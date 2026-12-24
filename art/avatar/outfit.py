"""Neck, white shirt and grey wool suit of the avatar, after ben-4.jpeg. Runs inside Blender, used by build_avatar.py.

The body of the jacket is a distance field. Everything that hangs or folds - collars, lapels, shirt front - is a
sheet of cloth with a real thickness and a rounded hem, laid over the field below it.
"""
import math

import numpy as np

from kit import (add_mesh, bump, cap, curve, ell, mesh_sdf, onto, outside, shade_by_field, sheet, slope, smax, smin,
                 step, weave_box)

FLOOR = -2.72  # just below the picture


# ---------- skin ----------
def bust(P):
    """Neck and chest: the skin below the jaw."""
    x, y, z = P
    S = (np.abs(x), y, z)
    d = cap(P, (0, 0.185, -0.85), (0, 0.255, -1.80), 0.405, 0.440)
    d = smin(d, cap(S, (0.545, 0.20, -0.72), (0.085, -0.165, -1.80), 0.078, 0.046), 0.075)  # muscle from ear to breastbone
    d = d - 0.022 * np.exp(-(x / 0.075) ** 2 - ((z + 1.40) / 0.11) ** 2) * step(0.05, -0.10, y)  # larynx
    d = smin(d, cap(S, (0.20, 0.38, -1.22), (1.0, 0.28, -1.84), 0.15, 0.12), 0.12)
    chest = ell(P, (0, 0.21, -2.60), (1.08, 0.64, 1.05))
    chest = smin(chest, cap(S, (0.25, 0.24, -1.86), (1.05, 0.24, -1.92), 0.22, 0.20), 0.20)
    d = smin(d, chest, 0.10)
    d = smin(d, cap(S, (0.115, -0.215, -1.835), (0.80, -0.02, -1.70), 0.030, 0.045), 0.055)  # collarbones
    return d


# ---------- jacket ----------
def trunk(P):
    x, y, z = P
    S = (np.abs(x), y, z)
    d = ell(P, (0, 0.21, -2.62), (1.25, 0.76, 1.16))
    d = smin(d, ell(P, (0, 0.21, -3.35), (1.15, 0.72, 1.2)), 0.25)
    d = smin(d, cap(S, (0.34, 0.24, -1.67), (1.30, 0.23, -1.800), 0.30, 0.27), 0.20)
    d = smin(d, ell(S, (0.62, 0.10, -1.98), (0.54, 0.47, 0.42)), 0.22)  # canvas that fills the chest below the shoulder
    return smin(d, smax(bust(P) - 0.105, z + 1.50, 0.05), 0.10)  # room for the shirt and its collar


def armhole(z):
    """|x| of the seam between body and sleeve."""
    return np.interp(z, [-2.75, -2.40, -2.15, -1.90, -1.65, -1.45], [1.185, 1.185, 1.215, 1.300, 1.385, 1.405])


def opening(z):
    """Half-width of the jacket front, along the roll of the lapels."""
    return np.interp(z, [-2.95, -2.30, -1.77, -1.30], [0.0, 0.255, 0.455, 0.60])


