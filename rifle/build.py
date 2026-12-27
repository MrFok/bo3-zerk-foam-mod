import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / ".build")]
from PyCoD import xmodel as xm
from finish import textures
from relay import blaster


BIND = {
    "tag_weapon": (0, 0, 0),
    "tag_clip": (5.3, 0, -0.476 / 0.88),
    "tag_bolt": (2.1, -1.54, 3.23),
    "tag_flash": (22, 0, 2.05),
    "tag_brass": (3, -1.32, 2.82),
    "tag_ads": (-1.77, 0, 4.8),
}
NAMES = {
    "body": ("tag_weapon", "j_gun", "tag_weapon_right"),
    "mag": ("tag_clip", "tag_mag", "tag_magazine", "j_clip", "j_mag", "j_magazine"),
    "bolt": ("tag_bolt_animate", "tag_bolt", "tag_slide", "j_bolt", "j_slide", "tag_charging_handle"),
    "flash": ("tag_flash", "tag_flash_1", "tag_muzzle"),
}


def pitch_matrix(degrees):
    a = np.deg2rad(degrees)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def new_bone(name, parent, offset, matrix=np.eye(3)):
    b = xm.Bone(name, parent)
    b.offset = tuple(offset)
    b.matrix = [tuple(row) for row in matrix]
    return b


def read_rig(path, world):
    if not path:
        pitch = -12.581
        scale = np.array([4.303 / 5.3, 0.82, 0.766] if world else [4.952 / 5.3, 0.91, 0.88])
        # AP9 idle camera height minus the torso lift in ads_base_up.
        sight_height = 5.49 if world else 7.049 - 0.74657
        origin = np.array([0, 0, sight_height - scale[2] * BIND["tag_ads"][2]])
        seat = origin + scale * BIND["tag_clip"]
        bones = [
            new_bone("tag_weapon", -1, (0, 0, 0)),
            new_bone("tag_clip", 0, (seat[0], 0, -0.476), pitch_matrix(pitch).T),
            new_bone("tag_bolt_animate", 0, (4.558, 0.304, 3.791) if world else (5.068, 0.338, 4.357)),
            new_bone("tag_flash", 0, origin + scale * BIND["tag_flash"]),
            new_bone("tag_brass", 0, origin + scale * BIND["tag_brass"]),
        ]
        return bones, {"width_scale": scale[1], "mag_pitch": pitch, "seat": seat}
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return [new_bone(**row) for row in data["bones"]], data
    if suffix == ".xmodel_bin":
        return xm.Model.FromFile_Bin(str(path), split_meshes=False).bones, {}
    if suffix == ".xmodel_export":
        return xm.Model.FromFile_Raw(str(path), split_meshes=False).bones, {}
    raise ValueError("Expected a weapon-only XMODEL_BIN, XMODEL_EXPORT or JSON skeleton")


def rig(bones, options):
    index = {b.name.lower(): i for i, b in enumerate(bones)}
    if len(index) != len(bones) or not 3 <= len(bones) < 256:
        raise ValueError("Check bone count and duplicate names")
    for i, b in enumerate(bones):
        if (i == 0 and b.parent != -1) or (i > 0 and not 0 <= b.parent < i):
            raise ValueError("Expected one parent-first weapon hierarchy")
        if not np.isfinite(b.offset).all() or not np.allclose(b.scale, 1):
            raise ValueError("Expected finite bind offsets and unit scale")
        basis = np.array(b.matrix)
        if not np.allclose(basis.T @ basis, np.eye(3), atol=0.001) or np.linalg.det(basis) < 0:
            raise ValueError(f"Invalid bind basis on {b.name}")
    roles = {}
    for role, choices in NAMES.items():
        if role in options.get("roles", {}):
            choices = [options["roles"][role].lower()]
        match = next((index[n] for n in choices if n in index), None)
        if match is None:
            if role == "bolt" and role not in options.get("roles", {}):
                match = roles["body"]
            else:
                raise ValueError(f"Missing {role} pivot, supply a JSON role override")
        roles[role] = match
    if len(set(roles[k] for k in ("body", "mag", "flash"))) != 3:
        raise ValueError("Body, magazine and flash require distinct bones")
    for key in ("body", "bolt", "flash"):
        i = roles[key]
        while i >= 0:
            if i == roles["mag"]:
                raise ValueError("Magazine motion would also move weapon parts")
            i = bones[i].parent
    if roles["bolt"] == roles["flash"]:
        raise ValueError("Cannot use flash as a slider bone")
    return roles


