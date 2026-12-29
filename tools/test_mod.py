import csv
import json
import re
import sys
import tempfile
import unittest
import wave
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'.build')]
import build
from PyCoD import xanim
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


class TestMod(unittest.TestCase):
    def test_preview_hand_tracks_and_scope_material(self):
        aliases = Path('share/raw/sound/aliases/fd_relay.csv')
        data = {build.GDT: build.combine_gdt(BASE,(foam.BO3/build.GDT).read_text()).encode(),
                aliases: (foam.BO3/aliases).read_bytes()}
        for action in ('reload','reload_empty'):
            data[Path(f'xanim_export/fd/fd_relay18_upgraded_{action}.XANIM_BIN')] = b'\x00fd_relay18'
        result = build.preview_plan(data)
        gdt = result[Path('source_data/fd_relay04.gdt')]
        dot = gdt.split(b'"fd_relay04_dot" ( "material.gdf" )')[1].split(b'}')[0]
        self.assertIn(b'"materialType" "emissive_add"', dot)
        self.assertIn(b'"colorMap" "fd_relay04_c"', dot)
        self.assertIn(b'"surfaceType" "glass"', dot)
        for key,action in [('reloadAnim','reload'),('reloadEmptyAnim','reload_empty')]:
            self.assertIn(f'"{key}" "fd04_{action}"'.encode(),gdt)
            drum = f'fd_relay04_upgraded_{action}'
            self.assertIn(f'"{key}" "{drum}"'.encode(),gdt)
            self.assertIn(rf'"filename" "fd\\{drum}.XANIM_BIN"'.encode(),gdt)
            self.assertEqual(result[Path(f'xanim_export/fd/{drum}.XANIM_BIN')], b'\x00fd_relay18')
            self.assertIn(rf'"filename" "t7_viewmodels\\ap9\\vm_ap9_{action}.XANIM_BIN"'.encode(),gdt)
            self.assertNotIn(b'fly_ap9_',gdt)
            self.assertIn(Path('sound_assets/fd')/f'fd04_{action}.wav',result)

    def test_rifle_data(self):
        custom = (foam.BO3/build.GDT).read_text()
        combined = build.combine_gdt(BASE,custom)
        self.assertNotIn('smg_standard_mp',combined)
        rifle = combined.split('"fd_relay18" ( "bulletweapon.gdf" )')[1].split('}')[0]
        fields = re.findall(r'"(\w+)" "([^"]*)"',rifle)
        w = dict(fields)
        self.assertEqual(len(w),len(fields))
        self.assertEqual(w['ammoCountClipRelative'],'1')
        self.assertEqual((w['clipSize'],w['fireTime'],w['fireDelay']),('24','0.1','0'))
        self.assertEqual(w['attachViewModel5']+w['attachWorldModel5']+w['worldClipModel'],'')
        self.assertEqual(w['loopFireSoundPlayer'],'')
        self.assertEqual(w['gunModel'],'fd_relay18_view')
        self.assertEqual(w['weaponClass'],'rifle')
        for key,anim in [('reload','fd_relay18_reload'),('reloadEmpty','fd_relay18_reload_empty')]:
            self.assertEqual(w[key+'Anim'],anim)
            add = float(w[key+'AddTime'])
            duration = float(w[key+'Time'])
            self.assertLess(add,duration)
            with wave.open(str(foam.BO3/'sound_assets/fd'/(w[key+'Sound'][3:]+'.wav'))) as f:
                self.assertEqual(f.getnframes()/f.getframerate(),duration)
                self.assertGreater(f.getnframes()/f.getframerate(),add)

    def test_pack_a_punch_pair(self):
        combined = build.combine_gdt(BASE, (foam.BO3/build.GDT).read_text())
        zone = (foam.MOD/'zone_source/zm_mod.zone').read_text().splitlines()
        script = build.add_starting_rifle(SCRIPT)
        self.assertIn('zm_weapons::add_zombie_weapon( "fd_relay18", "fd_relay18_upgraded"', script)
        self.assertIn("zm_weapons::get_upgrade_weapon( weapon, false ) != upgrade", script)
        for upgraded in (False, True):
            name = foam.UPGRADE if upgraded else foam.WEAPON
            self.assertIn('weapon,'+name, zone)
            body = combined.split(f'"{name}" ( "bulletweapon.gdf" )')[1].split('}')[0]
            fields = dict(re.findall(r'"(\w+)" "([^"]*)"', body))
            self.assertEqual(fields['displayName'], 'Revolter 99' if upgraded else 'Zerk Relay-24')
            self.assertEqual(fields['clipSize'], '99' if upgraded else '24')
            self.assertEqual([int(fields[k]) for k in foam.RANGES],
                             [100,101,1000,1001,1500,1501] if upgraded else [600,840,1080,1320,1560,1800])
            self.assertEqual([int(fields[k]) for k in foam.DAMAGE],
                             [175]*6 if upgraded else [120,110,100,90,80,70])
            self.assertEqual(float(fields['locHead']), 4 if upgraded else 3.5)
            self.assertEqual(float(fields['fireTime']), 0.1)
            self.assertEqual(fields['ammoCountClipRelative'], '1')
            reserves = [int(fields[k])*int(fields['clipSize']) for k in ('startAmmo','maxAmmo')]
            self.assertEqual(reserves, [396,396] if upgraded else [120,240])
            self.assertEqual(fields['parentWeaponName'], name)
            self.assertEqual(fields['reloadAnim'], name+'_reload')
            self.assertEqual(fields['reloadEmptyAnim'], name+'_reload_empty')
            for slot, kind in [('gunModel','view'), ('worldModel','world')]:
                self.assertEqual(fields[slot], name+'_'+kind)
                self.assertTrue((build.MODELS/(fields[slot]+'.XMODEL_BIN')).is_file())
        self.assertEqual(fields['adsTransInTime'], '0.18')
        self.assertEqual(fields['adsUpAnim'], 'vm_ap9_ads_hybrid_upper_up')
        self.assertEqual(fields['adsDownAnim'], 'vm_ap9_ads_hybrid_upper_down')
        self.assertEqual(fields['adsFireAnim'], 'vm_ap9_fire_ads_hybrid')
        self.assertEqual(fields['adsLastShotAnim'], fields['adsFireAnim'])
        self.assertEqual(fields['adsViewKickPitchMax'], '33')
        for zoom in (1, 2, 3):
            self.assertEqual(fields[f'adsZoom{zoom}_focalLength'], '30')
            self.assertEqual(fields[f'adsZoom{zoom}_fStop'], '120')
        self.assertEqual((fields['adsDofStart'], fields['adsDofEnd']), ('0', '0.1'))

    def test_balance_chart_matches_rifle_settings(self):
        html = (ROOT/'docs/balance.html').read_text(encoding='utf-8')
        rows, _ = json.JSONDecoder().raw_decode(html.split('const guns =', 1)[1].lstrip())
        chart = {row[0]: row[1:5] for row in rows}
        for weapon in (foam.rifle(), foam.rifle(upgraded=True)):
            points = [[weapon[r], weapon[d]] for r, d in zip(foam.RANGES, foam.DAMAGE)]
            self.assertEqual(chart[weapon['displayName']], [
                weapon['clipSize'], float(weapon['fireTime'])*1000, weapon['locHead'], points])

    def test_dock_only_primes_on_empty(self):
        def samples(path):
            with wave.open(str(path)) as f:
                return f.readframes(f.getnframes())
        master = samples(ROOT/'sources/relay-dock-balanced.wav')
        folder = foam.BO3/'sound_assets/fd'
        self.assertEqual(samples(folder/'reload_empty.wav'), master[:2300*96])
        tactical = samples(folder/'reload.wav')
        self.assertEqual(tactical[850*96:1550*96], master[900*96:1600*96])
        self.assertFalse(any(tactical[1570*96:]))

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

    def test_invalid_bo2_archive_does_not_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            foam.write(root/'share/raw'/build.SCRIPT, SCRIPT)
            foam.write(root/'source_data/smg_standard.gdt', BASE)
            for name in ('Galil', 'HAMR'):
                archive = root/f'Skye_BO2_{name}.zip'
                archive.write_bytes(b'unexpected input')
                options = dict(galil=None, hamr=None)
                options[name.lower()] = archive
                with self.assertRaisesRegex(ValueError, archive.stem):
                    build.plan(root, **options)
            self.assertFalse((root/build.MANIFEST).exists())

    def test_galil_staging_and_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            foam.write(root/'share/raw'/build.SCRIPT, SCRIPT)
            foam.write(root/'source_data/smg_standard.gdt', BASE)
            archive = root/'Skye_BO2_Galil.zip'
            with ZipFile(archive, 'w') as pack:
                pack.writestr('Skye_BO2_Galil/source_data/skye_t6_galil.gdt', ''.join(
                    foam.definition('am_t6_galil_'+action, 'xanim', dict(
                        customnote0action='2D Sound', customnote0actionparam1='wpn_t6_galil_mag_in',
                        customnote0frame=65)) for action in ('reload', 'reload_empty')))
                pack.writestr('Skye_BO2_Galil/sound_assets/skye_ports/t6_galil/foley/wpn_t6_galil_mag_in.wav',
                              b'galil-sample')
            motions = {Path(f'xanim_export/fd/fd_relay18_{a}.XANIM_BIN'): b'\x00fd_relay18'+a.encode()
                       for a in ('reload','reload_empty')}
            with patch('tools.galil.GalilRig.assets', return_value=motions), \
                    patch('build.drum_reloads', return_value={}) as legacy:
                data = build.plan(root, galil=archive, hamr=None)
                legacy.assert_called_once_with(root)
            for files, gdt, name in ((data, build.GDT, 'fd_relay18'),
                                     (build.preview_plan(data), Path('source_data/fd_relay04.gdt'), 'fd04')):
                definitions = files[gdt]
                self.assertNotIn(b'vm_ap9_reload', definitions)
                self.assertEqual(definitions.count(b'"customnote0frame" "65"'), 2)
                self.assertEqual(definitions.count(b'"reloadSoundPlayer" "fd_reload_plr"'), 1)
                self.assertEqual(files[build.FOLEY/'fd_galil_mag_in.wav'], b'galil-sample')
                aliases = build.ALIASES.with_name(gdt.stem+'.csv')
                self.assertEqual(files[aliases].count(b'fd_galil_mag_in,'), 1)
                for key, seconds in (('reloadAddTime', '1.32'), ('reloadEmptyAddTime', '1.35')):
                    self.assertEqual(definitions.count(f'"{key}" "{seconds}"'.encode()), 1)
                    self.assertEqual(definitions.count(f'"{key}" "1.3"'.encode()), 1)
                for source, payload in motions.items():
                    target = source.name.replace('fd_relay18', name)
                    self.assertIn(rf'"filename" "fd\\{target}"'.encode(), definitions)
                    self.assertEqual(files[source.with_name(target)], payload)

    @unittest.skipUnless(build.GALIL.is_file() and build.HAMR.is_file(), 'Local BO2 packs required')
    def test_bo2_sound_notes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            foam.write(root/'share/raw'/build.SCRIPT, SCRIPT)
            foam.write(root/'source_data/smg_standard.gdt', BASE)
            with patch('tools.galil.GalilRig.assets', return_value={}), \
                    patch('tools.hamr.HamrRig.assets', return_value={}):
                data = build.plan(root)
            for files, mod in [(data, 'fd_relay'), (build.preview_plan(data), 'fd_relay04')]:
                gdt = files[build.GDT.with_name(mod+'.gdt')].decode()
                rows = csv.DictReader(files[build.ALIASES.with_name(mod+'.csv')].decode().splitlines())
                aliases = {r['Name']: r for r in rows if r['FileSpec'].startswith('fd\\bo2\\')}
                self.assertEqual(len(aliases), 11)
                self.assertEqual(gdt.count('"2D Sound"'), 18)
                for action in ('reload', 'reloadEmpty'):
                    self.assertEqual(gdt.count(f'"{action}SoundPlayer" ""'), 2)
                self.assertEqual(gdt.count('"fireSoundPlayer" "fd_elite_shot_plr"'), 2)
                for donor, start, end, bolt in [('galil', 22, 65, 86), ('hamr', 51, 72, 100)]:
                    for empty in (False, True):
                        name = 'fd_relay18' if mod == 'fd_relay' else 'fd04'
                        if donor == 'hamr':
                            name = ('fd_relay18' if mod == 'fd_relay' else 'fd_relay04') + '_upgraded'
                        name += '_reload_empty' if empty else '_reload'
                        block = gdt.split(f'"{name}" ( "xanim.gdf" )')[1].split('}')[0]
                        cues = dict(re.findall(r'"(fd_\w+)"\s+"customnote\d+frame" "(\d+)"', block))
                        self.assertEqual(cues[f'fd_{donor}_mag_out'], str(start))
                        self.assertEqual(cues[f'fd_{donor}_mag_in'], str(end))
                        self.assertEqual(cues.get(f'fd_{donor}_bolt_back'), str(bolt) if empty else None)
                        self.assertEqual(f'fd_{donor}_bolt_forward' in cues, empty)
                        for cue in cues:
                            row = aliases[cue]
                            self.assertEqual((row['VolMin'], row['VolMax'], row['PanType']), ('86','86','2d'))
                            self.assertEqual(row['NeverPlayTwice'], 'no')
                            self.assertIn(Path('sound_assets')/row['FileSpec'].replace('\\','/'), files)

    def test_staging(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original = root/'share/raw'/build.SCRIPT
            base = root/'source_data/smg_standard.gdt'
            foam.write(original,SCRIPT)
            foam.write(base,BASE)
            folder = root/'xanim_export/t7_viewmodels/ap9'
            folder.mkdir(parents=True)
            identity = [(1,0,0), (0,1,0), (0,0,1)]
            for action, length in (('reload',69), ('reload_empty',84)):
                anim = xanim.Anim()
                anim.parts = [xanim.PartInfo('j_wrist_le'), xanim.PartInfo('tag_clip')]
                anim.framerate = 30
                for i in range(length):
                    frame = xanim.Frame(i)
                    frame.parts = [xanim.FramePart((i,0,0),identity), xanim.FramePart((0,0,0),identity)]
                    anim.frames.append(frame)
                anim.WriteFile_Bin(str(folder/f'vm_ap9_{action}.XANIM_BIN'),version=4)
            data = build.plan(root, hamr=None, galil=None)
            self.assertNotIn(b'.tga"',data[build.GDT])
            for suffix in 'cgns':
                self.assertTrue(data[Path(f'model_export/fd/fd_relay18_{suffix}.tif')].startswith(b'II*'))
            self.assertIn(b'"cosinePowerMap" "fd_relay18_g"',data[build.GDT])
            self.assertIn(b'"normalMap" "fd_relay18_n"',data[build.GDT])
            self.assertIn(b'"specColorMap" "fd_relay18_s"',data[build.GDT])
            build.stage(root,data)
            build.stage(root,data)
            for action in ('reload','reload_empty'):
                path = root/'xanim_export/fd'/f'fd_relay18_upgraded_{action}.XANIM_BIN'
                frames = xanim.Anim.FromFile_Bin(str(path)).frames
                for i in (27,47):
                    self.assertEqual(frames[i].parts[1].offset, (0,0,0))
                for i in (28,35,42):
                    hand, clip = frames[i].parts
                    self.assertEqual(hand.offset, (i,0,0))
                    self.assertAlmostEqual(clip.offset[0]-hand.offset[0], 3.610, places=4)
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
        volumes = {r['Name']: (int(r['VolMin']), int(r['VolMax'])) for r in rows}
        for cue in ('fd_reload','fd_reload_empty'):
            self.assertEqual(volumes[cue+'_plr'], (76,76))
            self.assertEqual(volumes[cue], (67,67))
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
