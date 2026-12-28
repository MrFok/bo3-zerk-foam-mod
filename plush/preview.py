"""Software renderer for judging the bear. Reads only what ships: the mesh and its four textures."""
import numpy as np
from numba import njit, prange
from PIL import Image

from shape import unit


def camera(direction):
    back = unit(direction)
    right = unit(np.cross([0, 0, 1], back))
    return np.array([right, np.cross(back, right), back])


@njit(cache=True)
def draw(points, width, height):
    depth = np.full((height, width), -1.0e6, np.float32)
    ids = np.full((height, width), -1, np.int32)
    weights = np.zeros((height, width, 3), np.float32)
    for i in range(len(points)):
        x, y, z = points[i, 0]
        x1, y1, z1 = points[i, 1]
        x2, y2, z2 = points[i, 2]
        ax, ay, bx, by = x1 - x, y1 - y, x2 - x, y2 - y
        det = ax * by - ay * bx
        if det > -1.0e-9:  # seen from behind
            continue
        for v in range(max(0, int(min(y, y1, y2))), min(height, int(max(y, y1, y2)) + 1)):
            for u in range(max(0, int(min(x, x1, x2))), min(width, int(max(x, x1, x2)) + 1)):
                b = ((u - x) * by - (v - y) * bx) / det
                c = ((v - y) * ax - (u - x) * ay) / det
                if min(1 - b - c, b, c) < -1.0e-7:
                    continue
                d = z * (1 - b - c) + z1 * b + z2 * c
                if d > depth[v, u]:
                    depth[v, u] = d
                    ids[v, u] = i
                    weights[v, u] = (1 - b - c, b, c)
    return depth, ids, weights


@njit(cache=True, parallel=True)
def illuminate(spots, normal, shaded, view, to, project, depth, strength, power, light, shine):
    """Add one lamp with its shadow map. Pile scatters light a little past the edge of the lit side."""
    size = len(depth)
    half = to + view
    half = half / np.sqrt(np.sum(half * half))
    for i in prange(len(spots)):
        if normal[i, 0] * to[0] + normal[i, 1] * to[1] + normal[i, 2] * to[2] < -0.15:
            continue
        x, y, z = spots[i, 0] + 0.12 * normal[i, 0], spots[i, 1] + 0.12 * normal[i, 1], spots[i, 2] + 0.12 * normal[i, 2]
        u = int(project[0, 0] * x + project[0, 1] * y + project[0, 2] * z + size / 2 + 0.5)
        v = int(project[1, 0] * x + project[1, 1] * y + project[1, 2] * z + size / 2 + 0.5)
        w = project[2, 0] * x + project[2, 1] * y + project[2, 2] * z
        if 0 <= u < size and 0 <= v < size and depth[v, u] - w > 0.35:
            continue
        a = shaded[i, 0] * to[0] + shaded[i, 1] * to[1] + shaded[i, 2] * to[2]
        b = shaded[i, 0] * half[0] + shaded[i, 1] * half[1] + shaded[i, 2] * half[2]
        light[i] += strength * max(0.0, (a + 0.18) / 1.18)
        shine[i] += strength * max(0.0, b) ** power[i] * (power[i] + 8) / 25


def sample(image, uv):
    size = len(image)
    x, y = np.clip(uv * size - 0.5, 0, size - 1.001).T
    i, j = x.astype(int), y.astype(int)
    x, y = (x - i)[:, None], (y - j)[:, None]
    return ((image[j, i] * (1 - x) + image[j, i + 1] * x) * (1 - y)
            + (image[j + 1, i] * (1 - x) + image[j + 1, i + 1] * x) * y)


