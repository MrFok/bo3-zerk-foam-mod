"""Cut the finished bear into the parts the game swaps in when a zombie loses a limb.

Every cut is closed with a plug of white fluff. Run teddy.py first, then:
uv run --no-project --python 3.11 --with numpy --with scipy --with numba --with pillow python -B plush/limbs.py
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from teddy import HERE as PLUSH, MODEL, NAME, arrays, exact, read, xm
from build import PARTS

FLUFF = "fd_fluff"
EPS = 0.12  # points nearer to a cut than this move to its far side, which avoids sliver triangles
# Loose limbs hang on one bone, where the game throws them from.
ROOT = dict(head="J_Head", larm="J_Elbow_LE", rarm="J_Elbow_RI", lleg="J_Knee_LE", rleg="J_Knee_RI")


class Pieces:
    """The bear with extra points along every cut and a label on every triangle."""

    def __init__(self, model):
        self.bones = model.bones
        self.xyz, self.faces, self.normals, self.weights, self.uv, _ = arrays(model)
        self.label = np.full(len(self.faces), "core", dtype=object)
        self.axis, self.loop = {}, {}
        at = {b.name: np.array(b.offset, float) for b in self.bones}
        for side, tag in (("l", "LE"), ("r", "RI")):
            a, b = at[f"J_Shoulder_{tag}"], at[f"J_Elbow_{tag}"]
            self.cut(f"{side}arm", a + 0.5 * (b - a), b - a, self.below(f"J_Shoulder_{tag}"))
            a, b = at[f"J_Hip_{tag}"], at[f"J_Knee_{tag}"]
            self.cut(f"{side}leg", a + 0.55 * (b - a), b - a, self.below(f"J_Hip_{tag}"))
        self.cut("head", at["J_Neck"] + [0, 0, 1.6], [0, 0, 1], None)

    def below(self, name):
        """Points that mostly follow this bone or anything hanging from it."""
        inside = [False] * len(self.bones)
        for i, bone in enumerate(self.bones):
            inside[i] = bone.name == name or (bone.parent >= 0 and inside[bone.parent])
        return self.weights[:, inside].sum(1) > 0.5

    def cut(self, name, point, axis, region):
        axis = np.asarray(axis, float) / np.linalg.norm(axis)
        height = (self.xyz - point) @ axis
        if region is not None:
            height = np.where(region, height, -1e3)
        height[abs(height) < EPS] = EPS
        out_faces, out_uv, out_label, made = [], [], [], {}
        points, normals, weights = [self.xyz], [self.normals], [self.weights]

        def between(a, b):
            a, b = min(a, b), max(a, b)
            if (a, b) not in made:
                t = height[a] / (height[a] - height[b])
                made[a, b] = len(self.xyz) + len(made), t
                points.append((self.xyz[a] + t * (self.xyz[b] - self.xyz[a]))[None])
                n = self.normals[a] + t * (self.normals[b] - self.normals[a])
                normals.append((n / np.linalg.norm(n))[None])
                w = self.weights[a] + t * (self.weights[b] - self.weights[a])
                w[np.argsort(w)[:-4]] = 0  # the game allows four bones per point
                weights.append((w / w.sum())[None])
            return made[a, b]

        for tri, uv, label in zip(self.faces.tolist(), self.uv, self.label):
            up = [height[v] > 0 for v in tri]
            if all(up) or not any(up):
                out_faces.append(tri); out_uv.append(uv); out_label.append(name if up[0] and label == "core" else label)
                continue
            k = next(i for i in range(3) if up[i] != up[i - 1] and up[i] != up[i - 2])  # the corner on its own
            (a, b, c), (ta, tb, tc) = [tri[(k + i) % 3] for i in range(3)], [uv[(k + i) % 3] for i in range(3)]
            corner = []
            for v, tv in ((b, tb), (c, tc)):
                index, t = between(a, v)
                corner.append((index, ta + (t if a < v else 1 - t) * (tv - ta)))
            (p, tp), (q, tq) = corner
            for face, tex, high in (([a, p, q], [ta, tp, tq], up[k]), ([p, b, c], [tp, tb, tc], not up[k]), ([p, c, q], [tp, tc, tq], not up[k])):
                out_faces.append(face); out_uv.append(np.array(tex)); out_label.append(name if high else label)
        self.xyz, self.normals, self.weights = map(np.concatenate, (points, normals, weights))
        self.faces, self.uv, self.label = np.array(out_faces), np.array(out_uv), np.array(out_label, dtype=object)
        self.axis[name], self.loop[name] = axis, self.ring(name)

    def ring(self, name):
        """The points around a cut, in the order that faces along its axis."""
        follow = {}
        limb = self.faces[self.label == name]
        edges = {(a, b) for t in limb.tolist() for a, b in zip(t, t[1:] + t[:1])}
        for a, b in edges:
            if (b, a) not in edges:
                assert a not in follow, f"The {name} cut crosses itself"
                follow[a] = b
        start = min(follow)
        loop = [start]
        while follow[loop[-1]] != start:
            loop.append(follow[loop[-1]])
        assert len(loop) == len(follow), f"The {name} cut has more than one ring"
        return np.array(loop)

    def plug(self, name, outward, seed):
        """A lumpy dome of fluff over a cut: bulging along the limb (+1) or back out of it (-1)."""
        rng = np.random.default_rng(seed)
        loop, axis = self.loop[name], self.axis[name] * outward
        # The limb's open edge runs clockwise seen from outside the body, so turn it round for the stump.
        loop = loop if outward < 0 else loop[::-1]
        rim, middle = self.xyz[loop], self.xyz[loop].mean(0)
        radius = np.linalg.norm(rim - middle, axis=1).mean()
        steps = [1.0, 0.93, 0.8, 0.62, 0.42, 0.21]
        xyz, weights = [], []
        mean = self.weights[loop].mean(0)
        mean[np.argsort(mean)[:-4]] = 0
        mean /= mean.sum()
        lumps = rng.normal(size=(14, 2)) * 0.5
        for i, s in enumerate(steps):
            ring = middle + s * (rim - middle)
            if i:
                flat = s * (rim - middle) / radius
                u = np.cross(axis, [0.3, 0.9, 0.31]); u /= np.linalg.norm(u)
                spot = np.c_[flat @ u, flat @ np.cross(axis, u)]
                bump = np.exp(-((spot[:, None] - lumps[None]) ** 2).sum(2) / 0.045).max(1)
                rise = radius * (0.42 * np.sqrt(max(1 - s * s, 0)) + 0.17 * bump * min(1, 3 * (1 - s)))
                ring = ring + rise[:, None] * axis
            xyz.append(ring)
            weights.append(np.where(i == 0, self.weights[loop], mean))
        xyz.append((middle + radius * 0.5 * axis)[None]); weights.append(mean[None])
        n, faces = len(loop), []
        for i in range(len(steps) - 1):
            for j in range(n):
                a, b, c, d = i * n + j, i * n + (j + 1) % n, (i + 1) * n + j, (i + 1) * n + (j + 1) % n
                faces += [[a, b, d], [a, d, c]]
        top = len(steps) * n
        faces += [[top - n + j, top - n + (j + 1) % n, top] for j in range(n)]
        xyz, faces = np.concatenate(xyz), np.array(faces)
        area = np.cross(xyz[faces[:, 1]] - xyz[faces[:, 0]], xyz[faces[:, 2]] - xyz[faces[:, 0]])
        if (area @ axis).sum() < 0:
            faces, area = faces[:, ::-1], -area
        normals = np.zeros_like(xyz)
        for k in range(3):
            np.add.at(normals, faces[:, k], area)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        u = np.cross(axis, [0.3, 0.9, 0.31]); u /= np.linalg.norm(u)
        flat = np.c_[(xyz - middle) @ u, (xyz - middle) @ np.cross(axis, u)]
        return xyz, faces, normals, np.concatenate(weights), (0.5 + flat / 22)[faces]


def part(pieces, keep, stumps=(), ends=()):
    """Mesh arrays for some labels, plus fluff on the body side (stumps) and the limb side (ends) of cuts."""
    chosen = np.isin(pieces.label.astype(str), keep)
    used, faces = np.unique(pieces.faces[chosen], return_inverse=True)
    faces = faces.reshape(-1, 3)
    out = [pieces.xyz[used], faces, pieces.normals[used], pieces.weights[used], pieces.uv[chosen], np.zeros(len(faces), int)]
    for names, way in ((stumps, 1), (ends, -1)):
        for name in names:
            xyz, tri, normals, weights, uv = pieces.plug(name, way, sum(map(ord, name)) + way)
            for k, new in enumerate((xyz, tri + len(out[0]), normals, weights, uv, np.ones(len(tri), int))):
                out[k] = np.concatenate([out[k], new])
    return out


def write(path, name, bones, root, xyz, faces, normals, weights, uv, material):
    model = xm.Model(name)
    kept = bones if root is None else [b for b in bones if b.name == root]
    for bone in kept:
        copy = xm.Bone(bone.name, bone.parent if root is None else -1, bone.cosmetic)
        copy.offset, copy.scale, copy.matrix = bone.offset, bone.scale, exact(bone.matrix)
        model.bones.append(copy)
    mesh = xm.Mesh(name)
    for p, w in zip(xyz.tolist(), weights):
        used = np.flatnonzero(w)
        rig = [(int(b), float(w[b])) for b in used[np.argsort(-w[used])]] if root is None else [(0, 1.0)]
        mesh.verts.append(xm.Vertex(tuple(p), rig))
    kinds = sorted(set(material.tolist()))
    for tri, corner, kind in zip(faces.tolist(), uv.tolist(), material.tolist()):
        face = xm.Face(0, kinds.index(kind))
        points = [xm.FaceVertex(v, tuple(normals[v].tolist()), (1.0,) * 4, tuple(t)) for v, t in zip(tri, corner)]
        face.indices = points[::-1]
        mesh.faces.append(face)
    model.meshes = [mesh]
    names = [(NAME, FLUFF)[k] for k in kinds]
    model.materials = [xm.Material(n, "Phong", {"color": f"{n}_c.tga"}) for n in names]
    temp = path.with_suffix(".tmp")
    model.WriteFile_Bin(str(temp), version=7)
    temp.replace(path)


def fluff(size=512):
    """Cotton: soft clumps with fine curled fibres, dull and nearly white."""
    rng = np.random.default_rng(3)
    wrap = lambda sigma: gaussian_filter(rng.normal(size=(size, size)), sigma, mode="wrap")
    unit = lambda a: (a - a.min()) / (a.max() - a.min())
    ridge = 1 - unit(abs(wrap(4))) ** 0.5
    height = unit(0.55 * unit(wrap(22)) + 0.3 * ridge + 0.15 * unit(wrap(1.3)))
    shade = 0.84 + 0.16 * height
    colour = shade[..., None] * np.array([250, 246, 236])
    dy, dx = np.gradient(gaussian_filter(height, 1.6, mode="wrap") * 15)
    normal = np.dstack([-dx, dy, np.ones_like(dx)])
    normal = normal / np.linalg.norm(normal, axis=2, keepdims=True) * 127.5 + 127.5
    flat = lambda v: np.full((size, size, 3), v, float)
    for suffix, image in dict(c=colour, n=normal, g=flat(14), s=flat(18)).items():
        Image.fromarray(image.round().clip(0, 255).astype("uint8")).save(PLUSH / f"{FLUFF}_{suffix}.tga")


def shapes(pieces):
    limbs = ["head", "larm", "rarm", "lleg", "rleg"]
    arms, legs = ["larm", "rarm"], ["lleg", "rleg"]
    out = {
        "body": part(pieces, ["core", *arms, *legs], ["head"]),
        "head": part(pieces, ["head"]),
        "torso": part(pieces, ["core", *arms], ["head", *legs]),
        "torso_rarmoff": part(pieces, ["core", "larm"], ["head", "rarm", *legs]),
        "torso_larmoff": part(pieces, ["core", "rarm"], ["head", "larm", *legs]),
        "legs": part(pieces, legs),
        "legs_rlegoff": part(pieces, ["lleg"]),
        "legs_llegoff": part(pieces, ["rleg"]),
    }
    out.update({"loose_" + name: part(pieces, [name], ends=[name]) for name in limbs})
    return out


def picture(pieces, made):
    """The damaged bear and the loose limbs, side by side."""
    from preview import render
    maps = {}
    for s in "cngs":  # both materials in one square sheet: bear top left, fluff top right
        with Image.open(PLUSH / f"{NAME}_{s}.tga") as bear, Image.open(PLUSH / f"{FLUFF}_{s}.tga") as white:
            top = np.concatenate([np.asarray(bear, np.float32), np.asarray(white.resize(bear.size), np.float32)], axis=1)
            maps[s] = np.concatenate([top, top])

    def draw(names, direction, size, window=None):
        points, normals, uvs = [], [], []
        for name in names:
            xyz, faces, normal, _, uv, material = made[name]
            points.append(xyz[faces]); normals.append(normal[faces])
            uvs.append(np.stack([(uv[..., 0] + material[:, None]) / 2, uv[..., 1] / 2], axis=-1))
        return render(np.concatenate(points), np.concatenate(normals), np.concatenate(uvs), maps, direction, size, window)

    views = [draw(["body", "head"], [0.4, -1, 0.1], (520, 760)),
             draw(["torso_rarmoff", "legs", "head"], [-0.7, -1, 0.1], (520, 760)),
             draw(["torso_larmoff", "legs_llegoff"], [0.7, -1, 0.35], (520, 760)),
             draw(["torso"], [0.3, -1, -0.45], (520, 760)),
             draw(["loose_larm"], [-1, -0.5, 0.5], (520, 760)),
             draw(["loose_head"], [0.4, -1, -0.5], (520, 760))]
    sheet = Image.new("RGB", (520 * 6, 760))
    for i, view in enumerate(views):
        sheet.paste(view.convert("RGB"), (520 * i, 0))
    sheet.save(PLUSH / "teddy-limbs.png")


def build():
    pieces = Pieces(read(MODEL))
    fluff()
    made = shapes(pieces)
    assert sorted(made) == sorted(PARTS)
    for name, data in made.items():
        full = f"{NAME}_{name}"
        root = ROOT[name[6:]] if name.startswith("loose_") else None
        write(PLUSH / f"{full}.XMODEL_BIN", full, pieces.bones, root, *data)
        print(f"{full}: {len(data[1])} triangles")
    picture(pieces, made)


if __name__ == "__main__":
    build()
