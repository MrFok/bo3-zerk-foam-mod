"""Standalone Ripper Hatchet with the supplied Wrench motion set."""
import argparse
import csv
import io
import json
import re
import tempfile
import zipfile
from pathlib import Path

import build
from hatchet.import_wrench import OUT, SKELETON, xmodel

SOURCE = build.ROOT / 'hatchet'
RELAY = build.ROOT / 'bo3'
CLIENT = Path('scripts/zm/gametypes/_weaponobjects.csc')
NAME = 'zk_ripper_w'
WEAPON = NAME + '_hatchet'
MOD = Path('mods') / NAME
SLASH = 'zk_wrench_melee_miss'
MOTION = {
    'idleAnim': 'idle',
    'adsDownAnim': 'ads_base_down',
    'firstRaiseAnim': 'first_raise',
    'raiseAnim': 'pullout',
    'dropAnim': 'putaway',
    'emptyRaiseAnim': 'pullout',
    'emptyDropAnim': 'putaway',
    'quickRaiseAnim': 'pullout',
    'quickDropAnim': 'putaway',
    'walkAnim': 'walk_f',
    'sprintInAnim': 'sprint_in',
    'sprintLoopAnim': 'sprint_loop',
    'sprintOutAnim': 'sprint_out',
    'jumpAnim': 'jump',
    'jumpLandAnim': 'jump_land',
    'fallAnim': 'fall',
    'slide_in': 'slide_in',
    'slide_in_air': 'slide_air_in',
    'slide_loop': 'slide_loop',
    'slide_out': 'slide_out',
    'crawlInAnim': 'crawl_in',
    'crawlOutAnim': 'crawl_out',
    'crawlBackAnim': 'crawl_b',
    'crawlForwardAnim': 'crawl_f',
    'crawlLeftAnim': 'crawl_l',
    'crawlRightAnim': 'crawl_r',
    'trmInAnim': 'mantle_wall_in',
    'trmInLowAnim': 'mantle_wall_in_low',
    'trmOverAnim': 'mantle_over',
    'trmOverLeftAnim': 'mantle_over_l',
    'trmOverRightAnim': 'mantle_over_r',
}
ANIMS = {field: 'zk_wrench_' + clip for field, clip in MOTION.items()}
CLIPS = set(MOTION.values()) | {'melee_miss'}
SOUNDS = ('hit1.wav', 'hit2.wav', 'hit3.wav', 'swing1.wav', 'swing2.wav')


def asset(name, kind, values):
    fields = ''.join(f'\t\t"{k}" "{v}"\n' for k, v in values.items())
    return f'\t"{name}" ( "{kind}.gdf" )\n\t{{\n{fields}\t}}\n'


def definition(tools):
    base = (RELAY / build.GDT).read_text()
    parts = base[base.index('\t"fd_relay18_c" (') : base.index('\t"fd_relay18" [')]
    parts = (
        parts.replace('fd_relay18', 'zk_ripper_w').replace('fd\\\\', 'zk_ripper_w\\\\').replace('.tga"', '.tif"')
    )

    def fields(name):
        text = (tools / 'source_data' / (name + '.gdt')).read_text(encoding='utf-8-sig')
        return re.findall(r'"(\w+)"\s+"[^"]*"', text.split('{', 2)[2].split('}')[0])

    shared = {}
    for key in fields('sharedweaponsounds'):
        if key.startswith('meleeEntityImpact'):
            shared[key] = 'zk_ripper_w_body'
        elif key.startswith('meleeSurfaceSound'):
            shared[key] = 'zk_ripper_w_wall'
        elif 'Whoosh' in key and key.startswith('melee'):
            shared[key] = 'zk_ripper_w_swing'
        elif key.startswith(('meleeHitShield', 'meleeFromBehind')):
            shared[key] = 'zk_ripper_w_hit'
    assert shared['meleeEntityImpactSwipePlayer'] and shared['meleeWhooshPlayer']
    for name, kind in [('zk_ripper_w_body', 'entitysoundimpacts'), ('zk_ripper_w_wall', 'surfacesounddefs')]:
        sounds = {k: 'zk_ripper_w_hit' for k in fields(kind)}
        assert 'zombieBody' in sounds or 'defaultsurface' in sounds
        parts += asset(name, 'surfacesounddef' if kind == 'surfacesounddefs' else kind, sounds)
    parts += asset('zk_ripper_w_sounds', 'sharedweaponsounds', shared)
    melee = dict(
        configstringFileType='WEAPONFILE',
        displayName='Ripper Hatchet',
        parentWeaponName=WEAPON,
        inventoryType='primary',
        weaponType='bullet',
        weaponClass='melee',
        fireType='Melee',
        playerAnimType='singleknife',
        gunModel='zk_ripper_w_view',
        worldModel='zk_ripper_w_world',
        useAsMelee=1,
        disallowUseAsOffhandMelee=1,
        customBool1=1,
        unlimitedAmmo=1,
        suppressAmmoReserveDisplay=1,
        ammoName=WEAPON,
        clipName=WEAPON,
        clipSize=1,
        startAmmo=1,
        maxAmmo=1,
        aimDownSight=0,
        damage=0,
        meleeDamage=150,
        meleePowerDamage=150,
        meleeFromBehindDamage=150,
        meleeDelay=0.45,
        meleeTime=1.233,
        meleeChargeDelay=0.45,
        meleeChargeTime=1.233,
        meleePowerDelay=0.45,
        meleePowerTime=1.233,
        fireTime=1.233,
        meleeAnim=SLASH,
        meleeAnimEmpty=SLASH,
        meleeMissAnim=SLASH,
        meleePowerAnim=SLASH,
        meleeChargeAnim=SLASH,
        meleeChargeAnimHit=SLASH,
        meleeChargeAnimMiss=SLASH,
        meleeChargeAnimFatal=SLASH,
        fireAnim=SLASH,
        firstRaiseTime=1.5,
        raiseTime=0.667,
        dropTime=0.5,
        quickRaiseTime=0.3,
        quickDropTime=0.25,
        moveSpeedScale=1,
        sprintDurationScale=1,
        sharedWeaponSounds='zk_ripper_w_sounds',
        **ANIMS,
    )
    parts += asset(WEAPON, 'bulletweapon', melee)
    clips = json.loads((OUT / 'clips.json').read_text())
    for suffix in sorted(CLIPS):
        _, loop, mode = clips[suffix]
        name = 'zk_wrench_' + suffix
        parts += asset(name, 'xanim', dict(
            filename=NAME + '\\\\' + name + '.XANIM_BIN',
            model=SKELETON.replace('/', '\\\\'),
            type={1: 'relative', 6: 'additive'}[mode],
            looping=loop, useBones=0, angleError=0.05, translationError=0.005,
        ))
    return ('{\n' + parts + '}\n').encode()


