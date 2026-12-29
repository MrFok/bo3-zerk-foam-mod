"""Stage an isolated mod from the player's installed tools. No stock files are replaced."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
DEFAULT = Path(os.getenv('ProgramFiles(x86)', 'C:/Program Files (x86)')) / 'Steam/steamapps/common/Call of Duty Black Ops III'
MOD = Path('mods/fd_relay')
MANIFEST = MOD / 'fd-sources.json'
GDT = Path('source_data/fd_relay.gdt')
ALIASES = Path('share/raw/sound/aliases/fd_relay.csv')
FOLEY = Path('sound_assets/fd/bo2')
MODELS = ROOT/'rifle/relay24'
HAMR = ROOT/'.build/hamr/Skye_BO2_HAMR.zip'
GALIL = ROOT/'.build/bo2galil/Skye_BO2_Galil.zip'
SCRIPT = Path('scripts/zm/gametypes/_clientids.gsc')


def combine_gdt(stock, custom, *, relay_transfer=None):
    base = re.search(r'"smg_standard_mp"\s*\(\s*"bulletweapon.gdf"\s*\)\s*\{([^{}]*)\}',stock)
    child = re.compile(r'"(fd_relay18(?:_upgraded)?)"\s*\[\s*"smg_standard_mp"\s*\]\s*\{([^{}]*)\}')
    if not base or sorted(m[1] for m in child.finditer(custom)) != ['fd_relay18', 'fd_relay18_upgraded']:
        raise ValueError('Cannot match the AP9 template and Relay weapon')
    key_value = re.compile(r'^\s*"(\w+)"\s+("(?:\\.|[^"\\])*")\s*$', re.M)
    values = dict(key_value.findall(base[1]))
    if values.get('reloadAnim') != '"vm_ap9_reload"' or values.get('reloadEmptyAnim') != '"vm_ap9_reload_empty"':
        raise ValueError('Unsupported weapon animation set')
    for key in values:
        if key.startswith('acv_') or key in ('camo','cacAttachmentsXCam','weaponIconXCam'):
            values[key] = '""'
    if not all(k in values for k in ('gunModel','tracerType','fireSoundPlayer','clipSize')):
        raise ValueError('Incomplete stock weapon data')
    def expand(match):
        attrs = {**values, **dict(key_value.findall(match[2]))}
        if relay_transfer and match[1] == 'fd_relay18':
            for key, seconds in relay_transfer.items():
                attrs[key] = f'"{seconds}"'
        data = ''.join(f'\t\t"{k}" {v}\n' for k,v in attrs.items())
        return f'"{match[1]}" ( "bulletweapon.gdf" )\n\t{{\n{data}\t}}'
    return child.sub(expand, custom)


def add_starting_rifle(source):
    anchor = re.compile(r'(?m)^([ \t]*)callback::on_connect\(\s*&on_player_connect\s*\);[ \t]*$')
    if (len(anchor.findall(source)) != 1 or '#namespace clientids;' not in source
            or 'function __init__()' not in source or 'fd_first_spawn' in source):
        raise ValueError('Unrecognized Zombies client registration. Original files unchanged.')
    source = anchor.sub(r'\g<0>\n\1callback::on_spawned( &fd_first_spawn );', source)
    return '#using scripts\\zm\\_zm_weapons;\n'+source+'\n'+(ROOT/'tools/register.gsc').read_text()


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def unit(v):
    length = math.hypot(*v)
    return tuple(x/length for x in v)


def fit_drum(animation):
    tracks = {part.name.lower(): i for i, part in enumerate(animation.parts)}
    wrist, clip = tracks['j_wrist_le'], tracks['tag_clip']
    # Wrist-local tag_clip pose with the thumb on the side pad and the fingers
    # around the front cover. AP9 exchanges magazines off screen at frame 28.
    grip = (3.610, -.323, -4.645)
    forward = (.561921, .221703, .796891)
    side = (-.066048, -.948320, .310369)
    # Roll the feed tower into line before the upward push finishes at 47.
    release = {43: .10, 44: .35, 45: .66, 46: .94}
    for i in range(28, 47):
        parts = animation.frames[i].parts
        hand, mag = parts[wrist], parts[clip]

        def rotate(vector):
            return tuple(sum(a*b for a,b in zip(column, vector)) for column in zip(*hand.matrix))

        def blend(a, b, t):
            return tuple(x+(y-x)*t for x,y in zip(a,b))

        turn = release.get(i, 0)
        held = tuple(a+b for a,b in zip(hand.offset, rotate(grip)))
        mag.offset = blend(held, mag.offset, turn*turn)
        x = unit(blend(rotate(forward), mag.matrix[0], turn))
        y = blend(rotate(side), mag.matrix[1], turn)
        z = unit(cross(x,y))
        mag.matrix = [x, cross(z,x), z]
    animation.notes = []


def drum_reloads(tools):
    sys.path.insert(0, str(ROOT/'.build'))
    from PyCoD import xanim
    source = tools/'xanim_export/t7_viewmodels/ap9'
    data = {}
    with tempfile.TemporaryDirectory() as folder:
        for action, length in (('reload', 69), ('reload_empty', 84)):
            anim = xanim.Anim.FromFile_Bin(str(source/f'vm_ap9_{action}.XANIM_BIN'))
            if anim.framerate != 30 or len(anim.frames) != length:
                raise ValueError(f'Unexpected AP9 {action} timing')
            fit_drum(anim)
            path = Path(folder)/f'fd_relay18_upgraded_{action}.XANIM_BIN'
            anim.WriteFile_Bin(str(path), version=anim.version)
            data[Path('xanim_export/fd')/path.name] = path.read_bytes()
    return data


def add_reload_audio(data, rig, archive):
    """Restore only the verified pack's first-person reload events."""
    from tools.foam import fields

    donor = rig.donor.lower()
    root = f'Skye_BO2_{rig.donor}'
    prefix = f'wpn_t6_{donor}_'
    gdt = data[GDT].decode().replace('\r\n', '\n')
    rows = io.StringIO(newline='')
    writer = csv.DictWriter(rows, fieldnames=next(csv.reader(data[ALIASES].decode().splitlines())))
    with ZipFile(archive) as source:
        definitions = source.read(f'{root}/source_data/skye_t6_{donor}.gdt').decode('utf-8-sig')
        for action in rig.frames:
            name = f'am_t6_{donor}_{action}'
            block = re.search(rf'"{name}"\s*\(\s*"xanim.gdf"\s*\)\s*\{{([^{{}}]*)\}}', definitions)
            notes = dict(re.findall(r'"customnote(\d+\w+)"\s+"([^"]+)"', block[1])) if block else {}
            events = {}
            for i in range(16):
                if notes.get(f'{i}action') != '2D Sound':
                    break
                cue = notes[f'{i}actionparam1']
                frame = int(notes[f'{i}frame'])
                if not cue.startswith(prefix) or not 0 <= frame < rig.frames[action]:
                    raise ValueError(f'Invalid {name} sound {cue} at frame {frame}')
                alias = 'fd_' + cue.removeprefix('wpn_t6_')
                path = FOLEY / (alias + '.wav')
                if path not in data:
                    data[path] = source.read(f'{root}/sound_assets/skye_ports/t6_{donor}/foley/{cue}.wav')
                    writer.writerow(dict(Name=alias, FileSpec=str(path.relative_to('sound_assets')).replace('/', '\\'),
                                         Template='UIN_MOD', Bus='BUS_FX', Storage='loaded', PanType='2d',
                                         VolMin=86, VolMax=86, Looping='nonlooping', NeverPlayTwice='no'))
                events[f'customnote{i}action'] = '2D Sound'
                events[f'customnote{i}actionparam1'] = alias
                events[f'customnote{i}frame'] = frame
            header = f'"{rig.weapon}_{action}" ( "xanim.gdf" )\n\t{{\n'
            if not events or gdt.count(header) != 1:
                raise ValueError(f'Missing or ambiguous reload definition for {name}')
            gdt = gdt.replace(header, header + fields(events))

    # Only the local player hears the animation notes. Retain distant 3D swaps.
    start = gdt.index(f'"{rig.weapon}" ( "bulletweapon.gdf" )')
    end = gdt.index('}', start)
    weapon, cleared = re.subn(r'("reload(?:Empty)?SoundPlayer" )"fd_reload(?:_empty)?_plr"', r'\1""', gdt[start:end])
    if cleared != 2:
        raise ValueError(f'Expected two player reload sounds for {rig.weapon}')
    data[GDT] = (gdt[:start] + weapon + gdt[end:]).encode()
    data[ALIASES] += rows.getvalue().encode()


