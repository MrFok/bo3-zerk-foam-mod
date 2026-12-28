"""Replace the Zombies starter knife models and sounds in an isolated mod."""

import argparse
import csv
import io
import json
import subprocess
import wave
from pathlib import Path, PureWindowsPath

import build

MOD = Path('mods/zk_rail')
SOURCE = build.ROOT / 'knife'
MODELS = ('wpn_t7_knife_combat_view', 'wpn_t7_knife_combat_world')
GDT = Path('source_data/zk_rail.gdt')
ALIASES = Path('share/raw/sound/aliases/zk_rail.csv')
WAVS = ('hit1', 'hit2', 'hit3', 'swing1', 'swing2')


def plan():
    files = {}
    template = build.ROOT / 'bo3' / build.MOD
    for name in ('mod.cfg', 'cp_mod.cfg', 'mp_mod.cfg', 'zm_mod.cfg', 'zone_source/core_mod.zone',
                 'sound/zoneconfig/zm_mod.szc'):
        files[MOD / name] = (template / name).read_bytes().replace(b'fd_relay', b'zk_rail')
    files[MOD / 'zone/workshop.json'] = json.dumps(dict(
        Title='ZERK | Rail Knife',
        Description='Use melee with the starter pistol.',
        FolderName=MOD.name, Type='mod', Tags='Mod,Weapon,Zombies',
    )).encode()
    files[MOD / 'zone_source/zm_mod.zone'] = (
        '>mode,zm\n>type,common\n#include "zm_mod.class"\n\n'
        f'xmodel,{MODELS[0]}\nxmodel,{MODELS[1]}\nsharedweaponsounds,knife\nsound,zm_mod\n'
    ).encode()
    files[GDT] = (SOURCE / GDT.name).read_text(encoding='utf-8').encode()
    for suffix in ('view.XMODEL_BIN', 'world.XMODEL_BIN', 'c.tif', 'n.tif', 's.tif', 'g.tif'):
        name = 'zk_rail_' + suffix
        files[Path('model_export/zk_rail') / name] = (SOURCE / name).read_bytes()
    files[ALIASES] = (SOURCE / ALIASES.name).read_bytes()
    rows = list(csv.DictReader(io.StringIO(files[ALIASES].decode())))
    if sorted(row['FileSpec'] for row in rows) != [f'zk_rail\\{name}.wav' for name in WAVS]:
        raise ValueError('Unexpected knife sound set')
    for row in rows:
        path = PureWindowsPath(row['FileSpec'])
        if row['NeverPlayTwice'] != 'no' or row['Name'] != 'zk_rail_' + path.stem[:-1]:
            raise ValueError(path)
        audio = (SOURCE / path.name).read_bytes()
        with wave.open(io.BytesIO(audio)) as sound:
            if sound.getparams()[:3] != (1, 2, 48000) or not 0 < sound.getnframes() < 24000:
                raise ValueError(path)
        files[Path('sound_assets', *path.parts)] = audio
    return files


def verify(mod):
    assets = mod / 'zone_source/all/assetlist'
    linked = set((assets / 'zm_mod.csv').read_text().splitlines())
    core = set((assets / 'core_mod.csv').read_text().splitlines())
    required = {'sound,zm_mod', 'material,mc/zk_rail', 'sharedweaponsounds,knife',
                'entitysoundimpacts,zk_rail_body', 'surfacesounddef,zk_rail_wall'}
    required.update(f'xmodel,{model}' for model in MODELS)
    required.update(f'image,zk_rail_{key}' for key in 'cgns')
    unexpected = {asset for asset in linked | core if asset.startswith(('weapon,', 'xanim,', 'scriptparsetree,'))}
    if unexpected:
        raise RuntimeError(f'Unexpected gameplay overrides: {sorted(unexpected)}')
    if required - linked:
        raise RuntimeError(sorted(required - linked))
    bank = (mod / 'zone/snd/all/zm_mod.all.sabl').read_bytes()
    if bank[:4] != b'2UX#' or int.from_bytes(bank[20:24], 'little') != len(WAVS):
        raise RuntimeError('Expected five knife sounds')
    for name in ('zm_mod.xpak', 'zm_mod.ff', 'core_mod.ff'):
        if not (mod / 'zone' / name).stat().st_size:
            raise RuntimeError(name)
    print('Verified knife models, textures and five sounds with no script, weapon or animation overrides.')


def require_closed():
    processes = subprocess.check_output(['tasklist', '/FI', 'IMAGENAME eq BlackOps3.exe', '/NH'])
    if b'blackops3.exe' in processes.lower():
        raise RuntimeError('Close BO3 through Steam before deployment.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--action', choices=['check', 'link', 'install'], default='check')
    args = parser.parse_args()
    game = build.DEFAULT
    tools = game if (game / 'bin/linker_modtools.exe').exists() else game.with_name(game.name + ' 455130')
    files = plan()
    print(len(files), 'knife inputs ready')
    if args.action == 'link':
        if tools == game:
            require_closed()
        build.stage(tools, files, MOD / 'zk-sources.json')
        build.compile_mod(tools, MOD, verify)
    if args.action == 'install':
        require_closed()
        for rel, expected in files.items():
            if (tools / rel).read_bytes() != expected:
                raise RuntimeError(f'Relink before deployment: {rel}')
        verify(tools / MOD)
        zone = tools / MOD / 'zone'
        output = {p.relative_to(tools): p.read_bytes() for p in zone.rglob('*') if p.is_file()}
        if tools != game:
            build.stage(game, output, MOD / 'zk-installed.json')
        for rel, expected in output.items():
            if (game / rel).read_bytes() != expected:
                raise RuntimeError(f'Installed file mismatch: {rel}')
        print('Verified installed zone files.')


if __name__ == '__main__':
    main()
