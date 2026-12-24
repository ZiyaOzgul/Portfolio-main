"""Builds the stylised avatar of Ziya from code and exports it as GLB.

Run (no Blender window needed):
  blender -b --factory-startup --python art/avatar/build_avatar.py -- --out <dir> [--views front,side,q] [--glb <file>]
Then render the poster from the live scene: node art/avatar/poster.mjs

Units: the pupils are 0.66 apart. Z is up, the face looks towards -Y, eyes sit at z = 0.
The face is measured from a photo (face.npz and skin.png, written by measure_face.py). Organic shapes are
signed distance fields meshed with OpenVDB; the clothes come from outfit.py. Hair, beard and brows are not in the
file as meshes: it carries guide lines, and strands.js grows the single hairs from them in the browser.
Animated parts stay separate objects with their origin at the pivot: Head, EyeL/R, LidL/R, LashL/R.
"""
import argparse
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from kit import M, TINT, apply_mods, cap, ell, mesh_sdf, poly, scene, shade_by_field, smax, smin, smooth, srgb, step  # noqa: E402
from outfit import bust, dress  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=".")
ap.add_argument("--views", default="", help="previews without hair, which only the site grows")
ap.add_argument("--glb", default="")
ap.add_argument("--blend", default="")
ap.add_argument("--size", type=int, default=700)
args = ap.parse_args(argv)
rng = random.Random(7)


# ---------- head ----------
# Measured from a photo by measure_face.py: landmark positions, beard density and the unrolled skin.
HERE = os.path.dirname(os.path.abspath(__file__))
FACE = np.load(os.path.join(HERE, "face.npz"))
LM = FACE["P"].astype(float) + (0, -0.60, 0)
AX0, AX1, AZ0, AZ1 = FACE["area"]
TZ0, TZ1 = FACE["saved"]  # height range of skin.png
EX, EY, EZ, ER = 0.330, -0.424, 0.0, 0.185  # eye centre and radius


def plate(pts, val, smooth_=1e-4):
    """Thin plate spline through scattered values."""
    d = np.linalg.norm(pts[:, None] - pts[None], axis=2)
    K = d * d * np.log(d + 1e-9) + np.eye(len(pts)) * smooth_
    A = np.c_[np.ones(len(pts)), pts]
    w = np.linalg.solve(np.block([[K, A], [A.T, np.zeros((3, 3))]]), np.r_[val, np.zeros(3)])

    def f(q):
        r = np.linalg.norm(q[:, None] - pts[None], axis=2)
        return (r * r * np.log(r + 1e-9)) @ w[:-3] + np.c_[np.ones(len(q)), q] @ w[-3:]
    return f


def lookup(tab, x, z):
    """Bilinear read of a table over (|x|, z)."""
    u = np.clip(np.abs(x) / FH, 0, tab.shape[0] - 1.001)
    v = np.clip((z - FZ0) / FH, 0, tab.shape[1] - 1.001)
    i, j = u.astype(int), v.astype(int)
    a, b_ = u - i, v - j
    return (tab[i, j] * (1 - a) * (1 - b_) + tab[i + 1, j] * a * (1 - b_)
            + tab[i, j + 1] * (1 - a) * b_ + tab[i + 1, j + 1] * a * b_)


FH, FZ0 = 0.0075, -1.35
_u, _v = np.meshgrid(np.arange(0, 0.95, FH), np.arange(FZ0, 0.75, FH), indexing="ij")
_q = np.c_[_u.ravel(), _v.ravel()]
FRONT = plate(LM[:468][:, [0, 2]], LM[:468, 1])(_q).reshape(_u.shape)
OVAL_P = LM[FACE["oval"]][:, [0, 2]]
OVAL_D = poly(_u, _v, OVAL_P)
EYE_P = LM[FACE["eye"]][:, [0, 2]] * (-1, 1)
EYE_D = poly(_u, _v, EYE_P)
LIP_D = poly(_u, _v, LM[FACE["lips"]][:, [0, 2]])
_g = np.gradient(FRONT, FH)
SLOPE = 1 / np.sqrt(1 + _g[0] ** 2 + _g[1] ** 2)
# Fold above the upper lid
_top = np.interp(_u, EYE_P[:9, 0][np.argsort(EYE_P[:9, 0])], EYE_P[:9, 1][np.argsort(EYE_P[:9, 0])])
CREASE = 0.016 * np.exp(-((_v - _top - 0.038) / 0.010) ** 2) * step(0.17, 0.23, _u) * step(0.54, 0.46, _u)
BEARD_D = FACE["beard"].astype(float) / 255


def density(x, z):
    """Beard density read from the photo."""
    h, w = BEARD_D.shape
    i = np.clip(((AZ1 - z) / (AZ1 - AZ0) * (h - 1)).round().astype(int), 0, h - 1)
    j = np.clip(((x - AX0) / (AX1 - AX0) * (w - 1)).round().astype(int), 0, w - 1)
    return BEARD_D[i, j]


# Ear: a shell that stands off the head, leaning back
EAR_C, EAR_OUT, EAR_LEAN = (0.785, 0.26, -0.12), 0.30, 0.17


def ear_point(u, v, w=0.0):
    """Ear plane to head space. u: backwards, v: up, w: away from the head."""
    a, dz = u * math.cos(EAR_LEAN) + v * math.sin(EAR_LEAN), v * math.cos(EAR_LEAN) - u * math.sin(EAR_LEAN)
    return (EAR_C[0] + a * math.sin(EAR_OUT) + w * math.cos(EAR_OUT), EAR_C[1] + a * math.cos(EAR_OUT) - w * math.sin(EAR_OUT), EAR_C[2] + dz)


def ear(S):
    dx, dy, dz = (S[i] - EAR_C[i] for i in range(3))
    a, w = dy * math.cos(EAR_OUT) + dx * math.sin(EAR_OUT), dx * math.cos(EAR_OUT) - dy * math.sin(EAR_OUT)
    u, v = a * math.cos(EAR_LEAN) - dz * math.sin(EAR_LEAN), a * math.sin(EAR_LEAN) + dz * math.cos(EAR_LEAN)
    r = np.sqrt((u / (0.138 * (1 - 0.35 * step(0.02, -0.235, v)))) ** 2 + (v / 0.235) ** 2)
    lobe = step(-0.10, -0.16, v)
    open_ = step(-0.02, -0.07, u) * step(0.05, -0.02, v)  # no rim where the ear meets the cheek
    h = 0.034 * np.exp(-((r - 0.90) / 0.13) ** 2) * (1 - open_) * (1 - 0.6 * lobe)  # helix
    h = h + 0.026 * np.exp(-((np.hypot((u + 0.015) / 0.075, (v + 0.01) / 0.125) - 1) / 0.22) ** 2) * step(-0.06, 0.0, u) * (1 - lobe)  # antihelix
    h = h - 0.036 * step(1.0, 0.45, np.hypot((u + 0.025) / 0.065, (v + 0.045) / 0.085))  # concha
    h = h + 0.034 * np.exp(-((u + 0.095) / 0.022) ** 2 - ((v + 0.045) / 0.035) ** 2)  # tragus
    h = h + 0.012 * lobe
    return smax(smax((r - 1) * 0.13, (w - h) * 0.8, 0.015), -0.075 - w, 0.02)


