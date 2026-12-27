import json
import sys
from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, xm


def unit(x):
    return x / np.linalg.norm(x)


def camera(direction):
    back = unit(np.asarray(direction))
    right = unit(np.cross([0, 0, 1], back))
    return np.array([right, np.cross(back, right), back])


@njit
def draw(points, width, height, focal):
    depth = np.full((height, width), -1.0e6, np.float32)
    ids = np.full((height, width), -1, np.int32)
    weights = np.zeros((height, width, 3), np.float32)
    for i in range(len(points)):
        x, y, z = points[i, 0]
        x1, y1, z1 = points[i, 1]
        x2, y2, z2 = points[i, 2]
        ax, ay, bx, by = x1 - x, y1 - y, x2 - x, y2 - y
        det = ax * by - ay * bx
        if det < 1.0e-9:
            continue
        for v in range(max(0, int(min(y, y1, y2))), min(height, int(max(y, y1, y2)) + 1)):
            for u in range(max(0, int(min(x, x1, x2))), min(width, int(max(x, x1, x2)) + 1)):
                b = ((u - x) * by - (v - y) * bx) / det
                c = ((v - y) * ax - (u - x) * ay) / det
                a = 1 - b - c
                if min(a, b, c) < -1.0e-7:
                    continue
                if focal:
                    a, b, c = a / (focal - z), b / (focal - z1), c / (focal - z2)
                    total = a + b + c
                    a, b, c = a / total, b / total, c / total
                d = z * a + z1 * b + z2 * c
                if d <= depth[v, u]:
                    continue
                depth[v, u] = d
                ids[v, u] = i
                weights[v, u, 0] = a
                weights[v, u, 1] = b
                weights[v, u, 2] = c
    return depth, ids, weights


@njit
def illuminate(world, normal, light, project, depth, size, density, power, illum):
    for j in range(len(world)):
        x, y, z = world[j]
        nx, ny, nz = normal[j]
        lambert = nx * light[0] + ny * light[1] + nz * light[2]
        if lambert <= 0:
            continue
        u = int((x * project[0, 0] + y * project[0, 1] + z * project[0, 2]) * density + size / 2 + 0.5)
        v = int(-(x * project[1, 0] + y * project[1, 1] + z * project[1, 2]) * density + size / 2 + 0.5)
        w = x * project[2, 0] + y * project[2, 1] + z * project[2, 2]
        if 0 <= u < size and 0 <= v < size and depth[v, u] - w < 0.022 + 0.018 / lambert:
            illum[j] += lambert * power


