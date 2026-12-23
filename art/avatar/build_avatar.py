"""Builds the stylised avatar of Ziya from code and exports it as GLB.

Run (no Blender window needed):
  blender -b --factory-startup --python art/avatar/build_avatar.py -- --out <dir> [--views front,side,q] [--glb <file>]

Units: the pupils are 0.66 apart. Z is up, the face looks towards -Y, eyes sit at z = 0.
The face is measured from a photo (face.npz and skin.png, written by measure_face.py). Organic shapes are
signed distance fields meshed with OpenVDB; hair is a dark mass covered with tapered locks and single
hairs; beard and brow hairs are rooted in the skin where the photo has them.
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
import openvdb as vdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=".")
ap.add_argument("--views", default="front,q,side")
ap.add_argument("--glb", default="")
ap.add_argument("--blend", default="")
ap.add_argument("--poster", default="", help="transparent PNG framed like the camera in Avatar.jsx")
ap.add_argument("--size", type=int, default=700)
args = ap.parse_args(argv)
rng = random.Random(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


# ---------- materials ----------
def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


TINT = {}


def material(name, color, rough=0.6, metal=0.0, alpha=1.0, vcol=False, double=False):
    TINT[name] = np.array(srgb(color))
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*srgb(color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    m.use_backface_culling = not double
    if alpha < 1:
        m.surface_render_method = "BLENDED"
    if vcol:
        a = m.node_tree.nodes.new("ShaderNodeVertexColor")
        a.layer_name = "Col"
        m.node_tree.links.new(a.outputs["Color"], b.inputs["Base Color"])
    return m


M = {
    "skin": material("Skin", "#E6B598", 0.62),
    "plain": material("SkinPlain", "#E6B598", 0.62, vcol=True),
    "lid": material("Lid", "#DBA88C", 0.6),
    "silver": material("Silver", "#C9CBCE", 0.25, 0.8),
    "hair": material("Hair", "#231C1B", 0.55, vcol=True),
    "eye": material("Eye", "#FFFFFF", 0.16, vcol=True),
    "glint": material("Glint", "#FFFFFF", 0.1),
    "frame": material("Frame", "#101012", 0.3, 0.7),
    "lens": material("Lens", "#FFFFFF", 0.05, alpha=0.04),
    "brow": material("Brow", "#241C1A", 0.7),
    "strand": material("Strand", "#241D1C", 0.62, vcol=True, double=True),
    "shirt": material("Shirt", "#F1ECE2", 0.8, vcol=True),
    "shirtbtn": material("ShirtButton", "#CFC8BA", 0.4, vcol=True),
    "suit": material("Suit", "#4B4D4E", 0.9, vcol=True),
    "lapel": material("SuitLapel", "#424445", 0.88, vcol=True),
    "button": material("Button", "#17171A", 0.35, vcol=True),
}


# ---------- signed distance helpers ----------
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def step(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def ell(P, c, r):
    q = [(P[i] - c[i]) / r[i] for i in range(3)]
    k0 = np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2) + 1e-9
    k1 = np.sqrt(sum((q[i] / r[i]) ** 2 for i in range(3))) + 1e-9
    return k0 * (k0 - 1) / k1


def cap(P, a, b, ra, rb):
    a, b = np.array(a, float), np.array(b, float)
    ab = b - a
    t = sum((P[i] - a[i]) * ab[i] for i in range(3)) / ab.dot(ab)
    t = np.clip(t, 0, 1)
    d = np.sqrt(sum((P[i] - a[i] - ab[i] * t) ** 2 for i in range(3)))
    return d - (ra + (rb - ra) * t)


def poly(u, v, pts):
    """Signed distance to a 2D polygon."""
    pts = np.array(pts, float)
    d = np.full(u.shape, 1e9)
    sign = np.ones(u.shape)
    for i in range(len(pts)):
        a, b = pts[i], pts[i - 1]
        ex, ey = b - a
        wx, wy = u - a[0], v - a[1]
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
        c1, c2, c3 = v >= a[1], v < b[1], ex * wy > ey * wx
        sign = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -sign, sign)
    return sign * np.sqrt(d)


def grid(lo, hi, h):
    ax = [np.arange(lo[i], hi[i] + h, h, dtype=np.float32) for i in range(3)]
    return np.meshgrid(*ax, indexing="ij")


def mesh_sdf(name, f, lo, hi, h, mat, tris=None):
    P = grid(lo, hi, h)
    g = vdb.FloatGrid(1.0)
    g.copyFromArray(np.asarray(f(P), dtype=np.float32))
    pts, quads = g.convertToQuads(0.0)
    pts = pts * h + np.array(lo)
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts.tolist(), [], quads.tolist())
    me.update()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    me.materials.append(M[mat])
    # OpenVDB winds inwards for negative-inside fields in some builds: check the volume sign.
    me.calc_loop_triangles()
    vol = sum(Vector(me.vertices[t.vertices[0]].co).dot(
        Vector(me.vertices[t.vertices[1]].co).cross(me.vertices[t.vertices[2]].co)) for t in me.loop_triangles)
    if vol < 0:
        me.flip_normals()
    n = len(me.loop_triangles)
    if tris and n > tris:
        d = o.modifiers.new("d", "DECIMATE")
        d.ratio = tris / n
        apply_mods(o)
    smooth(o)
    return o


def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me


def smooth(o):
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))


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
    # Neck
    d = smin(d, cap(P, (0, 0.18, -0.80), (0, 0.20, -1.95), 0.435, 0.470), 0.10)
    return smin(d, cap(P, (0, 0.15, -1.62), (0, 0.17, -1.95), 0.492, 0.490), 0.10)  # fills the collar


def surf_y(x, z, f=head):
    """y of the front surface at (x, z)."""
    ys = np.linspace(-1.4, 0.2, 1601)
    v = f((np.full_like(ys, x), ys, np.full_like(ys, z)))
    return float(ys[int(np.argmax(v < 0))])


H = mesh_sdf("Skin", head, (-1.0, -1.20, -1.95), (1.0, 1.2, 1.25), 0.0100, "skin", 12000)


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


def shade_by_field(o, f, e=0.006):
    """Take the shading normals from the distance field: decimation leaves slivers that shade as stripes."""
    c = np.array([v.co for v in o.data.vertices])
    g = np.stack([f(tuple(c[:, k] + e * (k == i) for k in range(3))) - f(tuple(c[:, k] - e * (k == i) for k in range(3)))
                  for i in range(3)], 1)
    o.data.normals_split_custom_set_from_vertices((g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-12)).tolist())


shade_by_field(H, head)

# Face coordinates double as texture coordinates; everything behind the ears samples plain skin
_uv = H.data.uv_layers.new(name="UV")
_co = [v.co for v in H.data.vertices]
for poly_ in H.data.polygons:
    mid = sum((_co[i] for i in poly_.vertices), Vector()) / len(poly_.vertices)
    back = mid.y > (0.10 if mid.z < -0.55 else -0.07) or (mid.z < -0.95 and mid.y > -0.42) or (mid.y > -0.42 and mid.z < np.interp(mid.y, [-0.42, -0.10, 0.17], [-1.03, -0.85, -0.68]))  # behind the ears, and the neck behind the chin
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


# ---------- swept locks ----------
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


HC = Vector((0, 0.16, 0.36))  # hair centre


def scalp(az, pol, extra=0.0):
    """Point above the scalp. az: 0 = front, +90 deg = +X. pol: 0 = crown."""
    d = Vector((math.sin(pol) * math.sin(az), -math.sin(pol) * math.cos(az), math.cos(pol)))
    r = 1 / math.sqrt((d.x / 0.78) ** 2 + (d.y / 0.91) ** 2 + (d.z / 0.81) ** 2)
    return HC + d * (r + extra), d


def hair_volume(az, pol):
    """Tall and loose on top, close to the head around the ears."""
    front = 0.5 + 0.5 * math.cos(az)
    v = 0.145 + 0.255 * math.exp(-(pol / 0.85) ** 2) + 0.09 * front * math.exp(-((pol - 0.7) / 0.30) ** 2)
    low = min(1.0, max(0.0, (pol - 0.90) / 0.50))
    return v - 0.112 * low * low * (3 - 2 * low)


def lock(az, p0, p1, drift, amp, turns, lift, n=11):
    """Path of one lock. Neighbours share their phase, so the hair moves in waves instead of crossing at random."""
    phase = 2.2 * math.sin(2 * az + 0.6) + 1.3 * math.sin(3 * az - 1.1) + 2.0 * p0 + U(-0.45, 0.45)
    base = []
    for i in range(n):
        t = i / (n - 1)
        p = p0 + (p1 - p0) * t
        a = az + drift * t ** 1.5 / max(0.5, math.sin(p))
        base.append(scalp(a, p, hair_volume(a, p) * min(1.0, 0.6 + 1.3 * t + 0.4 * max(0.0, 1 - p / 0.6)) + lift * min(1.0, p / 0.7))[0])
    out = []
    for i, q in enumerate(base):
        t = i / (n - 1)
        calm = min(1.0, (p0 + (p1 - p0) * t) / 0.7)  # lies flat at the crown
        up = (q - HC).normalized()
        side = (base[min(i + 1, n - 1)] - base[max(i - 1, 0)]).normalized().cross(up)
        w = 2 * math.pi * turns * t + phase
        out.append(q + side * (amp * calm * t ** 0.7 * math.sin(w)) + up * (0.75 * amp * calm * t * math.cos(w + 0.6)))
    return out


U = rng.uniform


def hair(P):
    """Dark mass under the locks."""
    x, y, z = P
    dx, dy, dz = x / 0.78, (y - 0.16) / 0.91, (z - 0.36) / 0.81
    k = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
    pol, az = np.arccos(np.clip(dz / k, -1, 1)), np.arctan2(x, -(y - 0.16))
    vol = 0.145 + 0.255 * np.exp(-(pol / 0.85) ** 2) + 0.09 * (0.5 + 0.5 * np.cos(az)) * np.exp(-((pol - 0.7) / 0.30) ** 2)
    vol = vol - 0.112 * step(0.90, 1.40, pol)
    bump = 0.018 * np.sin(9 * az + 4 * np.sin(3 * pol)) * np.sin(pol) + 0.012 * np.sin(17 * az + 8 * pol)
    d = (k - 1) * 0.83 - (vol * 0.78 + bump * step(1.6, 1.2, pol))
    line = np.interp(y, [-0.80, -0.60, -0.45, -0.30, -0.14, 0.08, 0.16, 0.38, 0.48, 0.95],
                     [0.76, 0.72, 0.60, 0.32, 0.05, 0.05, 0.12, 0.12, -0.30, -0.52]) + 0.035 * np.sin(13 * az)
    d = smax(d, line - z, 0.05)
    return smax(d, -(head(P) + 0.02), 0.01)


mesh_sdf("Hair", hair, (-1.25, -1.20, -0.75), (1.25, 1.45, 1.75), 0.025, "hair", 3000)

locks = []  # (path, half width, strip of the hair texture)
PART = -0.25  # the hair falls away from a loose parting
FULL, WISPY = (0, 1), (2, 3)


def add(path, w, strips):
    locks.append((path, w, rng.choice(strips)))


def flow(az):
    """Sideways fall shared by a whole region: away from the parting, with slow swirls."""
    return 0.42 * math.tanh(3 * math.sin(az - PART)) * max(0.0, math.cos(az)) + 0.22 * math.sin(3 * az + 0.7)


# Sides and nape: loose waves that cover the top of the ears
for i in range(76):
    az = 0.92 + (2 * math.pi - 1.84) * (i + U(-0.4, 0.4)) / 75
    back = max(0.0, -math.cos(az))
    add(lock(az, U(0.80, 1.15), 1.66 + 0.42 * back + U(-0.10, 0.10), flow(az) + U(-0.10, 0.10), U(0.02, 0.045), U(0.7, 1.1), U(0.0, 0.03)),
        U(0.09, 0.13), FULL)
for i in range(54):
    az = 0.80 + (2 * math.pi - 1.6) * (i + U(-0.4, 0.4)) / 53
    p0 = U(0.45, 0.80)
    add(lock(az, p0, p0 + U(0.80, 1.00), flow(az) + U(-0.12, 0.12), U(0.075, 0.125), U(0.9, 1.4), U(0.04, 0.14)),
        U(0.08, 0.12), (0, 1, 1, 2))
# Crown and top
for i in range(110):
    az = 2 * math.pi * (i + U(-0.5, 0.5)) / 110
    p0 = U(0.03, 0.70)
    add(lock(az, p0, p0 + U(0.60, 0.95), flow(az) + U(-0.18, 0.18), U(0.080, 0.135), U(0.8, 1.4), U(0.03, 0.20)),
        U(0.08, 0.13), (0, 1, 1))
# Fringe: short at the parting so some forehead shows, longer towards the temples
for i in range(28):
    az = -1.0 + 2.0 * (i + U(-0.3, 0.3)) / 27
    add(lock(az, U(0.62, 0.85), 1.40 + 0.20 * min(1.0, abs(az - PART) / 0.6) + U(-0.05, 0.05), flow(az), U(0.02, 0.04), U(0.6, 1.0), U(0.0, 0.03)),
        U(0.08, 0.12), (0, 1, 1))
for i in range(56):
    az = -1.05 + 2.1 * (i + U(-0.4, 0.4)) / 55
    out_ = min(1.0, abs(az - PART) / 0.7)
    add(lock(az * 0.8 + PART * 0.2, U(0.30, 0.60), 1.50 + 0.20 * out_ + U(-0.10, 0.08), 1.25 * flow(az) + U(-0.10, 0.10), U(0.06, 0.10), U(0.8, 1.3), U(0.03, 0.09)),
        U(0.07, 0.11), (1, 1, 2))
for i in range(14):  # a few thin curls that fall over the forehead
    az = U(-0.75, 0.75)
    add(lock(az, U(0.70, 0.90), U(1.56, 1.70), flow(az), U(0.06, 0.10), U(0.9, 1.4), U(0.02, 0.06)), U(0.035, 0.06), WISPY)
for i in range(26):  # temples, down to the ears
    az = (1 if i % 2 else -1) * U(0.85, 1.55)
    add(lock(az, U(1.15, 1.35), U(1.78, 1.92), U(-0.06, 0.06), U(0.02, 0.04), U(0.6, 1.0), U(0.015, 0.04)), U(0.06, 0.09), (0, 1, 1, 2))
# Loose curls that break up the outline
for i in range(64):
    p0 = U(0.10, 1.15)
    az = U(-math.pi, math.pi)
    add(lock(az, p0, p0 + U(0.45, 0.70), flow(az) + U(-0.3, 0.3), U(0.10, 0.17), U(1.0, 1.7), U(0.08, 0.18)), U(0.05, 0.08), WISPY)


# ---------- beard body ----------
def beard_mass(P):
    """The body of the beard: a wedge on the chin that narrows to a point, thinning out along the jaw."""
    x, y, z = P
    S = (np.abs(x), y, z)
    d = cap((x * 0.60, y, z), (0, -0.640, -0.985), (0, -0.670, -1.120), 0.158, 0.055)
    d = smin(d, cap(S, (0.16, -0.56, -0.995), (0.46, -0.24, -0.90), 0.105, 0.010), 0.08)
    d = d + 0.045 * step(0.26, 0.44, np.abs(x))  # sinks into the jaw
    d = d + 0.010 * step(0.34, 0.20, np.abs(x)) * np.sin(31 * x + 3 * np.sin(9 * z)) * np.sin(7 * z + 5 * y)
    return np.maximum(d, -(head(P) + 0.004))


BEARD = mesh_sdf("BeardBody", beard_mass, (-0.75, -0.85, -1.45), (0.75, 0.15, -0.70), 0.0145, "hair", 2200)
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
    if len(part) < 200:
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


# ---------- body ----------
def torso(P):
    x, y, z = P
    S = (np.abs(x), y, z)
    d = ell(P, (0, 0.18, -2.75), (0.98, 0.56, 1.05))
    d = smin(d, ell(P, (0, 0.18, -3.5), (0.88, 0.52, 1.1)), 0.2)
    d = smin(d, cap(S, (0.25, 0.20, -1.90), (1.06, 0.20, -2.02), 0.24, 0.26), 0.20)
    d = smin(d, cap(S, (1.15, 0.20, -2.09), (1.40, 0.04, -3.9), 0.275, 0.24), 0.05)
    return d


FLOOR = -3.60
NECK_AXIS = ((0, 0.10, -1.30), (0, 0.13, -1.95), 0.452, 0.474)


def torso_y(x, z):
    ys = np.linspace(-1.2, 0.4, 1601)
    v = torso((np.full_like(ys, x), ys, np.full_like(ys, z)))
    return float(ys[int(np.argmax(v < 0))])


def shirt(P):
    """White shirt, top button open."""
    x, y, z = P
    ax = np.abs(x)
    d = np.maximum(torso(P) - 0.012 * step(0.075, 0.065, ax) * step(0.0, -0.1, y), FLOOR - z)
    d = np.maximum(d, ax - 0.78)
    neck = ell(P, (0, 0.06, -1.58), (0.47, 0.49, 0.36))
    vee = np.maximum(ax - 0.34 * np.clip((z + 2.32) / 0.46, 0, 1), np.maximum(-2.32 - z, y - 0.1))
    return smax(d, -np.minimum(neck, vee), 0.02)


mesh_sdf("Shirt", shirt, (-0.85, -0.7, -3.65), (0.85, 0.9, -1.45), 0.026, "shirt", 1500)


def shirt_collar(P):
    x, y, z = P
    ax = np.abs(x)
    n = cap(P, *NECK_AXIS)
    # Stand: a band around the neck, dipping and open at the front
    top = np.interp(y, [-0.45, 0.0, 0.5], [-1.74, -1.58, -1.50])
    band = np.maximum(np.abs(n - 0.015) - 0.022, np.maximum(z - top, -2.0 - z))
    band = np.maximum(band, -np.maximum(ax - 0.12, y))
    # Wings: folded over the band and lying on the chest
    base = smin(torso(P), n, 0.10)
    wing = smax(np.abs(base - 0.055) - 0.020,
                poly(ax, z, [(0.08, -1.94), (0.30, -1.70), (0.48, -1.55), (0.63, -1.66), (0.56, -1.95), (0.31, -2.30)]), 0.02)
    wing = np.maximum(wing, y - 0.22)
    fold = np.maximum(np.abs(n - 0.05) - 0.022, np.maximum(z - top, top - 0.26 - z))
    fold = np.maximum(fold, 0.05 - y)
    return smin(np.minimum(band, wing), fold, 0.03)


mesh_sdf("ShirtCollar", shirt_collar, (-0.75, -0.75, -2.35), (0.75, 0.80, -1.40), 0.016, "shirt", 2600)


def chest(P):
    x, y, z = P
    d = smin(torso(P) + 0.05, cap(P, (0, 0.19, -1.60), (0, 0.19, -1.95), 0.360, 0.420), 0.12)  # the neck runs into the chest
    return np.maximum(np.maximum(d, FLOOR - z), np.maximum(np.abs(x) - 0.5, -2.5 - z))


mesh_sdf("Chest", chest, (-0.6, -0.7, -2.6), (0.6, 0.9, -1.45), 0.045, "plain", 1200)


def button(x, z, r, lift, mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=r, depth=0.022, location=(x, torso_y(x, z) - lift, z),
                                        rotation=(math.pi / 2, 0, 0))
    o = bpy.context.object
    o.name = "Button"
    o.data.materials.append(M[mat])


for z in (-2.42, -2.62, -2.82):
    button(0, z, 0.024, 0.018, "shirtbtn")

VEE = -2.96  # where the jacket closes


def edge(z):
    """Half-width of the jacket opening."""
    return np.interp(z, [VEE, -2.45, -2.0, -1.6], [0.0, 0.21, 0.385, 0.50])


def jacket(P):
    x, y, z = P
    ax = np.abs(x)
    t = torso(P)
    # Soft creases at the elbow and below the button; the left front overlaps the right one
    crease = 0.010 * np.sin(z * 11 + ax * 7) * step(1.0, 1.25, ax) \
        + 0.010 * np.sin(14 * (ax * 0.9 - (z - VEE))) * step(0.7, 0.1, ax) * step(VEE + 0.15, VEE - 0.25, z) * step(0, -0.2, y)
    over = 0.022 * step(-0.045, -0.030, x) * step(0.0, -0.1, y)
    d = np.maximum(t - 0.070 - crease - over, -(t - 0.014))
    front = np.maximum(np.maximum(ax - edge(z), y - 0.10), VEE - z)
    d = smax(d, -front, 0.015)
    d = smax(d, -cap(P, NECK_AXIS[0], NECK_AXIS[1], 0.550, 0.580), 0.03)
    return np.maximum(d, FLOOR - z)


mesh_sdf("Jacket", jacket, (-1.8, -0.8, -3.65), (1.8, 1.0, -1.45), 0.026, "suit", 5000)


def lapels(P):
    """Notch lapels and the jacket collar that runs behind the neck."""
    x, y, z = P
    ax = np.abs(x)
    t = torso(P)
    lap = poly(ax, z, [(0.0, VEE - 0.02), (0.21, -2.45), (0.355, -2.06), (0.50, -2.055), (0.77, -2.09), (0.69, -2.35),
                       (0.42, -2.70)])
    lapel = np.maximum(smax(np.abs(t - 0.100) - 0.022, lap, 0.018), y + 0.02)
    col = poly(ax, z, [(0.35, -2.09), (0.50, -2.07), (0.71, -2.00), (0.73, -1.76), (0.66, -1.50), (0.48, -1.50),
                       (0.44, -1.80)])
    n = cap(P, *NECK_AXIS)
    base = smin(t - 0.10, n - 0.115, 0.08)
    collar = np.maximum(smax(np.abs(base) - 0.024, col, 0.02), y - 0.20)
    top = np.interp(y, [0.0, 0.5], [-1.66, -1.58])
    roll = np.maximum(np.maximum(np.abs(n - 0.115) - 0.028, np.maximum(z - top, top - 0.52 - z)), 0.05 - y)
    return np.maximum(np.minimum(np.minimum(lapel, np.maximum(collar, y - 0.2)), roll), FLOOR - z)


mesh_sdf("Lapels", lapels, (-0.95, -0.8, -3.10), (0.95, 0.95, -1.40), 0.018, "lapel", 3200)


def welt(P):
    x, y, z = P
    return smax(np.abs(torso(P) - 0.085) - 0.016,
                poly(x, z, [(0.56, -2.70), (0.84, -2.66), (0.84, -2.60), (0.56, -2.64)]), 0.01)


mesh_sdf("Welt", welt, (0.4, -0.7, -2.85), (1.0, 0.3, -2.45), 0.014, "lapel", 500)
button(0.0, -3.06, 0.048, 0.108, "button")
button(0.0, -3.44, 0.048, 0.108, "button")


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


hair_o = bpy.data.objects["Hair"]
k, co = ridges(hair_o)
tint(hair_o, "#070606", "#151213", k)
tint(BEARD, "#0B0909", "#171312", ridges(BEARD)[0])


# ---------- single hairs ----------
def hairs(name, items):
    """Thin tapered hairs. items: (points, normals, radius, colour). Each is one flat strip facing outwards."""
    V, F, C = [], [], []
    for pts, nr, rad, col in items:
        base, n = len(V), len(pts)
        for i in range(n - 1):
            t = (pts[i + 1] - pts[max(i - 1, 0)]).normalized()
            side = t.cross(nr[i]).normalized()
            u = i / (n - 1)
            w = rad * (0.55 + 0.45 * math.sin(min(1, u * 3) * math.pi / 2)) * (1 - u ** 2.5)
            V += [pts[i] - side * w, pts[i] + side * w]
            C += [col * (0.75 + 0.5 * u)] * 2
        V.append(pts[-1])
        C.append(col * 1.25)
        for i in range(n - 2):
            a = base + 2 * i
            F.append((a, a + 1, a + 3, a + 2))
        a = base + 2 * (n - 2)
        F.append((a, a + 1, a + 2))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], F)
    me.materials.append(M["strand"])
    c = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    c.data.foreach_set("color", np.c_[np.array(C), np.ones(len(C))].astype(np.float32).ravel())
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    smooth(o)
    return o


def tree(o):
    return BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])


def settle(t, p, lift):
    """Lift a point that sank into the surface back on top of it. Returns point, normal, signed height."""
    q, n, _, _ = t.find_nearest(p)
    h = (p - q).dot(n)
    return (q + n * lift if h < lift else p), n, h


skin_t = tree(H)
tones = [np.array(srgb(c)) for c in ("#0D0C0D", "#1A1819", "#2B282A", "#454145")]


def tone(weights):
    return tones[rng.choices(range(4), weights)[0]]


def hair_texture(size=512, strips=4):
    """Strips of separate hairs on a transparent ground: two full ones, two wispy ones. Root at the bottom."""
    r_ = np.random.default_rng(11)
    w = size // strips
    rgb, a = np.full((size, size, 3), 0.045), np.zeros((size, size))
    t = np.linspace(0, 1, size)[:, None]
    xs = np.arange(w)[None]
    for s_ in range(strips):
        sl = np.s_[:, s_ * w:(s_ + 1) * w]
        clumps = r_.uniform(0.2, 0.8, 4 if s_ < 2 else 3)
        for i in range((105, 80, 46, 26)[s_]):
            x0 = r_.uniform(0.07, 0.93)
            goal = clumps[np.argmin(np.abs(clumps - x0 - r_.normal(0, 0.08)))] + r_.normal(0, 0.045)
            end = r_.uniform(0.62, 1.0)
            path = x0 + (goal - x0) * t ** 1.6 * 0.9 + 0.03 * np.sin(t * r_.uniform(3, 8) + r_.uniform(0, 6)) * t
            half = r_.uniform(0.9, 1.7) * np.clip((end - t) / 0.35, 0, 1) ** 0.6
            cover = np.clip(half - np.abs(xs - path.clip(0.03, 0.97) * w) + 0.5, 0, 1) * (t < end)
            tone_ = np.array([0.098, 0.090, 0.092]) * r_.uniform(0.35, 1.9)
            band = 1 + 1.15 * np.exp(-((t - r_.uniform(0.35, 0.6)) / 0.16) ** 2)
            rgb[sl] = rgb[sl] * (1 - cover[..., None]) + (tone_ * band)[:, None, :] * cover[..., None]
            a[sl] = np.maximum(a[sl], cover)
    im = bpy.data.images.new("HairStrips", size, size, alpha=True)
    im.pixels.foreach_set(np.dstack([rgb, a]).astype(np.float32).ravel())
    im.filepath_raw = os.path.join(args.out, "hair_strips.png")
    im.file_format = "PNG"
    im.save()
    im.pack()
    return im


def cards(name, items):
    """Curved strips of hair. items: (points, half width, strip)."""
    V, N, F, T, C = [], [], [], [], []
    for pts, w, strip, *own in items:
        base, n = len(V), len(pts)
        shade = U(0.50, 1.0) * np.array([U(0.92, 1.0), 0.96, U(0.94, 1.0)])  # some locks catch more light
        roll = U(-0.35, 0.35)
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            up = own[0][i] if own else (p - HC).normalized()
            side = (t.cross(up).normalized() + up * roll * (i / (n - 1))).normalized()
            u = i / (n - 1)
            k = w * (0.75 + 0.25 * math.sin(min(1.0, u * 2.5) * math.pi / 2)) * (1 - 0.45 * u ** 2)
            for c in (-1, 0, 1):
                C.append(shade * (0.42 + 0.58 * min(1.0, 1.8 * u)))
                V.append(p + side * k * c - up * k * 0.45 * c * c)
                N.append((up + side * 0.55 * c).normalized())
                T.append(((strip + 0.5 + 0.48 * c) / 4, 0.01 + 0.98 * u))
        for i in range(n - 1):
            for k in (0, 1):
                a = base + 3 * i + k
                F.append((a, a + 1, a + 4, a + 3))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], F)
    uv_ = me.uv_layers.new(name="UV")
    for l in me.loops:
        uv_.data[l.index].uv = T[l.vertex_index]
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", np.c_[np.array(C), np.ones(len(C))].astype(np.float32).ravel())
    m = bpy.data.materials.new("HairCard")
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.50
    b.inputs["Specular IOR Level"].default_value = 0.3
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = hair_texture()
    cut_ = nt.nodes.new("ShaderNodeMath")  # exported as an alpha mask
    cut_.operation = "GREATER_THAN"
    cut_.inputs[1].default_value = 0.25
    vc, mx = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeMix")
    vc.layer_name = "Col"
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    mx.inputs[0].default_value = 1
    nt.links.new(tx.outputs["Color"], mx.inputs[6])
    nt.links.new(vc.outputs["Color"], mx.inputs[7])
    nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    nt.links.new(tx.outputs["Alpha"], cut_.inputs[0])
    nt.links.new(cut_.outputs[0], b.inputs["Alpha"])
    m.use_backface_culling = False
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    smooth(o)
    me.normals_split_custom_set_from_vertices([tuple(n) for n in N])
    return o


def clear(pts, gap=0.012):
    """Keep a path outside the face."""
    out = []
    for p in pts:
        d = float(head((np.array([p.x]), np.array([p.y]), np.array([p.z])))[0])
        out.append(p + (p - HC).normalized() * (gap - d) if d < gap else p)
    return out


# Beard locks: rooted on the beard body, they follow it down and leave it at the tip
beard_t = BVHTree.FromPolygons(
    [v.co.copy() for o in (H, BEARD) for v in o.data.vertices],
    [tuple(k + off for k in p.vertices) for o, off in ((H, 0), (BEARD, len(H.data.vertices))) for p in o.data.polygons])
beard_v = [(v.co.copy(), v.normal.copy()) for v in BEARD.data.vertices
           if v.normal.y < 0.35 and v.co.z > -1.30 and abs(v.co.x) < 0.33 and v.co.y < -0.36 and float(head(tuple(np.array([c]) for c in v.co))[0]) > 0.012]
# Rooted on the jaw as well, so face and beard have no seam
jaw_v = [(v.co.copy(), v.normal.copy()) for v in H.data.vertices
         if -1.10 < v.co.z < -0.74 and v.co.y < -0.12 and v.normal.y < 0.2
         and float(density(np.array([v.co.x]), np.array([v.co.z]))[0]) > 0.45 and abs(v.co.x) < 0.42 and v.co.y < -0.34 and v.co.z < -0.85]


def beard_lock(length, lift, n=5):
    p, no = rng.choice(jaw_v if rng.random() < 0.5 else beard_v)
    slim = 1 - 0.80 * min(1.0, abs(p.x) / 0.42) ** 1.5  # short and flat towards the ears
    length, lift = length * slim, lift * slim
    d = Vector((-1.5 * p.x + U(-0.22, 0.22), -0.10 + U(-0.12, 0.12), -1))
    d = (d - no * d.dot(no) * 0.8).normalized()
    pts, nr = [], []
    for i in range(n):
        t = i / (n - 1)
        q, m, _ = settle(beard_t, p + d * length * t + Vector((0, 0, -0.25 * length * t * t)), 0.004 + lift * t)
        pts.append(q)
        nr.append((m * 0.6 + Vector((0, -0.8, 0.25))).normalized())  # lit like the front of the face
    return pts, nr


beard_cards = []
for i in range(280):
    pts, nr = beard_lock(U(0.06, 0.11), U(0.004, 0.016))
    beard_cards.append((pts, U(0.024, 0.044) * (1 - 0.6 * min(1.0, abs(pts[0].x) / 0.42) ** 2), rng.choice((2, 2, 3)), nr))
CARDS = cards("HairCards", [(clear(L, 0.02), w, k) for L, w, k in locks] + beard_cards)
# Single hairs that leave the locks
items = []
for L, w, _ in rng.sample(locks, 150):
    off = Vector((U(-1, 1), U(-1, 1), U(-0.4, 1))) * 0.06
    pts = clear([p + off * (0.2 + i / len(L)) for i, p in enumerate(L)])
    items.append((pts[2:], [(p - HC).normalized() for p in pts[2:]], U(0.0024, 0.0038), tone((3, 4, 1, 0))))
hairs("HairStrands", items)

# Beard and moustache: hairs rooted in the skin, as dense as in the photo
H.data.calc_loop_triangles()
tri = np.array([t.vertices[:] for t in H.data.loop_triangles])
vco = np.array([v.co for v in H.data.vertices])
ctr = vco[tri].mean(1)
tri = tri[(np.abs(ctr[:, 0]) < 0.85) & (ctr[:, 1] < 0.1) & (ctr[:, 2] < 0.40) & (ctr[:, 2] > -1.35)]
area = np.linalg.norm(np.cross(vco[tri[:, 1]] - vco[tri[:, 0]], vco[tri[:, 2]] - vco[tri[:, 0]]), axis=1)
nrng = np.random.default_rng(5)
N = 30000
pick = nrng.choice(len(tri), N, p=area / area.sum())
uv = nrng.random((N, 2))
flip = uv.sum(1) > 1
uv[flip] = 1 - uv[flip]
root_p = vco[tri[pick, 0]] + uv[:, :1] * (vco[tri[pick, 1]] - vco[tri[pick, 0]]) + uv[:, 1:] * (vco[tri[pick, 2]] - vco[tri[pick, 0]])
mask = beard_at(*root_p.T)
items = []
for p, m in zip(root_p, mask):
    if len(items) >= 3000:
        break
    if nrng.random() > m * (0.95 if abs(p[0]) > 0.54 else 0.26) or (p[2] < -0.95 and p[1] > -0.40):  # the neck lies behind the chin
        continue
    p = Vector(p)
    _, n, _ = settle(skin_t, p, 0)
    sx = 1 if p.x > 0 else -1
    if p.z > -0.70 and abs(p.x) < 0.38:  # moustache combs outwards
        flow, length = Vector((sx * (0.45 + 1.8 * abs(p.x)), 0, -0.75)), 0.070
    elif p.z > -0.92 and abs(p.x) > 0.45:  # sideburns and cheeks
        flow, length = Vector((-sx * 0.10, -0.25, -1)), 0.050
    else:  # chin: towards the point
        flow, length = Vector((-p.x * 0.7, -0.10, -1)), 0.062 - 0.026 * float(step(-0.98, -1.12, p.z))
    flow += Vector((U(-0.28, 0.28), U(-0.15, 0.15), U(-0.1, 0.1)))
    flow = (flow - n * flow.dot(n) * 0.85).normalized()
    length *= U(0.65, 1.25) * (0.6 + 0.4 * m)
    lift = U(0.006, 0.022)
    pts = [settle(skin_t, p + flow * length * u + n * (0.002 + lift * u), 0.003)[0] for u in (0.0, 0.5, 1.0)]
    if any(lookup(LIP_D, np.array([q.x]), np.array([q.z]))[0] < 0.004 for q in pts):
        continue  # never across the lips
    fine = 0.65 if abs(p.x) > 0.5 and p.z > -0.92 else 1.0
    items.append((pts, [n] * 3, U(0.0030, 0.0046) * fine, tone((3, 5, 3, 1))))
for i in range(600):
    pts, nr = beard_lock(U(0.05, 0.10), U(0.010, 0.032), 4)
    items.append((pts, nr, U(0.0030, 0.0046), tone((3, 5, 2, 1))))
hairs("BeardStrands", items)

# Brows: short hairs inside the measured outline
items = []
BROW = LM[FACE["brow"]][:, [0, 2]] * (-1, 1)
x0, x1 = BROW[:, 0].min(), BROW[:, 0].max()
while len(items) < 380:
    x, z = U(x0 - 0.02, x1), U(BROW[:, 1].min(), BROW[:, 1].max())
    if poly(np.array([x]), np.array([z]), BROW)[0] > 0.004:
        continue
    t = (x - x0) / (x1 - x0)
    if rng.random() > min(1.0, 0.25 + 4 * t, 0.15 + 3 * (1 - t)):
        continue
    d = Vector((1, 0, 1.0 * (1 - t) ** 2 - 0.45 * t + U(-0.15, 0.15))).normalized() * U(0.040, 0.065)
    pts = []
    for u in (0, 0.5, 1.0):
        xx, zz = x + d.x * u, z + d.z * u
        yy = float(lookup(FRONT, np.array([xx]), np.array([zz]))[0])
        pts.append(Vector((xx, yy - 0.003 - 0.005 * math.sin(u * 2.4), zz)))
    sx = 1 if len(items) % 2 else -1
    pts = [Vector((sx * p.x, p.y, p.z)) for p in pts]
    items.append((pts, [Vector((sx * 0.3 * t, -1, 0.1)).normalized()] * 3, 0.0032, tone((4, 5, 1, 0))))
hairs("BrowStrands", items)

# ---------- hierarchy ----------
body_names = ("Shirt", "Chest", "Button", "Jacket", "Lapels", "Welt")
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


keep = {o for t in parts.values() for o in t}
for tag, trio in parts.items():
    for o in trio:
        adopt(o, headp)
H.name = "Face"  # the only textured mesh, so it stays separate
adopt(H, headp)
adopt(CARDS, headp)
NECK = 0.33  # the torso is modelled lower down; raise it to shorten the neck
BUILD = 1.19  # shoulder width against the face, measured in ben-4.jpeg
meshes = [o for o in scene.objects if o.type == "MESH" and o.parent is None]
for o in meshes:
    if o.name.startswith(body_names):
        co = np.array([o.matrix_world @ v.co for v in o.data.vertices])
        co = (co - (0, 0.15, -1.5)) * BUILD + (0, 0.15, -1.5 + NECK)
        o.matrix_world.identity()
        o.location, o.rotation_euler, o.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
        o.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
        o.data.update()


# The site draws no shadows, so soft ones are baked into the vertex colours: under the hair, brows, nose and chin
def scene_tree(objs):
    V, F = [], []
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


bodies = [o for o in meshes if o.name.startswith(body_names)]
occ = scene_tree([H, hair_o, BEARD, CARDS] + bodies)
k = relax(H, openness(H, occ, 0.7))
co = np.array([v.co for v in H.data.vertices])
for i in np.where(co[:, 2] < -1.12)[0]:  # long triangles on the neck would show as stripes
    w = np.exp(-((co - co[i]) ** 2).sum(1) / 0.02)
    k[i] = (w * k).sum() / w.sum()
# No shadow on the rim of the eye openings: it would outline the lids during a blink
rim = step(0.030, 0.012, lookup(EYE_D, co[:, 0], co[:, 2])) * (co[:, 1] < -0.3) * (np.abs(co[:, 2]) < 0.2)
k = k * (1 - rim) + np.maximum(k, 0.86) * rim
furry = 0.8 * np.clip(density(co[:, 0], co[:, 2]) * 1.5, 0, 1) * (co[:, 1] < -0.1)  # no shadow line inside the beard
k = k * (1 - furry) + np.maximum(k, 0.9) * furry
k = k[:, None] ** 1.25
stub = 0.80 * side_beard(*co.T)[:, None]  # stubble tone under the hairs at the side
paint(H, (k + (1 - k) * np.array([0.34, 0.15, 0.11])) * (1 - stub * (1 - np.array([0.20, 0.17, 0.17]))))  # skin shadows stay warm
for o in bodies:
    k = relax(o, openness(o, occ, 1.0))[:, None] ** 1.2
    dark = np.array([0.34, 0.15, 0.11]) if o.name.startswith("Chest") else 0.22  # skin like the neck above it
    paint(o, TINT[o.data.materials[0].name] * (k + (1 - k) * dark))
join(bodies, "BodyMesh", bodyp)
join([o for o in scene.objects if o.type == "MESH" and o.parent is None and o.name.startswith("Lens")], "Lenses", headp)
join([o for o in scene.objects if o.type == "MESH" and o.parent is None], "HeadMesh", headp)

for o in scene.objects:  # only the face and the hair have textures
    if o.type == "MESH" and o not in (H, CARDS):
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])

tris = {}
for o in scene.objects:
    if o.type == "MESH":
        o.data.calc_loop_triangles()
        tris[o.name] = len(o.data.loop_triangles)
print("TRIS", sum(tris.values()), tris)

def pack(path):
    """Store normals and colours of a GLB as 16-bit integers instead of floats."""
    import json
    import struct

    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    doc, blob = json.loads(raw[20:20 + n]), raw[28 + n:]
    kind, coarse = {}, set()
    for m in doc["meshes"]:
        for p in m["primitives"]:
            kind.update({i: k for k, i in p["attributes"].items() if k in ("NORMAL", "COLOR_0")})
            if m["name"].startswith("Hair"):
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
                              export_cameras=False, export_lights=False, export_texcoords=True, export_image_format="WEBP", export_image_quality=70)
    pack(args.glb)
    print("GLB", os.path.getsize(args.glb))

# ---------- preview renders ----------
if args.views or args.poster:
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
        for tag in parts:  # same closed pose as in Avatar.jsx
            parts[tag][2].rotation_euler.x = 0.85 if v == "blink" else 0
            parts[tag][3].scale.z = -1.15 if v == "blink" else 1
        t = Vector((0, 0, -0.75 if not v.startswith("face") else -0.05))
        a = math.radians(a)
        cam.location = t + Vector((math.sin(a) * dist, -math.cos(a) * dist, 0.15))
        cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(args.out, v + ".png")
        bpy.ops.render.render(write_still=True)

if args.poster:
    for trio in parts.values():
        trio[2].rotation_euler.x, trio[3].scale.z = 0, 1
    scene.render.resolution_x = scene.render.resolution_y = 1000
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    cam.location = (0, -9.5, -0.65)
    cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()  # fiber's default camera looks at the origin
    scene.render.filepath = args.poster
    bpy.ops.render.render(write_still=True)

if args.blend:
    bpy.ops.wm.save_as_mainfile(filepath=args.blend)