def jacket(P):
    x, y, z = P
    a = np.abs(x)
    s = a - armhole(z) + 0.05 * np.clip(0.2 - y, 0, 0.5)  # the seam runs back over the shoulder
    front = step(0.25, -0.05, y)
    # Drape: a long soft fold in front of the sleeve, drag lines from the armpit, slow waves down the sleeve
    fold = 0.020 * bump(s, -0.105 - 0.05 * (z + 2.0), 0.050) * step(-1.75, -2.15, z) * front
    fold = fold - 0.012 * bump(s, -0.20 - 0.10 * (z + 2.0), 0.055) * step(-1.80, -2.20, z) * front
    fold = fold + 0.008 * np.sin(17 * (z + 0.75 * a) + 1.6 * np.sin(4 * z)) * bump(a, 0.98, 0.20) * bump(z, -2.38, 0.22) * front
    body = trunk(P) - fold
    y_ = (y - 0.10 * step(-1.6, -2.7, z) * -1) * 0.88
    sleeve = cap((a, y_, z), (1.335, 0.19, -1.850), (1.600, 0.10, -3.90), 0.330, 0.285)
    w = x > 0  # the two sleeves do not fall alike
    wave = 0.011 * np.sin(4.5 * z + 13 * (y + 0.25 * a) + 1.2 * np.sin(2.6 * z + w * 1.7)) * step(-1.80, -2.15, z)
    wave = wave + 0.005 * np.sin(13 * z + 16 * a - 7 * y + 3 * w + 1.5 * np.sin(5 * z)) * step(-1.95, -2.30, z)
    d = smin(body, sleeve - wave, 0.020 + 0.05 * step(-1.95, -1.70, z))
    set_in = step(-2.12, -1.92, z)
    d = d + (0.009 * bump(s, 0, 0.012) - 0.007 * bump(s, 0.050, 0.035)) * set_in  # the sleeve is set in slightly full
    # Seams: shoulder, front dart
    d = d + 0.007 * bump(y, 0.16 + 0.10 * (a - 0.6), 0.010) * step(0.55, 0.62, a) * step(1.40, 1.36, a) * (z > -1.7)
    d = d + 0.006 * bump(a, 0.665 - 0.02 * (z + 2.5), 0.009) * step(-2.42, -2.47, z) * front
    return d


def jacket_cut(P):
    x, y, z = P
    d = smax(jacket(P), -np.maximum(np.maximum(np.abs(x) - opening(z) - 0.035, y - 0.15), -2.98 - z), 0.012)
    d = np.maximum(d, -cap(P, (0, 0.20, -1.0), (0, 0.25, -1.95), 0.60, 0.60))
    return np.maximum(d, FLOOR - z)


def front(f, x, z, off=0.0, lo=-1.1, hi=0.62, n=260):
    """Points on the front of a field, seen from the camera, at (x, z)."""
    x, z = np.asarray(x, float).ravel(), np.asarray(z, float).ravel()
    ys = np.linspace(lo, hi, n)
    d = f((np.repeat(x[:, None], n, 1), np.repeat(ys[None], len(x), 0), np.repeat(z[:, None], n, 1))) - off
    i = np.where((d < 0).any(1), np.argmax(d < 0, 1), n - 1).clip(1)
    r = np.arange(len(x))
    a, b = d[r, i - 1], d[r, i]
    t = np.clip(a / np.where(np.abs(a - b) < 1e-9, 1, a - b), 0, 1)
    return np.c_[x, ys[i - 1] + (ys[i] - ys[i - 1]) * t, z]


def edges(near, fine=(0.0, 0.010, 0.020, 0.030, 0.040, 0.055)):
    """Positions 0..1 across a sheet, dense where the hem is stitched. near: width of the sheet."""
    inner = np.linspace(0, 1 - 0.075 / near, 13)
    return np.r_[inner, [1 - e / near for e in reversed(fine)]]


def quilt(v, width, at=0.030, deep=0.0045):
    """The stitched line along a hem and the soft roll outside it."""
    e = (1 - v) * width
    return -deep * bump(e, at, 0.007) + 0.35 * deep * step(at, at * 0.4, e)


def mirrored(name, build):
    parts = [build(name, s) for s in (1, -1)]
    return sum((p if isinstance(p, list) else [p] for p in parts), [])


def mirror(G, s):
    return G * (s, 1, 1)


ROLL = [(0.0, 0.00, -2.95), (0.28, 0.165, -2.55), (0.55, 0.315, -2.15), (0.80, 0.420, -1.86), (1.0, 0.490, -1.66)]
RIM = [(0.0, 0.03, -2.975), (0.25, 0.395, -2.77), (0.50, 0.640, -2.47), (0.75, 0.785, -2.16), (1.0, 0.860, -1.850)]
NOTCH = np.array([0.670, -1.795])  # where collar and lapel part


