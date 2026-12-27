"""Check the Relay magazine against locally installed BO3 animation tracks."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / '.build')]
from PyCoD import xanim, xmodel
from build import DEFAULT
from tools.foam import rifle


def relative_pose(parent, part):
    axes = np.array(parent.matrix)
    position = axes @ (np.array(part.offset) - parent.offset)
    return position, axes @ np.array(part.matrix).T


def check(model, animation, duration, transfer, empty):
    bones = {b.name: b for b in model.bones}
    tracks = {p.name.lower(): i for i, p in enumerate(animation.parts)}
    body, mag = 'tag_weapon', 'tag_clip'
    pivot, basis = relative_pose(bones[body], bones[mag])
    poses = [relative_pose(frame.parts[tracks[body]], frame.parts[tracks[mag]])
             for frame in animation.frames]
    displacement = np.linalg.norm(np.array([p for p, _ in poses]) - pivot, axis=1)
    rotation_error = max(np.linalg.norm(poses[i][1] - basis) for i in (0, -1))
    print(f'{len(poses)} frames, peak travel {displacement.max():.2f}, '
          f'seat error {displacement[0]:.3f} / {displacement[-1]:.3f}, '
          f'basis error {rotation_error:.3f}')
    if max(displacement[0], displacement[-1]) > .1 or rotation_error > .05:
        raise ValueError('Animation does not start and end at the magazine bind pose')
    if displacement.max() < 4:
        raise ValueError('Magazine never clears the well')
    if displacement[round((len(poses) - 1) * transfer / duration)] > 1:
        raise ValueError('Magazine not seated at the ammo transfer')
    bolt = 'tag_bolt_animate'
    if bolt not in bones:
        raise ValueError('Missing charging handle')
    stroke = [relative_pose(frame.parts[tracks[body]], frame.parts[tracks[bolt]])[0]
              for frame in animation.frames]
    travel = np.linalg.norm(np.array(stroke) - stroke[0], axis=1)
    if (travel.max() > 1) != empty or travel[-1] > .1:
        raise ValueError('Unexpected charging handle movement')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--tools', type=Path)
    args = parser.parse_args()
    tools = args.tools or (DEFAULT if (DEFAULT/'xanim_export').exists()
                           else DEFAULT.with_name(DEFAULT.name + ' 455130'))
    model = xmodel.Model.FromFile_Bin(str(ROOT/'rifle/fd_relay18_view.XMODEL_BIN'))
    folder = tools/'xanim_export/t7_viewmodels/ap9'
    weapon = rifle()
    idle = xanim.Anim.FromFile_Bin(str(folder/'vm_ap9_idle.XANIM_BIN'))
    ads = xanim.Anim.FromFile_Bin(str(folder/'vm_ap9_ads_base_up.XANIM_BIN'))
    torso = [p.name.lower() for p in ads.parts].index('tag_torso')
    grip = [p.name.lower() for p in idle.parts].index('tag_weapon')
    delta = np.subtract(ads.frames[-1].parts[torso].offset, ads.frames[0].parts[torso].offset)
    eye = -delta - idle.frames[0].parts[grip].offset
    geometry = json.loads((ROOT/'rifle/rig.json').read_text())['view']['geometry']
    for mark in ('rear_aim', 'front_aim'):
        np.testing.assert_allclose(geometry[mark][1:], eye[1:], atol=.002)
    print(f'AP9 sight line matches both sights at Z={eye[2]:.3f}')
    for action in ('reload', 'reloadEmpty'):
        path = folder/(weapon[action+'Anim']+'.XANIM_BIN')
        print(path.stem, end=' ')
        check(model, xanim.Anim.FromFile_Bin(str(path)), weapon[action+'Time'],
              weapon[action+'AddTime'], action == 'reloadEmpty')