def fit(bones, options, roles):
    def offset(key):
        return np.array(bones[roles[key]].offset, float)

    # Bone pivots need not coincide with the magazine seat.
    seat = np.array(options.get("seat", offset("mag")), float)
    muzzle = offset("flash")
    up = np.array(options.get("up", [0, 0, 1]), float)
    up /= np.linalg.norm(up)
    delta = muzzle - seat
    forward = delta - up * np.dot(delta, up)
    span = np.linalg.norm(forward)
    if not np.isfinite(span) or span < 1e-4:
        raise ValueError("Magazine and flash have no horizontal separation")
    forward /= span
    axes = np.column_stack([forward, np.cross(up, forward), up])
    sx = span / (BIND["tag_flash"][0] - BIND["tag_clip"][0])
    sz = np.dot(up, delta) / (BIND["tag_flash"][2] - BIND["tag_clip"][2])
    if not 0.35 * sx < sz < 2.2 * sx:
        raise ValueError("Implausible seat height. Set seat and up in skeleton JSON")
    scale = [sx, options.get("width_scale", sz * 0.91 / 0.88), sz]
    if not np.isfinite(scale).all() or min(scale) <= 0:
        raise ValueError("Nonpositive model scale")
    transform = axes @ np.diag(scale)
    origin = muzzle - transform @ BIND["tag_flash"]
    return transform, origin


def generate(world, donor=None):
    bones, options = read_rig(donor, world)
    roles = rig(bones, options)
    transform, origin = fit(bones, options, roles)
    geo = blaster(world)
    model = xm.Model()
    model.bones = bones
    model.meshes = geo.meshes
    model.materials = [xm.Material("fd_relay18", "Phong", {"color": "fd_relay18_c.tga"})]
    seat = transform @ BIND["tag_clip"] + origin
    axes = transform / np.linalg.norm(transform, axis=0)
    pitch = options.get("mag_pitch", -12.581 if world else 0)
    rotation = axes @ pitch_matrix(pitch) @ axes.T
    for mesh in model.meshes:
        bone = roles[geo.roles[mesh.name]]
        matrix, base = transform, origin
        if bone == roles["mag"]:
            matrix = rotation @ transform
            base = seat + rotation @ (origin - seat)
        normal_matrix = np.linalg.inv(matrix).T
        for v in mesh.verts:
            v.weights = [(bone, 1.0)]
            v.offset = tuple(matrix @ v.offset + base)
        for face in mesh.faces:
            for corner in face.indices:
                n = normal_matrix @ corner.normal
                corner.normal = tuple(n / np.linalg.norm(n))
    info = dict(
        base="smg_standard_mp",
        donor=bool(donor),
        bones={k: bones[v].name for k, v in roles.items()},
        weights={m.name: bones[m.verts[0].weights[0][0]].name for m in model.meshes},
        geometry={
            key: (transform @ pt + origin).tolist()
            for key, pt in dict(
                grip=BIND["tag_weapon"],
                trigger=(1.5, 0, -0.8),
                seat=BIND["tag_clip"],
                flash=BIND["tag_flash"],
                rear_aim=BIND["tag_ads"],
                front_aim=(15.09, 0, 4.8),
                slider=BIND["tag_bolt"],
            ).items()
        },
        transform=transform.tolist(),
        origin=origin.tolist(),
        mag_pitch=pitch,
    )
    return model, info


