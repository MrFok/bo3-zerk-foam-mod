import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, generate, pitch_matrix, rig, verify, xm


class AssetTests(unittest.TestCase):
    def test_revolter_dot(self):
        path = HERE / "relay24" / "fd_relay18_upgraded_view.XMODEL_BIN"
        model = xm.Model.FromFile_Bin(str(path))
        dot = [m.name for m in model.materials].index("fd_relay18_dot")
        points = np.array([mesh.verts[c.vertex].offset for mesh in model.meshes
                           for face in mesh.faces if face.material_id == dot for c in face.indices])
        self.assertGreater(len(points), 0)
        center = (points.min(axis=0) + points.max(axis=0)) / 2
        np.testing.assert_allclose(center, [1.96246, 0, 6.70243], atol=0.002)
        distance = center[0] + .65
        diameter = 2 * np.degrees(np.arctan(np.ptp(points[:, 1:], axis=0) / (2 * distance)))
        np.testing.assert_allclose(diameter, [.576, .576], atol=.01)
        # Project the whole scope at hip level, including the rubber eyecup.
        shell = next(mesh for mesh in model.meshes if mesh.name == 'shell')
        xyz = np.array([pt.offset for pt in shell.verts])
        scope = xyz[xyz[:, 2] > 6.1]
        x, y, z = (scope - [-7.436184, 3.415242, 7.049068]).T
        screen = .5 - .53*y/x
        self.assertGreater(screen.min(), .63)
        self.assertLess(screen.max(), .89)
        self.assertLess(np.ptp(screen), .235)
        self.assertLess(np.ptp(.53*z/x), .12)

    def test_relay_handguard_normals(self):
        for suffix in ("", "_upgraded"):
            for kind in ("view", "world"):
                path = HERE / "relay24" / f"fd_relay18{suffix}_{kind}.XMODEL_BIN"
                model = xm.Model.FromFile_Bin(str(path))
                shell = next(mesh for mesh in model.meshes if mesh.name == "shell")
                xyz = np.asarray([v.offset for v in shell.verts])
                faces = xyz[[[v.vertex for v in f.indices] for f in shell.faces]]
                # Sample the flat outer molding, excluding the bevel and inset.
                for side in (-1, 1):
                    with self.subTest(model=path.name, side=side):
                        planar = (np.abs(faces[:, :, 1] * side - 1.048 * 0.86) < 0.0015).all(axis=1)
                        indices = np.flatnonzero(planar & (faces[:, :, 0].min(axis=1) > 5.3))
                        self.assertGreater(len(indices), 0)
                        a, b, c = faces[indices].transpose(1, 0, 2)
                        area = np.abs(np.cross(b - a, c - a)[:, 1])
                        facing = [np.mean([side * v.normal[1] for v in shell.faces[i].indices])
                                  for i in indices]
                        self.assertGreater(np.average(facing, weights=area), 0.97)

    def test_shipped_models(self):
        rigs = json.loads((HERE / "rig.json").read_text())
        for name, info in rigs.items():
            path = HERE / f"fd_relay18_{name}.XMODEL_BIN"
            self.assertEqual(verify(path, info), info["meshes"])
            model = xm.Model.FromFile_Bin(str(path))
            bones = {b.name: b for b in model.bones}
            if not info["donor"]:
                x, pitch = (4.952 if name == "view" else 4.303), -12.581
                np.testing.assert_allclose(bones["tag_clip"].offset, [x, 0, -0.476], atol=1e-5)
                np.testing.assert_allclose(bones["tag_clip"].matrix, pitch_matrix(pitch).T, atol=5e-5)
                self.assertEqual(info["weights"]["slider"], "tag_bolt_animate")
                self.assertNotIn("tag_ads", bones)
                self.assertAlmostEqual(info["geometry"]["rear_aim"][2], info["geometry"]["front_aim"][2])
                self.assertGreater(x, info["geometry"]["trigger"][0])
            pivot = bones[info["bones"]["mag"]].offset
            mag_id = model.bones.index(bones[info["bones"]["mag"]])
            for mesh in model.meshes:
                bind = np.array([v.offset for v in mesh.verts])
                moving = np.array([v.weights[0][0] == mag_id for v in mesh.verts])
                for t in (0, 0.25, 0.5, 0.75, 1, 0.75, 0.5, 0.25, 0):
                    pose = bind.copy()
                    pose[moving] = (bind[moving] - pivot) @ pitch_matrix(t * 18).T + pivot - [0, 0, 6 * t]
                    if mesh.name != "magazine" or t == 0:
                        np.testing.assert_allclose(pose, bind, atol=1e-6)
                    else:
                        self.assertTrue(np.all(pose[:, 2] < bind[:, 2]))
                        np.testing.assert_allclose(
                            np.linalg.norm(pose - pose[0], axis=1),
                            np.linalg.norm(bind - bind[0], axis=1),
                            atol=1e-6,
                        )

    def test_textures(self):
        for suffix in ("c", "g", "n", "s"):
            with Image.open(HERE / f"fd_relay18_{suffix}.tga") as tex:
                self.assertEqual(tex.size, (2048, 2048))
                self.assertEqual(tex.mode, "RGB")
                values = np.asarray(tex)
                self.assertGreater(np.ptp(values), 100)
                if suffix == "n":
                    unit = values.astype(np.float32) / 127.5 - 1
                    np.testing.assert_allclose(np.linalg.norm(unit,axis=2), 1, atol=.015)

    def test_donor(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            source = Path(tmp) / "skeleton.json"
            source.write_text(
                json.dumps(
                    dict(
                        roles={"mag": "feed"},
                        mag_pitch=0,
                        bones=[
                            dict(name="j_gun", parent=-1, offset=[3, 1, 1]),
                            dict(name="feed", parent=0, offset=[3, 6, 0.5]),
                            dict(name="tag_optic", parent=0, offset=[3, 1, 4]),
                            dict(name="tag_muzzle", parent=0, offset=[3, 21, 3]),
                        ],
                    )
                ),
                encoding="utf-8",
            )
            fitted, info = generate(True, source)
            self.assertEqual(info["weights"]["slider"], "j_gun")
            self.assertEqual(info["weights"]["magazine"], "feed")
            np.testing.assert_allclose(info["geometry"]["seat"], [3, 6, 0.5])
            np.testing.assert_allclose(info["geometry"]["flash"], [3, 21, 3])
            path = Path(tmp) / "fit.XMODEL_BIN"
            fitted.WriteFile_Bin(str(path), version=6)
            verify(path, info)
            self.assertEqual(
                [b.name for b in xm.Model.FromFile_Bin(str(path)).bones],
                ["j_gun", "feed", "tag_optic", "tag_muzzle"],
            )
            with self.assertRaisesRegex(ValueError, "Missing mag"):
                rig(fitted.bones, {})
            fitted.bones[3].parent = 1
            with self.assertRaisesRegex(ValueError, "Magazine motion"):
                rig(fitted.bones, {"roles": {"mag": "feed"}})

    def test_standard_donor_formats(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            path = HERE / "fd_relay18_world.XMODEL_BIN"
            donor = xm.Model.FromFile_Bin(str(path))
            raw = Path(tmp) / "donor.XMODEL_EXPORT"
            donor.WriteFile_Raw(str(raw), version=6)
            for source in (path, raw):
                model, info = generate(True, source)
                self.assertTrue(info["donor"])
                np.testing.assert_allclose(info["geometry"]["seat"], donor.bones[1].offset, atol=0.0001)
                self.assertEqual(len(model.bones), len(donor.bones))
                for a, b in zip(model.bones, donor.bones):
                    self.assertEqual((a.name, a.parent), (b.name, b.parent))
                    np.testing.assert_allclose(a.matrix, b.matrix, atol=0.0001)


if __name__ == "__main__":
    unittest.main()