def lapel(name, s):
    u = np.r_[np.linspace(0, 0.93, 40), 0.955, 0.975, 0.99, 1.0]
    v = edges(0.42)
    A, B = curve(ROLL, u), curve(RIM, u)
    Q = A[:, None] * (1 - v[None, :, None]) + B[:, None] * v[None, :, None]
    # The upper edge follows the seam with the collar, then the free edge of the notch
    top = np.where((v < 0.5)[:, None], A[-1] + (NOTCH - A[-1]) * (v / 0.5)[:, None], NOTCH + (B[-1] - NOTCH) * ((v - 0.5) / 0.5)[:, None])
    Q = Q + (top - Q[-1])[None] * (u[:, None, None] ** 7)
    lift = 0.034 + 0.048 * np.exp(-(v / 0.13) ** 2)  # stands off at the roll
    lift = lift[None] + quilt(v, 0.42)[None] + 0.006 * np.sin(3.0 * v + 9 * u[:, None]) * v[None]
    edge_ = (1 - u)[:, None] * 1.35
    lift = lift + quilt(1 - edge_, 1.0) * (v[None] > 0.5) - 0.014 * np.exp(-(edge_ / 0.012) ** 2) * (v[None] < 0.5)
    P = front(jacket, Q[..., 0], Q[..., 1])
    N = slope(jacket, P)
    G = (P + N * lift.reshape(-1, 1)).reshape(*Q.shape[:2], 3)
    # The roll turns under
    under = G[:, :1] + np.array([(-0.004, 0.022, 0.0), (0.004, 0.050, 0.0)])[None, ::-1]
    line = [mirror(Q + slope(jacket, Q) * 0.002, s) for Q in (G[4:-3, -4], G[-4, 9:-3])]
    G = np.concatenate([under, G], 1)
    return [sheet(name, mirror(G, s), "suit", 0.024, ("v1", "u1"), turn=s * 0.50, flip=s > 0)] + [stitches("Stitches", L) for L in line]


FOLD = [(0.0, 0.490, -0.300, -1.66), (0.18, 0.555, -0.20, -1.50), (0.40, 0.620, 0.05, -1.345), (0.65, 0.560, 0.44, -1.255), (0.85, 0.30, 0.735, -1.225),
        (1.0, 0.0, 0.800, -1.220)]
FALL = [(0.0, 0.805, -0.28, -1.655), (0.18, 0.855, -0.12, -1.520), (0.40, 0.880, 0.18, -1.42), (0.65, 0.760, 0.62, -1.42), (0.85, 0.40, 0.90, -1.47),
        (1.0, 0.0, 0.960, -1.49)]


def jacket_collar(name, s):
    u = np.r_[0, 0.010, 0.022, 0.04, np.linspace(0.07, 1, 30)]
    w = 0.36
    v = edges(w)
    F, E = curve(FOLD, u), curve(FALL, u)
    E = onto(E, jacket, 0.034)
    a = curve(ROLL, 1.0)
    # Front edge: the seam with the lapel up to the notch, then the free edge
    seam = np.where((v < 0.62)[:, None], a + (NOTCH - a) * (v / 0.62)[:, None], NOTCH + (E[0][[0, 2]] - NOTCH) * ((v - 0.62) / 0.38)[:, None])
    C = (F + E) / 2 + slope(jacket, (F + E) / 2) * 0.035
    v_ = v[None, :, None]
    G = (1 - v_) ** 2 * F[:, None] + 2 * v_ * (1 - v_) * C[:, None] + v_ ** 2 * E[:, None]
    shift = np.zeros_like(G)
    shift[..., [0, 2]] = (seam - G[0][:, [0, 2]])[None] * np.exp(-(u / 0.10))[:, None, None]
    G = G + shift
    P = G.reshape(-1, 3)
    near = u < 0.12
    k = np.repeat(near, len(v))
    lay = onto(P[k], jacket, 0.034 + 0.050 * np.exp(-(np.tile(v, near.sum()) / 0.13) ** 2))
    b = np.repeat(step(0.12, 0.03, u[near]), len(v))[:, None]
    P[k] = P[k] * (1 - b) + lay * b
    P = outside(P, jacket, 0.034)
    lift = np.tile(quilt(v, w), len(u)) + (-0.014 * np.exp(-(u / 0.008) ** 2)[:, None] * (v[None] < 0.62)).ravel()
    P = P + slope(jacket, P) * lift[:, None]
    G = P.reshape(G.shape)
    inward = G[:, :1] * (0, 0, 1) + G[:, :1] * (0.985, 1, 0)
    inward[..., 1] = 0.2 + (G[:, :1, 1] - 0.2) * 0.985
    under = np.concatenate([inward - (0, 0, 0.10), inward - (0, 0, 0.012)], 1)
    line = mirror(G[2:20, -4] + slope(jacket, G[2:20, -4]) * 0.002, s)
    G = np.concatenate([under, G], 1)
    return [sheet(name, mirror(G, s), "suit", 0.024, ("v1", "u0"), turn=-s * 0.4, flip=s > 0), stitches("Stitches", line)]