def verify(path, info):
    model = xm.Model.FromFile_Bin(str(path))
    roles = rig(model.bones, {"roles": info["bones"]})
    assert model.version == 6
    assert len(model.materials) == 1 and model.materials[0].name == "fd_relay18"
    assert model.materials[0].images["color"] == "fd_relay18_c.tga"
    assert {m.name for m in model.meshes} == set(info["weights"])
    assert np.allclose(model.bones[roles["flash"]].offset, info["geometry"]["flash"], atol=1e-5)
    mag = roles["mag"]
    transform = np.array(info["transform"])
    for mesh in model.meshes:
        for v in mesh.verts:
            assert len(v.weights) == 1 and v.weights[0][1] == 1
            assert model.bones[v.weights[0][0]].name == info["weights"][mesh.name]
            assert (v.weights[0][0] == mag) == (mesh.name == "magazine")
        xyz = np.array([v.offset for v in mesh.verts])
        idx = np.array([[v.vertex for v in f.indices] for f in mesh.faces])
        assert np.isfinite(xyz).all() and len(np.unique(idx)) == len(xyz)
        uv = np.array([[v.uv for v in f.indices] for f in mesh.faces])
        assert uv.min() >= 0 and uv.max() <= 1
        assert np.min(abs(np.linalg.det(uv[:, 1:] - uv[:, :1]))) > 1e-10
        normals = np.array([[v.normal for v in f.indices] for f in mesh.faces])
        assert np.allclose(np.linalg.norm(normals, axis=2), 1, atol=0.0001)
        a, b, c = xyz[idx].transpose(1, 0, 2)
        area = np.cross(c - a, b - a)
        assert np.min(np.sum(area[:, None, :] * normals, axis=2)) > 1e-9
        edges = Counter((i, j) for tri in idx for i, j in zip(tri, np.roll(tri, -1)))
        assert all(n == 1 and edges[j, i] == 1 for (i, j), n in edges.items())
        local = (xyz - info["origin"]) @ np.linalg.inv(transform).T
        if mesh.name == "shell":
            assert abs(local[:, 0].max() - 22) < 0.001
            floor = local[:, 2].min()
        if mesh.name == "magazine":
            scale = np.linalg.norm(transform, axis=0)
            unpitched = (
                (local - BIND["tag_clip"]) * scale @ pitch_matrix(info["mag_pitch"])
            ) / scale + BIND["tag_clip"]
            assert unpitched[:, 0].min() > 3 and unpitched[:, 0].max() < 7.3
            assert local[:, 2].max() - 6 < floor
    return {m.name: dict(vertices=len(m.verts), triangles=len(m.faces)) for m in model.meshes}


def build():
    parser = argparse.ArgumentParser()
    parser.add_argument("--view", type=Path)
    parser.add_argument("--world", type=Path)
    args = parser.parse_args()
    result = {}
    for donor in (args.view, args.world):
        if donor and donor.resolve() in [HERE / f"fd_relay18_{v}.XMODEL_BIN" for v in ("view", "world")]:
            raise ValueError("Keep donor files separate from generated assets")
    for variant, donor in [("view", args.view), ("world", args.world)]:
        model, info = generate(variant == "world", donor)
        path = HERE / f"fd_relay18_{variant}.XMODEL_BIN"
        temp = path.with_suffix(".tmp")
        model.WriteFile_Bin(str(temp), version=6)
        info["meshes"] = verify(temp, info)
        print(variant, info["meshes"])
        result[variant] = info
    textures(HERE)
    for variant in result:
        path = HERE / f"fd_relay18_{variant}.XMODEL_BIN"
        path.with_suffix(".tmp").replace(path)

    def clean(value):
        if isinstance(value, dict):
            return {key: clean(v) for key, v in value.items()}
        if isinstance(value, list):
            return [clean(v) for v in value]
        return round(value, 8) + 0.0 if isinstance(value, float) else value

    (HERE / "rig.json").write_text(json.dumps(clean(result), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
