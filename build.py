"""Stage an isolated mod from the player's installed tools. No stock files are replaced."""
import argparse
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import wave as wavmodule
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT = Path(os.getenv('ProgramFiles(x86)', 'C:/Program Files (x86)')) / 'Steam/steamapps/common/Call of Duty Black Ops III'
MOD = Path('mods/fd_relay')
MANIFEST = MOD / 'fd-sources.json'
GDT = Path('source_data/fd_relay.gdt')
SWAP_TEST = 'fd_swap_test'
TEDDY = 'fd_teddy'
FLUFF = 'fd_fluff'
# plush/limbs.py cuts these from the bear: worn by the zombie, or thrown when a limb comes off.
PARTS = ('body','head','torso','torso_rarmoff','torso_larmoff','legs','legs_rlegoff','legs_llegoff',
         'loose_head','loose_larm','loose_rarm','loose_lleg','loose_rleg')
SCRIPT = Path('scripts/zm/gametypes/_clientids.gsc')
CLIENT = Path('scripts/zm/_zm_ffotd.csc')
PLUSH_SOUNDS = {  # stock sound: ours
    'zmb_zombie_head_gib':'fd_fluff_limb', 'zmb_death_gibs':'fd_fluff_limb', 'zmb_vocals_zombie_death':'fd_fluff_death',
    'prj_bullet_impact_headshot_helmet_nodie_2d':'fd_fluff_head'}  # the wet splash of every killing headshot
VOICE = 'zmb_vocals_zombie_'  # groans
PLUSH_SOUNDS.update({VOICE+kind:'fd_bear_walk' for kind in ('ambient','ambient_loud','crawler','teardown','taunt',*(f'taunt_v{i}' for i in range(1,10)))})
PLUSH_SOUNDS.update({VOICE+kind:'fd_bear_run' for kind in ('sprint','close','pain','electrocute')})
PLUSH_SOUNDS.update({name:'fd_bear_attack' for name in (VOICE+'attack_melee',VOICE+'behind','zmb_attack_fast','zmb_attack_med','zmb_attack_slow','zmb_attack_slow_low')})
ALIASES = Path('share/raw/sound/aliases/fd_relay.csv')
MOVES = ROOT/'plush/moves'  # plush/moves.py makes these: a waddle and a hug under the stock names
STUFFING = ('fd/fx_stuffing_burst', 'fd/fx_stuffing_puff')
BLOOD = dict(line.split() for line in (ROOT/'tools/blood.txt').read_text().splitlines()[1:])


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


def swap_test_gdt(stock):
    """Stand-in for a plushie: the stock zombie body under our own name, painted with the Relay material."""
    body = re.search(r'"c_zom_der_zombie_body1" \( "xmodel\.gdf" \)\s*\{([^{}]*)\}', stock)
    if not body or body[1].count('"skinOverride" ""') != 1:
        raise ValueError('Cannot find the stock zombie body')
    parts = ('body1', 'body1_chest', 'gear_mp40pouch')
    paint = ''.join(rf'mtl_c_zom_der_zombie_{part} fd_relay18\r\n' for part in parts)
    # The stock gore flag would move the model into the English-only zone.
    data = body[1].replace('"skinOverride" ""', f'"skinOverride" "{paint}"').replace('"japaneseUnsafe" "1"', '"japaneseUnsafe" "0"')
    return f'{{\n\t"{SWAP_TEST}" ( "xmodel.gdf" )\n\t{{{data}}}\n}}\n'


def models(zombie):
    return [f'{TEDDY}_{part}' for part in PARTS] if zombie == TEDDY else [zombie]