def plan(tools, model_dir=MODELS, hamr=HAMR, galil=GALIL):
    from PIL import Image
    base = tools/'source_data/smg_standard.gdt'
    script = tools/'share/raw'/SCRIPT
    if not (base.is_file() and script.is_file()):
        raise FileNotFoundError(f'BO3 Mod Tools required. Expected {base} and {script}')
    data = {p.relative_to(ROOT/'bo3'):p.read_bytes() for p in (ROOT/'bo3').rglob('*') if p.is_file()}
    for name in ('view.XMODEL_BIN','world.XMODEL_BIN','c.tga','g.tga','s.tga','n.tga'):
        file = 'fd_relay18_'+name
        data[Path('model_export/fd')/file] = (model_dir/file).read_bytes()
    for kind in ('view','world'):
        file = f'fd_relay18_upgraded_{kind}.XMODEL_BIN'
        data[Path('model_export/fd')/file] = (MODELS/file).read_bytes()
    sys.path[:0] = [str(ROOT), str(ROOT/'.build')]
    relay_transfer = None
    packs = []
    if model_dir == MODELS and galil is not None and galil.exists():
        from tools.galil import GalilRig
        rig = GalilRig()
        data.update(rig.assets(tools, galil, MODELS))
        packs.append((rig, galil))
        relay_transfer = GalilRig.transfer
        for action in ('reload', 'reload_empty'):
            source = rf't7_viewmodels\\ap9\\vm_ap9_{action}.XANIM_BIN'.encode()
            if data[GDT].count(source) != 1:
                raise ValueError(f'Expected one Relay {action} animation definition')
            data[GDT] = data[GDT].replace(source, rf'fd\\fd_relay18_{action}.XANIM_BIN'.encode())
        print('Zerk Relay-24: BO2 Galil tactical and empty reloads (Skye)')
    elif model_dir == MODELS:
        print('Zerk Relay-24: AP9 reloads (no local Galil archive selected)')
    if hamr is not None and hamr.exists():
        from tools.hamr import HamrRig
        rig = HamrRig()
        data.update(rig.assets(tools, hamr, MODELS))
        packs.append((rig, hamr))
        print('Revolter 99: BO2 HAMR tactical and empty reloads (Skye)')
    else:
        print('Revolter 99: legacy AP9 reloads (no local HAMR archive selected)')
        data.update(drum_reloads(tools))
    for asset in list(data):
        if asset.suffix == '.tga':
            out = io.BytesIO()
            with Image.open(io.BytesIO(data.pop(asset))) as atlas:
                atlas.save(out, format='TIFF')
            data[asset.with_suffix('.tif')] = out.getvalue()
    data[GDT] = data[GDT].replace(b'.tga"', b'.tif"')
    data[GDT] = combine_gdt(base.read_text(encoding='utf-8-sig'), data[GDT].decode(), relay_transfer=relay_transfer).encode()
    for rig, archive in packs:
        add_reload_audio(data, rig, archive)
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


