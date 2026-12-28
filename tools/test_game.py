import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import game


def error(*files):
    stack = ''.join(f"[ 1][SCRIPTERROR]  Error: \tfile '{f}' - missing line information\n" for f in files)
    return f'******* script error *******\nundefined is not a field object\n******* Call stack *******\n{stack}{"*"*36}\n'


@unittest.skipUnless(sys.platform == 'win32', 'game.py drives a Windows game')
class ScriptErrors(unittest.TestCase):
    def test_only_our_files_stop_a_run(self):
        ours = error('scripts/shared/spawner_shared.gsc', 'scripts/zm/gametypes/_clientids.gsc')
        mine, other = game.errors(error('scripts/zm/zm_test.gsc') + ours + error('scripts/zm/zm_test.gsc'))
        self.assertEqual(len(mine), 1)
        self.assertEqual(other, {'scripts/zm/zm_test.gsc': 2})

    def test_quiet_log(self):
        self.assertEqual(game.errors('nothing here'), ([], {}))


if __name__ == '__main__':
    unittest.main()
