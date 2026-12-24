"""Tools shared by the avatar scripts: materials, distance fields and cloth sheets. Runs inside Blender."""
import math

import bpy
import numpy as np
import openvdb as vdb
from mathutils import Vector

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
    "lid": material("Lid", "#DBA88C", 0.6),
    "silver": material("Silver", "#C9CBCE", 0.25, 0.8),
    "hair": material("Hair", "#231C1B", 0.95, vcol=True),
    "eye": material("Eye", "#FFFFFF", 0.16, vcol=True),
    "glint": material("Glint", "#FFFFFF", 0.1),
    "frame": material("Frame", "#101012", 0.3, 0.7),
    "lens": material("Lens", "#FFFFFF", 0.05, alpha=0.04),
    "brow": material("Brow", "#241C1A", 0.7),
    # The site weaves the cloth of these two: see cloth.js
    "shirt": material("Shirt", "#E2DED6", 0.85, vcol=True, double=True),
    "suit": material("Suit", "#626366", 0.92, vcol=True, double=True),
    "thread": material("Thread", "#3A3C40", 0.8, vcol=True),
    "shirtbtn": material("ShirtButton", "#E9E3D6", 0.28, vcol=True),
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


def bump(x, at, width):
    return np.exp(-((x - at) / width) ** 2)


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


def slope(f, c, e=0.006):
    """Unit gradient of a field at points c (n, 3): the direction away from its surface."""
    g = np.stack([f(tuple(c[:, k] + e * (k == i) for k in range(3))) - f(tuple(c[:, k] - e * (k == i) for k in range(3)))
                  for i in range(3)], 1)
    return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-12)


# ---------- meshes ----------
def add_mesh(name, V, F, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(V, float).tolist(), [], np.asarray(F).tolist() if isinstance(F, np.ndarray) else F)
    me.update()
    me.materials.append(M[mat])
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    smooth(o)
    return o


def sample(f, lo, hi, h, block=4):
    """Values of a field on a grid, worked out only near its surface; elsewhere just inside or outside."""
    size = [int(math.ceil((hi[i] - lo[i]) / h)) + 1 for i in range(3)]
    ax = [lo[i] + h * (np.arange(0, size[i], block) + (block - 1) / 2) for i in range(3)]
    rough = np.asarray(f(tuple(np.meshgrid(*ax, indexing="ij"))))
    full = np.kron(rough, np.ones((block,) * 3, np.float32))[: size[0], : size[1], : size[2]]
    out = np.where(full < 0, -1.0, 1.0).astype(np.float32)
    near = np.nonzero(np.abs(full) < 2.0 * block * h)
    out[near] = f(tuple(lo[i] + h * near[i] for i in range(3)))
    return out


def mesh_sdf(name, f, lo, hi, h, mat, tris=None):
    g = vdb.FloatGrid(1.0)
    g.copyFromArray(sample(f, lo, hi, h))
    pts, quads = g.convertToQuads(0.0)
    o = add_mesh(name, pts * h + np.array(lo), quads, mat)
    me = o.data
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


def shade_by_field(o, f, e=0.006):
    """Take the shading normals from the distance field: decimation leaves slivers that shade as stripes."""
    c = np.array([v.co for v in o.data.vertices])
    o.data.normals_split_custom_set_from_vertices(slope(f, c, e).tolist())


def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me


def smooth(o):
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))


# ---------- cloth ----------
SPAN = 8.0  # cloth coordinates are world units, stored as 0..1 of this span


def outside(p, f, off, rounds=4):
    """Push points (n, 3) out until they stand at least `off` clear of a field."""
    p = p.copy()
    for _ in range(rounds):
        d = f(tuple(p.T))
        p += slope(f, p) * np.clip(off - d, 0, None)[:, None]
    return p


def onto(p, f, off, rounds=6):
    """Lay points (n, 3) on the level `off` of a field."""
    p = p.copy()
    off = np.broadcast_to(off, len(p))
    for _ in range(rounds):
        p += slope(f, p) * (off - f(tuple(p.T)))[:, None]
    return p