def preview_model(content):
    sys.path.insert(0, str(ROOT/'.build'))
    from PyCoD import xmodel
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/'preview.XMODEL_BIN'
        path.write_bytes(content)
        model = xmodel.Model.FromFile_Bin(str(path))
        if model.materials[0].name == 'fd_relay04':
            return content
        model.materials[0].name = 'fd_relay04'
        for mat in model.materials[1:]:
            if mat.name.startswith('fd_relay18_'):
                mat.name = mat.name.replace('fd_relay18_', 'fd_relay04_', 1)
        model.WriteFile_Bin(str(path), version=6)
        return path.read_bytes()


def preview_plan(data,finish='stock'):
    preview = {}
    for path,content in data.items():
        if path.parent == FOLEY:
            preview[path] = content
            continue
        if path == GDT:
            start = content.index(b'"fd_relay18_c" ( "image.gdf" )')
            content = b'{\n' + content[start:]
        elif path.parts[0] not in ('mods','model_export','xanim_export') and path.name != 'fd_relay.csv':
            continue
        elif path.parts[0] == 'model_export' and not path.name.startswith('fd_relay18'):
            continue
        if path.suffix == '.XMODEL_BIN':
            content = preview_model(content)
        elif path.suffix not in ('.tif', '.XANIM_BIN'):
            content = content.replace(b'fd_relay18',b'fd_relay04').replace(b'"fd_relay"',b'"fd_relay04"').replace(b'fd_relay.csv',b'fd_relay04.csv')
        target = re.sub(r'fd_relay(?:18)?','fd_relay04',path.as_posix())
        if path.suffix == '.XANIM_BIN':
            target = target.replace('fd_relay04_reload', 'fd04_reload')
        preview[Path(target)] = content
    folder = ROOT/'studio/out/zerk_galil/game'/finish
    gdt = Path('source_data/fd_relay04.gdt')
    aliases = Path('share/raw/sound/aliases/fd_relay04.csv')
    preview[gdt] = preview[gdt].replace(b'fd_relay04_reload', b'fd04_reload')
    for action in ('reload','reload_empty'):
        name = 'fd04_'+action+'.wav'
        preview[Path('sound_assets/fd')/name] = (
            (ROOT/'bo3/sound_assets/fd'/(action+'.wav')) if finish == 'stock' else folder/name
        ).read_bytes()
        preview[aliases] = preview[aliases].replace(('fd\\'+action+'.wav').encode(),('fd\\'+name).encode())
    if finish != 'stock':
        workshop=Path('mods/fd_relay04/zone/workshop.json')
        metadata=json.loads(preview[workshop])
        metadata['Description']+=' Adapted motion from FPS AK-74m animations by Cransh, CC BY 4.0 https://sketchfab.com/3d-models/fps-ak-74m-animations-94be8385c402474cacd39bc096c6ca14 https://creativecommons.org/licenses/by/4.0/'
        preview[workshop]=json.dumps(metadata,indent=2).encode()
        for action in ('reload_empty','reload'):
            filename = 'fd04_'+action+'.XANIM_BIN'
            source = rf't7_viewmodels\\ap9\\vm_ap9_{action}.XANIM_BIN'
            preview[gdt] = preview[gdt].replace(source.encode(), rf'fd04\\{filename}'.encode())
            preview[Path('xanim_export/fd04')/filename] = (folder/filename).read_bytes()
    return preview