def skull(P):
    """Everything behind the measured face."""
    x, y, z = P
    S = (np.abs(x), y, z)
    d = ell(P, (0, 0.16, 0.36), (0.77, 0.90, 0.80))
    d = smin(d, ell(P, (0, 0.02, -0.34), (0.70, 0.62, 0.62)), 0.20)
    d = smin(d, ell(S, (0.30, -0.18, -0.68), (0.30, 0.34, 0.22)), 0.18)
    d = smin(d, cap(S, (0.53, 0.14, -0.54), (0.24, -0.42, -0.94), 0.125, 0.105), 0.10)  # jaw, with its corner below the ear
    d = smin(d, cap(S, (0.55, 0.14, -0.54), (0.60, 0.10, -0.15), 0.120, 0.100), 0.10)
    d = smin(d, ell(P, (0, -0.42, -0.90), (0.27, 0.24, 0.17)), 0.20)
    return d


def head(P):
    x, y, z = P
    S = (np.abs(x), y, z)
    d = skull(P)
    near = y < 0.25
    f = (lookup(FRONT + CREASE, x, z) - y) * lookup(SLOPE, x, z)
    m = step(0.0, -0.16, lookup(OVAL_D, x, z)) * step(0.25, -0.10, y) * (z > FZ0) * (z < 0.70)
    d = d * (1 - m) + f * m
    # Eye openings: a shallow pocket the eyeball sits in
    hole = np.maximum(lookup(EYE_D, x, z), y - lookup(FRONT, x, z) - 0.075)
    d = np.where(near & (np.abs(z) < 0.2), smax(d, -hole, 0.008), d)
    # Ears
    d = smin(d, ear(S), 0.025)
    return smin(d, bust(P), 0.08)


def skin(P):
    """The head runs on into neck and chest; what the clothes hide is cut away."""
    x, y, z = P
    hidden = np.minimum(-1.47 - z, np.maximum(np.abs(x) - 0.60, y - 0.30))
    return np.maximum(np.maximum(head(P), hidden), -2.25 - z)


def surf_y(x, z, f=head):
    """y of the front surface at (x, z)."""
    ys = np.linspace(-1.4, 0.2, 1601)
    v = f((np.full_like(ys, x), ys, np.full_like(ys, z)))
    return float(ys[int(np.argmax(v < 0))])


H = mesh_sdf("Skin", skin, (-1.0, -1.20, -2.28), (1.0, 1.2, 1.25), 0.0100, "skin", 15000)
_bm = bmesh.new()
_bm.from_mesh(H.data)
for _ in range(2):  # the neck is nearly straight: long triangles there would show as stripes
    long_ = [e for e in _bm.edges if e.calc_length() > 0.075 and max(v.co.z for v in e.verts) < -1.05 and min(v.co.y for v in e.verts) < 0.3]
    bmesh.ops.subdivide_edges(_bm, edges=long_, cuts=1, use_grid_fill=False)
    bmesh.ops.triangulate(_bm, faces=[f for f in _bm.faces if len(f.verts) > 3])
_bm.to_mesh(H.data)
_bm.free()


def side_beard(x, y, z):
    """Sideburn in front of the ear that widens into a band along the jaw."""
    front = np.interp(z, [-1.0, -0.75, -0.60, -0.45, -0.30, 0.0, 0.3], [-0.60, -0.50, -0.28, -0.10, -0.05, -0.07, -0.12])
    under = np.interp(y, [-0.42, -0.10, 0.17], [-1.00, -0.83, -0.66])
    return (step(front - 0.07, front + 0.07, y) * step(0.16, 0.07, y - 0.08 * step(-0.40, -0.55, z))
            * step(under - 0.03, under + 0.06, z) * step(0.40, 0.30, z) * step(0.46, 0.60, np.abs(x)))


def beard_at(x, y, z):
    """Beard density in 3D: the photo in front, a sideburn up to the hair at the side."""
    side = side_beard(x, y, z)
    return np.maximum(density(x, z) * step(0.05, -0.10, y), 1.0 * side)


shade_by_field(H, head)

# Face coordinates double as texture coordinates; everything behind the ears samples plain skin
_uv = H.data.uv_layers.new(name="UV")
_co = [v.co for v in H.data.vertices]
for poly_ in H.data.polygons:
    mid = sum((_co[i] for i in poly_.vertices), Vector()) / len(poly_.vertices)
    back = mid.z < -1.30 or mid.y > (0.10 if mid.z < -0.55 else -0.07) or (mid.z < -0.95 and mid.y > -0.42) or (mid.y > -0.42 and mid.z < np.interp(mid.y, [-0.42, -0.10, 0.17], [-1.03, -0.85, -0.68]))  # behind the ears, and the neck behind the chin
    for li in poly_.loop_indices:
        c = _co[H.data.loops[li].vertex_index]
        z_ = TZ0 if back else min(c.z, TZ1 - 0.02)
        _uv.data[li].uv = ((c.x - AX0) / (AX1 - AX0), (max(z_, TZ0 + 0.02) - TZ0) / (TZ1 - TZ0))
_nt = M["skin"].node_tree
_tex = _nt.nodes.new("ShaderNodeTexImage")
_tex.image = bpy.data.images.load(os.path.join(HERE, "skin.png"))
_vc, _mx = _nt.nodes.new("ShaderNodeVertexColor"), _nt.nodes.new("ShaderNodeMix")
_vc.layer_name = "Col"  # baked shadow, multiplied with the skin
_mx.data_type, _mx.blend_type = "RGBA", "MULTIPLY"
_mx.inputs[0].default_value = 1
_nt.links.new(_tex.outputs["Color"], _mx.inputs[6])
_nt.links.new(_vc.outputs["Color"], _mx.inputs[7])
_nt.links.new(_mx.outputs[2], next(n for n in _nt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])


# ---------- swept lines ----------
def sweep(paths, name, mat, sides=5):
    """paths: list of (points, widths, thicknesses, normals)."""
    V, F = [], []
    for pts, w, th, nr in paths:
        base = len(V)
        n = len(pts)
        for i in range(n):
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            nn = (nr[i] - t * nr[i].dot(t)).normalized()
            s = t.cross(nn)
            for k in range(sides):
                a = 2 * math.pi * k / sides
                V.append(pts[i] + s * (math.cos(a) * w[i]) + nn * (math.sin(a) * th[i]))
        for i in range(n - 1):
            for k in range(sides):
                a, b = base + i * sides + k, base + i * sides + (k + 1) % sides
                F.append((a, b, b + sides, a + sides))
        F.append(tuple(base + k for k in reversed(range(sides))))
        F.append(tuple(base + (n - 1) * sides + k for k in range(sides)))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], F)
    me.materials.append(M[mat])
    me.update()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    smooth(o)
    return o

# ---------- hair ----------
HC = Vector((0, 0.16, 0.36))  # hair centre
U = rng.uniform


def toward(az, pol):
    """Direction from the hair centre. az: 0 = front, +90 deg = +X. pol: 0 = crown."""
    return Vector((math.sin(pol) * math.sin(az), -math.sin(pol) * math.cos(az), math.cos(pol)))


def polar(d):
    return math.atan2(d.x, -d.y), math.acos(max(-1.0, min(1.0, d.z)))


