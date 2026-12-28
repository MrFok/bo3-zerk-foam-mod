import csv
import json
import re
import sys
import tempfile
import unittest
import wave
from collections import Counter
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import build
from tools import foam

BASE = '''
"smg_standard_mp" ( "bulletweapon.gdf" )
{
    "weaponClass" "smg"
    "weaponType" "bullet"
    "clipSize" "30"
    "fireTime" "0.0833"
    "reloadAnim" "vm_ap9_reload"
    "reloadEmptyAnim" "vm_ap9_reload_empty"
    "tracerType" "smg"
    "gunModel" "wpn_t7_smg_ap9_view"
    "attachViewModel5" "wpn_t7_smg_ap9_mag_view"
    "fireSoundPlayer" ""
    "loopFireSoundPlayer" "wpn_smg_standard_fire_plr"
}
'''
SCRIPT = '''#namespace clientids;
function __init__()
{
    callback::on_start_gametype( &init );
    callback::on_connect( &on_player_connect );
}
function on_player_connect() {}
'''


def fake_moves(root):
    """Two stock moves with their database entries, one of them used twice, and the bear's versions."""
    entries = {'stock_walk':'stock_walk','stock_hug':'stock_hug','stock_hug_again':'stock_hug','stock_death':'stock_death'}
    foam.write(root/'xanim_export/t7_ai_zombie.gdt','{\n'+''.join(
        f'\t"{name}" ( "xanim.gdf" )\n\t{{\n\t\t"filename" "ai\\\\zombie\\\\{file}.XANIM_BIN"\n\t}}\n' for name,file in entries.items())+'}\n')
    for name in ('walk','hug'):
        foam.write(root/f'xanim_export/ai/zombie/stock_{name}.xanim_bin','stock '+name)
        foam.write(root/f'ours/stock_{name}.XANIM_BIN','bear '+name)
    return root/'ours'


