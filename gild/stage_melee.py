"""Stage the Gild materials and selected melee models for BO3 Mod Tools."""
import argparse
import math
import shutil
import sys
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.build'))
from PyCoD import xmodel

SHELL = 'fd_gild_shell'
TRIM = 'zk_gild_inlay'
STONE, ONYX, RUBBER, GRAPHITE, GOLD, PRINT, IVORY = range(7)
# Tile order follows the two exporters' independently sorted material lists.
PALETTE = {
    'rail': (STONE, GOLD, ONYX, RUBBER, GOLD, ONYX, GRAPHITE, STONE, ONYX, IVORY, GOLD, GOLD),
    'ripper': (STONE, ONYX, GRAPHITE, ONYX, PRINT, ONYX, STONE, ONYX, ONYX, RUBBER, GOLD, GOLD),
}


def local_point(kind, part, point):
    """Return a common projection space for the separately posed view and world meshes."""
    x, y, z = point
    world = part == 'world'
    if kind == 'ripper':
        return .26-x, -y if world else y, (z if world else -z)-6.45
    if world:
        a = math.radians(119.4)
        c, s = math.cos(a), math.sin(a)
        x, z = x-.676, z-3.059
        return c*x-s*z, y, s*x+c*z
    return point


def marble(kind, point):
    x, y, z = point
    if kind == 'rail':
        # Follow the channel, with a fork just clear of the guard.
        u = 1.34*(x-6.4) + 4.6 + .24*y
        v = 1.45*z + 3.74 + .14*(x-6.4) + .29*y
    else:
        # Continue through the overlapping cheeks and down the blade.
        u = 1.55*(x+3.65) + 4.6 + .21*y
        v = 1.45*(z-2.55) + 3.55 + .32*y
    uv = ((u+10)/32, (10-v)/16)
    if not all(.003 < t < .997 for t in uv):
        raise ValueError(f'{kind} projection outside the flow tile at {point}')
    return uv


def paint(model, kind, part):
    if [m.name for m in model.materials] != ['zk_'+kind]:
        raise ValueError('Expected an unpainted melee export')
    model.materials = [xmodel.Material(name, 'Phong', {'color': name+'_c.tif'})
                       for name in (SHELL, TRIM)]
    seen = set()
    forward = kind == 'ripper' and part == 'view'
    for mesh in model.meshes:
        points = [local_point(kind, part, v.offset) for v in mesh.verts]
        for f in mesh.faces:
            tiles = {int(c.uv[0]*4)+4*int(c.uv[1]*4) for c in f.indices}
            if len(tiles) != 1:
                raise ValueError('Face spans multiple palette tiles')
            tile = tiles.pop()
            seen.add(tile)
            role = PALETTE[kind][tile]
            if kind == 'ripper' and tile == 6 and points[f.indices[0].vertex][2] < -8:
                role = IVORY
            f.material_id = int(role != STONE)
            for c in f.indices:
                if role == STONE:
                    c.uv = marble(kind, points[c.vertex])
                else:
                    u, v = c.uv
                    c.uv = (u + (role%4 - tile%4)/4, v + (role//4 - tile//4)/4)
                if forward:
                    x, y, z = c.normal
                    c.normal = (-x, y, -z)
        if forward:
            for vertex in mesh.verts:
                x, y, z = vertex.offset
                vertex.offset = (-x-.35, y-.1, 2.55-z)
    if seen != set(range(len(PALETTE[kind]))):
        raise ValueError(f'{kind} {part} material layout changed')


def stage(kind, dest, repaint=False):
    source = ROOT / {'rail': 'knife', 'ripper': 'hatchet'}[kind]
    assets = source / 'gild'
    shared = ROOT / 'gild'
    if not assets.is_dir():
        raise FileNotFoundError(f'Missing {assets} on this branch')
    models = dest / 'model_export/zk_gild'
    gdts = dest / 'source_data'
    models.mkdir(parents=True, exist_ok=True)
    gdts.mkdir(exist_ok=True)
    for path in (shared / 'fd_gild_shared.gdt', shared / 'zk_gild_inlay.gdt',
                 assets / f'zk_{kind}_gild.gdt'):
        shutil.copyfile(path, gdts / path.name)
    for folder in ('fd', 'zk_gild'):
        textures = dest / 'texture_assets' / folder
        textures.mkdir(parents=True, exist_ok=True)
        for path in (shared / folder).glob('*.tga'):
            with Image.open(path) as atlas:
                tifffile.imwrite(textures / (path.stem + '.tif'), np.asarray(atlas), photometric='rgb')
    for part in ('view', 'world'):
        name = f'zk_{kind}_gild_{part}.XMODEL_BIN'
        if repaint:
            model = xmodel.Model.FromFile_Bin(str(source / f'zk_{kind}_{part}.XMODEL_BIN'))
            paint(model, kind, part)
            model.WriteFile_Bin(str(models / name), version=6)
        else:
            shutil.copyfile(assets / name, models / name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=PALETTE)
    parser.add_argument('output', type=Path)
    parser.add_argument('--repaint', action='store_true', help='Project Gild onto the raw exports again')
    args = parser.parse_args()
    stage(args.kind, args.output, args.repaint)