def welt():
    """Breast pocket on the character's left."""
    u, v = np.linspace(0, 1, 16), np.r_[0, 0.08, 0.2, 0.5, 0.8, 0.92, 1]
    x = 0.735 + 0.30 * u[:, None] + 0.012 * v[None]
    z = -2.395 + 0.030 * u[:, None] + 0.072 * v[None]
    lift = 0.020 - 0.004 * bump(v, 0.14, 0.05)[None] + 0 * u[:, None]
    P = front(jacket, x, z)
    G = (P + slope(jacket, P) * lift.reshape(-1, 1)).reshape(16, 7, 3)
    return sheet("Welt", G, "suit", 0.020, ("v1", "v0", "u0", "u1"), turn=0.1, flip=False)


def stitches(name, line, every=0.052, long=0.017):
    """Hand stitches along a line of points on the cloth."""
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    V, F = [], []
    for c in np.arange(0.03, d[-1] - 0.03, every):
        a, b = (np.array([np.interp(c + o, d, line[:, k]) for k in range(3)]) for o in (0, long))
        t = b - a
        n = slope(jacket, a[None])[0]
        s = np.cross(t, n) / np.linalg.norm(t) * 0.0042
        i = len(V)
        V += [a, (a + b) / 2 + s, b, (a + b) / 2 - s, (a + b) / 2 + n * 0.0045]
        F += [(i + k, i + (k + 1) % 4, i + 4) for k in range(4)]
        if np.dot(np.cross(V[i + 1] - V[i], V[i + 4] - V[i]), n) < 0:
            F[-4:] = [f[::-1] for f in F[-4:]]
    return add_mesh(name, V, F, "thread")


# ---------- shirt ----------
def shirt(P):
    return bust(P) - 0.035


STAND = [(0.0, 0.165, -0.300, -1.640), (0.15, 0.330, -0.215, -1.560), (0.40, 0.520, 0.060, -1.365), (0.70, 0.430, 0.520, -1.215), (1.0, 0.0, 0.705, -1.165)]
LEAF = [(0.0, 0.375, -0.42, -2.060), (0.10, 0.520, -0.36, -1.900), (0.25, 0.640, -0.15, -1.680), (0.45, 0.655, 0.13, -1.480), (0.72, 0.470, 0.59, -1.360), (1.0, 0.0, 0.765, -1.330)]


def collar_top(u):
    p = curve(STAND, u)
    q = outside(p, bust, 0.030)  # never through the neck
    return np.c_[q[:, :2], p[:, 2]]


