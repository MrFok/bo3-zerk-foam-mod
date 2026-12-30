"""Stage an isolated mod from the player's installed tools. No stock files are replaced."""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT = Path(os.getenv('ProgramFiles(x86)', 'C:/Program Files (x86)')) / 'Steam/steamapps/common/Call of Duty Black Ops III'
MOD = Path('mods/fd_relay')
MANIFEST = MOD / 'fd-sources.json'
GDT = Path('source_data/fd_relay.gdt')
SCRIPT = Path('scripts/zm/gametypes/_clientids.gsc')


def combine_gdt(stock, custom):
    base = re.search(r'"smg_standard_mp"\s*\(\s*"bulletweapon.gdf"\s*\)\s*\{([^{}]*)\}',stock)
    child = re.search(r'"fd_relay18"\s*\[\s*"smg_standard_mp"\s*\]\s*\{([^{}]*)\}',custom)
    if not base or not child:
        raise ValueError('Cannot match the AP9 template and Relay weapon')
    key_value = re.compile(r'^\s*"(\w+)"\s+("(?:\\.|[^"\\])*")\s*$', re.M)
    values = dict(key_value.findall(base[1]))
    if values.get('reloadAnim') != '"vm_ap9_reload"' or values.get('reloadEmptyAnim') != '"vm_ap9_reload_empty"':
        raise ValueError('Unsupported weapon animation set')
    for key in values:
        if key.startswith('acv_') or key in ('camo','cacAttachmentsXCam','weaponIconXCam'):
            values[key] = '""'
    overrides = dict(key_value.findall(child[1]))
    if not all(k in values for k in ('gunModel','tracerType','fireSoundPlayer','clipSize')):
        raise ValueError('Incomplete stock weapon data')
    values.update(overrides)
    data = ''.join(f'\t\t"{k}" {v}\n' for k,v in values.items())
    return custom[:child.start()]+'"fd_relay18" ( "bulletweapon.gdf" )\n\t{\n'+data+'\t}'+custom[child.end():]


def add_starting_rifle(source):
    anchor = re.compile(r'(?m)^([ \t]*)callback::on_connect\(\s*&on_player_connect\s*\);[ \t]*$')
    if (len(anchor.findall(source)) != 1 or '#namespace clientids;' not in source
            or 'function __init__()' not in source or 'fd_first_spawn' in source):
        raise ValueError('Unrecognized Zombies client registration. Original files unchanged.')
    source = anchor.sub(r'\g<0>\n\1callback::on_spawned( &fd_first_spawn );', source)
    return '#using scripts\\zm\\_zm_weapons;\n'+source+'\n'+(ROOT/'tools/register.gsc').read_text()


def plan(tools):
    from PIL import Image
    base = tools/'source_data/smg_standard.gdt'
    script = tools/'share/raw'/SCRIPT
    if not (base.is_file() and script.is_file()):
        raise FileNotFoundError(f'BO3 Mod Tools required. Expected {base} and {script}')
    data = {p.relative_to(ROOT/'bo3'):p.read_bytes() for p in (ROOT/'bo3').rglob('*') if p.is_file()}
    for name in ('view.XMODEL_BIN','world.XMODEL_BIN','c.tga','g.tga','s.tga','n.tga'):
        file = 'fd_relay18_'+name
        data[Path('model_export/fd')/file] = (ROOT/'rifle'/file).read_bytes()
    for asset in list(data):
        if asset.suffix == '.tga':
            out = io.BytesIO()
            with Image.open(io.BytesIO(data.pop(asset))) as atlas:
                atlas.save(out, format='TIFF')
            data[asset.with_suffix('.tif')] = out.getvalue()
    data[GDT] = data[GDT].replace(b'.tga"', b'.tif"')
    data[GDT] = combine_gdt(base.read_text(encoding='utf-8-sig'), data[GDT].decode()).encode()
    data[MOD/SCRIPT] = add_starting_rifle(script.read_text(encoding='utf-8-sig')).encode()
    return data


def stage(root, data, manifest_path=MANIFEST):
    manifest = root/manifest_path
    old = json.loads(manifest.read_text()) if manifest.is_file() else {}
    if manifest.parent.exists() and not manifest.is_file():
        raise FileExistsError(f'Preserving untracked mod directory {manifest.parent}')
    verify_and_write(root,data,old)
    manifest.write_text(json.dumps({p.as_posix():hashlib.sha256(v).hexdigest() for p,v in data.items()}, indent=2))


def verify_and_write(root,data,previous):
    for rel,content in data.items():
        target = root/rel
        if not target.resolve().is_relative_to(root.resolve()):
            raise ValueError(f'Path outside selected root: {target}')
        if target.exists():
            existing = target.read_bytes()
            if existing != content and hashlib.sha256(existing).hexdigest()!=previous.get(rel.as_posix()):
                raise FileExistsError(f'Preserving existing edits to {target}')
    for rel,content in data.items():
        target = root/rel
        target.parent.mkdir(exist_ok=True,parents=True)
        if not target.exists() or target.read_bytes()!=content:
            target.write_bytes(content)