def hair_volume(az, pol):
    """Full and loose on top, cropped around the ears and the nape."""
    front = 0.5 + 0.5 * np.cos(az)
    v = 0.110 + 0.160 * np.exp(-(pol / 0.85) ** 2) + 0.055 * front * np.exp(-((pol - 0.75) / 0.30) ** 2)
    return v - 0.088 * step(0.92, 1.22, pol)


def hairline(y):
    """Height at which the hair starts, from the forehead (left) to the nape."""
    return np.interp(y, [-0.80, -0.60, -0.45, -0.30, -0.14, 0.08, 0.16, 0.38, 0.48, 0.95],
                     [0.76, 0.72, 0.60, 0.32, 0.05, 0.05, 0.12, 0.12, -0.30, -0.52])


def hair(P):
    """Dark mass under the hairs."""
    x, y, z = P
    dx, dy, dz = x / 0.78, (y - 0.16) / 0.91, (z - 0.36) / 0.81
    k = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
    pol, az = np.arccos(np.clip(dz / k, -1, 1)), np.arctan2(x, -(y - 0.16))
    d = (k - 1) * 0.83 - hair_volume(az, pol) * 0.50
    d = smax(d, hairline(y) + 0.035 * np.sin(13 * az) + 0.02 - z, 0.05)
    return smax(d, -(head(P) + 0.02), 0.01)


HAIR = mesh_sdf("Hair", hair, (-1.25, -1.20, -0.75), (1.25, 1.45, 1.75), 0.030, "hair", 2200)

WHORL = Vector((0.12, 0.42, 1)).normalized()  # the hair falls away from this point at the back of the crown
PART = -0.25  # the fringe falls away from a loose parting
groom = []  # guide lines; the site grows `hairs` single hairs around each


def guide(pts, r0, r1, hairs, width, tone, out=None):
    """r0, r1: radius of the lock at root and tip. width: half the thickness of a hair. out: away from the skin."""
    groom.append((pts, r0, r1, hairs, width, tone, out or (pts[0] - HC).normalized()))


def lock(d, turn, length, height, curl, n=7):
    """Path of one lock: starts at direction d, leaves the whorl, turned by `turn`, and bends by `curl` on its way.

    height: function of 0..1 that says how far it stands off the volume below it.
    """
    t_ = d - WHORL
    t_ = (t_ - d * t_.dot(d)).normalized()
    t_.rotate(Quaternion(d, turn))
    out = []
    for i in range(n):
        t = i / (n - 1)
        az, pol = polar(d)
        r = 1 / math.sqrt((d.x / 0.78) ** 2 + (d.y / 0.91) ** 2 + (d.z / 0.81) ** 2)
        r += float(hair_volume(az, pol)) * min(1.0, 0.30 + 1.5 * t) + height(t)
        out.append(HC + d * r)
        d = (d + t_ * (length / (n - 1) / r)).normalized()
        t_ = (t_ - d * t_.dot(d)).normalized()
        t_.rotate(Quaternion(d, curl / (n - 1)))
    return out


def seen(d):
    """The visitor never sees the back of the head."""
    return d.y < 0.52 or d.z > 0.80


def clear(paths, gap=0.012):
    """Keep the paths outside the face."""
    c = np.array([p for g in paths for p in g[0]])
    d = np.clip(gap - head(tuple(c.T)), 0, None)[:, None]
    out = c - np.array(HC)
    c = c + out / np.linalg.norm(out, axis=1, keepdims=True) * d
    at = np.cumsum([0] + [len(g[0]) for g in paths])
    return [([Vector(p) for p in c[a:b]], *g[1:]) for g, a, b in zip(paths, at, at[1:])]


def bend(least, most):
    """Curl to one side or the other, never straight."""
    return U(least, most) * (1 if rng.random() < 0.5 else -1)


def tone():
    return U(0.55, 1.25)


def tuft(d, turn, length, lift, flick, curl, count, hairs, spread=0.075, n=7):
    """A few locks that start side by side and share one tip, like hair ruffled by hand."""
    side = d.cross(Vector((U(-1, 1), U(-1, 1), U(-1, 1)))).normalized()
    ahead = d.cross(side)
    shade = tone()
    for i in range(count):
        a = 2 * math.pi * (i + U(-0.3, 0.3)) / count
        r = spread * U(0.4, 1.0)
        off = side * (math.cos(a) * r) + ahead * (math.sin(a) * r)
        up, out_ = lift * U(0.4, 1.3), flick * U(0.6, 1.3)
        root_ = (d + off).normalized()
        if not seen(root_):
            continue
        path = lock(root_, turn + U(-0.18, 0.18), length * U(0.75, 1.12), lambda t: up * math.sin(math.pi * min(1.0, 0.85 * t + 0.1)) + out_ * t * t,
                    curl + U(-0.35, 0.35), n)
        pull = U(0.55, 0.9)
        guide([q - off * (pull * (j / (n - 1)) ** 1.3) for j, q in enumerate(path)], U(0.042, 0.060), U(0.008, 0.024), hairs, 0.0023, shade * U(0.85, 1.15))


# Sides and nape: cropped, combed down, close to the head
for i in range(430):
    d = toward((1 if i % 2 else -1) * U(0.90, 2.3), U(1.00, 1.95))
    q = HC + d * 0.85
    low = float(hairline(np.array([q.y]))[0])
    if q.z < low + 0.02 or not seen(d):
        continue
    pol = polar(d)[1]
    rise = U(0.006, 0.026) + 0.06 * float(step(1.25, 1.00, pol))
    path = lock(d, U(-0.30, 0.30), max(0.06, min(U(0.13, 0.24), q.z - low + 0.05)), lambda t: rise * (0.2 + t), U(-0.7, 0.7), 4)
    guide(path, U(0.045, 0.060), U(0.026, 0.048), 26, 0.0021, tone() * 0.9)
# Top: tufts that point in different directions; some stand up, some lie down
for i in range(150):
    pol = 0.08 + 1.04 * math.sqrt((i + 0.5) / 150)
    az = i * 2.399963 + U(-0.15, 0.15)
    up = rng.random() < 0.45
    tuft(toward(az, pol), 0.35 * math.sin(3 * az + 0.7) + rng.gauss(0, 0.65), U(0.28, 0.52), U(0.010, 0.085), U(0.05, 0.17) if up else U(-0.06, 0.03),
         bend(0.6, 2.2), 5, 24, 0.080, 8)
# Fringe: uneven tufts that stop above the brows
for i in range(30):
    az = -1.02 + 2.04 * (i + U(-0.45, 0.45)) / 29
    away = math.tanh(3 * (az - PART))
    tuft(toward(az, U(0.70, 0.98)), 0.30 * away + U(-0.40, 0.40), U(0.40, 0.74) + 0.05 * abs(az), U(0.03, 0.09), U(-0.05, 0.06), bend(0.5, 2.0), 4, 22, 0.070, 8)
for i in range(70):  # a short layer behind it covers the hairline
    az = -1.15 + 2.3 * (i + U(-0.4, 0.4)) / 69
    rise = U(0.005, 0.03)
    guide(lock(toward(az, U(0.84, 1.06)), 0.25 * math.tanh(3 * (az - PART)) + U(-0.3, 0.3), U(0.18, 0.34), lambda t: rise, U(-0.6, 0.6), 5),
          U(0.045, 0.065), U(0.016, 0.040), 16, 0.0020, tone())