def parts_gdt(custom):
    """The bear's own settings again for every part, and its fur settings again for the fluff."""
    def entry(name, kind):
        body = re.search(rf'"{name}" \( "{kind}\.gdf" \)\s*\{{([^{{}}]*)\}}', custom)
        if not body:
            raise ValueError(f'Cannot find {name} in {GDT}')
        return body[1]
    text = ''
    for name, kind in [(f'{TEDDY}_{s}', 'image') for s in 'cgns'] + [(TEDDY, 'material')]:
        text += f'\t"{name.replace(TEDDY, FLUFF)}" ( "{kind}.gdf" )\n\t{{{entry(name, kind).replace(TEDDY, FLUFF)}}}\n'
    whole = entry(TEDDY, 'xmodel')
    for name in models(TEDDY):
        data = whole.replace(TEDDY+'.xmodel_bin', name+'.xmodel_bin')
        if 'loose_' in name:  # a thrown limb bounces and needs simple collision, like the stock ones
            data = re.sub(r'\t*"(hitBoxModel|usage_zombie_body)" "[^"]*"\r?\n', '', data)
            data += '\t"physicsPreset" "gib"\n\t\t"BulletCollisionLOD" "LOD7"\n' + ''.join(
                f'\t\t"autogenLod{i}" "1"\n\t\t"autogenLod{i}Percent" "{p}"\n' for i, p in ((4, 8), (5, 4), (6, 2), (7, 1))) + '\t'
        text += f'\t"{name}" ( "xmodel.gdf" )\n\t{{{data}}}\n'
    return '{\n'+text+'}\n'


def move_assets(tools):
    """Every stock animation that plays one of the bear's files. A few stock names share one file."""
    ours = {p.stem.lower() for p in MOVES.glob('*.XANIM_BIN')}
    if not ours:
        raise FileNotFoundError(f'No bear moves in {MOVES}. Run plush/moves.py first.')
    text = (tools/'xanim_export/t7_ai_zombie.gdt').read_text(encoding='utf-8-sig', errors='replace')
    found = [(name, file.lower()) for name, file in re.findall(
        r'(?m)^\t"(\w+)" \( "xanim\.gdf" \)\s*\{[^{}]*"filename" "ai\\+zombie\\+(\w+)\.XANIM_BIN"', text, re.I) if file.lower() in ours]
    unknown = ours.difference(file for _, file in found)
    if unknown:
        raise ValueError('No stock animation uses: '+', '.join(sorted(unknown)))
    return sorted(name for name, _ in found)


def close_view(view):
    """Take the mirror folder apart. A junction loses only its link, never what it points to."""
    for path in list(view.iterdir()):
        if os.lstat(path).st_reparse_tag:
            os.rmdir(path)
        elif path.is_dir():
            close_view(path)
        else:
            path.unlink()
    view.rmdir()


def open_view(tools, view):
    """A mirror of the Mod Tools in which the stock walks and attacks are the bear's.

    The asset database refuses a second animation with a stock name, and the linker does not look for one in the mod.
    So the linker gets links to the real tools, with our files in place of a few of them. The originals stay as they are."""
    ours = {p.name.lower(): p for p in MOVES.glob('*.XANIM_BIN')}

    def mirror(source, target, real):
        target.mkdir()
        for path in source.iterdir():
            if path == view:
                continue
            if real and path.name.lower() == real[0]:
                mirror(path, target/path.name, real[1:])
            elif path.is_dir():
                subprocess.run(['cmd', '/d', '/c', 'mklink', '/J', str(target/path.name), str(path)], check=True, capture_output=True)
            elif real or path.name.lower() not in ours:
                os.link(path, target/path.name)

    if view.exists():
        close_view(view)
    mirror(tools, view, ['xanim_export', 'ai', 'zombie'])
    for name, path in ours.items():
        (view/'xanim_export/ai/zombie'/name).write_bytes(path.read_bytes())