def collar_stand(name, s):
    """The band around the neck, seen inside the open collar."""
    u = np.r_[0, 0.003, 0.008, 0.015, 0.024, 0.035, 0.05, np.linspace(0.075, 1, 32)]
    tab = 0.075 * (1 - np.sqrt(1 - np.clip(1 - u / 0.05, 0, 1) ** 2))  # round end with the open button
    top = collar_top(u) - tab[:, None] * (0, 0, 1)
    down = np.c_[top[:, 0] * 1.03, 0.22 + (top[:, 1] - 0.22) * 1.03, top[:, 2] - 0.215 + 0.03 * np.exp(-u / 0.05)]
    down = outside(down, bust, 0.056)
    v = np.linspace(0, 1, 7)[None, :, None]
    G = top[:, None] * (1 - v) + down[:, None] * v
    return sheet(name, mirror(G, s), "shirt", 0.014, ("u0",), flip=s > 0)


def collar_leaf(name, s):
    u = np.r_[0, 0.006, 0.014, 0.024, 0.034, 0.05, np.linspace(0.075, 1, 34)]
    w = 0.46
    v = edges(w)
    F, E = collar_top(0.075 + 0.925 * u), curve(LEAF, u)
    E = outside(E, shirt, 0.022)
    F = F + (0, 0, 0.004)
    mid = (F + E) / 2
    C = mid + slope(bust, mid) * 0.055 + (0, 0, 0.035)
    v_ = v[None, :, None]
    G = (1 - v_) ** 2 * F[:, None] + 2 * v_ * (1 - v_) * C[:, None] + v_ ** 2 * E[:, None]
    P = outside(G.reshape(-1, 3), shirt, 0.022)
    under = step(0.0, 0.06, np.abs(P[:, 0]) - opening(P[:, 2]))  # stays below the lapel
    P = P - slope(jacket, P) * (under * np.clip(jacket(tuple(P.T)) + 0.012, 0, None))[:, None]
    along = lengths_from(G)
    lift = quilt(v, w, 0.034, 0.0045)[None] + quilt(1 - np.minimum(along, 0.9), 1.0, 0.034, 0.0045) * (v[None] > 0.03)
    P = P + slope(bust, P) * lift.reshape(-1, 1)
    G = P.reshape(G.shape)
    # Over the fold and down on the inside
    inner = np.stack([F * (1, 1, 1) + (0, 0, 0.010), F + (0, 0, 0.004)], 1)
    c = np.array([0, 0.22, 0])
    d = (F - c) * (1, 1, 0)
    d = d / np.linalg.norm(d, axis=1, keepdims=True)
    inner[:, 0] -= d * 0.012
    inner[:, 1] -= d * 0.024 + (0, 0, 0.012)
    G = np.concatenate([inner[:, ::-1], G], 1)
    return sheet(name, mirror(G, s), "shirt", 0.017, ("v1", "u0"), turn=s * 0.6, flip=s > 0)


def lengths_from(G):
    d = np.linalg.norm(np.diff(G, axis=0), axis=2)
    return np.concatenate([np.zeros((1, G.shape[1])), np.cumsum(d, 0)], 0)


BUTTONS = (-2.17, -2.46)
TUCK, TUCKS = 0.042, 6  # sewn pleats beside the button band