# Loose hairs that break up the outline
for i in range(320):
    d = toward(U(-math.pi, math.pi), U(0.05, 1.20))
    if not seen(d):
        continue
    flick = U(0.02, 0.17)
    guide(lock(d, rng.gauss(0, 0.9), U(0.22, 0.50), lambda t: 0.02 + flick * t * t, bend(0.8, 3.0), 13), 0.05, U(0.02, 0.07), 4, 0.0018, tone() * 1.2)
_n = 0
while _n < 150:  # fine short hairs along the temples, so the hair does not end in a hard edge
    d = toward((1 if _n % 2 else -1) * U(0.70, 1.45), U(1.10, 1.80))
    q = HC + d * 0.86
    if not -0.02 < q.z - float(hairline(np.array([q.y]))[0]) < 0.10:
        continue
    guide(lock(d, U(-0.5, 0.5), U(0.07, 0.14), lambda t: 0.006, U(-0.8, 0.8), 4), 0.030, 0.020, 8, 0.0017, tone())
    _n += 1
groom = clear(groom)
SCALP = len(groom)


# ---------- beard body ----------
_soft = BEARD_D.copy()
for _ in range(4):  # box blur, so the pixels of the density map leave no steps in the surface
    for ax_ in (0, 1):
        _soft = sum(np.roll(_soft, k, ax_) for k in (-2, -1, 0, 1, 2)) / 5


def soft_density(x, z):
    h, w = _soft.shape
    i, j = np.clip((AZ1 - z) / (AZ1 - AZ0) * (h - 1), 0, h - 1.001), np.clip((x - AX0) / (AX1 - AX0) * (w - 1), 0, w - 1.001)
    a, b = i.astype(int), j.astype(int)
    u, v = i - a, j - b
    return _soft[a, b] * (1 - u) * (1 - v) + _soft[a + 1, b] * u * (1 - v) + _soft[a, b + 1] * (1 - u) * v + _soft[a + 1, b + 1] * u * v


def beard_depth(x, y, z):
    """How far the beard stands off the skin: thickest in the moustache, thinning out towards the ears."""
    a = np.abs(x)
    m = np.maximum(soft_density(x, z) * step(0.05, -0.10, y), side_beard(x, y, z))
    lip = step(-0.008, 0.026, lookup(LIP_D, x, z))
    m = m * np.where(y < -0.45, lip, 1.0)
    stache = step(-0.78, -0.68, z) * step(0.46, 0.38, a)
    full = 0.046 + 0.030 * stache * step(0.42, 0.12, a) - 0.016 * step(0.42, 0.62, a) - 0.040 * step(-0.75, -0.40, z) * (1 - stache)
    full = np.maximum(full, 0) * (1 - 0.45 * step(-0.72, -0.76, z) * step(-0.96, -0.90, z) * step(0.24, 0.18, a))  # the soul patch lies flatter
    clumps = np.sin(34 * x + 5 * np.sin(8 * z)) * np.sin(15 * z + 6 * y + 4 * a) + 0.6 * np.sin(57 * x - 21 * z)
    m = m * (1 - step(-0.94, -1.02, z) * step(-0.52, -0.40, y))  # not on the throat
    return full * (0.55 * step(0.25, 0.70, m) + 0.45 * step(0.45, 1.0, m)) * (1 + 0.14 * clumps)  # long slope, no visible rim


def beard_mass(P):
    """The body of the beard: a layer that swells out of the skin, and a wedge on the chin that narrows to a point."""
    x, y, z = P
    S = (np.abs(x), y, z)
    d = cap((x * 0.60, y, z), (0, -0.640, -0.985), (0, -0.670, -1.120), 0.158, 0.055)
    d = smin(d, cap(S, (0.16, -0.56, -0.995), (0.46, -0.24, -0.90), 0.105, 0.010), 0.08)
    d = d + 0.045 * step(0.26, 0.44, np.abs(x))  # sinks into the jaw
    d = d + 0.010 * step(0.34, 0.20, np.abs(x)) * np.sin(31 * x + 3 * np.sin(9 * z)) * np.sin(7 * z + 5 * y)
    skin_ = head(P)
    d = smin(d, skin_ + 0.012 - beard_depth(x, y, z), 0.02) + 0.010  # the hairs fill the rest
    return np.maximum(d, -(skin_ + 0.006))


BEARD = mesh_sdf("BeardBody", beard_mass, (-0.92, -1.15, -1.45), (0.92, 0.35, 0.45), 0.0125, "hair", 3600)
_bm = bmesh.new()  # crumbs where the body dives under the skin
_bm.from_mesh(BEARD.data)
_todo = set(_bm.verts)
while _todo:
    part, edge = set(), [_todo.pop()]
    while edge:
        v = edge.pop()
        part.add(v)
        near_ = [e.other_vert(v) for e in v.link_edges if e.other_vert(v) in _todo]
        _todo.difference_update(near_)
        edge += near_
    if len(part) < 60:
        bmesh.ops.delete(_bm, geom=list(part), context="VERTS")
_bm.to_mesh(BEARD.data)
_bm.free()


# ---------- eyes ----------
def ball(name, r, segs=28, rings=20, angles=None):
    """Sphere whose pole looks at -Y, so ring index maps to the angle from the gaze."""
    V, F = [(0, -r, 0)], []
    for i in range(1, rings):
        a = math.radians(angles[i]) if angles else math.pi * i / rings
        for k in range(segs):
            b = 2 * math.pi * k / segs
            V.append((r * math.sin(a) * math.cos(b), -r * math.cos(a), r * math.sin(a) * math.sin(b)))
    V.append((0, r, 0))
    ring_of = []
    for k in range(segs):
        F.append((0, 1 + k, 1 + (k + 1) % segs))
        ring_of.append(0)
    for i in range(rings - 2):
        for k in range(segs):
            a, b = 1 + i * segs + k, 1 + i * segs + (k + 1) % segs
            F.append((a, a + segs, b + segs, b))
            ring_of.append(i + 1)
    e = len(V) - 1
    for k in range(segs):
        F.append((e, 1 + (rings - 2) * segs + (k + 1) % segs, 1 + (rings - 2) * segs + k))
        ring_of.append(rings - 1)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    smooth(o)
    return o, ring_of


def lid(name, r, cut, tilt, thick=0.004):
    """Upper eyelid used for blinking: a cap of a sphere that waits behind the skin, origin at the eye centre."""
    o, _ = ball(name, r, 20, 16)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    n = Vector((tilt, 0, 1)).normalized()
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=n * cut, plane_no=n,
                           clear_inner=True)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y > 0.05], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    o.data.materials.append(M["lid"])
    s = o.modifiers.new("s", "SOLIDIFY")
    s.thickness = thick
    s.offset = 1
    apply_mods(o)
    smooth(o)
    return o


EYE_ANGLES = [0, 4, 8, 9.5, 12, 15, 18, 20, 22, 24.5, 30, 38, 48, 62, 80, 110, 145, 180]
IRIS = [(0, "#070606"), (8, "#070606"), (9.5, "#4A3A1E"), (12, "#806431"), (15, "#77683A"), (18, "#565433"), (20, "#33341F"),
        (22, "#4F4A40"), (24.5, "#DDD5CB"), (38, "#D8CDC2"), (62, "#C09C90"), (180, "#B08A7E")]


