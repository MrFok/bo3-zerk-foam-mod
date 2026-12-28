"""Build the plush teddy bear that stands in for the normal zombie body.

uv run --no-project --python 3.11 --with numpy --with scipy --with numba --with pillow python -B plush/teddy.py
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / ".build")]
from PyCoD import xmodel as xm
from paint import textures
from preview import pose, render, walk
from shape import Bear
from unwrap import label, unwrap

NAME = "fd_teddy"
MODEL = HERE / f"{NAME}.XMODEL_BIN"
LIMIT = 20000
BODY = "common/Call of Duty Black Ops III{}/model_export/t7_characters/zombies/zombies/c_zom_der_zombie_body1_LOD0.XMODEL_BIN"
LIBRARIES = ["C:/Program Files (x86)/Steam/steamapps"] + [f"{drive}:/SteamLibrary/steamapps" for drive in "CDEFG"]
PLACES = [Path(library, BODY.format(suffix)) for library in LIBRARIES for suffix in (" 455130", "")]
# Use --donor when the Mod Tools live somewhere else.
DONOR = next((p for p in PLACES if p.is_file()), PLACES[0])


def read(path):
    return xm.Model.FromFile_Bin(str(path), split_meshes=False)


def zoom(name):
    """Extra texture detail where players look."""
    if name.startswith("eye"):
        return 1.5
    return {"head-front": 1.45, "torso-front": 1.1, "head-back": 0.9}.get(name, 1.0)


def occlusion(bear, xyz, normals):
    """How boxed in each point is, 0 open to 1 closed."""
    dark = np.zeros(len(xyz))
    for reach, share in ((0.7, 0.2), (1.6, 0.3), (3.2, 0.3), (5.5, 0.2)):
        dark += share * np.clip(1 - bear.field(xyz + normals * reach) / reach, 0, 1)
    return dark


def exact(matrix):
    """PyCoD truncates when it packs a matrix. A nudge keeps the donor's stored numbers."""
    m = np.array(matrix)
    return [tuple(row) for row in np.clip(m + np.sign(m) * 0.25 / 32767, -1, 1).tolist()]


def generate(donor):
    source = read(donor)
    floor = min(v.offset[2] for m in source.meshes for v in m.verts)
    bear = Bear(source.bones, floor)
    xyz, faces, normals = bear.mesh()
    weights = bear.weights(xyz)
    labels = label(bear, xyz, faces, normals)
    shade = occlusion(bear, xyz, normals)
    side = np.zeros(len(faces), int)
    head = bear.index["J_Head"]
    for s in (1, -1):
        eye, tri, normal = bear.eye(s)
        faces = np.r_[faces, tri + len(xyz)]
        # The back of a button is a separate small disc, hidden in the fur.
        out = normal[tri].mean(1) @ bear.eye_frame(s)[1][2]
        tag = "L" if s > 0 else "R"
        labels = np.r_[labels, np.where(tri.max(1) == len(eye) - 1, f"eyeback-{tag}", f"eye-{tag}")]
        assert out.max() > 0.9
        side = np.r_[side, np.full(len(tri), s)]
        xyz, normals = np.r_[xyz, eye], np.r_[normals, normal]
        rigid = np.zeros((len(eye), len(bear.bones)))
        rigid[:, head] = 1
        weights, shade = np.r_[weights, rigid], np.r_[shade, np.zeros(len(eye))]
    if len(faces) > LIMIT:
        raise ValueError(f"{len(faces)} triangles is over the limit of {LIMIT}")
    uv, density = unwrap(xyz, faces, labels, zoom)
    return bear, xyz, faces, normals, weights, uv, shade, side, density


def write(path, bones, xyz, faces, normals, weights, uv):
    model = xm.Model(NAME)
    for bone in bones:
        copy = xm.Bone(bone.name, bone.parent, bone.cosmetic)
        copy.offset, copy.scale, copy.matrix = bone.offset, bone.scale, exact(bone.matrix)
        model.bones.append(copy)
    mesh = xm.Mesh(NAME)
    for p, w in zip(xyz.tolist(), weights):
        used = np.flatnonzero(w)
        mesh.verts.append(xm.Vertex(tuple(p), [(int(b), float(w[b])) for b in used[np.argsort(-w[used])]]))
    for tri, corner in zip(faces.tolist(), uv.tolist()):
        face = xm.Face(0, 0)
        points = [xm.FaceVertex(v, tuple(normals[v].tolist()), (1.0,) * 4, tuple(t)) for v, t in zip(tri, corner)]
        face.indices = points[::-1]  # the format winds clockwise
        mesh.faces.append(face)
    model.meshes = [mesh]
    model.materials = [xm.Material(NAME, "Phong", {"color": f"{NAME}_c.tga"})]
    model.WriteFile_Bin(str(path), version=7)