def shirt_front(name, s):
    """One half of the front: button band, sewn pleats, open above the first closed button."""
    over = s > 0  # the character's left half lies on top
    z = np.r_[np.linspace(-2.70, -2.16, 22), np.linspace(-2.135, -1.70, 18)]
    inner = curve([(-2.70, -0.050), (-2.17, -0.050), (-2.05, -0.012), (-1.85, 0.100), (-1.70, 0.172)], z)[:, 0]
    band = np.array([0, 0.004, 0.010, 0.016, 0.022, 0.05, 0.078, 0.084, 0.090, 0.096, 0.100])
    pleats = np.concatenate([0.112 + TUCK * (k + np.array([0, 0.16, 0.34, 0.62, 0.86, 0.94])) for k in range(TUCKS)])
    across = np.r_[band, pleats, np.linspace(0.385, 0.80, 9)]
    wide = np.interp(z, [-1.90, -1.70], [0.92, 0.66])[:, None]  # nothing of it may show above the jacket
    if not over:
        inner = inner + 0.030 * step(-1.95, -2.10, z)  # ends below the other half
    x = np.minimum(inner[:, None] + across[None], wide + 0.02 * across[None])
    lift = np.where(across < 0.099, 0.011, 0.0) - 0.0035 * bump(across, 0.013, 0.004) - 0.0035 * bump(across, 0.087, 0.004)
    f = np.mod((across - 0.112) / TUCK, 1)
    lift = lift + np.where((across >= 0.112) & (across < 0.112 + TUCK * TUCKS), 0.0095 * np.clip(f / 0.16, 0, 1) * (1 - 0.88 * np.clip((f - 0.16) / 0.78, 0, 1)), 0)
    pull = sum(bump(z, b, 0.055) for b in BUTTONS)[:, None]
    ripple = 0.007 * np.sin(22 * z[:, None] + 9 * across[None] + (1.3 if over else 0)) * np.exp(-across[None] / 0.25) * (1 - pull) * (1 if over else step(0.10, 0.20, across)[None])
    tucked = step(-1.71, -1.95, z)[:, None]  # the top is sewn into the collar
    lift, ripple = lift[None] * tucked, ripple * tucked
    opened = tucked * step(-2.17, -1.85, z)[:, None] * np.exp(-across[None] / 0.10)  # the open edge stands off the chest
    P = front(bust, x * s, z[:, None] + 0 * x)
    total = 0.036 + (0.016 if over else 0.0) * np.exp(-across[None] / 0.12) + lift + ripple + 0.040 * opened
    G = (P + slope(bust, P) * total.reshape(-1, 1)).reshape(*x.shape, 3)
    return sheet(name, G, "shirt", 0.012, ("v0",), flip=s > 0)


def button(p, n, r=0.030):
    """Four holes and a raised rim."""
    k = 24
    n = n / np.linalg.norm(n)
    a = np.cross(n, (0, 0, 1.0))
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    rings = [(1.0, 0.000), (1.0, 0.010), (0.94, 0.0145), (0.84, 0.0145), (0.74, 0.0115), (0.40, 0.0105), (0.0, 0.0105)]
    ang = np.arange(k) * 2 * math.pi / k
    V = [p + (a * math.cos(t) + b * math.sin(t)) * r * q + n * h for q, h in rings[:-1] for t in ang] + [p + n * rings[-1][1]]
    F = [(i * k + j, (i + 1) * k + j, (i + 1) * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(len(rings) - 2) for j in range(k)]
    c = len(V) - 1
    F += [((len(rings) - 2) * k + j, c, (len(rings) - 2) * k + (j + 1) % k) for j in range(k)]
    o = add_mesh("ShirtButton", V, [f[::-1] for f in F], "shirtbtn")
    V, F = [], []
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = p + (a * sx + b * sy) * r * 0.19 + n * 0.0118
            i = len(V)
            V += [c + (a * math.cos(t) + b * math.sin(t)) * r * 0.10 for t in np.arange(8) * math.pi / 4]
            F.append(tuple(range(i, i + 8))[::-1])
    return [o, add_mesh("ButtonHoles", V, F, "thread")]


def dress():
    """Build the clothes. Returns the objects."""
    j = mesh_sdf("Jacket", jacket_cut, (-2.05, -0.75, FLOOR - 0.03), (2.05, 1.05, -1.20), 0.0125, "suit", 16000)
    shade_by_field(j, jacket_cut, 0.010)
    out = [j]
    weave_box(j)
    for build, name in ((lapel, "Lapel"), (jacket_collar, "JacketCollar"), (collar_stand, "CollarStand"), (collar_leaf, "CollarLeaf"),
                        (shirt_front, "ShirtFront")):
        out += mirrored(name, build)
    out.append(welt())
    for z in BUTTONS:
        p = front(bust, [0.0], [z], 0.036 + 0.016 + 0.011)[0]
        out += button(p, slope(bust, p[None])[0])
    return out