def paint_eye(o):
    """Pupil, iris fibres and a white that turns pink in the corners and darker under the upper lid."""
    c = np.array([v.co for v in o.data.vertices]) / ER
    ang = np.degrees(np.arccos(np.clip(-c[:, 1], -1, 1)))
    stops = np.array([srgb(h) for _, h in IRIS])
    col = np.stack([np.interp(ang, [a for a, _ in IRIS], stops[:, k]) for k in range(3)], 1)
    fibre = 1 + 0.22 * np.sin(np.arctan2(c[:, 2], c[:, 0]) * 13) * ((ang > 9) & (ang < 19))
    low = 1 + 0.55 * np.clip(-c[:, 2] / 0.3, -0.6, 1) * ((ang > 8.5) & (ang < 19))
    under = 1 - 0.55 * step(0.12, 0.42, c[:, 2])
    col = np.clip(col * (fibre * low * under)[:, None], 0, 1)
    a = o.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[col, np.ones(len(col))].astype(np.float32).ravel())


parts = {}
for sx, tag in ((1, "L"), (-1, "R")):
    c = Vector((sx * EX, EY, EZ))
    eye, _ = ball("Eye" + tag, ER, 40, len(EYE_ANGLES) - 1, EYE_ANGLES)
    eye.data.materials.append(M["eye"])
    paint_eye(eye)
    g, _ = ball("Glint" + tag, 0.0095, 10, 8)
    g.data.materials.append(M["glint"])
    g.location = c + Vector((-0.026, -ER * 0.960, 0.028))
    eye.location = c
    up = lid("Lid" + tag, ER + 0.005, float(EYE_P[:, 1].max()) + 0.020, 0.05 * sx)
    up.location = c
    parts[tag] = (eye, g, up)
    # Lash lines along the measured edge of the lids
    corner = [Vector((sx * p[0], 0, p[1])) for p in EYE_P]
    for name, line, w_ in (("Lash", corner[:9], 0.0085), ("LowLash", corner[8:] + corner[:1], 0.0020)):
        for p in line:
            p.y = float(lookup(FRONT, np.array([p.x]), np.array([p.z]))[0]) - 0.002
        if name == "Lash":
            line[0] = line[0] + Vector((sx * 0.018, 0.012, -0.004))
        n = len(line)
        k = [w_ * (0.35 + 0.65 * math.sin(math.pi * min(1, 0.25 + i / (n - 1) * 0.75))) for i in range(n)]
        if name == "Lash":  # its own object: a blink flips it down onto the lower lid
            lash = sweep([([p - c for p in line], k, [0.6 * w for w in k], [Vector((0, -1, 0))] * n)], "Lash" + tag, "brow", 5)
            lash.location = c
            parts[tag] += (lash,)
        else:
            sweep([(line, k, [0.6 * w for w in k], [Vector((0, -1, 0))] * n)], name, "brow", 5)


# ---------- glasses ----------
GX, GZ, GR, GY = 0.385, -0.115, 0.275, -0.905