def arrays(model):
    """Mesh data of a written model, wound outward again."""
    mesh = model.meshes[0]
    xyz = np.array([v.offset for v in mesh.verts])
    weights = np.zeros((len(xyz), len(model.bones)))
    for i, v in enumerate(mesh.verts):
        for bone, w in v.weights:
            weights[i, bone] += w
    faces = np.array([[c.vertex for c in f.indices[::-1]] for f in mesh.faces])
    corner = np.array([[c.normal for c in f.indices[::-1]] for f in mesh.faces])
    uv = np.array([[c.uv for c in f.indices[::-1]] for f in mesh.faces])
    normals = np.zeros_like(xyz)
    normals[faces] = corner
    return xyz, faces, normals, weights, uv, corner


def same_skeleton(model, donor):
    if len(model.bones) != len(donor.bones):
        raise ValueError(f"{len(model.bones)} bones, donor has {len(donor.bones)}")
    for a, b in zip(model.bones, donor.bones):
        if (a.name, a.parent, a.offset, a.scale) != (b.name, b.parent, b.offset, b.scale) or a.matrix != b.matrix:
            raise ValueError(f"Bone {a.name} differs from donor bone {b.name}")


def check(model):
    """Everything about the mesh that must hold without the donor. Returns its counts."""
    assert model.version == 7 and len(model.meshes) == 1
    assert [m.name for m in model.materials] == [NAME]
    xyz, faces, normals, weights, uv, corner = arrays(model)
    for values in (xyz, weights, uv, corner):
        assert np.isfinite(values).all()
    assert len(faces) <= LIMIT
    assert np.array_equal(np.unique(faces), np.arange(len(xyz)))
    assert weights.min() >= 0 and np.allclose(weights.sum(1), 1, atol=1e-5)
    assert uv.min() >= 0 and uv.max() <= 1
    assert np.allclose(np.linalg.norm(corner, axis=2), 1, atol=2e-4)
    cross = np.cross(xyz[faces[:, 1]] - xyz[faces[:, 0]], xyz[faces[:, 2]] - xyz[faces[:, 0]])
    area = np.linalg.norm(cross, axis=1) / 2
    assert area.min() > 1e-3
    assert np.min(np.sum(cross[:, None] * corner, axis=2) / area[:, None]) > 0
    a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    assert np.min(a[:, 1] * b[:, 0] - a[:, 0] * b[:, 1]) > 1e-9
    edges = Counter((i, j) for t in faces.tolist() for i, j in zip(t, t[1:] + t[:1]))
    assert all(n == 1 and edges[j, i] == 1 for (i, j), n in edges.items())
    return dict(vertices=len(xyz), triangles=len(faces), influences=int((weights > 0).sum(1).max()))


def previews(bear, only=None):
    """Pictures come from the files on disk, not from the generator's memory."""
    model = read(MODEL)
    xyz, faces, normals, weights, uv, _ = arrays(model)
    maps = {}
    for s in "cngs":
        with Image.open(HERE / f"{NAME}_{s}.tga") as image:
            maps[s] = np.asarray(image, dtype=np.float32)
    moved, bent = pose(model.bones, xyz, normals, weights, walk(bear))
    views = dict(
        front=(xyz, normals, [0, -1, 0.06], (900, 1300), None),
        side=(xyz, normals, [1, -0.02, 0.06], (900, 1300), None),
        back=(xyz, normals, [0, 1, 0.06], (900, 1300), None),
        face=(xyz, normals, [0.28, -1, 0.08], (1100, 1000), ([0, -2, 70.3], 25)),
        walk=(moved, bent, [0.75, -1, 0.14], (1000, 1300), None),
    )

    for name, (points, normal, direction, size, window) in views.items():
        if not only or name in only:
            render(points[faces], normal[faces], uv, maps, direction, size, window).save(HERE / f"teddy-{name}.png")


def build():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--donor", type=Path, default=DONOR, help="stock body whose skeleton is reused")
    args = parser.parse_args()
    bear, xyz, faces, normals, weights, uv, shade, side, density = generate(args.donor)
    temp = MODEL.with_suffix(".tmp")
    write(temp, bear.bones, xyz, faces, normals, weights, uv)
    model = read(temp)
    same_skeleton(model, read(args.donor))
    print(check(model), f"{density:.1f} texels per inch")
    textures(HERE, bear, uv, xyz, faces, normals, shade, side)
    temp.replace(MODEL)
    previews(bear)


if __name__ == "__main__":
    build()