def add_starting_rifle(source, test=None, zombie=None):
    anchor = re.compile(r'(?m)^([ \t]*)callback::on_connect\(\s*&on_player_connect\s*\);[ \t]*$')
    if (len(anchor.findall(source)) != 1 or '#namespace clientids;' not in source
            or 'function __init__()' not in source or 'fd_first_spawn' in source):
        raise ValueError('Unrecognized Zombies client registration. Original files unchanged.')
    hooks = ['fd_first_spawn'] + ['fd_test_spawned']*bool(test)
    calls = [f'callback::on_spawned( &{h} );' for h in hooks] + ['fd_zombies_init();']*bool(zombie)
    source = anchor.sub(r'\g<0>'+''.join(rf'\n\1{c}' for c in calls), source)
    extra = (ROOT/'tools/testmode.gsc').read_text().replace('FD_TEST_MODE', test) if test else ''
    using = '#using scripts\\zm\\_zm_weapons;\n'
    if test:
        using += '#using scripts\\shared\\ai\\systems\\gib;\n#using scripts\\zm\\_zm_spawner;\n'
    if test or zombie:
        using += '#using scripts\\shared\\ai\\zombie_utility;\n'
    if zombie:
        using += '#using scripts\\shared\\spawner_shared;\n'
        assets = [('model', m) for m in models(zombie)] + [('fx', fx) for fx in STUFFING]
        precache = ''.join(f'#precache( "{kind}", "{name}" );\n' for kind, name in assets)
        source = source.replace('#namespace clientids;', precache+'\n#namespace clientids;')
        extra += (ROOT/'tools/zombies.gsc').read_text().replace('FD_ZOMBIE_MODEL', zombie)
        extra += (ROOT/'tools/stuffing.gsc').read_text()
    return using+source+'\n'+(ROOT/'tools/register.gsc').read_text()+extra


def client_script(stock, test=None, zombie=None):
    """The stock client hook is empty. Refuse to replace one that is not."""
    if re.sub(r'\s', '', stock) != '#namespacezm_ffotd;functionmain_start(){}functionmain_end(){}':
        raise ValueError(f'{CLIENT} is no longer empty. Merge tools/client.csc by hand.')
    names = ['client.csc', 'stuffing.gsc'] + ['testmode.csc']*bool(test)
    return ''.join((ROOT/'tools'/name).read_text() for name in names).replace('FD_ZOMBIE_MODEL', zombie or '')


def pitch(i):
    return round(400*1.1**i)


def tone(i):
    """A beep whose pitch tells which stock sound played."""
    wave = array('h', (round(9000*math.sin(2*math.pi*pitch(i)*n/48000)) for n in range(14400)))
    out = io.BytesIO()
    with wavmodule.open(out, 'wb') as file:
        file.setparams((1, 2, 48000, 0, 'NONE', ''))
        file.writeframes(wave.tobytes())
    return out.getvalue()