def tube(pts, r, name, mat="frame", sides=8, closed=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    s = cu.splines.new("NURBS" if not closed else "POLY")
    s.points.add(len(pts) - 1)
    for p, q in zip(s.points, pts):
        p.co = (*q, 1)
    s.use_cyclic_u = closed
    if not closed:
        s.use_endpoint_u = True
        s.order_u = 3
        cu.resolution_u = 4
    cu.bevel_depth = r
    cu.bevel_resolution = max(0, sides // 4 - 1)
    cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(o)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    me.materials.clear()
    me.materials.append(M[mat])
    smooth(o)
    return o


def rim_y(x):
    return GY + 0.13 * (abs(x) / 0.6) ** 2  # slight wrap around the face


for sx in (1, -1):
    ring = [(sx * GX + GR * math.cos(a), rim_y(sx * GX + GR * math.cos(a)), GZ + GR * 0.97 * math.sin(a))
            for a in [2 * math.pi * i / 48 for i in range(48)]]
    tube(ring, 0.0095, "Rim", closed=True)
    me = bpy.data.meshes.new("Lens")
    me.from_pydata([(sx * GX, rim_y(GX) - 0.02, GZ)] + ring, [],
                   [(0, 1 + i, 1 + (i + 1) % 48) if sx > 0 else (0, 1 + i, 1 + (i + 1) % 48) for i in range(48)])
    me.materials.append(M["lens"])
    o = bpy.data.objects.new("Lens", me)
    scene.collection.objects.link(o)
    smooth(o)
    xo = GX + GR
    tube([(sx * (xo - 0.005), rim_y(xo), -0.02), (sx * (xo + 0.08), rim_y(xo) + 0.02, 0.0),
          (sx * (xo + 0.14), rim_y(xo) + 0.16, 0.01), (sx * 0.80, -0.22, 0.015), (sx * 0.765, 0.14, 0.05), (sx * 0.750, 0.32, 0.0), (sx * 0.74, 0.38, -0.08)],
         0.0105, "Temple")
# Three hoops, only in the character's own left ear: up the edge from the lobe
for u_, v_, er in ((0.015, -0.245, 0.050), (0.080, -0.165, 0.042), (0.118, -0.070, 0.036)):
    ex, ey, ez = ear_point(u_, v_)
    hoop = [(ex + 0.35 * er * math.cos(a), ey + er * math.cos(a), ez + er * math.sin(a))
            for a in [2 * math.pi * i / 24 for i in range(24)]]
    tube(hoop, 0.0095, "Hoop", "silver", closed=True)
xi = GX - GR
tube([(-xi - 0.012, rim_y(xi), GZ + 0.085), (-xi * 0.7, GY - 0.015, GZ + 0.125), (0, GY - 0.02, GZ + 0.135),
      (xi * 0.7, GY - 0.015, GZ + 0.125), (xi + 0.012, rim_y(xi), GZ + 0.085)], 0.0115, "Bridge")


# ---------- clothes ----------
bodies = dress()


# ---------- colour ----------
def tint(o, low, high, k):
    """Colour a mesh between two tones by a 0..1 value per vertex."""
    a, b = np.array(srgb(low)), np.array(srgb(high))
    k = np.clip(k, 0, 1)[:, None]
    c = o.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    c.data.foreach_set("color", np.c_[a * (1 - k) + b * k, np.ones(len(k))].astype(np.float32).ravel())


def ridges(o):
    """How far each vertex stands out from its neighbours: creases low, ridges high."""
    me = o.data
    n = len(me.vertices)
    co, no = np.empty(n * 3), np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    e = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", e)
    e = np.r_[e.reshape(-1, 2), e.reshape(-1, 2)[:, ::-1]]
    cnt = np.maximum(np.bincount(e[:, 0], minlength=n), 1)

    def mean(v):
        return np.stack([np.bincount(e[:, 0], v[e[:, 1], i], n) for i in range(v.shape[1])], 1) / cnt[:, None]

    h = ((co - mean(co)) * no).sum(1, keepdims=True)
    for _ in range(3):
        h = 0.5 * h + 0.5 * mean(h)
    h = h[:, 0]
    lo, hi = np.percentile(h, [8, 92])
    return (h - lo) / (hi - lo), co


tint(HAIR, "#050404", "#0B0909", ridges(HAIR)[0])
tint(BEARD, "#060505", "#0D0B0A", ridges(BEARD)[0])


# ---------- beard and brow hairs ----------
def tree(*objs):
    V, F = [], []
    for o in objs:
        n = len(V)
        V += [v.co.copy() for v in o.data.vertices]
        F += [tuple(n + i for i in p.vertices) for p in o.data.polygons]
    return BVHTree.FromPolygons(V, F)


def settle(t, p, lift):
    """Lift a point that sank into the surface back on top of it. Returns point, normal, signed height."""
    q, n, _, _ = t.find_nearest(p)
    h = (p - q).dot(n)
    return (q + n * lift if h < lift else p), n, h


skin_t, beard_only, beard_t = tree(H), tree(BEARD), tree(H, BEARD)


def combed(p, m):
    """Direction and length of the beard hairs at p: the moustache outwards, the cheeks down, the chin to its point."""
    sx, a = (1 if p.x > 0 else -1), abs(p.x)
    if p.z > -0.70 and a < 0.38:
        flow, length = Vector((sx * (0.35 + 1.9 * a), 0, -0.80)), 0.080
    elif p.z > -0.92 and a > 0.45:
        flow, length = Vector((-sx * 0.10, -0.25, -1)), 0.058
    else:
        flow, length = Vector((-p.x * 0.7, -0.10, -1)), 0.072 - 0.026 * float(step(-0.98, -1.12, p.z))
    return flow, length * (0.6 + 0.4 * m)


def on_beard(p, n):
    """From a root in the skin to the surface of the beard above it."""
    hit, _, _, d = beard_only.ray_cast(p + n * 0.30, -n, 0.30)
    return hit if hit and d > 0.08 else p


def in_lips(pts, limit):
    return any(lookup(LIP_D, np.array([q.x]), np.array([q.z]))[0] < limit for q in pts)


# Roots spread over the skin, as dense as in the photo
def scatter(o, n, keep):
    o.data.calc_loop_triangles()
    tri = np.array([t.vertices[:] for t in o.data.loop_triangles])
    vco = np.array([v.co for v in o.data.vertices])
    tri = tri[keep(vco[tri].mean(1))]
    area = np.linalg.norm(np.cross(vco[tri[:, 1]] - vco[tri[:, 0]], vco[tri[:, 2]] - vco[tri[:, 0]]), axis=1)
    pick = nrng.choice(len(tri), n, p=area / area.sum())
    uv = nrng.random((n, 2))
    flip = uv.sum(1) > 1
    uv[flip] = 1 - uv[flip]
    return vco[tri[pick, 0]] + uv[:, :1] * (vco[tri[pick, 1]] - vco[tri[pick, 0]]) + uv[:, 1:] * (vco[tri[pick, 2]] - vco[tri[pick, 0]])


nrng = np.random.default_rng(5)
root_p = scatter(H, 40000, lambda c: (np.abs(c[:, 0]) < 0.85) & (c[:, 1] < 0.1) & (c[:, 2] < 0.40) & (c[:, 2] > -1.35))
mask = beard_at(*root_p.T)
roots = [(Vector(p), m) for p, m in zip(root_p, mask) 
         if m > 0.05 and not (p[2] < -0.95 and p[1] > -0.40) and float(ear((abs(p[0]), p[1], p[2]))) > 0.03]  # not on ears and neck


def beard_guide(p, n, m, base, hairs, spread, fine=1.0):
    flow, length = combed(p, m)
    flow += Vector((U(-0.30, 0.30), U(-0.12, 0.12), U(-0.12, 0.12)))
    flow = (flow - n * flow.dot(n) * 0.85).normalized()
    length *= U(0.65, 1.35)
    lift, curl = U(0.006, 0.034), U(-0.8, 0.8)
    side = flow.cross(n)
    pts = []
    for u in (0.0, 0.33, 0.67, 1.0):
        q = base + (flow + side * (curl * u * 0.35)) * (length * u) + n * (lift * math.sin(1.9 * u))
        pts.append(settle(beard_t, q, 0.002 + 0.004 * u)[0])
    if in_lips(pts[:3], 0.004) or in_lips(pts[3:], -0.012):
        return False
    guide(pts, spread, spread * U(0.5, 1.0), hairs, U(0.0014, 0.0021) * fine, U(0.6, 1.35), n)
    return True


done = 0
for p, m in roots:
    if done >= 2900:
        break
    side_ = abs(p.x) > 0.5 and p.z > -0.92
    if nrng.random() > max(m * (0.55 if side_ else 0.34), 0.5 * float(step(0.08, 0.25, m) * step(0.70, 0.45, m))):  # most at the thin edge
        continue
    _, n, _ = settle(skin_t, p, 0)
    thick = m > 0.45 and not side_
    done += beard_guide(p, n, m, on_beard(p, n), 8 if thick else 4, 0.024 if thick else 0.022, 0.85 if side_ else 1.0)
# The wedge on the chin has more surface than the skin below it
for p in scatter(BEARD, 1500, lambda c: (np.abs(c[:, 0]) < 0.42) & (c[:, 1] < -0.34) & (c[:, 2] < -0.72) & (c[:, 2] > -1.30)):
    p = Vector(p)
    q, n, _, _ = beard_only.find_nearest(p)
    if n.y < 0.35 and float(head(tuple(np.array([c]) for c in p))[0]) > 0.004:
        beard_guide(p, n, 1.0, p, 9, 0.024)

# Brows: short hairs inside the measured outline
BROW = LM[FACE["brow"]][:, [0, 2]] * (-1, 1)
x0, x1 = BROW[:, 0].min(), BROW[:, 0].max()
made = 0
while made < 440:
    x, z = U(x0 - 0.02, x1), U(BROW[:, 1].min(), BROW[:, 1].max())
    if poly(np.array([x]), np.array([z]), BROW)[0] > 0.004:
        continue
    t = (x - x0) / (x1 - x0)
    if rng.random() > min(1.0, 0.55 + 4 * t, 0.15 + 3 * (1 - t)):
        continue
    d = Vector((1, 0, 1.0 * (1 - t) ** 2 - 0.45 * t + U(-0.15, 0.15))).normalized() * U(0.045, 0.070)
    sx = 1 if made % 2 else -1
    pts = []
    for u in (0, 0.33, 0.67, 1.0):
        xx, zz = x + d.x * u, z + d.z * u
        yy = float(lookup(FRONT, np.array([xx]), np.array([zz]))[0])
        pts.append(Vector((sx * xx, yy - 0.003 - 0.007 * math.sin(u * 2.4), zz)))
    guide(pts, 0.010, 0.008, 6, 0.0014, U(0.7, 1.2), Vector((sx * 0.3 * t, -1, 0.1)).normalized())
    made += 1


# ---------- light inside the hair ----------
KEY = np.array([-3.5, -5.0, 3.5]) / math.sqrt(3.5 ** 2 + 25 + 3.5 ** 2)  # the main light in AvatarScene.jsx


def occlusion():
    """How much light reaches each guide point through the other hairs: from everywhere, and from the main light."""
    lo, h = np.array([-1.5, -1.5, -1.6]), 0.032
    shape = (np.array([3.0, 3.0, 3.6]) / h).astype(int)
    G = np.zeros(shape, np.float32)
    for pts, r0, r1, hairs, w, *_ in groom:
        c = np.array(pts)
        t = np.linspace(0, len(c) - 1, 14)
        q = np.stack([np.interp(t, np.arange(len(c)), c[:, k]) for k in range(3)], 1)
        size = np.linalg.norm(np.diff(c, axis=0), axis=1).sum()
        i = ((q - lo) / h).astype(int).clip(0, shape - 1)
        np.add.at(G, tuple(i.T), 1.6 * hairs * w * size / 14 / h ** 3)
    for _ in range(2):
        for ax_ in range(3):
            G = (np.roll(G, 1, ax_) + 2 * G + np.roll(G, -1, ax_)) / 4
    ax = [lo[k] + h * (np.arange(shape[k]) + 0.5) for k in range(3)]
    P = np.meshgrid(*ax, indexing="ij")
    G[(head(P) < -0.03) | (hair(P) < -0.02)] = 30

    def through(p, d):
        s = sum(G[tuple((((p + d * r) - lo) / h).astype(int).clip(0, shape - 1).T)] for r in np.arange(1.2, 14) * h) * h
        return np.exp(-0.75 * s)

    P = np.array([q for g in groom for q in g[0]])
    N = np.array([g[6] for g in groom for _ in g[0]])
    k = np.arange(22) + 0.5
    r_, a_ = np.sqrt(1 - (1 - 2 * k / 22) ** 2), k * 2.399963
    dirs = np.c_[r_ * np.cos(a_), r_ * np.sin(a_), 1 - 2 * k / 22]
    ao, total = np.zeros(len(P)), np.zeros(len(P))
    for d in dirs:
        wt = np.clip(N @ d + 0.3, 0, None)
        ao += wt * through(P, np.tile(d, (len(P), 1)))
        total += wt
    return ao / total, through(P, np.tile(KEY, (len(P), 1)))


AO, LIT = occlusion()
print("GROOM", len(groom), "guides", sum(g[3] for g in groom), "hairs; light", AO.mean().round(2), LIT.mean().round(2))


def groom_bytes(pivot):
    """The guides as 16-bit integers, y up like the GLB. Read by strands.js."""
    out, at = [], 0
    for pts, r0, r1, hairs, w, shade, n in groom:
        out.append([len(pts), hairs, r0 * 1e4, r1 * 1e4, w * 1e6, shade * 1e3, n.x * 1e4, n.z * 1e4, -n.y * 1e4])
        for p in pts:
            q = p - pivot
            out.append([q.x * 1e4, q.z * 1e4, -q.y * 1e4, AO[at] * 1e4, LIT[at] * 1e4])
            at += 1
    return np.round(np.concatenate(out)).astype("<i2").tobytes()


def curtain():
    """Rough strips in place of the locks, to shade the skin below them."""
    V, F = [], []
    for pts, *_ in groom[:SCALP]:
        for p, q in zip(pts[1:-1], pts[2:]):
            s = (q - p).cross(p - HC).normalized() * 0.022
            i = len(V)
            V += [p - s, p + s, q + s, q - s]
            F.append((i, i + 1, i + 2, i + 3))
    return V, F


# ---------- hierarchy ----------
root = bpy.data.objects.new("Avatar", None)
headp = bpy.data.objects.new("Head", None)
bodyp = bpy.data.objects.new("Body", None)
for e in (root, headp, bodyp):
    scene.collection.objects.link(e)
headp.location = (0, 0.12, -1.15)
headp.parent = bodyp.parent = root
bpy.context.view_layer.update()


def join(objs, name, parent):
    with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
        if len(objs) > 1:
            bpy.ops.object.join()
    o = objs[0]
    o.name = name
    adopt(o, parent)
    return o


def adopt(o, parent):
    o.parent = parent
    o.matrix_parent_inverse = parent.matrix_world.inverted()


for tag, trio in parts.items():
    for o in trio:
        adopt(o, headp)
H.name = "Skin"  # follows the head above and the body below: see bendNeck in AvatarScene.jsx
adopt(H, root)


# Soft shadows are baked into the vertex colours; the main light casts its own in the site
def scene_tree(objs):
    V, F = curtain()
    for o in objs:
        n = len(V)
        V += [v.co.copy() for v in o.data.vertices]
        F += [tuple(n + i for i in p.vertices) for p in o.data.polygons]
    return BVHTree.FromPolygons(V, F)


def openness(o, t, reach, rays=40):
    """Share of the hemisphere above each vertex that is free, 0..1."""
    k = np.arange(rays) + 0.5
    r_, a_ = np.sqrt(k / rays), k * 2.399963
    dirs = np.c_[r_ * np.cos(a_), r_ * np.sin(a_), np.sqrt(1 - k / rays)]
    out = np.empty(len(o.data.vertices))
    for v in o.data.vertices:
        n = v.normal
        s = n.cross(Vector((0.31, 0.17, 0.93))).normalized()
        c = n.cross(s)
        p, hit = v.co + n * 0.012, 0.0
        for x, y, z in dirs:
            d = t.ray_cast(p, s * x + c * y + n * z, reach)[3]
            if d is not None:
                hit += 1 - d / reach
        out[v.index] = 1 - hit / rays
    return out


def relax(o, k, times=2):
    e = np.array([x.vertices[:] for x in o.data.edges])
    cnt = np.bincount(e.ravel(), minlength=len(k)).clip(1)
    for _ in range(times):
        k = 0.5 * k + 0.5 * (np.bincount(e[:, 0], k[e[:, 1]], len(k)) + np.bincount(e[:, 1], k[e[:, 0]], len(k))) / cnt
    return k


def paint(o, col):
    a = o.data.color_attributes.get("Col") or o.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[np.clip(col, 0, 1), np.ones(len(col))].astype(np.float32).ravel())


occ = scene_tree([H, HAIR, BEARD] + bodies)
k = relax(H, openness(H, occ, 0.7))
co = np.array([v.co for v in H.data.vertices])
for i in np.where(co[:, 2] < -1.12)[0]:  # long triangles on the neck would show as stripes
    w = np.exp(-((co - co[i]) ** 2).sum(1) / 0.03)
    k[i] = (w * k).sum() / w.sum()
# No shadow on the rim of the eye openings: it would outline the lids during a blink
rim = step(0.030, 0.012, lookup(EYE_D, co[:, 0], co[:, 2])) * (co[:, 1] < -0.3) * (np.abs(co[:, 2]) < 0.2)
k = k * (1 - rim) + np.maximum(k, 0.86) * rim
furry = 0.8 * np.clip(density(co[:, 0], co[:, 2]) * 1.5, 0, 1) * (co[:, 1] < -0.1)  # no shadow line inside the beard
k = k * (1 - furry) + np.maximum(k, 0.9) * furry
k = k[:, None] ** 1.25
stub = 0.62 * side_beard(*co.T)[:, None]  # stubble tone under the hairs at the side
paint(H, (k + (1 - k) * np.array([0.34, 0.15, 0.11])) * (1 - stub * (1 - np.array([0.20, 0.17, 0.17]))))  # skin shadows stay warm
for o in bodies:
    k = relax(o, openness(o, occ, 1.0))[:, None]
    paint(o, TINT[o.data.materials[0].name] * (k + (1 - k) * 0.25))
join(bodies, "BodyMesh", bodyp)
join([o for o in scene.objects if o.type == "MESH" and o.parent is None and o.name.startswith("Lens")], "Lenses", headp)
join([o for o in scene.objects if o.type == "MESH" and o.parent is None], "HeadMesh", headp)

for o in scene.objects:  # only the skin and the cloth have textures
    if o.type == "MESH" and o != H and o.name != "BodyMesh":
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])

