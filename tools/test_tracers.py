import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import tracers

CLIENT = """#namespace weaponobjects;
function __init__()
{
    weaponobjects::init_shared();
}
"""


class TracerTests(unittest.TestCase):
    def test_single_weapon_client(self):
        client = tracers.add_client_darts(CLIENT, weapons=['example_rifle'])
        self.assertIn('level.fd_dart_weapons["example_rifle"] = true;', client)
        self.assertEqual(client.count('] = true;'), 1)
        self.assertIn('weapon == previous && ammo < last_ammo', client)
        self.assertIn('#precache( "client_fx", "weapon/fd_launch" );', client)
        self.assertIn('PlayViewmodelFX( client, "weapon/fd_launch", "tag_flash" );', client)
        self.assertEqual(client.count('function fd_flight('), 1)
        with self.assertRaises(ValueError):
            tracers.add_client_darts(client)

    def test_reject_ambiguous_rosters_and_anchors(self):
        for weapons in ('example_rifle', [], ['invalid name']):
            with self.assertRaises(ValueError):
                tracers.add_client_darts(CLIENT, weapons=weapons)
        for source in ('', CLIENT+CLIENT):
            with self.assertRaises(ValueError):
                tracers.add_client_darts(source, weapons=['example_rifle'])

    def test_other_mod_can_link_only_the_dart(self):
        mod = Path('mods/example')
        zone = mod/'zone_source/zm_mod.zone'
        data = {zone:b'weapon,example_rifle'}
        tracers.dart_assets(data, mod)
        self.assertIn(mod/'fx/weapon/fd_launch.efx', data)
        self.assertTrue(data[tracers.DART_MESH].startswith(b'*LZ4*'))
        self.assertIn(b'"fd_dart" ( "xmodel.gdf" )', data[tracers.DART_GDT])
        self.assertIn(b'scriptparsetree,'+tracers.CLIENT_SCRIPT.as_posix().encode(), data[zone])
        self.assertNotIn(b'tracer,', data[zone])
        original = data.copy()
        tracers.dart_assets(data, mod)
        self.assertEqual(data, original)
        tracers.dart_assets(data, mod, tracer_overrides=['pistol'])
        self.assertEqual(data[zone], original[zone]+b'tracer,pistol\n')
        self.assertEqual(data[tracers.DART_GDT], original[tracers.DART_GDT])
        with self.assertRaises(ValueError):
            tracers.dart_assets(data, mod, tracer_overrides=['unknown'])


if __name__ == '__main__':
    unittest.main()