def plan(tools, test=None, zombie=None, tones=()):
    from PIL import Image
    base = tools/'source_data/smg_standard.gdt'
    script = tools/'share/raw'/SCRIPT
    if not (base.is_file() and script.is_file()):
        raise FileNotFoundError(f'BO3 Mod Tools required. Expected {base} and {script}')
    data = {p.relative_to(ROOT/'bo3'):p.read_bytes() for p in (ROOT/'bo3').rglob('*') if p.is_file()}
    for name in ('view.XMODEL_BIN','world.XMODEL_BIN','c.tga','g.tga','s.tga','n.tga'):
        file = 'fd_relay18_'+name
        data[Path('model_export/fd')/file] = (ROOT/'rifle'/file).read_bytes()
    if zombie == TEDDY:
        for name in ('.XMODEL_BIN','_c.tga','_g.tga','_s.tga','_n.tga'):
            data[Path('model_export/fd')/(TEDDY+name)] = (ROOT/'plush'/(TEDDY+name)).read_bytes()
        for file in [m+'.XMODEL_BIN' for m in models(TEDDY)] + [f'{FLUFF}_{s}.tga' for s in 'cgns']:
            data[Path('model_export/fd')/file] = (ROOT/'plush'/file).read_bytes()
    for asset in list(data):
        if asset.suffix == '.tga':
            out = io.BytesIO()
            with Image.open(io.BytesIO(data.pop(asset))) as atlas:
                atlas.save(out, format='TIFF')
            data[asset.with_suffix('.tif')] = out.getvalue()
    if zombie == TEDDY:
        data[Path('source_data/fd_teddy_parts.gdt')] = parts_gdt(data[GDT].decode()).replace('.tga"', '.tif"').encode()
    data[GDT] = data[GDT].replace(b'.tga"', b'.tif"')
    data[GDT] = combine_gdt(base.read_text(encoding='utf-8-sig'), data[GDT].decode()).encode()
    data[MOD/SCRIPT] = add_starting_rifle(script.read_text(encoding='utf-8-sig'), test, zombie).encode()
    if zombie:
        moves = move_assets(tools) if zombie == TEDDY else []
        zone = MOD/'zone_source/zm_mod.zone'
        lines = data[zone].decode().splitlines() + [f'scriptparsetree,{CLIENT.as_posix()}', *('fx,'+fx for fx in (*STUFFING, *BLOOD)), *('xmodel,'+m for m in models(zombie)), *('xanim,'+a for a in moves), '']
        rows = data[ALIASES].decode().splitlines()
        rows += [stock+row[len(ours):] for stock, ours in PLUSH_SOUNDS.items() if stock not in tones for row in rows if row.startswith(ours+',')]
        shape = next(row for row in rows if row.startswith('fd_fluff_limb,'))
        for i, name in enumerate(tones):
            data[Path(f'sound_assets/fd/tone_{i}.wav')] = tone(i)
            rows.append(shape.replace('fd_fluff_limb,', name+',', 1).replace('fluff_limb_1.wav', f'tone_{i}.wav'))
        data[ALIASES] = '\r\n'.join([*rows, '']).encode()
        stock = (tools/'share/raw'/CLIENT).read_text(encoding='utf-8-sig')
        data[MOD/CLIENT] = client_script(stock, test, zombie).encode()
        for name, kind in BLOOD.items():  # same name inside the mod, so stock guns puff stuffing too
            data[MOD/'fx'/(name+'.efx')] = data[Path(f'share/raw/fx/fd/fx_stuffing_{kind}.efx')]
        data[zone] = '\r\n'.join(lines).encode()
    if zombie == SWAP_TEST:
        stock = (tools/'model_export/t7_characters_zombie.gdt').read_text(encoding='utf-8-sig')
        data[Path('source_data')/(SWAP_TEST+'.gdt')] = swap_test_gdt(stock).encode()
    return data


def stage(root, data, manifest_path=MANIFEST):
    manifest = root/manifest_path
    old = json.loads(manifest.read_text()) if manifest.is_file() else {}
    if (root/MOD).exists() and not manifest.is_file():
        raise FileExistsError(f'Preserving untracked mod directory {root/MOD}')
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


def compile_mod(tools, zombie=None, tones=()):
    def env(root):
        return dict(os.environ, TA_GAME_PATH=str(root)+os.sep, TA_TOOLS_PATH=str(root)+os.sep,
                    TA_LOCAL_ASSET_CACHE=str(tools/'share/assetconvert')+os.sep)
    log = ROOT/'build-logs'
    log.mkdir(exist_ok=True)
    def run(cmd, phase, root=tools, one_core=False):
        if one_core:  # snd_convert.exe fails at random when it converts files in parallel
            cmd = f'cmd /d /c start "" /b /wait /affinity 1 {subprocess.list2cmdline(map(str,cmd))}'
        result = subprocess.run(cmd, cwd=root, env=env(root), capture_output=True)
        output = result.stdout + b'\n' + result.stderr
        (log/(phase+'.log')).write_bytes(output)
        print(output.decode(errors='replace')[-1600:])
        if result.returncode or re.search(rb'(?im)^\s*(?:\^1|error:|error\[|fatal error|unrecoverable error)',output):
            raise RuntimeError(f'{phase} failed. See {log}')
        return output.decode(errors='replace')
    run([tools/'gdtdb/gdtdb.exe','/update'],'gdtdb')
    view = tools/'fd_relay_view'
    try:
        if zombie == TEDDY:
            open_view(tools, view)
        for phase in ('core_mod','zm_mod'):
            root = view if zombie == TEDDY and phase == 'zm_mod' else tools
            file = tools/MOD/'zone'/(phase+'.ff')
            before = file.stat().st_mtime_ns if file.exists() else None
            output = run([root/'bin/linker_modtools.exe','-language','english','-fs_game','fd_relay','-modsource',phase],phase,root,one_core=True)
            cached = re.search(rf'Linking "{phase}" .*: unchanged\.\.\.done:', output)
            if not file.exists() or not file.stat().st_size or (file.stat().st_mtime_ns == before and not cached):
                raise RuntimeError(f'No fresh fastfile at {file}. Inspect {log}.')
    finally:
        if view.exists():
            close_view(view)
    verify_zone(tools/MOD, zombie, tones, move_assets(tools) if zombie == TEDDY else ())


