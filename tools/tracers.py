"""Cosmetic BO3 dart flight shared by weapon builds."""
import csv
import io
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DART_GDT = Path('source_data/fd_range.gdt')
DART_MESH = Path('model_export/fd_range/fd_dart.XMODEL_BIN')
CLEAR_IMAGE = Path('texture_assets/fd_range/transparent.tif')
RANGE_TRACERS = ('assaultrifle', 'assaultrifle_semiauto', 'shotgun', 'pistol', 'lmg')
CLIENT_SCRIPT = Path('scripts/zm/gametypes/_weaponobjects.csc')


def relay_weapons():
    with (ROOT/'tools/stock.csv').open() as file:
        names = [r['weapon'] for r in csv.DictReader(file) if r['profile'] != 'projectile']
    names.extend(('fd_relay18', 'fd_relay18_upgraded'))
    return names


def register_darts(source, anchor, callback, script, weapons=None):
    if isinstance(weapons, str):
        raise ValueError('Pass a collection of root weapon names')
    names = relay_weapons() if weapons is None else tuple(weapons)
    if not names or any(not re.fullmatch(r'[a-zA-Z0-9_]+', name) for name in names):
        raise ValueError('Expected root weapon names')
    setup = ['level.fd_dart_weapons = [];']
    setup.extend(f'level.fd_dart_weapons["{name}"] = true;' for name in names)
    setup.append(callback)
    source = anchor.sub(lambda m:m[0]+''.join('\n'+m[1]+line for line in setup),source)
    using = '#using scripts\\shared\\math_shared;'
    if using not in source:
        source = using+'\n'+source
    body = (ROOT/'tools'/script).read_text()
    if script == 'darts.csc':
        body = body.rstrip()+'\n\n'
    return '\n'.join((source,body,(ROOT/'tools/flight.gsh').read_text()))


def add_client_darts(source, weapons=None):
    anchor = re.compile(r'(?m)^([ \t]*)weaponobjects::init_shared\(\s*\);[ \t]*$')
    if len(anchor.findall(source)) != 1 or '#namespace weaponobjects;' not in source or 'fd_connect' in source:
        raise ValueError('Unrecognized Zombies weapon initialization. Original files unchanged.')
    return register_darts(source,anchor,'callback::on_localclient_connect( &fd_connect );','darts.csc',weapons)


def dart_assets(data, mod, *, tracer_overrides=()):
    from PIL import Image
    from tools.foam import image, definition
    tracer_overrides = tuple(tracer_overrides)
    if not set(tracer_overrides).issubset(RANGE_TRACERS):
        raise ValueError('Unknown stock tracer override')
    source = Path('model_export/fd')/DART_MESH.name
    if DART_MESH not in data:
        data[DART_MESH] = data.pop(source) if source in data else (ROOT/'bo3'/source).read_bytes()
    effect = Path('fx/weapon/fd_launch.efx')
    if mod/effect not in data:
        data[mod/effect] = (ROOT/'bo3/mods/fd_relay'/effect).read_bytes()
    zone = mod/'zone_source/zm_mod.zone'
    entries = ['scriptparsetree,'+CLIENT_SCRIPT.as_posix(), 'xmodel,fd_dart', 'fx,weapon/fd_launch']
    entries.extend('tracer,'+name for name in tracer_overrides)
    existing = data[zone].decode().splitlines()
    missing = [entry for entry in entries if entry not in existing]
    if missing:
        if data[zone] and not data[zone].endswith(b'\n'):
            data[zone] += b'\n'
        data[zone] += ('\n'.join(missing)+'\n').encode()
    blank = io.BytesIO()
    Image.new('RGBA', (16,16)).save(blank, format='TIFF')
    data[CLEAR_IMAGE] = blank.getvalue()
    definitions = image('fd_clear', r'texture_assets\fd_range\transparent.tif', 'effectMap')
    definitions += definition('fd_clear_mat','material',dict(template='material.template', materialCategory='Effect',
                              materialType='effect_lit_emissive_blend', surfaceType='<none>',
                              colorMap='fd_clear', alphaRevealMap='$white_reveal'))
    for name in RANGE_TRACERS:
        definitions += definition(name,'tracer',dict(configstringFileType='TRACER', type='Laser',
                                  beamWidth=0, beamLength=1, speed=26000, drawInterval=1,
                                  material='fd_clear_mat'))
    definitions += definition('fd_dart','xmodel',dict(filename=r'fd_range\fd_dart.xmodel_bin',type='rigid')).lstrip()
    data[DART_GDT] = ('{\n'+definitions+'}\n').encode()
