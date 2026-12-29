"""Check the Relay magazine against locally installed BO3 animation tracks."""
import argparse
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / '.build')]
from PyCoD import xanim, xmodel
from build import DEFAULT, MODELS, drum_reloads
from tools.foam import rifle


def relative_pose(parent, part):
    axes = np.array(parent.matrix)
    position = axes @ (np.array(part.offset) - parent.offset)
    return position, axes @ np.array(part.matrix).T


def check_scope(shell, eye):
    # Intersect the exported triangles with the horizontal plane through the ADS eye.
    xyz = np.asarray([v.offset for v in shell.verts]) - eye
    triangles = xyz[[[c.vertex for c in face.indices] for face in shell.faces]]
    next_vertex = np.roll(triangles, -1, axis=1)
    crosses = (triangles[:, :, 2] < 0) != (next_vertex[:, :, 2] < 0)
    start = triangles[crosses]
    delta = next_vertex[crosses] - start
    hits = start - delta * (start[:, 2] / delta[:, 2])[:, None]
    x, y = hits[hits[:, 0] > 0, :2].T
    angles = np.degrees(np.arctan2(y, x))
    # Reserve the central degree for the dot and its outline.
    rim = []
    for side in (-1, 1):
        edges = side * angles[side * angles > 1]
        if not edges.size or edges.min() < 8:
            raise ValueError('Revolter scope must clear 8 degrees on each side of the ADS eye')
        rim.append(edges.min())
    if np.any((np.abs(angles) <= 1) & (np.abs(angles) > 0.35)):
        raise ValueError('Revolter reticle obscures the target')
    print(f'Revolter scope spans {sum(rim):.1f} degrees horizontally in view-model space')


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
    threshold = .1 if 'tag_ext_mag_animate' in bones else 1
    if (travel.max() > threshold) != empty or travel[-1] > .1:
        raise ValueError('Unexpected charging handle movement')


def check_drum(model, source, fitted):
    tracks = {part.name.lower(): i for i, part in enumerate(source.parts)}
    clip = tracks['tag_clip']
    bone = next(b for b in model.bones if b.name == 'tag_clip')
    drum = next(mesh for mesh in model.meshes if mesh.name == 'magazine')
    surface = np.array([v.offset for v in drum.verts]) - bone.offset
    if fitted.notes or fitted.framerate != source.framerate:
        raise ValueError('Unexpected drum sound notes or timing')
    grips = []
    for i, (original, frame) in enumerate(zip(source.frames, fitted.frames, strict=True)):
        for j, (before, after) in enumerate(zip(original.parts, frame.parts, strict=True)):
            if j == clip and 28 <= i < 47:
                continue
            if before.offset != after.offset or before.matrix != after.matrix:
                raise ValueError(f'Unexpected change to {source.parts[j].name} at frame {i}')
        if 28 <= i <= 45:
            mag = frame.parts[clip]
            if i <= 42:
                offset, basis = relative_pose(frame.parts[tracks['j_wrist_le']], mag)
                grips.append(np.column_stack((basis, offset)))
            # Distal joints sit inside the fingers, farther from the cover
            # than the skin. The old AP9 grip missed both by over one unit.
            for finger, limit in (('thumb', .75), ('mid', .85)):
                joint = frame.parts[tracks[f'j_{finger}_le_3']]
                local = np.array(bone.matrix).T @ relative_pose(mag, joint)[0]
                if np.min(np.linalg.norm(surface-local, axis=1)) > limit:
                    raise ValueError(f'{finger} loses the incoming drum at frame {i}')
    np.testing.assert_allclose(grips, np.broadcast_to(grips[0],np.shape(grips)), atol=.002)


