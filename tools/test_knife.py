import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / '.build')]

import build
import build_knife as knife
from PyCoD import xmodel


class RailKnifeTests(unittest.TestCase):
    def test_swap_keeps_stock_gameplay(self):
        files = knife.plan()
        zone = files[knife.MOD / 'zone_source/zm_mod.zone'].decode()
        self.assertEqual([line for line in zone.splitlines() if ',' in line and not line.startswith('>')], [
            'xmodel,wpn_t7_knife_combat_view',
            'xmodel,wpn_t7_knife_combat_world',
            'sharedweaponsounds,knife',
            'sound,zm_mod',
        ])
        gdt = files[knife.GDT].decode()
        for part in ('view', 'world'):
            self.assertIn(f'"wpn_t7_knife_combat_{part}" ( "xmodel.gdf" )', gdt)
        self.assertIn('"knife" ( "sharedweaponsounds.gdf" )', gdt)
        config = json.loads(files[knife.MOD / 'sound/zoneconfig/zm_mod.szc'])
        self.assertEqual([s['Filename'] for s in config['Sources']], [knife.ALIASES.name])
        self.assertEqual(sum(p.suffix == '.wav' for p in files), 5)

    def test_exported_grips(self):
        for part in ('view', 'world'):
            model = xmodel.Model.FromFile_Bin(str(knife.SOURCE / f'zk_rail_{part}.XMODEL_BIN'))
            self.assertEqual([b.name for b in model.bones], ['tag_weapon'])
            self.assertEqual([m.name for m in model.materials], ['zk_rail'])
            vertices = model.meshes[0].verts
            self.assertTrue(all(v.weights == [(0, 1.0)] for v in vertices))
            x, y, z = zip(*(v.offset for v in vertices))
            if part == 'view':
                self.assertAlmostEqual(max(x), 13.06, delta=0.1)
                self.assertAlmostEqual(min(x), -4.06, delta=0.1)
                self.assertLess(max(map(abs, y)), 1)
                self.assertLess(max(map(abs, z)), 2)
            else:
                self.assertGreater(max(z) - min(z), max(x) - min(x))
                self.assertLess(x[z.index(min(z))], 0)

    def test_staging_uses_knife_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = knife.MOD / 'zk-sources.json'
            files = {knife.MOD / 'mod.cfg': b'\n'}
            (root / build.MOD).mkdir(parents=True)
            build.stage(root, files, manifest)
            self.assertFalse((root / build.MANIFEST).exists())
            (root / manifest).unlink()
            with self.assertRaises(FileExistsError):
                build.stage(root, files, manifest)


if __name__ == '__main__':
    unittest.main()
