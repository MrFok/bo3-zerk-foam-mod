"""Checks on the shipped bear.

uv run --no-project --python 3.11 --with numpy --with scipy --with numba --with pillow python -B plush/test_teddy.py
"""
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from teddy import DONOR, HERE, LIMIT, MODEL, NAME, arrays, check, read, same_skeleton
from unwrap import neighbours


class TeddyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = read(MODEL)
        cls.xyz, cls.faces, cls.normals, cls.weights, cls.uv, _ = arrays(cls.model)

    @unittest.skipUnless(DONOR.is_file(), "stock zombie body is not installed")
    def test_skeleton_is_the_donors(self):
        donor = read(DONOR)
        self.assertEqual(len(donor.bones), 78)
        same_skeleton(self.model, donor)
        floor = min(v.offset[2] for m in donor.meshes for v in m.verts)
        self.assertAlmostEqual(self.xyz[:, 2].min(), floor, delta=0.05)

    def test_mesh(self):
        """Triangle limit, weights, finite values, sound faces, UV range and a closed surface."""
        self.assertEqual(len(self.model.bones), 78)
        counts = check(self.model)
        self.assertLessEqual(counts["triangles"], LIMIT)
        self.assertLessEqual(counts["influences"], 4)

    def test_weights(self):
        bones = [b.name for b in self.model.bones]
        used = {bones[i] for i in np.flatnonzero(self.weights.sum(0))}
        self.assertFalse({n for n in used if n.upper().startswith("TAG_")})
        for joint in ("Shoulder", "Elbow", "Wrist", "Hip", "Knee", "Ankle", "Index", "Ring", "Thumb"):
            for side in ("LE", "RI"):
                self.assertTrue(any(n.startswith(f"J_{joint}_{side}") for n in used), f"{joint} {side}")
        side = np.array([1 if "_LE" in n else -1 if "_RI" in n else 0 for n in bones])
        far = abs(self.xyz[:, 0]) > 3
        crossed = self.weights[far] * (side[None] * np.sign(self.xyz[far, :1]) < 0)
        self.assertLess(crossed.sum(1).max(), 0.05)
        # Nothing below the collar may follow the head.
        low = self.xyz[:, 2] < 55
        self.assertEqual(self.weights[low][:, [bones.index("J_Head"), bones.index("J_Neck")]].max(), 0)
        # The whole face must turn as one piece.
        face = self.xyz[:, 2] > 68
        self.assertGreater(self.weights[face, bones.index("J_Head")].min(), 0.99)
        # Neighbouring points never jump from one bone to another.
        edges = np.unique(np.sort(np.concatenate([self.faces[:, [i, (i + 1) % 3]] for i in range(3)]), axis=1), axis=0)
        jump = abs(self.weights[edges[:, 0]] - self.weights[edges[:, 1]]).sum(1) / 2
        self.assertLess(jump.max(), 0.45)

    def test_pattern_pieces_do_not_overlap(self):
        size = 1024
        pairs = neighbours(self.faces)
        hits = np.zeros((size, size), np.uint8)
        for t in self.uv * size - 0.5:
            lo, hi = np.floor(t.min(0)).astype(int), np.ceil(t.max(0)).astype(int) + 1
            u, v = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
            inside = np.ones(u.shape, bool)
            for a, b in zip(t, np.roll(t, -1, axis=0)):
                inside &= (b[0] - a[0]) * (v - a[1]) - (b[1] - a[1]) * (u - a[0]) < -1e-6
            hits[lo[1]:hi[1], lo[0]:hi[0]] += inside
        self.assertEqual(len(pairs) * 2, len(self.faces) * 3)
        self.assertEqual(hits.max(), 1)

    def test_textures(self):
        for suffix in "cngs":
            with Image.open(HERE / f"{NAME}_{suffix}.tga") as image:
                self.assertEqual((image.size, image.mode), ((2048, 2048), "RGB"))
                values = np.asarray(image).astype(np.float32)
            if suffix == "n":
                np.testing.assert_allclose(np.linalg.norm(values / 127.5 - 1, axis=2), 1, atol=0.015)
            if suffix == "g":
                self.assertLess(np.median(values), 40)  # plush is dull
                self.assertGreater(values.max(), 200)  # buttons shine


if __name__ == "__main__":
    unittest.main()