def render(kind, angle, width, height, drop=0, eye=None, target=None, zoom=1):
    info = json.loads((HERE / "rig.json").read_text())[kind]
    model = xm.Model.FromFile_Bin(str(HERE / f"fd_relay18_{kind}.XMODEL_BIN"))
    axes = np.array(info["transform"])
    axes /= np.linalg.norm(axes, axis=0)
    triangles, normals, uv = [], [], []
    mag = next(i for i, b in enumerate(model.bones) if b.name == info["bones"]["mag"])
    for mesh in model.meshes:
        xyz = np.array([(np.array(v.offset) - info["origin"]) @ axes for v in mesh.verts])
        xyz[:, 2] -= drop * np.array([v.weights[0][0] == mag for v in mesh.verts])
        triangles.extend([xyz[[v.vertex for v in f.indices]] for f in mesh.faces])
        normals.extend([[v.normal for v in f.indices] for f in mesh.faces])
        uv.extend([[v.uv for v in f.indices] for f in mesh.faces])
    points = np.array(triangles)
    normals = np.array(normals) @ axes
    uv = np.array(uv)
    center = (points.min((0, 1)) + points.max((0, 1))) * 0.5
    points -= center
    width, height = width * 2, height * 2
    if eye is not None:
        cam = camera(np.subtract(eye, target))
        focal = np.linalg.norm(np.subtract(eye, target))
        projected = (points + center - target) @ cam.T
        projected[:, :, :2] *= focal / (focal - projected[:, :, 2:])
        density = zoom * width / focal
    else:
        cam = camera(angle)
        projected = points @ cam.T
        projected -= (projected.min((0, 1)) + projected.max((0, 1))) * [0.5, 0.5, 0]
        density = 0.91 * min(np.array([width, height]) / np.ptp(projected, axis=(0, 1))[:2])
        focal = 0.0
    projected = projected * [density, -density, 1] + [width / 2, height / 2, 0]
    _, ids, weights = draw(projected, width, height, focal)
    mask = ids >= 0
    rows, cols = np.where(mask)
    ids = ids[mask]
    weights = weights[mask]

    def interp(values):
        return np.einsum("ijk,ij->ik", values[ids], weights)

    xyz = interp(points)
    n = interp(normals)
    n /= np.linalg.norm(n, axis=1)[:, None]
    u, v = (interp(uv) * 2048).astype(int).T
    albedo = np.asarray(Image.open(HERE / "fd_relay18_c.tga"))[v, u] / 255.0
    gloss = np.asarray(Image.open(HERE / "fd_relay18_g.tga"))[v, u, 0] / 255.0
    view = cam[2] if eye is None else eye - center - xyz
    if eye is not None:
        view /= np.linalg.norm(view, axis=1)[:, None]
    diffuse = np.zeros(len(xyz))
    rng = np.random.default_rng(44)
    lights = [
        ([-0.4, -0.6, 1], 0.83, 0.36),
        ([0.75, 0.3, 0.55], 0.49, 0.43),
        ([-0.4, 0.9, 0.24], 0.41, 0.57),
        ([1, -0.4, -0.3], 0.21, 0.62),
    ]
    size = 1080
    density = size / (2 * np.linalg.norm(np.max(abs(points), axis=(0, 1))) + 1)
    for direction, power, spread in lights:
        for i in range(9):
            light = unit(unit(np.array(direction)) + rng.normal(size=3) * spread)
            project = camera(light)
            shadow_map = (points @ project.T) * [density, -density, 1] + [size / 2, size / 2, 0]
            depth, _, _weights = draw(shadow_map, size, size, 0.0)
            illuminate(xyz, n, light, project, depth, size, density, power / 9, diffuse)
    fresnel = np.clip(1 - np.sum(n * view, axis=1), 0, 1) ** 4
    reflection = 2 * np.sum(n * view, axis=1)[:, None] * n - view
    spec = np.zeros(len(xyz))
    for d, power, sharp in [
        ([-0.35, -0.46, 1], 0.68, 36),
        ([1, 0.5, 0.4], 0.54, 15),
        ([-0.6, 0.7, 0.45], 0.58, 9),
        ([0.4, -1, 0.32], 0.25, 32),
    ]:
        spec += np.maximum(0, reflection @ unit(np.array(d))) ** sharp * power
    spec *= gloss**1.9 * np.minimum(1, diffuse * 1.7)
    linear = albedo**2.2 * (0.22 + diffuse[:, None] * 1.05)
    linear += (spec + 0.09 * fresnel)[:, None] * np.array([0.89, 0.95, 1.0])
    out = Image.new("RGB", (width, height))
    bg = np.array(out)
    for i in range(height):
        bg[i, :, :] = np.array([229, 239, 252]) - np.array([44, 37, 26]) * (i / height)
    bg[rows, cols] = (255 * np.clip(linear, 0, 1) ** (1 / 2.2)).astype("uint8")
    return Image.fromarray(bg).resize((width // 2, height // 2), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    render("view", [0.47, -1, 0.26], 1800, 870).save(HERE / "relay18-preview.png")
    render("world", [0, 1, 0.04], 1320, 820, drop=5.45).save(HERE / "relay18-magazine.png")
    info = json.loads((HERE / "rig.json").read_text())["view"]
    scale = np.linalg.norm(info["transform"], axis=0)
    render(
        "view", None, 1280, 720, eye=[-13, 4.9, 6.5] * scale, target=[14, 1.9, 3.6] * scale, zoom=1.02
    ).save(HERE / "relay18-hip.png")
    render(
        "view", None, 1280, 720, eye=[-13, 0, 4.8] * scale, target=[10, 0, 4.8] * scale, zoom=2.35
    ).save(HERE / "relay18-ads.png")
