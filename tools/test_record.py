"""Checks how recorded sound is laid under the picture. Windows only.

uv run --no-project --python 3.11 --with numpy --with comtypes python -B tools/test_record.py
"""
import unittest

import numpy as np

from record import RATE, Sound


class TrackTests(unittest.TestCase):
    def test_packets_land_at_their_time(self):
        sound = Sound(0)
        packet = np.ones((480, 2), np.float32)
        # Before the film, two packets with a rounding wobble, one after a gap, one past the end.
        sound.packets = [(9.995, packet), (10.5, packet), (10.5101, packet*2), (11.0, packet*3), (11.995, packet*4)]
        track = sound.track(10, 2)
        self.assertEqual(track.shape, (2*RATE, 2))
        self.assertEqual(np.flatnonzero(track[:RATE//4, 0]).tolist(), list(range(240)))
        self.assertTrue((track[24000:24480] == 1).all() and (track[24480:24960] == 2).all())  # no click between them
        self.assertEqual(track[24960:48000].max(), 0)
        self.assertTrue((track[48000:48480] == 3).all())
        self.assertTrue((track[-240:] == 4).all())


if __name__ == '__main__':
    unittest.main()
