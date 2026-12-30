from math import pi, cos, sin

import numpy as np
from PyCoD import xmodel as xm


PALETTE = {
    "ink": ("111934", 92),
    "navy": ("233557", 135),
    "steel": ("516b94", 167),
    "mist": ("b5d1df", 146),
    "snow": ("f4f6ee", 164),
    "azure": ("1264ed", 170),
    "blue": ("163fb4", 162),
    "sky": ("46ccff", 185),
    "fire": ("ff5417", 184),
    "tangerine": ("ff8822", 178),
    "lime": ("d7ff48", 210),
    "rubber": ("212d47", 54),
}
TILES = {name: (i % 4 * 256, i // 4 * 144, 256, 144) for i, name in enumerate(PALETTE)}
PALETTE.update(bore=("060a14", 36), foam=("186ddd", 45), grip=("23304b", 57), chrome=("b4c5d5", 208))
TILES.update(
    bore=(704, 936, 160, 88),
    foam=(864, 936, 160, 88),
    grip=(0, 952, 384, 72),
    chrome=(384, 952, 320, 72),
    signature=(0, 432, 800, 184),
    count=(800, 432, 224, 184),
    model=(0, 616, 704, 144),
    sight=(0, 760, 704, 192),
    hub=(704, 616, 320, 320),
)
GROUND = dict(signature="snow", count="fire", model="navy", sight="ink", hub="blue")
FILL = dict(signature=0.80, count=0.85, model=0.68, sight=0.60, hub=0.72)


def rounded(points, radius, steps):
    pts = np.array(points, float)
    if np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - pts[:, 1] * np.roll(pts[:, 0], -1)) < 0:
        pts = pts[::-1]
    if not steps:
        return pts
    out = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1] - p, pts[(i + 1) % len(pts)] - p
        d, e = np.linalg.norm(a), np.linalg.norm(b)
        t = min(radius, 0.42 * d, 0.42 * e)
        for f in np.linspace(0, 1, steps + 1):
            out.append(p + t * ((1 - f) ** 2 * a / d + f * f * b / e))
    return np.array(out)