class TestMod(unittest.TestCase):
    def test_rifle_data(self):
        custom = (foam.BO3/build.GDT).read_text()
        combined = build.combine_gdt(BASE,custom)
        self.assertNotIn('smg_standard_mp',combined)
        rifle = combined.split('"fd_relay18" ( "bulletweapon.gdf" )')[1]
        fields = re.findall(r'"(\w+)" "([^"]*)"',rifle)
        w = dict(fields)
        self.assertEqual(len(w),len(fields))
        self.assertEqual(w['ammoCountClipRelative'],'1')
        self.assertEqual((w['clipSize'],w['fireTime'],w['fireDelay']),('18','0.1','0'))
        self.assertEqual(w['attachViewModel5']+w['attachWorldModel5']+w['worldClipModel'],'')
        self.assertEqual(w['loopFireSoundPlayer'],'')
        self.assertEqual(w['gunModel'],'fd_relay18_view')
        self.assertEqual(w['weaponClass'],'rifle')
        for key,anim in [('reload','vm_ap9_reload'),('reloadEmpty','vm_ap9_reload_empty')]:
            self.assertEqual(w[key+'Anim'],anim)
            add = float(w[key+'AddTime'])
            duration = float(w[key+'Time'])
            self.assertLess(add,duration)
            with wave.open(str(foam.BO3/'sound_assets/fd'/(w[key+'Sound'][3:]+'.wav'))) as f:
                self.assertLess(f.getnframes()/f.getframerate(),duration)
                self.assertGreater(f.getnframes()/f.getframerate(),add)

    def test_first_spawn_equips_before_removing_pistol(self):
        result = build.add_starting_rifle(SCRIPT)
        self.assertEqual(result.count('callback::on_connect( &on_player_connect );'),1)
        self.assertEqual(result.count('callback::on_spawned( &fd_first_spawn );'),1)
        self.assertIn('if ( IsDefined( self.fd_spawn_checked ) )',result)
        self.assertNotIn('level.start_weapon =',result)
        self.assertNotIn('TakeAllWeapons',result)
        self.assertEqual(result.count('self TakeWeapon('),1)
        checkpoints = ['self GetWeaponsListPrimaries()', 'primaries.size == 0',
                       'zm_weapons::add_zombie_weapon(', 'self GiveWeapon( weapon )',
                       'self SwitchToWeaponImmediate( weapon )', 'if ( self GetCurrentWeapon() != weapon )',
                       'self TakeWeapon( starter )']
        indexes = [result.index(pattern) for pattern in checkpoints]
        self.assertEqual(indexes,sorted(indexes))
        with self.assertRaises(ValueError):
            build.add_starting_rifle(result)
        with self.assertRaises(ValueError):
            build.add_starting_rifle(SCRIPT.replace('on_player_connect','other'))

    def test_staging(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original = root/'share/raw'/build.SCRIPT
            base = root/'source_data/smg_standard.gdt'
            foam.write(original,SCRIPT)
            foam.write(base,BASE)
            data = build.plan(root)
            self.assertNotIn(b'.tga"',data[build.GDT])
            for suffix in 'cgns':
                self.assertTrue(data[Path(f'model_export/fd/fd_relay18_{suffix}.tif')].startswith(b'II*'))
            self.assertIn(b'"cosinePowerMap" "fd_relay18_g"',data[build.GDT])
            self.assertIn(b'"normalMap" "fd_relay18_n"',data[build.GDT])
            self.assertIn(b'"specColorMap" "fd_relay18_s"',data[build.GDT])
            build.stage(root,data)
            build.stage(root,data)
            self.assertEqual(original.read_text(),SCRIPT)
            self.assertEqual(base.read_text(),BASE)
            self.assertIn('fd_first_spawn', (root/build.MOD/build.SCRIPT).read_text())
            for name in ['view','world']:
                self.assertTrue((root/f'model_export/fd/fd_relay18_{name}.XMODEL_BIN').read_bytes().startswith(b'*LZ4*'))
            edited = root/build.GDT
            edited.write_text('keep')
            with self.assertRaises(FileExistsError):
                build.stage(root,data)
            self.assertEqual(edited.read_text(),'keep')

    def test_plush_zombies(self):
        hook = '#namespace zm_ffotd;\r\nfunction main_start() {}\r\nfunction main_end() {}'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            foam.write(root/'share/raw'/build.SCRIPT,SCRIPT)
            foam.write(root/'share/raw'/build.CLIENT,hook)
            foam.write(root/'source_data/smg_standard.gdt',BASE)
            with mock.patch.object(build,'MOVES',fake_moves(root)):
                data = build.plan(root,zombie='fd_teddy')
            plain = build.plan(root)[build.ALIASES].decode()
        zone = data[build.MOD/'zone_source/zm_mod.zone'].decode().splitlines()
        self.assertEqual([l for l in zone if l.startswith('xanim,')],['xanim,stock_hug','xanim,stock_hug_again','xanim,stock_walk'])
        server,client = (data[build.MOD/name].decode() for name in (build.SCRIPT,build.CLIENT))
        self.assertIn('SetModel( "fd_teddy_body" )',server)
        self.assertIn('add_zombie_gib_weapon_callback( "fd_relay18"',server)  # without it no dart can pop a head
        self.assertIn('#using scripts\\shared\\ai\\zombie_utility;',server)
        self.assertNotIn('FD_ZOMBIE_MODEL',server+client)
        parts = data[Path('source_data/fd_teddy_parts.gdt')].decode()
        for name in build.models('fd_teddy'):
            self.assertIn('xmodel,'+name,zone)
            self.assertIn(f'"{name}" ( "xmodel.gdf" )',parts)
            self.assertIn(Path(f'model_export/fd/{name}.XMODEL_BIN'),data)
            self.assertIn(name.replace('fd_teddy_loose_','')+'"' if 'loose' in name else f'"{name}"',client if 'loose' in name else server)
        self.assertEqual(parts.count('{'),parts.count('}'))
        self.assertEqual(parts.count('"physicsPreset" "gib"'),5)
        self.assertNotIn('fd_test',server+client)
        for stock,ours in build.PLUSH_SOUNDS.items():
            self.assertNotIn(stock,plain)  # the rifle-only build keeps the stock sounds
            self.assertEqual(data[build.ALIASES].decode().count(f'\n{stock},'),plain.count(f'\n{ours},'))
        for effect in (*build.STUFFING,*build.BLOOD):
            self.assertIn('fx,'+effect,zone)
        for effect in build.BLOOD:
            content = data[build.MOD/'fx'/(effect+'.efx')]
            self.assertTrue(content.startswith(b'iwfx 3'))
            self.assertEqual(content.count(b'{'),content.count(b'}'))
        for script in (server,client):
            self.assertEqual(script.count('function fd_stuff_effects('),1)
        with self.assertRaises(ValueError):
            build.client_script(hook.replace('{}','{ hotfix(); }',1))

    def test_mirror_swaps_moves_and_spares_the_originals(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            stock = root/'xanim_export/ai/zombie'
            with mock.patch.object(build,'MOVES',fake_moves(root)):
                foam.write(stock/'stock_death.xanim_bin','death')
                foam.write(root/'bin/tool.txt','tool')
                before = {p.relative_to(root):p.read_bytes() for p in root.rglob('*') if p.is_file()}
                view = root/'view'
                for _ in range(2):  # the second time over a mirror that a crash left behind
                    build.open_view(root,view)
                self.assertEqual((view/'xanim_export/ai/zombie/stock_hug.xanim_bin').read_text(),'bear hug')
                self.assertEqual((view/'xanim_export/ai/zombie/stock_death.xanim_bin').read_text(),'death')
                self.assertEqual((view/'bin/tool.txt').read_text(),'tool')
                self.assertFalse((view/'view').exists())
                build.close_view(view)
            self.assertFalse(view.exists())
            self.assertEqual({p.relative_to(root):p.read_bytes() for p in root.rglob('*') if p.is_file()},before)

    def test_separate_install_updates_preserve_edits(self):
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp)
            manifest = build.MOD/'fd-installed.json'
            core = build.MOD/'zone/core_mod.ff'
            zombies = build.MOD/'zone/zm_mod.ff'
            build.stage(game,{core:b'a',zombies:b'b'},manifest)
            build.stage(game,{core:b'a',zombies:b'c'},manifest)
            self.assertEqual((game/zombies).read_bytes(),b'c')
            (game/zombies).write_bytes(b'edit')
            with self.assertRaises(FileExistsError):
                build.stage(game,{core:b'd',zombies:b'e'},manifest)
            self.assertEqual((game/core).read_bytes(),b'a')
            self.assertEqual((game/zombies).read_bytes(),b'edit')

    def test_audio_graph(self):
        config = json.loads((foam.MOD/'sound/zoneconfig/zm_mod.szc').read_text())
        path = foam.BO3/'share/raw/sound/aliases'/config['Sources'][0]['Filename']
        with path.open() as handle:
            rows = list(csv.DictReader(handle))
        names = Counter(r['Name'] for r in rows)
        files = set()
        for row in rows:
            file = foam.BO3/'sound_assets'/row['FileSpec'].replace('\\','/')
            files.add(file)
            with wave.open(str(file)) as audio:
                self.assertEqual((audio.getframerate(),audio.getnchannels(),audio.getsampwidth()),(48000,1,2))
            self.assertEqual(row['Looping'],'nonlooping')
            self.assertEqual(row['NeverPlayTwice'],'no')
        self.assertEqual(files,set((foam.BO3/'sound_assets/fd').glob('*.wav')))
        for kind in foam.PROFILES:
            fx = foam.effect_fields(kind)
            for key in ('fireSound','fireSoundPlayer'):
                self.assertEqual(names[fx[key]],4)
            self.assertEqual(names[fx['whizbySound']],1)
            self.assertEqual(names[f'fd_{kind}_hit'],3)
        for key,val in foam.rifle().items():
            if 'Sound' in key and val.startswith('fd_') and 'Table' not in key:
                self.assertIn(val,names)

    def test_profiles(self):
        data = (foam.BO3/build.GDT).read_text()
        for kind,(speed,length,width,color) in foam.PROFILES.items():
            name = 'fd_'+kind
            tracer = data.split(f'"{name}" ( "tracer.gdf" )')[1].split('}')[0]
            self.assertIn('"drawInterval" "1"',tracer)
            self.assertIn(f'"speed" "{speed}"',tracer)
            self.assertGreater(length/width,5)
            raw = (foam.BO3/f'texture_assets/fd/{name}.tga').read_bytes()[18:]
            def pixel(x,y):
                i=4*(y*256+x)
                b,g,r,a=raw[i:i+4]
                return r,g,b,a
            self.assertGreater(pixel(232,32)[0],240)
            self.assertLess(pixel(232,32)[2],20)
            self.assertEqual(pixel(254,32)[3],0)
            self.assertEqual(pixel(229,8)[3],0)
            self.assertGreater(pixel(92,31)[3],245)
            if kind == 'elite':
                self.assertGreater(pixel(92,31)[2],210)

    def test_conversion(self):
        other = foam.definition('launcher','projectileweapon',{'weaponClass':'rifle','fireSound':'leave'})
        other += foam.definition('knife','bulletweapon',{'weaponType':'melee','weaponClass':'rifle'})
        other += foam.definition('untouched','image',{'baseImage':'a/b'})
        body = BASE + foam.definition('upgrade','smg_standard_mp',{'tracerType':'other','damage':300},True)
        for kind in foam.CLASSES:
            body += foam.definition(kind.replace(' ',''),'bulletweapon',
                        dict(weaponClass=kind,fireSound='old',reloadTime='3.2'))
        result,changed = foam.convert('{\n'+body+other+'}\n')
        self.assertIn(other,result)
        self.assertNotIn('wpn_smg_standard_fire_plr',result)
        self.assertIn('"damage" "300"',result)
        self.assertEqual(result.count('"reloadTime" "3.2"'),len(foam.CLASSES))
        self.assertEqual(changed['upgrade'],'light')
        self.assertEqual(changed['rifle'],'elite')
        self.assertEqual(changed['spread'],'mega')
        self.assertEqual(len(changed),len(foam.CLASSES)+2)
        self.assertEqual(foam.convert(result)[0],result)
        self.assertEqual(foam.convert(other),(other,{}))

    def test_mixed_family_is_rejected(self):
        other = foam.definition('bash','smg_standard_mp',{'weaponType':'melee'},True)
        with self.assertRaisesRegex(ValueError,'non-bullet child'):
            foam.convert(BASE+other)


if __name__ == '__main__':
    unittest.main()