def compile_mod(tools, mod=MOD, verify=None):
    env = dict(os.environ, TA_GAME_PATH=str(tools)+os.sep, TA_TOOLS_PATH=str(tools)+os.sep,
               TA_LOCAL_ASSET_CACHE=str(tools/'share/assetconvert')+os.sep)
    linker = tools/'bin/linker_modtools.exe'
    log = ROOT/'build-logs'
    if mod != MOD:
        log /= mod.name
    log.mkdir(parents=True, exist_ok=True)
    def run(cmd, phase):
        result = subprocess.run(cmd, cwd=tools, env=env, capture_output=True)
        output = result.stdout + b'\n' + result.stderr
        (log/(phase+'.log')).write_bytes(output)
        print(output.decode(errors='replace')[-1600:])
        if result.returncode or re.search(rb'(?im)^\s*(?:\^1|error:|error\[|fatal error|unrecoverable error)',output):
            raise RuntimeError(f'{phase} failed. See {log}')
        return output.decode(errors='replace')
    run([tools/'gdtdb/gdtdb.exe','/update'],'gdtdb')
    for phase in ('core_mod','zm_mod'):
        file = tools/mod/'zone'/(phase+'.ff')
        before = file.stat().st_mtime_ns if file.exists() else None
        output = run([linker,'-language','english','-fs_game',mod.name,'-modsource',phase],phase)
        cached = re.search(rf'Linking "{phase}" .*: unchanged\.\.\.done:', output)
        if not file.exists() or not file.stat().st_size or (file.stat().st_mtime_ns == before and not cached):
            raise RuntimeError(f'No fresh fastfile at {file}. Inspect {log}.')
    (verify or verify_zone)(tools/mod)


def verify_zone(mod):
    assets = (mod/'zone_source/all/assetlist/zm_mod.csv').read_text().splitlines()
    required = {'weapon,fd_relay18','xmodel,fd_relay18_view','xmodel,fd_relay18_world',
                'xanim,vm_ap9_reload','xanim,vm_ap9_reload_empty',
                'scriptparsetree,scripts/zm/gametypes/_clientids.gsc','impactsoundstable,fd_elite_impact'}
    required.update('image,fd_relay18_'+suffix for suffix in 'cgns')
    required.update('tracer,fd_'+kind for kind in ('elite','light','mega'))
    missing = required.difference(assets)
    if missing:
        raise RuntimeError('Missing linked assets: '+', '.join(sorted(missing)))
    bank = mod/'zone/snd/all/zm_mod.all.sabl'
    with bank.open('rb') as stream:
        header = stream.read(24)
    count = len(list((ROOT/'bo3/sound_assets/fd').glob('*.wav')))
    if header[:4] != b'2UX#' or int.from_bytes(header[20:24],'little') != count:
        raise RuntimeError(f'Expected {count} sound entries in {bank}')
    if not (mod/'zone/zm_mod.xpak').stat().st_size:
        raise RuntimeError('Empty Zerk texture package')
    print(f'Checked {len(required)} asset references and {count} sound entries.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--tools', type=Path)
    parser.add_argument('--game', type=Path,default=DEFAULT)
    parser.add_argument('--action',choices=['check','stage','link'],default='check')
    args = parser.parse_args()
    game = args.game.resolve()
    roots = [args.tools.resolve()] if args.tools else [game,game.with_name(game.name+' 455130')]
    tools = next((r for r in roots if (r/'bin/linker_modtools.exe').is_file()),None)
    if not tools:
        raise FileNotFoundError('Steam Mod Tools (455130) linker missing under '+', '.join(map(str,roots)))
    if not (tools/'gdtdb/gdtdb.exe').is_file():
        raise FileNotFoundError(tools/'gdtdb/gdtdb.exe')
    data = plan(tools)
    print(f'{len(data)} inputs ready under {tools}')
    if args.action == 'check':
        return
    if args.action == 'link' and not (game/'BlackOps3.exe').is_file():
        raise FileNotFoundError(game/'BlackOps3.exe')
    stage(tools,data)
    if args.action == 'link':
        compile_mod(tools)
        if game != tools:
            zone = tools/MOD/'zone'
            files = {p.relative_to(tools):p.read_bytes() for p in zone.rglob('*') if p.is_file()}
            stage(game,files,MOD/'fd-installed.json')
        print('Linked both zones. Select fd_relay in the Mods menu.')


if __name__ == '__main__':
    try:
        main()
    except (OSError,RuntimeError,ValueError) as error:
        sys.exit(str(error))