class Modeler:
    def __init__(self, world, tiles=TILES):
        self.world = world
        self.tiles = tiles
        self.scale = np.array([4.303 / 5.3, 0.82, 0.766] if world else [4.952 / 5.3, 0.91, 0.88])
        self.meshes = []
        self.roles = {}
        self.part("lower")

    def part(self, name, role="body"):
        self.mesh = xm.Mesh(name)
        self.meshes.append(self.mesh)
        self.roles[name] = role

    def surface(self, xyz, faces, material, smooth=None, decal=None):
        xyz = np.asarray(xyz, float)
        start = len(self.mesh.verts)
        self.mesh.verts.extend(xm.Vertex(tuple(p)) for p in xyz)
        faces = np.array(faces)
        tris = xyz[faces]
        cross = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        norm = cross / np.linalg.norm(cross, axis=1)[:, None]
        bounds = np.maximum(np.ptp(xyz, axis=0), 0.0001)
        local = (xyz - xyz.min(axis=0)) / bounds
        directions = np.argmax(abs(norm), axis=1)
        for j, (ids, n, axis) in enumerate(zip(faces, norm, directions)):
            paint = material
            decal_axis = 0 if decal == "sight" else 1
            if decal and axis == decal_axis and abs(n[axis]) > 0.9999:
                paint = decal
            x, y, w, h = self.tiles[paint]
            du, dv = w - 16, h - 16
            if paint == decal:
                extent = bounds * self.scale
                aspect = extent[int(axis == 0)] / extent[2]
                du, dv = min(du, dv * aspect), min(dv, du / aspect)
            face = xm.Face(len(self.meshes) - 1, 0)
            corners = []
            for k, v in enumerate(ids):
                u, t = local[v, int(axis == 0)], local[v, 1 if axis == 2 else 2]
                if (axis == 1 and n[1] > 0) or (axis == 0 and n[0] < 0):
                    u = 1 - u
                uv = ((x + w / 2 + (u - 0.5) * du) / 1024, (y + h / 2 + (0.5 - t) * dv) / 1024)
                normal = smooth[j][k] if smooth is not None and smooth[j] is not None else n
                corners.append(xm.FaceVertex(int(v) + start, tuple(normal), (1.0,) * 4, uv))
            face.indices = corners[::-1]
            self.mesh.faces.append(face)

    def panel(self, pts, half, color, bevel=0.065, radius=0.18, y=0, decal=None):
        steps = 0 if self.world or not radius else (5 if radius > 0.22 else 3 if radius > 0.07 else 2)
        p = rounded(pts, radius, steps)
        edges = np.roll(p, -1, axis=0) - p
        length = np.linalg.norm(edges, axis=1)
        normal = (edges / length[:, None])[:, ::-1] * [-1, 1]
        prev = np.roll(normal, 1, axis=0)
        inset = (normal + prev) / (1 + np.sum(normal * prev, axis=1)[:, None])
        shrink = np.sum((inset - np.roll(inset, -1, axis=0)) * edges, axis=1) / length
        b = min(bevel, half * 0.75, 0.75 * np.min(length / np.maximum(shrink, 1e-6)))
        rings = [(-half, b), (b - half, 0), (half - b, 0), (half, b)] if b else [(-half, 0), (half, 0)]
        xyz = [(x, y + dy, z) for dy, r in rings for x, z in p + inset * r]
        count = len(p)
        faces = []
        for i in range(len(rings) - 1):
            for j in range(count):
                a, c = i * count + j, i * count + (j + 1) % count
                faces.extend([(a, a + count, c + count), (a, c + count, c)])
        for end in (0, 1):
            base = end * (len(rings) - 1) * count
            xyz.append(tuple(np.mean(xyz[base : base + count], axis=0)))
            for j in range(count):
                tri = (len(xyz) - 1, base + j, base + (j + 1) % count)
                faces.append(tri[::-1] if end else tri)
        smooth = None
        if b and steps:
            rim = -inset / np.linalg.norm(inset, axis=1)[:, None]
            sides = np.column_stack([rim[:, 0], np.zeros(count), rim[:, 1]])
            caps = np.tile([0., 1., 0.], (count, 1))
            profile = np.vstack([-caps, sides, sides, caps, [0., -1., 0.], [0., 1., 0.]])
            smooth = profile[np.array(faces)]
        self.surface(xyz, faces, color, smooth=smooth, decal=decal)

    def box(self, x, z, width, height, half, color, **kw):
        a, b = width / 2, height / 2
        self.panel([(x - a, z - b), (x + a, z - b), (x + a, z + b), (x - a, z + b)], half, color, **kw)

    def lathe(self, x, y, z, rings, color, axis="x", count=24, hollow=False, decal=None):
        count = max(6, count // 2) if self.world else count
        center = np.array([x, y, z])
        along, a, b = np.roll(np.eye(3), -"xyz".index(axis), axis=0)
        circle = [a * cos(i * 2 * pi / count) + b * sin(i * 2 * pi / count) for i in range(count)]
        xyz = [center + along * d + r * p for d, r in rings for p in circle]
        faces, smooth = [], []
        for k in range(len(rings) - 1 + int(hollow)):
            h = (k + 1) % len(rings)
            dx, dr = np.subtract(rings[h], rings[k])
            normals = [(dx * p - dr * along) / np.hypot(dx, dr) for p in circle]
            for i in range(count):
                j = (i + 1) % count
                l, m = k * count, h * count
                faces.extend([(l + i, l + j, m + j), (l + i, m + j, m + i)])
                u, v = normals[i], normals[j]
                smooth.extend([(u, v, v), (u, v, u)])
        if not hollow:
            for side in (0, 1):
                base = side * (len(rings) - 1) * count
                xyz.append(center + along * rings[-side][0])
                for i in range(count):
                    tri = (len(xyz) - 1, base + i, base + (i + 1) % count)
                    faces.append(tri if side else tri[::-1])
                    smooth.append(None)
        self.surface(xyz, faces, color, smooth, decal)

    def sweep(self, sections, color, loop=False, blend=0.68):
        sections = np.array(sections)
        m, n, _ = sections.shape
        strips = m if loop else m - 1
        rings = sections.reshape(-1, 3)
        i = np.arange(n * strips)
        j = i // n * n + (i + 1) % n
        a, b = (i + n) % len(rings), (j + n) % len(rings)
        triangles = np.stack([i, j, b, i, b, a], axis=1).reshape(-1, 3)
        pts = rings[triangles]
        norms = np.cross(pts[:, 1] - pts[:, 0], pts[:, 2] - pts[:, 0])
        norms /= np.linalg.norm(norms, axis=1)[:, None]
        quads = norms.reshape(-1, 2, 3).mean(axis=1)
        quads /= np.linalg.norm(quads, axis=1)[:, None]
        quads = quads.reshape(strips, n, 3)
        smooth = []
        for x, y in ((0, 0), (0, 1), (1, 1), (1, 0)):
            total = np.zeros_like(quads)
            for dx in [x - 1, x]:
                for dy in [y - 1, y]:
                    other = np.roll(quads, (-dx, -dy), axis=(0, 1))
                    use = np.sum(quads * other, axis=2) > blend
                    if not loop and dx:
                        use[-1 if dx > 0 else 0] = False
                    total += use[:, :, None] * other
            smooth.append(total / np.linalg.norm(total, axis=2)[:, :, None])
        smooth = list(np.stack(smooth, axis=2)[:, :, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3))
        vertices = list(rings)
        faces = list(triangles)
        if not loop:
            for side in (0, 1):
                base = side * (m - 1) * n
                vertices.append(sections[-side].mean(axis=0))
                for k in range(n):
                    tri = (len(vertices) - 1, base + k, base + (k + 1) % n)
                    faces.append(tri if side else tri[::-1])
                    smooth.append(None)
        self.surface(vertices, faces, color, smooth)

    def mold(self, stations, color, axis="x", power=0.53, split=False, segments=24):
        # A station is the axial position, transverse center and the two half spans.
        basis = np.roll(np.eye(3), -"xyz".index(axis), axis=0)
        n = segments if not self.world else max(8, segments // 2)
        t = np.arange(n) * 2 * pi / n
        circle = np.stack([np.cos(t), np.sin(t)], axis=1)
        circle[np.abs(circle) < 1e-7] = 0
        shape = np.sign(circle) * abs(circle) ** power
        for side in (-1, 1) if split else (0,):
            curve = shape
            if split:
                d = 0 if axis == "x" else 1
                curve = shape[side * shape[:, d] >= 0].copy()
                curve[:, d] = side * (0.018 + 0.982 * abs(curve[:, d]))
            sections = []
            for p, u, v, a, b in stations:
                cross = curve * [a, b] + [u, v]
                sections.append(np.column_stack([np.full(len(curve), p), cross]) @ basis)
            self.sweep(sections, color)

    def frame(self, outer, inner, depth, half, color, lip=0.04, fillet=0.1):
        # Through opening with a rolled perimeter on both faces.
        steps = 1 if self.world else 3
        outer = rounded(outer, fillet, steps)
        inner = rounded(inner, fillet, steps)
        sections = []
        for t, y in [
            (lip, -half),
            (0, -half + lip),
            (0, half - lip),
            (lip, half),
            (1 - lip, half),
            (1, half - lip),
            (1, -half + lip),
            (1 - lip, -half),
        ]:
            path = outer * (1 - t) + inner * t
            sections.append([(x, depth + y, z) for x, z in path[::-1]])
        self.sweep(sections, color, True)

    def screw(self, x, z, d, r, housing):
        # Raised counterbore with a recessed cross formed in the head.
        if self.world:
            self.lathe(
                x,
                0,
                z,
                [(-d - 0.018, 0.79 * r), (-d + 0.02, r), (d - 0.02, r), (d + 0.018, 0.79 * r)],
                "ink",
                "y",
                20,
            )
            self.lathe(x, 0, z, [(-d - 0.024, 0.45 * r), (d + 0.024, 0.45 * r)], "steel", "y", 16)
            return
        corner = np.array([[1, 0.20], [0.44, 0.20], [0.27, 0.27], [0.20, 0.44], [0.20, 1]])
        star = np.concatenate(
            [corner, corner[:, ::-1] * [-1, 1], -corner, corner[:, ::-1] * [1, -1]]
        ).copy()
        theta = x * 1.7 + z
        star = star @ [[cos(theta), sin(theta)], [-sin(theta), cos(theta)]]
        disc = star / np.linalg.norm(star, axis=1)[:, None]
        for s in (-1, 1):
            rim = [(-0.37, 1.1), (0.16, 1.1), (0.29, 1.02), (0.32, 0.85), (0.21, 0.77), (-0.37, 0.77)]
            self.lathe(x, s * d, z, [(s * r * l, r * w) for l, w in rim[::s]], housing, "y", 20, True)
            sections = []
            for depth, radius, profile in [
                (-0.19, 0.745, disc),
                (0.08, 0.745, disc),
                (0.166, 0.62, disc),
                (0.17, 0.49, star),
                (0.017, 0.41, star),
            ]:
                sections.append(
                    [
                        (x + u * r * radius, s * (d + depth * r), z + v * r * radius)
                        for u, v in profile[::-s]
                    ]
                )
            self.sweep(sections, "chrome", blend=0.95)
            self.lathe(x, s * d, z, [(-0.015 * r, 0.28 * r), (0.025 * r, 0.28 * r)], "ink", "y", 12)
