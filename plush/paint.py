"""Paint fur, felt, thread and buttons. Every texel is coloured from its 3D position, so cuts never show."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy.ndimage import distance_transform_edt

from shape import EYE, PATCH, SMILE, ramp, unit

SIZE = 2048
BLEED = 12
FUR = [(126, 76, 33), (193, 129, 64), (233, 180, 112)]
CREAM = [(196, 160, 112), (238, 212, 168), (252, 236, 204)]
FELT = (226, 186, 138)
THREAD = (124, 80, 41)
DARK = (52, 31, 22)
BLUSH = (232, 132, 98)


@njit(cache=True)
def rasterize(uv, size):
    """Triangle id for every texel centre covered by a pattern piece."""
    ids = np.full((size, size), -1, np.int32)
    for i in range(len(uv)):
        x0, y0 = uv[i, 0] * size - 0.5
        x1, y1 = uv[i, 1] * size - 0.5
        x2, y2 = uv[i, 2] * size - 0.5
        det = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
        for v in range(max(0, int(min(y0, y1, y2))), min(size - 1, int(max(y0, y1, y2)) + 1) + 1):
            for u in range(max(0, int(min(x0, x1, x2))), min(size - 1, int(max(x0, x1, x2)) + 1) + 1):
                b = ((u - x0) * (y2 - y0) - (v - y0) * (x2 - x0)) / det
                c = ((v - y0) * (x1 - x0) - (u - x0) * (y1 - y0)) / det
                if b >= -1e-6 and c >= -1e-6 and b + c <= 1 + 1e-6:
                    ids[v, u] = i
    return ids


@njit(cache=True, inline="always")
def lattice(i, j, k, seed):
    h = (i * 374761393 + j * 668265263 + k * 1274126177 + seed * 974634241) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1103515245) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


@njit(cache=True, inline="always")
def noise(x, y, z, seed):
    i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
    x, y, z = x - i, y - j, z - k
    total = 0.0
    for a in range(2):
        for b in range(2):
            for c in range(2):
                w = (x if a else 1 - x) * (y if b else 1 - y) * (z if c else 1 - z)
                total += w * lattice(i + a, j + b, k + c, seed)
    return total


@njit(cache=True, parallel=True)
def strands(points, flow, cell, length, steps, seed):
    """Noise smeared along the lie of the fur. Zero steps gives plain noise."""
    out = np.zeros(len(points), np.float32)
    for n in prange(len(points)):
        total = 0.0
        for s in range(-steps, steps + 1):
            t = length * s / max(steps, 1)
            total += noise((points[n, 0] + flow[n, 0] * t) / cell, (points[n, 1] + flow[n, 1] * t) / cell,
                           (points[n, 2] + flow[n, 2] * t) / cell, seed)
        out[n] = total / (2 * steps + 1)
    return out


def even(values):
    """Stretch noise to mean 0.5 and a steady contrast."""
    return np.clip(0.5 + 0.22 * (values - values.mean()) / values.std(), 0, 1)


def blend(a, b, t):
    return a + (np.asarray(b, np.float32) - a) * np.asarray(t, np.float32)[:, None]


def shades(ramp_colors, t):
    low, mid, high = np.array(ramp_colors, np.float32)
    t = t[:, None]
    return np.where(t < 0.5, low + (mid - low) * 2 * t, mid + (high - mid) * (2 * t - 1))


class Sewing:
    """Collects seams: a groove in the pile and thread crossing it."""

    def __init__(self, count):
        self.groove = np.zeros(count, np.float32)
        self.thread = np.zeros(count, np.float32)

    def seam(self, d, t, mask, period=1.0, reach=0.36, width=0.1, groove=1.0):
        near = (abs(d) < 1.2) & (mask > 0)
        d, t, mask = d[near], t[near], np.asarray(mask, np.float32)[near]
        self.groove[near] = np.maximum(self.groove[near], groove * mask * np.exp(-((d / 0.17) ** 2)))
        if period:
            across = (np.mod(t / period, 1) - 0.5) * period - 0.3 * d
            ends = np.hypot(across, np.maximum(abs(d) - reach, 0))
            self.thread[near] = np.maximum(self.thread[near], mask * ramp(-ends, -width - 0.035, -width + 0.035))

    def line(self, d, mask, width=0.13):
        self.thread = np.maximum(self.thread, mask * ramp(-abs(d), -width - 0.035, -width + 0.035))


def surface(uv, xyz, faces, normals, shade):
    """3D position behind every texel, carried a little past each cut for clean filtering."""
    ids = rasterize(uv, SIZE)
    gap, near = distance_transform_edt(ids < 0, return_indices=True)
    ids = ids[near[0], near[1]]
    rows, cols = np.nonzero(gap <= BLEED)
    tri = ids[rows, cols]
    c = uv[tri] * SIZE - 0.5
    e1, e2, r = c[:, 1] - c[:, 0], c[:, 2] - c[:, 0], np.column_stack([cols, rows]) - c[:, 0]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    b = (r[:, 0] * e2[:, 1] - r[:, 1] * e2[:, 0]) / det
    a = (r[:, 1] * e1[:, 0] - r[:, 0] * e1[:, 1]) / det
    bary = np.column_stack([1 - a - b, b, a])
    corner = faces[tri]
    points = np.einsum("nk,nki->ni", bary, xyz[corner])
    normal = unit(np.einsum("nk,nki->ni", bary, normals[corner]))
    held = np.clip(bary, 0, 1)
    dark = np.sum(held * shade[corner], axis=1) / held.sum(1)
    return rows, cols, tri, points, normal, dark


def flow_field(bear, p, q, part, normal):
    """Which way the pile lies: down the body, away from the nose, out along the limbs."""
    side = np.sign(p[:, :1])
    down = np.column_stack([0.02 * p[:, 0], np.zeros(len(p)), -np.ones(len(p))])
    face = unit(p - [0, -12.5, 69.0]) + [0, 0, -0.25]
    ear = unit(q - [5.6, 0.2, 72.4])
    bend = ramp((q - bear.elbow) @ unit(bear.wrist - bear.elbow), -4, 4)[:, None]
    arm = unit(bear.elbow - bear.shoulder) * (1 - bend) + unit(bear.wrist - bear.elbow) * bend
    toe = ramp(-p[:, 2], -7.0, -3.5)[:, None]
    leg = np.array([0, 0, -1.0]) * (1 - toe) + np.array([0, -1.0, -0.35]) * toe
    flow = np.choose(part[:, None], [down, face, ear, arm, leg])
    flow[:, 0] *= np.where(np.isin(part, (2, 3)), side[:, 0], 1)
    still = np.zeros_like(flow, np.float32)
    sway = np.column_stack([strands(p, still, 1.5, 0, 0, s) for s in (3, 4, 5)]) - 0.5
    flow = flow + 1.1 * sway
    flow -= normal * np.sum(flow * normal, axis=1)[:, None]
    return unit(flow + 1e-9).astype(np.float32)


def textures(folder, bear, uv, xyz, faces, normals, shade, eye_side):
    """eye_side holds +1 or -1 for button triangles and 0 for the plush."""
    rows, cols, tri, p, normal, dark = surface(uv, xyz, faces, normals, shade)
    q = p.copy()
    q[:, 0] = abs(q[:, 0])
    pieces = np.array_split(p, 24)
    with ThreadPoolExecutor(8) as pool:
        done = list(pool.map(bear.parts, pieces))
    d = {k: np.concatenate([x[k] for x in done]) for k in done[0]}
    head = np.minimum.reduce([d["skull"], d["muzzle"], d["nose"]])
    trunk = np.minimum(d["torso"], d["tail"])
    part = np.argmin([np.minimum(trunk, d["neck"]), head, d["ear"], d["arm"], d["leg"]], axis=0)
    on = [part == i for i in range(5)]

    flow = flow_field(bear, p, q, part, normal)
    fine = even(strands(p, flow, 0.085, 0.3, 5, 11))
    clump = even(strands(p, flow, 0.34, 0.6, 5, 23))
    still = np.zeros_like(flow)
    patchy = even(strands(p, still, 4.5, 0, 0, 31))
    weave = even(strands(p, still, 0.11, 0, 0, 47))

    # Lighter plush and felt. Each value is the distance in inches inside the piece.
    x, y, z = p.T
    ear = bear.ear_local(q)
    inner = 2.75 * (1 - np.hypot(ear[:, 0] / 2.75, (ear[:, 2] - 0.15) / 2.7))
    belly = 7.2 * (1 - np.hypot(x / PATCH["size"][0], (z - PATCH["center"][1]) / PATCH["size"][1]))
    lean = unit(0.8 * bear.palm + 0.6 * bear.reach)
    hand = q - bear.paw
    ahead = hand @ lean
    pad = 2.55 - np.linalg.norm(hand - ahead[:, None] * lean, axis=1)
    step = q - bear.foot
    sole = 3.6 * (1 - np.hypot(step[:, 0] / 3.1, step[:, 1] / 4.7))

    def cut(inside, allowed):
        return ramp(inside, -0.05, 0.05) * allowed

    muzzle_in = d["skull"] - d["muzzle"]
    cream = np.maximum.reduce([cut(muzzle_in, on[1] & (y < -3)), cut(inner, on[2] & (normal[:, 1] < 0)),
                               cut(belly, on[0] & (y < 0))])
    felt = np.maximum(cut(pad, on[3] & (ahead > 0)), cut(sole, on[4] & (z < 1) & (normal[:, 2] < -0.5)))
    nose = ramp(-d["nose"], -0.2, -0.08) * on[1]

    pile = np.clip(0.52 * fine + 0.48 * clump, 0, 1)
    tone = np.clip(0.5 + 0.8 * (pile - 0.5) + 0.22 * (patchy - 0.5), 0, 1)
    color = shades(FUR, tone)
    color = blend(color, shades(CREAM, tone), cream)
    color = blend(color, np.array(FELT, np.float32) + 22 * (weave - 0.5)[:, None], felt)
    cheek = np.exp(-(((q[:, 0] - 6.1) ** 2 + (z - 67.6) ** 2) / 2.3)) * on[1] * (y < 0)
    color = blend(color, color * 0.45 + np.array(BLUSH) * 0.55, 0.5 * cheek)
    height = (1 - felt) * (0.8 * (fine - 0.5) + 1.1 * (clump - 0.5)) + 0.5 * felt * (weave - 0.5)

    sew = Sewing(len(p))
    angle = np.arctan2
    body = np.minimum(d["torso"], d["neck"])
    spoke = (q - bear.shoulder) @ np.array([0, 0.93, -0.37]), (q - bear.shoulder) @ np.array([0.72, 0.26, 0.65])
    sew.seam(d["arm"] - body, 4.2 * angle(*spoke), (part == 0) | on[3])
    sew.seam(d["leg"] - body, 5.6 * angle(y, q[:, 0] - 5.7), (part == 0) | on[4])
    lower = np.minimum.reduce([body, d["arm"]])
    sew.seam(np.minimum(head, d["ear"]) - lower, 6.5 * angle(x, y), z < 66, period=0)
    sew.seam(d["ear"] - head, ear[:, 0], on[1] | on[2], period=0.8)
    sew.seam(d["tail"] - d["torso"], z, on[0] & (y > 5), period=0)
    sew.seam(muzzle_in, 4.2 * angle(z - 66.7, x), on[1] & (y < -3), period=0.75, reach=0.24, width=0.075)
    sew.seam(inner, ear[:, 0], on[2] & (normal[:, 1] < 0), period=0)
    sew.seam(belly, 7.2 * angle(z - PATCH["center"][1], x), on[0] & (y < 0), period=0.9, reach=0.33)
    sew.seam(pad, 2.55 * angle(hand @ np.cross(lean, bear.arm_plane), hand @ bear.arm_plane), on[3] & (ahead > 0),
             period=0.72, reach=0.25, width=0.08)
    sew.seam(sole, 3.8 * angle(step[:, 1], step[:, 0]), on[4] & (z < 1), period=0.8, reach=0.25, width=0.08)
    clear = ramp(-belly, 0.3, 0.6)
    sew.seam(x, z, on[0] * np.where(y < 0, clear, 1))
    sew.seam(y - 0.3, z, on[0])
    sew.seam(x, z, on[1] * ramp(-muzzle_in, 0.2, 0.4) * ((z > 69) | (y > 0)), period=0, groove=0.45)
    chain = (q - bear.elbow) @ (unit(bear.wrist - bear.elbow) + unit(bear.elbow - bear.shoulder)) / 2
    sew.seam((q - bear.elbow) @ bear.arm_plane, chain, on[3] * ramp(-pad, 0.3, 0.6) * (hand @ bear.reach < 2.0))
    shin = q[:, 0] - bear.leg[1][0]
    sew.seam(shin, z, on[4] * ramp(z, 7.5, 9.5))

    # Embroidered face and toes, always on top of the pile.
    face = on[1] & (y < -8)
    cx, cz = SMILE["center"]
    turn = angle(x - cx, cz - z)
    held = np.clip(turn, -SMILE["spread"], SMILE["spread"])
    end = cx + SMILE["radius"] * np.sin(held), cz - SMILE["radius"] * np.cos(held)
    stitched = Sewing(len(p))
    stitched.line(np.hypot(x - end[0], z - end[1]), face)
    low = cz - SMILE["radius"]
    stitched.line(np.hypot(x, z - np.clip(z, low, 67.8)), face)
    for lane in (-1.55, 0, 1.55):
        stitched.line(np.hypot(step[:, 0] - lane, z - np.clip(z, 1.3, 3.7 - 0.25 * abs(lane))),
                      on[4] & (normal[:, 1] < -0.35) & (y < -4), 0.12)
        over = np.cross(bear.reach, bear.palm)
        lift = -(hand @ bear.palm)
        stitched.line(np.hypot(hand @ over - lane, lift - np.clip(lift, 0.6, 2.9)), on[3] & (hand @ bear.reach > 1.6), 0.12)

    twist = 0.5 + 0.5 * np.sin(2 * np.pi * (x + y + 2 * z) / 0.22)
    color *= (1 - 0.42 * sew.groove * (1 - 0.6 * sew.thread))[:, None]
    color = blend(color, np.array(THREAD, np.float32) * (0.85 + 0.35 * twist)[:, None], sew.thread)
    satin = 0.5 + 0.5 * np.sin(2 * np.pi * (x + 0.25 * weave) / 0.2)
    color = blend(color, np.array(DARK, np.float32) * (0.75 + 0.6 * satin)[:, None], nose)
    color = blend(color, np.array(DARK, np.float32) * (0.85 + 0.4 * twist)[:, None], stitched.thread)
    height = height * (1 - 0.8 * np.maximum(sew.thread, stitched.thread)) * (1 - nose) - 3.4 * sew.groove
    height += 2.6 * sew.thread + 2.4 * stitched.thread + nose * (2.0 + 0.8 * satin)
    color *= (1 - 0.5 * dark)[:, None]
    gloss = 17 + 9 * tone + 16 * felt + 22 * sew.thread + 26 * stitched.thread + 40 * nose
    spec = 20 + 6 * tone + 6 * sew.thread + 12 * nose

    # Black buttons with a painted glint, so they look lively even in a dark map.
    for side in (-1, 1):
        center, frame = bear.eye_frame(side)
        m = eye_side[tri] == side
        u, v, _ = ((p[m] - center) @ frame.T).T
        r = np.hypot(u, v) / EYE["radius"]
        glint = ramp(-np.hypot(u + 0.4, v - 0.45), -0.34, -0.2) + 0.5 * ramp(-np.hypot(u - 0.42, v + 0.45), -0.2, -0.08)
        color[m] = blend(np.array([[17, 13, 13]], np.float32) + 16 * ramp(r, 0.7, 1.0)[:, None], (238, 236, 230), 0.9 * glint)
        height[m] = 0
        gloss[m] = 226
        spec[m] = 92
        # A soft shadow where the button presses into the fur.
        ring = (np.linalg.norm(p - center, axis=1) / EYE["radius"] - 1)
        soft = (eye_side[tri] == 0) & (ring < 0.6)
        color[soft] *= (1 - 0.45 * np.exp(-((np.maximum(ring[soft], 0) / 0.22) ** 2)))[:, None]

    field = np.zeros((SIZE, SIZE), np.float32)
    valid = np.zeros((SIZE, SIZE), bool)
    field[rows, cols], valid[rows, cols] = height, True
    near = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    field = field[near[0], near[1]]
    dy, dx = np.gradient(field)
    bump = unit(np.stack([-dx, dy, np.ones_like(dx)], axis=2))

    def sheet(values):
        full = np.zeros((SIZE, SIZE, 3), np.uint8)
        values = np.clip(np.round(values), 0, 255).astype(np.uint8)
        full[rows, cols] = values if values.ndim == 2 else values[:, None]
        return Image.fromarray(full[near[0], near[1]])

    result = dict(c=sheet(color), g=sheet(gloss), s=sheet(spec), n=Image.fromarray(np.uint8(np.round(127.5 + 127.5 * bump))))
    for suffix, image in result.items():
        image.save(folder / f"fd_teddy_{suffix}.tga")
    return result