tris = {}
for o in scene.objects:
    if o.type == "MESH":
        o.data.calc_loop_triangles()
        tris[o.name] = len(o.data.loop_triangles)
print("TRIS", sum(tris.values()), tris)


def pack(path, hair_):
    """Store normals and colours of a GLB as integers instead of floats, and add the guides of the hair."""
    import json
    import struct

    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    doc, blob = json.loads(raw[20:20 + n]), raw[28 + n:]
    kind, coarse = {}, set()
    for m in doc["meshes"]:
        for p in m["primitives"]:
            kind.update({i: k for k, i in p["attributes"].items() if k in ("NORMAL", "COLOR_0")})
            if m["name"].startswith(("Hair", "HeadMesh")):
                coarse.add(p["attributes"]["NORMAL"])  # 8 bits are enough for hair
    # Positions and texture coordinates as 16-bit integers; the node scales them back
    small, uvs = {}, set()
    for node in doc["nodes"]:
        if "mesh" not in node or "children" in node or "rotation" in node:
            continue
        ids = sorted({p["attributes"]["POSITION"] for p in doc["meshes"][node["mesh"]]["primitives"]})
        if sum(doc["accessors"][i]["count"] for i in ids) < 2000:
            continue
        lo = np.min([doc["accessors"][i]["min"] for i in ids], 0)
        hi = np.max([doc["accessors"][i]["max"] for i in ids], 0)
        mid, half = (lo + hi) / 2, float((hi - lo).max() / 2)
        small.update({i: (mid, half) for i in ids})
        uvs |= {p["attributes"]["TEXCOORD_0"] for p in doc["meshes"][node["mesh"]]["primitives"] if "TEXCOORD_0" in p["attributes"]}
        sc = np.array(node.get("scale", [1, 1, 1]), float)
        node["translation"] = (np.array(node.get("translation", [0, 0, 0])) + sc * mid).tolist()
        node["scale"] = (sc * half).tolist()
    views = {a["bufferView"]: i for i, a in enumerate(doc["accessors"])}
    assert len(views) == len(doc["accessors"]), "accessors must not share buffer views"
    out = bytearray()
    for v, view in enumerate(doc["bufferViews"]):
        start = view.get("byteOffset", 0)
        data = blob[start:start + view["byteLength"]]
        acc = doc["accessors"][views[v]] if v in views else None
        k = kind.get(views.get(v))
        if k and acc["componentType"] == 5126:
            f = np.frombuffer(data, np.float32).reshape(acc["count"], -1)
            acc["normalized"] = True
            if k == "NORMAL":  # padded to 4 values so every vertex stays 4-byte aligned
                f = np.c_[f, np.zeros(len(f))]
                low_ = views[v] in coarse
                data = np.round(np.clip(f, -1, 1) * (127 if low_ else 32767)).astype("<i1" if low_ else "<i2").tobytes()
                acc["componentType"], view["byteStride"] = (5120, 4) if low_ else (5122, 8)
            else:
                small_ = f[:, :3].mean() > 0.3  # light colours need only 8 bits
                data = np.round(np.clip(f, 0, 1) * (255 if small_ else 65535)).astype("<u1" if small_ else "<u2").tobytes()
                acc["componentType"] = 5121 if small_ else 5123
            acc.pop("min", None), acc.pop("max", None)
        i = views.get(v)
        if i in small:
            mid, half = small[i]
            q = np.round((np.frombuffer(data, np.float32).reshape(-1, 3) - mid) / half * 32767).clip(-32767, 32767).astype("<i2")
            acc.update(componentType=5122, normalized=True, min=q.min(0).tolist(), max=q.max(0).tolist())
            data, view["byteStride"] = np.c_[q, np.zeros(len(q), "<i2")].astype("<i2").tobytes(), 8
        elif i in uvs:
            q = np.round(np.frombuffer(data, np.float32).clip(0, 1) * 65535).astype("<u2")
            acc.update(componentType=5123, normalized=True)
            acc.pop("min", None), acc.pop("max", None)
            data = q.tobytes()
        view["byteOffset"], view["byteLength"] = len(out), len(data)
        out += data + bytes(-len(data) % 4)
    doc["bufferViews"].append({"buffer": 0, "byteOffset": len(out), "byteLength": len(hair_)})
    doc["extras"] = {"groom": len(doc["bufferViews"]) - 1}
    out += hair_ + bytes(-len(hair_) % 4)
    doc["buffers"][0]["byteLength"] = len(out)
    for key in ("extensionsUsed", "extensionsRequired"):
        doc[key] = sorted({*doc.get(key, []), "KHR_mesh_quantization"})
    head_ = json.dumps(doc, separators=(",", ":")).encode()
    head_ += b" " * (-len(head_) % 4)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, 28 + len(head_) + len(out)))
        fh.write(struct.pack("<I4s", len(head_), b"JSON") + head_)
        fh.write(struct.pack("<I4s", len(out), b"BIN\0") + out)


