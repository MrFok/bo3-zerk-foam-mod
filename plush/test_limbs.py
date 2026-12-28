"""Checks on the bear's parts as shipped.

uv run --no-project --python 3.11 --with numpy --with scipy --with numba --with pillow python -B plush/test_limbs.py
"""
import sys
import unittest
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from limbs import FLUFF, HERE, NAME, PARTS, ROOT
from teddy import MODEL, arrays, read, same_skeleton


class LimbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.whole = read(MODEL)
        cls.models = {name: read(HERE / f"{NAME}_{name}.XMODEL_BIN") for name in PARTS}
        cls.data = {name: arrays(model) for name, model in cls.models.items()}

    def test_meshes(self):
        for name, (xyz, faces, normals, weights, uv, corner) in self.data.items():
            with self.subTest(name):
                self.assertEqual(self.models[name].version, 7)
                self.assertTrue(all(np.isfinite(v).all() for v in (xyz, normals, weights, uv)))
                self.assertLessEqual(len(faces), 20000)
                self.assertTrue(np.allclose(weights.sum(1), 1, atol=1e-5))
                self.assertLessEqual((weights > 0).sum(1).max(), 4)
                self.assertTrue(uv.min() >= 0 and uv.max() <= 1)
                self.assertTrue(np.allclose(np.linalg.norm(corner, axis=2), 1, atol=2e-4))
                cross = np.cross(xyz[faces[:, 1]] - xyz[faces[:, 0]], xyz[faces[:, 2]] - xyz[faces[:, 0]])
                self.assertGreater(np.linalg.norm(cross, axis=1).min(), 0)
                a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
                self.assertGreater(abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).min(), 0)

    def test_skeletons(self):
        for name, model in self.models.items():
            with self.subTest(name):
                if name.startswith("loose_"):
                    self.assertEqual([b.name for b in model.bones], [ROOT[name[6:]]])
                else:
                    same_skeleton(model, self.whole)

    def test_materials(self):
        plain = {"head", "legs", "legs_rlegoff", "legs_llegoff"}
        for name, model in self.models.items():
            self.assertEqual([m.name for m in model.materials], [NAME] if name in plain else [NAME, FLUFF], name)

    def test_seams_close(self):
        """Parts worn together share the exact points along each cut, so no gap can open when the bear bends."""
        def rim(name):
            xyz, faces, _, weights, _, _ = self.data[name]
            keys = [tuple(np.r_[p, w].round(4)) for p, w in zip(xyz, weights)]
            edges = Counter(tuple(sorted((i, j))) for t in faces.tolist() for i, j in zip(t, t[1:] + t[:1]))
            return {keys[i] for edge, n in edges.items() if n == 1 for i in edge}, set(keys)

        for piece, body in (("head", "body"), ("head", "torso_rarmoff"), ("legs", "torso"), ("legs_rlegoff", "torso_larmoff")):
            edge, _ = rim(piece)
            self.assertGreater(len(edge), 20)
            self.assertFalse(edge - rim(body)[1], f"{piece} on {body}")


if __name__ == "__main__":
    unittest.main()
