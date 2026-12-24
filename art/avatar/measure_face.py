"""Measures Ziya's face in one near-frontal photo. Runs offline; the photo never leaves the computer.

Run (Python 3.12 with mediapipe==0.10.21, scipy, pillow):
  python art/avatar/measure_face.py <photo> <landmarks.npy or -> <out dir>

Writes face.npz (landmarks in model units: x right, y back, z up, pupils at z = 0) and skin.png, the
face unrolled to a straight front view with the glasses and fringe removed. build_avatar.py uses both.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import gaussian_filter, grey_closing, grey_opening
from scipy.optimize import linear_sum_assignment

PUPILS = 0.66  # distance between the pupils in model units
X0, X1, Z0, Z1 = -0.95, 0.95, -1.95, 1.25  # area covered by skin.png
W = 1024
H = round(W * (Z1 - Z0) / (X1 - X0))
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149,
        150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
EYE_R = [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7]
BROW_R = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
LIPS = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146]

photo, saved, out = sys.argv[1:4]
img = np.asarray(ImageOps.exif_transpose(Image.open(photo)).convert("RGB"), np.float32) / 255
if saved == "-":
    import mediapipe as mp
    with mp.solutions.face_mesh.FaceMesh(static_image_mode=True, refine_landmarks=True) as fm:
        res = fm.process((img * 255).astype(np.uint8))
    px = np.array([(p.x * img.shape[1], p.y * img.shape[0], p.z * img.shape[1])
                   for p in res.multi_face_landmarks[0].landmark])
else:
    px = np.load(saved)

# ---------- straighten ----------
P = np.c_[px[:, 0], px[:, 2], -px[:, 1]]
unit = np.linalg.norm(P[468] - P[473])
P = (P - (P[468] + P[473]) / 2) / unit
P[:, [0, 2]] *= (1 + P[:, 1:2] / 14)  # undo what is left of the selfie perspective


def frame(x, up):
    x = x / np.linalg.norm(x)
    up = up - x * up.dot(x)
    up /= np.linalg.norm(up)
    return np.stack([x, np.cross(up, x), up])


R = frame(P[263] - P[33] + P[454] - P[234], P[10] - P[152])
P = P @ R.T
for _ in range(3):
    M = P * [-1, 1, 1]
    cost = np.linalg.norm(P[:, None] - M[None], axis=2)
    pair = linear_sum_assignment(cost)[1]
    d = P - P[pair]
    far = d[:, 0] > 0.3
    P = P @ frame((d[far] * d[far, :1]).sum(0), P[10] - P[152]).T
    P[:, 0] -= (P[:, 0] + P[pair, 0]).mean() / 2
print("asymmetry", np.abs(P - P[pair] * [-1, 1, 1]).mean().round(4))
P = (P + P[pair] * [-1, 1, 1]) / 2
P = (P - [0, 0, P[468, 2]]) * PUPILS / np.linalg.norm(P[468] - P[473])
# Averaged over three photos the lower face is 5% shorter than here (this camera was raised); widths agree
P[:, 2] += 0.055 * np.clip((-0.42 - P[:, 2]) / 0.70, 0, 1.2)


# ---------- character ----------
# The proportions stay as measured. Only the expression changes: eyes slightly more open, a hint of a smile.
def near(x, z, rx, rz):
    return np.exp(-((np.abs(P[:, 0]) - x) / rx) ** 2 - ((P[:, 2] - z) / rz) ** 2)


for c in (-1, 1):
    w = np.exp(-((P[:, 0] - c * 0.33) / 0.26) ** 4 - (P[:, 2] / 0.13) ** 4)
    P[:, 0] += w * 0.07 * (P[:, 0] - c * 0.33)
    P[:, 2] += w * 0.16 * P[:, 2]
P[:, 2] += 0.034 * near(0.28, -0.70, 0.12, 0.11) + 0.012 * near(0.42, -0.45, 0.16, 0.16)
BASE = P[2, 2]  # underside of the nose
for n, i in dict(chin=152, top=10, nose=1, nosebase=2, mouthR=61, side=234, jaw=172, alaR=129, eyeOut=33, eyeIn=133,
                 lidTop=159, lidLow=145, browIn=55, browOut=46, browTop=105, lipTop=0, lipLow=17).items():
    print(n, P[i].round(3))

# ---------- unroll the photo ----------
xs, zs = np.meshgrid(np.linspace(X0, X1, W), np.linspace(Z1, Z0, H))
q = np.c_[xs.ravel(), zs.ravel()]
use = np.arange(478)
warp = RBFInterpolator(P[use][:, [0, 2]], px[use, :2], neighbors=40, smoothing=1e-4, kernel="thin_plate_spline")
small = np.s_[::4, ::4]
g = warp(np.c_[xs[small].ravel(), zs[small].ravel()]).reshape(*xs[small].shape, 2)
from scipy.ndimage import map_coordinates, zoom  # noqa: E402

g = np.stack([zoom(g[..., k], 4, order=1, grid_mode=True, mode="nearest")[:H, :W] for k in (0, 1)], -1)
g = np.pad(g, ((0, H - g.shape[0]), (0, W - g.shape[1]), (0, 0)), mode="edge")
soft = np.stack([gaussian_filter(img[..., k], 1.0) for k in range(3)], -1)
flat = np.stack([map_coordinates(soft[..., k], [g[..., 1], g[..., 0]], order=1, mode="nearest") for k in range(3)], -1)
if "--debug" in sys.argv:
    Image.fromarray((flat.clip(0, 1) * 255).astype(np.uint8)).save(out + "/unrolled.png")


# ---------- clean skin ----------
def inside(ids, grow=0.0):
    """1 inside the closed outline through the landmarks, fading over a few pixels."""
    pts = P[ids][:, [0, 2]]
    c = pts.mean(0)
    pts = c + (pts - c) * (1 + grow / np.linalg.norm(pts - c, axis=1, keepdims=True))
    im = Image.new("L", (W, H))
    ImageDraw.Draw(im).polygon([((x - X0) / (X1 - X0) * W, (Z1 - z) / (Z1 - Z0) * H) for x, z in pts], fill=255)
    return np.asarray(im, np.float32) / 255


def ramp(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def both(m):
    return np.maximum(m, m[:, ::-1])


ax = np.abs(xs)
eyes = both(inside(EYE_R, 0.035))
lids = both(inside(EYE_R, 0.012))
brows = both(inside(BROW_R, 0.05))
lips = inside(LIPS, 0.012)
oval = inside(OVAL)
lum = flat.mean(-1)

# Nostrils and the shadow beside the nose are not glasses
nose = 1 - ramp(0.25, 0.21, ax) * ramp(-0.24, -0.29, zs)

# Thin dark lines (frame, stray hairs) disappear when bright skin closes over them
closed = np.stack([gaussian_filter(grey_closing(flat[..., k], size=(31, 31)), 5) for k in range(3)], -1)
line = gaussian_filter((np.clip(closed.mean(-1) - lum - 0.05, 0, 1) > 0).astype(np.float32), 6) * 2.4
line = line.clip(0, 1) * ramp(-0.47, -0.42, zs) * (1 - gaussian_filter(np.maximum(lids, brows), 3)) * nose
skin = flat * (1 - line[..., None]) + closed * line[..., None]
# The frame also leaves thin bright reflections next to it
opened = np.stack([gaussian_filter(grey_opening(skin[..., k], size=(27, 27)), 3) for k in range(3)], -1)
shine = gaussian_filter((skin.mean(-1) - opened.mean(-1) > 0.035).astype(np.float32), 3) * 2.2
shine = shine.clip(0, 1) * ramp(-0.47, -0.42, zs) * (1 - gaussian_filter(np.maximum(lids, brows), 3)) * ramp(0.13, 0.19, ax)
skin = skin * (1 - shine[..., None]) + opened * shine[..., None]

# Even out the room light, using only pixels that are bare skin
hairy = np.clip((0.42 - gaussian_filter(skin.mean(-1), 3)) / 0.12, 0, 1)
bare = (oval * (1 - lips) * (1 - eyes) * (1 - brows) * (1 - hairy) * ramp(0.24, 0.14, zs) * ramp(0.72, 0.62, ax)) ** 2
TONE = np.array([0.900, 0.710, 0.595])  # sRGB
wsum = gaussian_filter(bare, 70) + 1e-5
light = np.stack([gaussian_filter(skin[..., k] * bare, 70) for k in range(3)], -1) / wsum[..., None]
mean = (skin * bare[..., None]).sum((0, 1)) / bare.sum()
light = light * 0.75 + mean * 0.25
known = np.clip(wsum / 0.02, 0, 1)[..., None]
gain = TONE / (light * known + mean * (1 - known))
skin = (skin * gain).clip(0, 1)

# Soften the skin: keep freckles and colour, lose the grey shadows of the photo
soft_ = (1 - gaussian_filter(np.maximum(np.maximum(hairy * ramp(BASE - 0.015, BASE - 0.045, zs), brows), lips), 5)).clip(0, 1)
calm = np.stack([gaussian_filter(skin[..., k], 9) for k in range(3)], -1)
fine = skin - calm
blush = 0.30 * (np.exp(-((ax - 0.44) / 0.17) ** 2 - ((zs + 0.33) / 0.14) ** 2) + 0.8 * np.exp(-(ax / 0.12) ** 2 - ((zs + 0.33) / 0.10) ** 2))
face = TONE + (calm - TONE) * 0.38
face = face * (1 - blush[..., None]) + np.array([0.90, 0.56, 0.47]) * blush[..., None] + fine * 0.7
photo_skin = skin
skin = skin * (1 - soft_[..., None]) + face * soft_[..., None]
# The lashes are modelled; printed ones would stay visible while the character blinks
lash = gaussian_filter(both(inside(EYE_R, 0.030)), 4)[..., None]
skin = skin * (1 - lash) + TONE * [0.93, 0.88, 0.86] * lash
for sx in (-1, 1):  # nostrils: soft and small instead of the photo's cast shadow
    hole = 0.75 * np.exp(-((xs - sx * 0.072) / 0.034) ** 4 - ((zs - BASE - 0.012 + 0.12 * (ax - 0.072)) / 0.017) ** 4)[..., None]
    skin = skin * (1 - hole) + np.array([0.30, 0.16, 0.13]) * hole
# The photo has a white reflection on the upper lip
pale = np.exp(-(xs / 0.085) ** 4 - ((zs + 0.622) / 0.030) ** 4)[..., None] * 0.9
skin = skin * (1 - pale) + np.array([0.83, 0.58, 0.51]) * pale
rosy = gaussian_filter(lips, 3)[..., None]
skin = skin * (1 - 0.35 * rosy) + np.array([0.76, 0.46, 0.42]) * 0.35 * rosy

# Beard density, averaged over both sides so the room light does not matter
dens = np.clip((0.56 - gaussian_filter(photo_skin.mean(-1), 5)) / 0.30, 0, 1)
jaw = np.interp(ax, [0, 0.2, 0.4, 0.55, 0.66, 0.74], [-1.26, -1.20, -1.05, -0.92, -0.76, -0.45])
dens *= ramp(0.68, 0.56, ax) * ramp(-0.40, -0.46, zs) * (1 - lips) * ramp(-0.03, 0.05, zs - jaw)
dens = (dens + dens[:, ::-1]) / 2
# The other two photos show a beard that closes along the jaw and thins out over the cheeks
band = ramp(-0.10, -0.02, zs - jaw) * ramp(0.27, 0.14, zs - jaw) * ramp(0.68, 0.56, ax) * (1 - lips)
dens = np.maximum(dens, 0.62 * band)
dens = np.maximum(dens, 0.85 * ramp(-0.80, -0.88, zs + 0.38 * ax) * ramp(0.36, 0.24, ax) * ramp(-0.03, 0.05, zs - jaw) * (1 - lips))  # up onto the chin

# Outside the visible face: plain skin
keep = gaussian_filter(inside(OVAL, -0.05), 14) * ramp(0.30, 0.20, zs + 0.10 * ramp(0.35, 0.6, ax))
keep = keep * (1 - ramp(0.68, 0.58, ax) * 0) * ramp(0.72, 0.60, ax)
stub = np.array([0.40, 0.30, 0.26])
plain = np.tile(TONE, (H, W, 1)) + (skin * 0)
grain = gaussian_filter(np.random.default_rng(3).normal(size=(H, W)), 1.2)[..., None] * 0.012
grain = grain * ramp(-1.20, -1.05, zs)[..., None]  # would smear into stripes on the neck
plain = plain + grain
d3 = gaussian_filter(dens, 4)[..., None]
plain = plain * (1 - 0.75 * d3) + stub * 0.75 * d3
tex = skin * keep[..., None] + plain * (1 - keep[..., None])
# The beard is modelled, so the photo's own beard goes: a printed one looks like a mask. Only shaved-looking skin stays
shaved = gaussian_filter((dens * 1.8).clip(0, 1) * (1 - lips), 5)[..., None]
tex = tex * (1 - shaved) + (np.tile(TONE, (H, W, 1)) * [0.86, 0.80, 0.79] + grain) * shaved
# Stubble under the sideburns, which the front photo hardly shows
burn = 0.0 * ramp(0.645, 0.715, ax) * ramp(-1.0, -0.80, zs) * ramp(0.60, 0.45, zs) * (0.9 + 5 * grain[..., 0])
tex = tex * (1 - burn[..., None]) + stub * burn[..., None]

# ---------- hair detail ----------
# All hairs are modelled. The texture only holds what lies below them: a soft shade, and the pores of a shaved beard
TOP, LOW = 1.02, -1.40  # part of the area that is saved
r0, r1 = round((Z1 - TOP) / (Z1 - Z0) * H), round((Z1 - LOW) / (Z1 - Z0) * H)
Z_TOP, Z_LOW = Z1 - r0 / H * (Z1 - Z0), Z1 - r1 / H * (Z1 - Z0)


def hairline(a):
    return np.interp(a, [0, 0.25, 0.45, 0.60, 0.68, 0.76], [0.70, 0.69, 0.63, 0.46, 0.24, 0.05])


rnd = np.random.default_rng(21)
brow_core = (gaussian_filter(both(inside(BROW_R, 0.004)), 6) > 0.5).astype(np.float32)
pores = np.zeros((H, W))
pores[rnd.integers(0, H, 30000), rnd.integers(0, W, 30000)] = 1
pores = (gaussian_filter(pores, 0.9) * 4.5).clip(0, 1) * dens ** 0.7 * 0.45
scalp = 0.85 * ramp(-0.05, 0.12, zs - hairline(ax))
ground = np.maximum(np.maximum(0.34 * dens ** 1.5, scalp), 0.36 * gaussian_filter(brow_core, 5))
ground = (np.maximum(gaussian_filter(ground, 3), pores) * (1 - gaussian_filter(lips, 1.5))).clip(0, 1)[..., None]
big = (tex * (1 - ground) + np.array([0.17, 0.125, 0.11]) * ground)[r0:r1]
Image.fromarray((big.clip(0, 1) * 255).astype(np.uint8)).save(out + "/skin.png")
np.savez_compressed(out + "/face.npz", P=P.astype(np.float32), area=(X0, X1, Z0, Z1), saved=(Z_LOW, Z_TOP), beard=(dens[::4, ::4] * 255).astype(np.uint8),
                    oval=OVAL, eye=EYE_R, brow=BROW_R, lips=LIPS)
if "--debug" in sys.argv:
    Image.fromarray((np.concatenate([tex, np.repeat(dens[..., None], 3, 2)], 1).clip(0, 1) * 255).astype(np.uint8)).resize((1024, H // 2)).save(out + "/debug.png")