def normals(G):
    a, b = np.gradient(G, axis=0), np.gradient(G, axis=1)
    n = np.cross(a, b)
    return n / (np.linalg.norm(n, axis=2, keepdims=True) + 1e-12)


def lengths(G, axis):
    d = np.linalg.norm(np.diff(G, axis=axis), axis=2)
    return np.concatenate([np.zeros_like(np.take(d, [0], axis)), np.cumsum(d, axis)], axis)


def hem(G, N, t, side):
    """Fold the border of a sheet over: a rounded edge as thick as the cloth."""
    G, N = (G, N) if side[0] == "u" else (G.swapaxes(0, 1), N.swapaxes(0, 1))
    end = side[1] == "1"
    G, N = (G, N) if end else (G[::-1], N[::-1])
    out = G[-1] - G[-2]
    out = out / (np.linalg.norm(out, axis=1, keepdims=True) + 1e-9)
    rows = [G[-1] + out * t * a - N[-1] * t * b for a, b in ((0.34, 0.16), (0.50, 0.50), (0.34, 0.84), (-1.2, 1.0))]
    G, N = np.concatenate([G, np.array(rows)]), np.concatenate([N, np.repeat(N[-1:], 4, 0)])
    G, N = (G, N) if end else (G[::-1], N[::-1])
    return (G, N) if side[0] == "u" else (G.swapaxes(0, 1), N.swapaxes(0, 1))


def sheet(name, G, mat, thick=0.02, hems=("v1",), turn=0.0, flip=False):
    """A piece of cloth from a grid of points (nu, nv, 3). `turn` rotates the weave on it."""
    N = normals(G) * (-1 if flip else 1)
    for side in hems:
        G, N = hem(G, N, thick, side)
    nu, nv = G.shape[:2]
    i = np.arange(nu * nv).reshape(nu, nv)
    F = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    o = add_mesh(name, G.reshape(-1, 3), F[:, ::-1] if flip else F, mat)
    along, across = lengths(G, 0).ravel(), lengths(G, 1).ravel()
    c, s = math.cos(turn), math.sin(turn)
    weave(o, np.c_[across * c - along * s, across * s + along * c])
    return o


def weave(o, st):
    """Set the cloth coordinates per vertex, in world units."""
    uv = o.data.uv_layers.new(name="UV")
    vi = np.empty(len(o.data.loops), int)
    o.data.loops.foreach_get("vertex_index", vi)
    uv.data.foreach_set("uv", (st[vi] / SPAN + 0.5).astype(np.float32).ravel())


def weave_box(o):
    """Cloth coordinates for a body: every face is looked at along its main direction."""
    uv = o.data.uv_layers.new(name="UV")
    co = np.array([v.co for v in o.data.vertices])
    out = np.empty((len(o.data.loops), 2), np.float32)
    for p in o.data.polygons:
        n = np.abs(p.normal)
        a, b = ((1, 2), (0, 2), (0, 1))[int(np.argmax(n * (1, 1, 0.8)))]
        for li, vi in zip(p.loop_indices, p.vertices):
            out[li] = co[vi][a], co[vi][b]
    uv.data.foreach_set("uv", (out / SPAN + 0.5).ravel())


def curve(keys, t):
    """Smooth path through keys [(t, x, y, ...)], monotone in t (Catmull-Rom)."""
    k = np.array(keys, float)
    s, v = k[:, 0], k[:, 1:]
    m = np.gradient(v, s, axis=0)
    t = np.asarray(t, float)
    i = np.clip(np.searchsorted(s, t, side="right") - 1, 0, len(s) - 2)
    h = (s[i + 1] - s[i])[..., None]
    u = ((t - s[i]) / (s[i + 1] - s[i]))[..., None]
    return ((2 * u ** 3 - 3 * u ** 2 + 1) * v[i] + (u ** 3 - 2 * u ** 2 + u) * h * m[i]
            + (-2 * u ** 3 + 3 * u ** 2) * v[i + 1] + (u ** 3 - u ** 2) * h * m[i + 1])