def aliases():
    with (RELAY / 'share/raw/sound/aliases/fd_relay.csv').open() as stream:
        template = next(r for r in csv.DictReader(stream) if r['Name'] == 'fd_elite_shot_plr')
    output = io.StringIO()
    writer = csv.DictWriter(output, template.keys())
    writer.writeheader()
    for wav in SOUNDS:
        kind = Path(wav).stem[:-1]
        volume = {'hit': 78, 'swing': 68}[kind]
        writer.writerow(
            dict(
                template,
                Name='zk_ripper_w_' + kind,
                FileSpec='zk_ripper_w\\' + wav,
                VolMin=volume,
                VolMax=volume,
                NeverPlayTwice='no',
            )
        )
    return output.getvalue().encode()


def mesh(part):
    path = SOURCE / f'zk_ripper_{part}.XMODEL_BIN'
    model = xmodel.Model.FromFile_Bin(str(path))
    if [m.name for m in model.materials] != ['zk_ripper']:
        raise ValueError(f'Unexpected material in {path}')
    model.materials[0].name = NAME
    # Align the exported handle with the Wrench's forward grip.
    if part == 'view':
        for surface in model.meshes:
            for vertex in surface.verts:
                x, y, z = vertex.offset
                vertex.offset = (-x - 0.35, y - 0.1, 2.55 - z)
            for face in surface.faces:
                for corner in face.indices:
                    x, y, z = corner.normal
                    corner.normal = (-x, y, -z)
    with tempfile.TemporaryDirectory(dir=build.ROOT / '.build') as tmp:
        output = Path(tmp) / path.name
        model.WriteFile_Bin(str(output), version=6)
        return output.read_bytes()