def check_arms(animation):
    tracks = {p.name.lower(): i for i, p in enumerate(animation.parts)}
    for side in ('le', 'ri'):
        joints = [tracks['j_'+joint+'_'+side] for joint in ('shoulder','elbow','wrist')]
        points = np.array([[frame.parts[j].offset for j in joints] for frame in animation.frames])
        lengths = np.linalg.norm(np.diff(points,axis=1),axis=2)
        np.testing.assert_allclose(lengths, np.broadcast_to(lengths[0],lengths.shape),atol=.001)
        np.testing.assert_allclose(points[-1],points[0],atol=.001)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--tools', type=Path)
    parser.add_argument('--model-dir',type=Path,default=MODELS)
    args = parser.parse_args()
    tools = args.tools or (DEFAULT if (DEFAULT/'xanim_export').exists()
                           else DEFAULT.with_name(DEFAULT.name + ' 455130'))
    model = xmodel.Model.FromFile_Bin(str(args.model_dir/'fd_relay18_view.XMODEL_BIN'))
    if any(mesh.name == 'spare' for mesh in model.meshes):
        donor = xmodel.Model.FromFile_Bin(str(tools/'model_export/weapons_t7/ap9_gremlin/wpn_t7_smg_ap9_skeleton.XMODEL_BIN'))
        parents = {b.name: donor.bones[b.parent].name for b in donor.bones}
        spare = next(mesh for mesh in model.meshes if mesh.name=='spare')
        bindings = {model.bones[v.weights[0][0]].name for v in spare.verts}
        if bindings != {'tag_ext_mag_animate'} or parents['tag_ext_mag_animate'] != 'tag_weapon':
            raise ValueError('Spare magazine must move independently of tag_clip')
    folder = tools/'xanim_export/t7_viewmodels/ap9'
    weapon = rifle()
    idle = xanim.Anim.FromFile_Bin(str(folder/'vm_ap9_idle.XANIM_BIN'))
    grip = [p.name.lower() for p in idle.parts].index('tag_weapon')

    def sight_line(name):
        ads = xanim.Anim.FromFile_Bin(str(folder/(name+'.XANIM_BIN')))
        torso = [p.name.lower() for p in ads.parts].index('tag_torso')
        delta = np.subtract(ads.frames[-1].parts[torso].offset, ads.frames[0].parts[torso].offset)
        if name.endswith('_down'):
            delta = -delta
        return -delta - idle.frames[0].parts[grip].offset

    eye = sight_line('vm_ap9_ads_base_up')
    models = [model]
    if args.model_dir.resolve() == MODELS:
        from PIL import Image
        models.append(xmodel.Model.FromFile_Bin(str(MODELS/'fd_relay18_upgraded_view.XMODEL_BIN')))
        with Image.open(MODELS/'fd_relay18_c.tga') as atlas:
            for upgraded, current in enumerate(models):
                settings = rifle(bool(upgraded))
                eye = sight_line(settings.get('adsUpAnim', 'vm_ap9_ads_base_up'))
                down = sight_line(settings.get('adsDownAnim', 'vm_ap9_ads_base_down'))
                np.testing.assert_allclose(eye, down, atol=.01)
                shell = next(mesh for mesh in current.meshes if mesh.name == 'shell')
                points = []
                for face in shell.faces:
                    u, v = face.indices[0].uv
                    r, g, b = atlas.getpixel((int(u*atlas.width), int(v*atlas.height)))
                    if g > max(r,b):
                        points.extend(shell.verts[c.vertex].offset for c in face.indices)
                center = (np.min(points,axis=0)+np.max(points,axis=0))/2
                np.testing.assert_allclose(center[1:], eye[1:], atol=.01)
                print(f"{settings['displayName']} matches ADS at Z={eye[2]:.3f}")
                if upgraded:
                    check_scope(shell, eye)
                mag = next(mesh for mesh in current.meshes if mesh.name == 'magazine')
                if not all(current.bones[v.weights[0][0]].name == 'tag_clip' for v in mag.verts):
                    raise ValueError('Detached magazine geometry')
    else:
        geometry = json.loads((args.model_dir/'rig.json').read_text())['view']['geometry']
        for mark in ('rear_aim', 'front_aim'):
            np.testing.assert_allclose(geometry[mark][1:], eye[1:], atol=.002)
    generated = drum_reloads(tools) if len(models) == 2 else {}
    for action in ('reload', 'reloadEmpty'):
        if args.model_dir.resolve() in (ROOT/'rifle', MODELS) or args.model_dir.name == 'stock':
            path = folder/(weapon[action+'Anim'].replace('fd_relay18_', 'vm_ap9_')+'.XANIM_BIN')
        else:
            suffix = '_empty' if action == 'reloadEmpty' else ''
            path = args.model_dir/('fd04_reload'+suffix+'.XANIM_BIN')
        print(path.stem, end=' ')
        animation = xanim.Anim.FromFile_Bin(str(path))
        if path.name.startswith('fd04_'):
            check_arms(animation)
        check(model, animation, weapon[action+'Time'], weapon[action+'AddTime'], action == 'reloadEmpty')
        if generated:
            upgrade = rifle(True)
            filename = upgrade[action+'Anim']+'.XANIM_BIN'
            with tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp)/filename
                dest.write_bytes(generated[Path('xanim_export/fd')/filename])
                fitted = xanim.Anim.FromFile_Bin(str(dest))
            print(filename, end=' ')
            check_drum(models[1], animation, fitted)
            check(models[1], fitted, upgrade[action+'Time'],
                  upgrade[action+'AddTime'], action == 'reloadEmpty')
