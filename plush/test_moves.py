"""Checks on the bear's moves: what the game relies on, and that a foot on the ground stays there.

uv run --no-project --python 3.11 --with numpy --with lz4 python -B plush/test_moves.py
"""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moves

RATE = 30


def walk(speed, seconds=3.0):
    return np.linspace(0, speed * seconds, round(seconds * RATE) + 1)


class MoveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skeleton = moves.Skeleton()

    def bone(self, poses, name):
        return np.array([spot[self.skeleton.index[name]] for _, spot in poses])

    def test_waddle_keeps_length_and_travel(self):
        for speed in (23, 40, 90, 145):
            for name in ("ai_zombie_base_walk_ad_v1", "ai_zombie_base_walk_au_v1"):
                travel = walk(speed)
                poses, marks = moves.move(self.skeleton, name, RATE, travel, [(3, "footstep_left_large")])
                root = self.bone(poses, "TAG_ORIGIN")
                self.assertEqual(len(poses), len(travel))
                self.assertAlmostEqual(root[0, 1] - root[-1, 1], travel[-1], places=3)
                self.assertTrue(marks and all(text.startswith("footstep_") and 0 <= f < len(travel) for f, text in marks))

    def test_waddle_loops(self):
        poses, _ = moves.move(self.skeleton, "ai_zombie_base_run_ad_v1", RATE, walk(110), [])
        (a, first), (b, last) = poses[0], poses[-1]
        np.testing.assert_allclose(a, b, atol=1e-6)
        np.testing.assert_allclose(first - first[0], last - last[0], atol=1e-6)

    def test_planted_foot_does_not_slide(self):
        for speed in (40, 90, 145):
            poses, _ = moves.move(self.skeleton, "ai_zombie_base_walk_ad_v1", RATE, walk(speed), [])
            for tag in ("LE", "RI"):
                ankle = self.bone(poses, "J_Ankle_" + tag)
                self.assertGreater(ankle[:, 2].min(), 4.5)
                down = ankle[:, 2] < 4.79
                both = down[1:] & down[:-1]
                self.assertGreater(both.sum(), 8)
                self.assertLess(np.abs(np.diff(ankle[:, 1]))[both].max(), 0.35, f"speed {speed}")

    def test_bones_keep_their_length(self):
        poses, _ = moves.move(self.skeleton, "ai_zombie_base_au_attack_v2", RATE, np.zeros(216), [(f, "zombie_melee") for f in (21, 70, 115, 134, 160)])
        at = self.skeleton.place
        for i, bone in enumerate(self.skeleton.bones):
            if bone.parent > 0:
                gaps = np.array([np.linalg.norm(spot[i] - spot[bone.parent]) for _, spot in poses])
                self.assertLess(np.abs(gaps - np.linalg.norm(at[i] - at[bone.parent])).max(), 1e-6, bone.name)

    def test_hug_closes_on_the_hit(self):
        for frames, hits in ((55, [27]), (33, [6]), (216, [21, 70, 115, 134, 160])):
            notes = [(f, "zombie_melee") for f in hits]
            poses, marks = moves.move(self.skeleton, "ai_zombie_base_ad_attack_v1", RATE, np.zeros(frames), notes)
            self.assertEqual(marks, notes)  # the game deals its damage on these
            apart = np.linalg.norm(self.bone(poses, "J_Wrist_LE") - self.bone(poses, "J_Wrist_RI"), axis=1)
            self.assertGreater(apart[: hits[0]].max(), 45)
            for hit in hits:
                self.assertLess(apart[hit], 0.4 * apart.max())

    def test_files_survive_a_round_trip(self):
        notes = [(6, "zombie_melee"), (20, "zombie_melee")]
        poses, marks = moves.move(self.skeleton, "ai_zombie_base_walk_ad_attack_v1", RATE, walk(48, 1.0), notes)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "x.XANIM_BIN"
            moves.save(path, self.skeleton, RATE, 0, poses, marks)
            anim = moves.xa.Anim.FromFile_Bin(str(path))
        self.assertEqual([(n.frame, n.string) for n in anim.notes], notes)
        self.assertEqual([p.name for p in anim.parts], [b.name for b in self.skeleton.bones])
        for frame, (axes, spot) in zip(anim.frames, poses):
            np.testing.assert_allclose([p.offset for p in frame.parts], spot, atol=1e-3)
            np.testing.assert_allclose([p.matrix for p in frame.parts], axes, atol=1e-4)

    @unittest.skipUnless(moves.SOURCE.is_dir(), "the Mod Tools are not installed")
    def test_every_stock_walk_and_attack_has_one(self):
        wanted = {p.stem.lower() for p in moves.SOURCE.rglob("*") if p.suffix.lower() == ".xanim_bin" and moves.NAMES.fullmatch(p.stem)}
        self.assertEqual({p.stem for p in moves.OUT.glob("*.XANIM_BIN")}, wanted)


if __name__ == "__main__":
    unittest.main()