def plan(tools):
    files = {}
    for path in (RELAY / build.MOD).rglob('*'):
        if path.is_file():
            files[MOD / path.relative_to(RELAY / build.MOD)] = path.read_bytes().replace(
                b'fd_relay', NAME.encode()
            )
    files[MOD / 'zone/workshop.json'] = json.dumps(dict(
        Title='ZERK | Ripper Hatchet (Wrench)',
        Description='Wrench animations and foam impacts. Mystery Box on Zombies maps, equipped at spawn on Zerk Range.',
        FolderName=NAME, Type='mod', Tags='Mod,Weapon,Zombies',
    )).encode()
    files[MOD / 'zone_source/zm_mod.zone'] = (
        '>mode,zm\n>type,common\n#include "zm_mod.class"\n\n'
        f'scriptparsetree,{build.SCRIPT.as_posix()}\nweapon,{WEAPON}\nsound,zm_mod\n'
        f'scriptparsetree,{CLIENT.as_posix()}\n'
    ).encode()
    files[Path('source_data') / (NAME + '.gdt')] = definition(tools)
    files[Path('share/raw/sound/aliases') / (NAME + '.csv')] = aliases()
    export = Path('model_export') / NAME
    for suffix in 'cgns':
        files[export / f'{NAME}_{suffix}.tif'] = (SOURCE / f'zk_ripper_{suffix}.tif').read_bytes()
    for part in ('view', 'world'):
        files[export / f'{NAME}_{part}.XMODEL_BIN'] = mesh(part)
    for wav in SOUNDS:
        files[Path('sound_assets') / NAME / wav] = (SOURCE / wav).read_bytes()
    for suffix in sorted(CLIPS):
        clip = 'zk_wrench_' + suffix + '.XANIM_BIN'
        files[Path('xanim_export') / NAME / clip] = (OUT / clip).read_bytes()
    script = (tools / 'share/raw' / build.SCRIPT).read_text(encoding='utf-8-sig')
    anchor = 'callback::on_connect( &on_player_connect );'
    if script.count(anchor) != 1:
        raise ValueError('Unknown client registration script')
    script = script.replace(anchor, anchor + '\n\tcallback::on_spawned( &zk_spawn );')
    files[MOD / build.SCRIPT] = (
        '#using scripts\\zm\\_zm_weapons;\n' + script + '\n' + (SOURCE / 'wrench_spawn.gsc').read_text()
    ).encode()
    client = (tools / 'share/raw' / CLIENT).read_text(encoding='utf-8-sig')
    anchor = 'weaponobjects::init_shared();'
    if client.count(anchor) != 1:
        raise ValueError('Unknown weapon preview script')
    client = client.replace(anchor, anchor + '\n\tcallback::on_localclient_connect( &zk_preview );')
    files[MOD / CLIENT] = (
        '#using scripts\\zm\\_zm_weapons;\n#using scripts\\shared\\flag_shared;\n'
        + client + '\n' + (SOURCE / 'wrench_preview.csc').read_text()
    ).encode()
    return files


def verify(folder):
    assets = set((folder / 'zone_source/all/assetlist/zm_mod.csv').read_text().splitlines())
    required = {'weapon,' + WEAPON, 'material,mc/' + NAME, 'sound,zm_mod',
                'sharedweaponsounds,' + NAME + '_sounds', 'entitysoundimpacts,' + NAME + '_body',
                'surfacesounddef,' + NAME + '_wall'}
    required.update('xmodel,' + NAME + '_' + k for k in ('view', 'world'))
    required.update('image,' + NAME + '_' + k for k in 'cgns')
    required.update('xanim,zk_wrench_' + k for k in CLIPS)
    required.update('scriptparsetree,' + p.as_posix() for p in (build.SCRIPT, CLIENT))
    if required - assets or any('vm_combat_knife_' in a for a in assets):
        raise RuntimeError(f'Unexpected motion set or missing assets {required - assets}')
    bank = (folder / 'zone/snd/all/zm_mod.all.sabl').read_bytes()
    if bank[:4] != b'2UX#' or int.from_bytes(bank[20:24], 'little') != len(SOUNDS):
        raise RuntimeError('Missing Ripper sounds or invalid sound bank')
    if not (folder / 'zone/zm_mod.xpak').stat().st_size:
        raise RuntimeError('Empty Ripper texture pack')
    print(f'Verified {len(CLIPS)} Wrench clips, weapon, models, textures, box scripts and five sounds.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['link', 'pack', 'install'])
    args = parser.parse_args()
    game = build.DEFAULT
    tools = game if (game / 'bin/linker_modtools.exe').exists() else game.with_name(game.name + ' 455130')
    if not (OUT / 'clips.json').is_file():
        parser.error('Run python hatchet/import_wrench.py <path-to-core_frontend_patch.ff> first')
    data = plan(tools)
    if args.action == 'link':
        build.stage(tools, data, MOD / 'zk-sources.json')
        build.compile_mod(tools, MOD, verify)
        return
    for path, expected in data.items():
        if (tools / path).read_bytes() != expected:
            raise RuntimeError(f'Relink required for {path}')
    verify(tools / MOD)
    files = {p.relative_to(tools): p.read_bytes() for p in (tools / MOD / 'zone').rglob('*') if p.is_file()}
    if args.action == 'install':
        if game != tools:
            build.stage(game, files, MOD / 'zk-installed.json')
        for path, expected in files.items():
            assert (game / path).read_bytes() == expected
        return
    assets = {p: v for p, v in data.items() if MOD not in p.parents}
    motion = {Path(p.name): p.read_bytes() for p in OUT.glob('*.XANIM_BIN')}
    assert len(motion) == 49
    motion[Path('clips.json')] = (OUT / 'clips.json').read_bytes()
    for suffix, contents in [('', files), ('-Assets', assets), ('-Motion', motion)]:
        output = build.ROOT / ('Ripper-Hatchet-Wrench' + suffix + '.zip')
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
            for key, value in contents.items():
                archive.writestr(key.as_posix(), value)
        with zipfile.ZipFile(output) as archive:
            assert archive.testzip() is None and len(archive.namelist()) == len(contents)
        print(output, len(contents))


if __name__ == '__main__':
    main()