if args.glb:
    bpy.ops.export_scene.gltf(filepath=args.glb, export_format="GLB", export_apply=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_texcoords=True, export_image_format="WEBP", export_image_quality=80)
    pack(args.glb, groom_bytes(headp.location))
    print("GLB", os.path.getsize(args.glb))

# ---------- preview renders ----------
if args.views:
    w = bpy.data.worlds.new("W")
    scene.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (*srgb("#D9D4CC"), 1)
    bg.inputs[1].default_value = 0.55

    def area(loc, power, size, color):
        l = bpy.data.lights.new("A", "AREA")
        l.energy, l.size, l.color = power, size, srgb(color)
        o = bpy.data.objects.new("A", l)
        o.location = loc
        o.rotation_euler = (Vector((0, 0, -0.4)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(o)

    area((-3.5, -5, 3.5), 420, 3, "#FFF1E0")
    area((4.5, -3, 1), 140, 3, "#DCE8FF")
    area((1.5, 4.5, 3.5), 420, 2, "#FFFFFF")
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = 70
    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = args.size, int(args.size * 1.2)
    views = {"front": (0, 9.5), "q": (35, 9.5), "side": (90, 9.5), "back": (180, 9.5), "bust": (-28, 9.5), "blink": (0, 5.6), "face": (0, 5.6), "faceq": (-30, 5.6)}
    for v in filter(None, args.views.split(",")):
        a, dist = views[v]
        for tag in parts:  # same closed pose as in AvatarScene.jsx
            parts[tag][2].rotation_euler.x = 0.85 if v == "blink" else 0
            parts[tag][3].scale.z = -1.15 if v == "blink" else 1
        t = Vector((0, 0, -0.75 if not v.startswith("face") else -0.05))
        a = math.radians(a)
        cam.location = t + Vector((math.sin(a) * dist, -math.cos(a) * dist, 0.15))
        cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(args.out, v + ".png")
        bpy.ops.render.render(write_still=True)

if args.blend:
    bpy.ops.wm.save_as_mainfile(filepath=args.blend)