def compile_mod(tools,mod=MOD,finish='stock'):
    env = dict(os.environ, TA_GAME_PATH=str(tools)+os.sep, TA_TOOLS_PATH=str(tools)+os.sep,
               TA_LOCAL_ASSET_CACHE=str(tools/'share/assetconvert')+os.sep)
    linker = tools/'bin/linker_modtools.exe'
    log = ROOT/'build-logs'
    log.mkdir(exist_ok=True)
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
    verify_zone(tools/mod,finish)


def verify_zone(mod,finish='stock'):
    assets = (mod/'zone_source/all/assetlist/zm_mod.csv').read_text().splitlines()
    required = {'weapon,fd_relay18','xmodel,fd_relay18_view','xmodel,fd_relay18_world',
                'weapon,fd_relay18_upgraded','xmodel,fd_relay18_upgraded_view','xmodel,fd_relay18_upgraded_world',
                'xanim,fd_relay18_reload','xanim,fd_relay18_reload_empty',
                'xanim,fd_relay18_upgraded_reload','xanim,fd_relay18_upgraded_reload_empty',
                'scriptparsetree,scripts/zm/gametypes/_clientids.gsc','impactsoundstable,fd_elite_impact'}
    required.add('material,mc/fd_relay18_dot')
    required.update('image,fd_relay18_'+suffix for suffix in 'cgns')
    required.update('tracer,fd_'+kind for kind in ('elite','light','mega'))
    if mod.name == 'fd_relay04':
        required = {asset.replace('fd_relay18','fd_relay04') for asset in required}
        required = {asset.replace('fd_relay04_reload','fd04_reload') for asset in required}
    missing = required.difference(assets)
    if missing:
        raise RuntimeError('Missing linked assets: '+', '.join(sorted(missing)))
    bank = mod/'zone/snd/all/zm_mod.all.sabl'
    with bank.open('rb') as stream:
        header = stream.read(24)
    aliases = mod.parents[1] / ALIASES.with_name(mod.name + '.csv')
    with aliases.open(newline='') as handle:
        count = len({r['FileSpec'] for r in csv.DictReader(handle) if r['FileSpec']})
    if header[:4] != b'2UX#' or int.from_bytes(header[20:24],'little') != count:
        raise RuntimeError(f'Expected {count} sound entries in {bank}')
    if not (mod/'zone/zm_mod.xpak').stat().st_size:
        raise RuntimeError('Empty Zerk texture package')
    print(f'Checked {len(required)} asset references and {count} sound entries.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--tools', type=Path)
    parser.add_argument('--finish',choices=['stock','slide','door','heel','button'],default='stock')
    parser.add_argument('--preview04',action='store_true',help='Build alongside the existing Relay mod and its shared dart effects')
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
    model_dir = ROOT/'studio/out/zerk_galil/game'/args.finish if args.preview04 and args.finish != 'stock' else MODELS
    data = plan(tools, model_dir)
    mod = MOD
    if args.preview04:
        mod = Path('mods/fd_relay04')
        data = preview_plan(data,args.finish)
    print(f'{len(data)} inputs ready under {tools}')
    if args.action == 'check':
        return
    if args.action == 'link' and not (game/'BlackOps3.exe').is_file():
        raise FileNotFoundError(game/'BlackOps3.exe')
    stage(tools,data,mod/MANIFEST.name)
    if args.action == 'link':
        compile_mod(tools,mod,args.finish)
        if game != tools:
            zone = tools/mod/'zone'
            files = {p.relative_to(tools):p.read_bytes() for p in zone.rglob('*') if p.is_file()}
            stage(game,files,mod/'fd-installed.json')
        print(f'Linked both zones. Select {mod.name} in the Mods menu.')


if __name__ == '__main__':
    try:
        main()
    except (OSError,RuntimeError,ValueError) as error:
        sys.exit(str(error))