def verify_zone(mod, zombie=None, tones=(), moves=()):
    assets = (mod/'zone_source/all/assetlist/zm_mod.csv').read_text().splitlines()
    required = {'weapon,fd_relay18','xmodel,fd_relay18_view','xmodel,fd_relay18_world',
                'xanim,vm_ap9_reload','xanim,vm_ap9_reload_empty',
                'scriptparsetree,scripts/zm/gametypes/_clientids.gsc','impactsoundstable,fd_elite_impact'}
    required.update('image,fd_relay18_'+suffix for suffix in 'cgns')
    required.update('tracer,fd_'+kind for kind in ('elite','light','mega'))
    if zombie:
        required.update({*('xmodel,'+m for m in models(zombie)), f'scriptparsetree,{CLIENT.as_posix()}', *('fx,'+fx for fx in (*STUFFING, *BLOOD))})
    required.update('xanim,'+a for a in moves)
    missing = required.difference(assets)
    if missing:
        raise RuntimeError('Missing linked assets: '+', '.join(sorted(missing)))
    bank = mod/'zone/snd/all/zm_mod.all.sabl'
    with bank.open('rb') as stream:
        header = stream.read(24)
    count = len(list((ROOT/'bo3/sound_assets/fd').glob('*.wav'))) + len(tones)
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
    parser.add_argument('--test',nargs='?',const='view',choices=['view','limbs','gore','show','extras','pose','demo','moves'],
                        help='include tools/testmode.gsc; never release this build')
    parser.add_argument('--zombie-model',type=str.lower,help=f'xmodel that replaces every normal zombie: {TEDDY}, or {SWAP_TEST} for a painted stand-in')
    parser.add_argument('--tones',type=str.split,default=[],help='test builds: stock sound names, each replaced by a beep of its own pitch, to find out which one plays')
    args = parser.parse_args()
    if args.tones and not (args.test and args.zombie_model):
        parser.error('--tones needs --test and --zombie-model')
    if args.zombie_model and not re.fullmatch(r'\w+', args.zombie_model):
        parser.error('--zombie-model must be an xmodel name')
    game = args.game.resolve()
    roots = [args.tools.resolve()] if args.tools else [game,game.with_name(game.name+' 455130')]
    tools = next((r for r in roots if (r/'bin/linker_modtools.exe').is_file()),None)
    if not tools:
        raise FileNotFoundError('Steam Mod Tools (455130) linker missing under '+', '.join(map(str,roots)))
    if not (tools/'gdtdb/gdtdb.exe').is_file():
        raise FileNotFoundError(tools/'gdtdb/gdtdb.exe')
    data = plan(tools, args.test, args.zombie_model, args.tones)
    for i, name in enumerate(args.tones):
        print(f'{pitch(i)} Hz {name}')
    print(f'{len(data)} inputs ready under {tools}')
    if args.action == 'check':
        return
    if args.action == 'link' and not (game/'BlackOps3.exe').is_file():
        raise FileNotFoundError(game/'BlackOps3.exe')
    stage(tools,data)
    if args.action == 'link':
        compile_mod(tools, args.zombie_model, args.tones)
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