def render(tri, normals, uv, maps, direction, size, window=None):
    """tri, normals: face corners in 3D. window: (centre point, inches shown vertically)."""
    width, height = size[0] * 2, size[1] * 2
    cam = camera(direction)
    seen = tri @ cam.T
    if window:
        middle, tall = cam @ np.array(window[0], float), window[1]
    else:
        lo, hi = seen.min((0, 1)), seen.max((0, 1))
        middle, tall = (lo + hi) / 2, 1.08 * max(hi[1] - lo[1], (hi[0] - lo[0]) * height / width)
    density = height / tall
    screen = (seen - middle) * [density, -density, 1] + [width / 2, height / 2, 0]
    _, ids, bary = draw(screen, width, height)
    rows, cols = np.nonzero(ids >= 0)
    face, bary = ids[rows, cols], bary[rows, cols].astype(float)

    def interp(values):
        return np.einsum("nki,nk->ni", values[face], bary)

    p, n, t = interp(tri), unit(interp(normals)), interp(uv)
    # Tangent frame of the face, green up the picture like the rifle's normal map.
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    det = (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])[:, None]
    tangent, up = (e1 * b[:, 1:] - e2 * a[:, 1:]) / det, -(e2 * a[:, :1] - e1 * b[:, :1]) / det
    bump = sample(maps["n"], t) / 127.5 - 1
    tangent = unit(tangent[face] - n * np.sum(tangent[face] * n, axis=1)[:, None])
    up = unit(up[face] - n * np.sum(up[face] * n, axis=1)[:, None])
    shaded = unit(tangent * bump[:, :1] + up * bump[:, 1:2] + n * bump[:, 2:])
    albedo = (sample(maps["c"], t) / 255) ** 2.2
    gloss = sample(maps["g"], t)[:, 0] / 255
    spec = sample(maps["s"], t)[:, 0] / 255

    rng = np.random.default_rng(7)
    light = np.zeros(len(p))
    shine = np.zeros(len(p))
    view = cam[2]
    lamps = [(cam.T @ [-0.55, 0.75, 0.75], 1.05, 0.16), (cam.T @ [0.9, 0.25, 0.6], 0.4, 0.3),
             (cam.T @ [0.3, 0.7, -0.8], 0.45, 0.2)]
    side = 1100
    reach = side / (2.1 * np.linalg.norm(np.ptp(tri, axis=(0, 1)) / 2))
    centre = (tri.min((0, 1)) + tri.max((0, 1))) / 2
    power = 2 ** (1 + 9 * gloss)
    for aim, strength, spread in lamps:
        for _ in range(8):
            to = unit(unit(aim) + rng.normal(size=3) * spread)
            frame = camera(to)
            project = frame * np.array([[reach], [-reach], [1]])
            depth = draw((tri - centre) @ project.T + [side / 2, side / 2, 0], side, side)[0]
            illuminate(p - centre, n, shaded, view, to, project, depth, strength / 8, power, light, shine)
    sky = 0.30 + 0.12 * shaded[:, 2]
    linear = albedo * (light + sky)[:, None] + (spec ** 1.6 * shine)[:, None]
    shade = np.linspace(0, 1, height)[:, None, None]
    out = np.broadcast_to(np.array([226, 236, 246]) - np.array([40, 40, 36]) * shade, (height, width, 3)).copy()
    out[rows, cols] = 255 * np.clip(linear, 0, 1) ** (1 / 2.2)
    return Image.fromarray(np.uint8(out)).resize(size, Image.Resampling.LANCZOS)


def turn(axis, degrees):
    x, y, z = unit(axis)
    a = np.deg2rad(degrees)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def pose(bones, xyz, normals, weights, turns):
    """Linear blend skinning. turns: bone name to (world axis, degrees) in the bind pose."""
    rotation, offset = [], []
    for bone in bones:
        r, t = (rotation[bone.parent], offset[bone.parent]) if bone.parent >= 0 else (np.eye(3), np.zeros(3))
        if bone.name in turns:
            local = turn(*turns[bone.name])
            pivot = np.array(bone.offset)
            t = t + r @ (pivot - local @ pivot)
            r = r @ local
        rotation.append(r)
        offset.append(t)
    rotation, offset = np.array(rotation), np.array(offset)
    moved = np.einsum("vb,bij,vj->vi", weights, rotation, xyz, optimize=True) + weights @ offset
    return moved, unit(np.einsum("vb,bij,vj->vi", weights, rotation, normals, optimize=True))


def walk(bear):
    """Mid stride: elbows and knees bent 60 degrees, head turned 30."""
    turns = {"J_Head": ([0, 0, 1], 30), "J_Hip_LE": ([1, 0, 0], -50), "J_Hip_RI": ([1, 0, 0], 4),
             "J_Knee_LE": ([1, 0, 0], 60), "J_Knee_RI": ([1, 0, 0], 60),
             "J_Ankle_LE": ([1, 0, 0], -8), "J_Ankle_RI": ([1, 0, 0], 12)}
    hinge = bear.arm_plane
    turns["J_Elbow_LE"] = (hinge, 60)
    turns["J_Elbow_RI"] = (hinge * [1, -1, -1], 60)
    return turns
