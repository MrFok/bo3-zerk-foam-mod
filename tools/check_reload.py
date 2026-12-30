"""Check the Relay magazine against locally installed BO3 animation tracks."""
import argparse
import json
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / '.build')]
from PyCoD import xanim, xmodel
from build import DEFAULT, GALIL, HAMR, MODELS, drum_reloads
from tools.foam import rifle


def relative_pose(parent, part):
    axes = np.array(parent.matrix)
    position = axes @ (np.array(part.offset) - parent.offset)
    return position, axes @ np.array(part.matrix).T


def check_scope(shell, eye):
    # Include the near end of the tube, angled dial and cradle. Stop beyond the hood.
    xyz = np.asarray([v.offset for v in shell.verts]) - eye
    triangles = xyz[[[c.vertex for c in face.indices] for face in shell.faces]]
    x = triangles[:, :, 0]
    optic = triangles[((x > 0) & (x <= 3.6)).all(axis=1)]
    projected = optic[:, :, 1:] / optic[:, :, :1]
    end = np.roll(projected, -1, axis=1)
    radii = []
    for angle in np.arange(0, 180, 3) * np.pi / 180:
        direction = np.array([np.cos(angle), np.sin(angle)])
        distance = projected @ [-direction[1], direction[0]]
        other = np.roll(distance, -1, axis=1)
        crosses = (distance < 0) != (other < 0)
        fraction = distance[crosses] / (distance[crosses] - other[crosses])
        hits = projected[crosses] + (end[crosses] - projected[crosses]) * fraction[:, None]
        angles = np.degrees(np.arctan(hits @ direction))
        for side in (-1, 1):
            edges = side * angles[side * angles > 1]
            if not edges.size or not 8.3 <= edges.min() <= 8.6:
                raise ValueError('Revolter sight must clear 16.6–17.2 degrees across every diameter')
            radii.append(edges.min())
        outline = np.abs(angles[np.abs(angles) <= 1])
        if not outline.size or not .37 <= outline.max() <= .42:
            raise ValueError('Revolter reticle needs a narrow, visible outline')
    if np.ptp(radii) > .03:
        raise ValueError('Revolter scope must have a circular opening centered on the ADS eye')
    print(f'Revolter circular opening spans {2 * min(radii):.1f} degrees in view-model space')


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


def check_hand_tracks(source, fitted, *, galil=False):
    original = {part.name.lower(): i for i, part in enumerate(source.parts)}
    tracks = {part.name.lower(): i for i, part in enumerate(fitted.parts)}
    hand = [name for name in original if name.startswith('j_') and name != 'j_bolt']
    if fitted.notes or fitted.framerate != source.framerate:
        raise ValueError('Unexpected BO2 sound notes or timing')
    before = [frame.parts for frame in source.frames]
    after = [frame.parts for frame in fitted.frames]
    def hand_pose(poses, indices, joints):
        parts = [[frame[indices[joint]] for joint in joints] for frame in poses]
        points = np.array([[part.offset for part in row] for row in parts])
        axes = np.array([[part.matrix for part in row] for row in parts])
        return np.concatenate((axes, (points - points[:, :1])[:, :, :, None]), axis=3)

    if galil:
        left = [name for name in hand if 'le' in name.split('_')]
        right = [name for name in hand if 'ri' in name.split('_')]
        np.testing.assert_allclose(hand_pose(before, original, right), hand_pose(after, tracks, right), atol=.0001)

        def support_arm(frame, indices):
            wrist = frame[indices['j_wrist_le']]
            return [relative_pose(wrist, frame[indices[name]]) for name in left]

        # XANIM stores axes as signed shorts. The wrist basis error grows with reach.
        for i in range(55, 70):
            pos, axes = zip(*support_arm(before[i], original))
            actual_pos, actual_axes = zip(*support_arm(after[i], tracks))
            np.testing.assert_allclose(actual_pos, pos, atol=.002)
            np.testing.assert_allclose(actual_axes, axes, atol=.0002)
        before = before[:55] + before[70:]
        after = after[:55] + after[70:]
    np.testing.assert_allclose(hand_pose(before, original, hand), hand_pose(after, tracks, hand), atol=.0001)
    print(f'{len(hand)} arm and hand tracks verified,', end=' ')


def check_galil(model, fitted, empty):
    from tools.galil import FEED_LIP

    tracks = {part.name.lower(): i for i, part in enumerate(fitted.parts)}
    meshes = {mesh.name: mesh for mesh in model.meshes}
    bones = {bone.name: bone for bone in model.bones}

    def check_contact(mesh, tag, frames, limits):
        bone = bones[tag]
        surface = (np.array([v.offset for v in meshes[mesh].verts])-bone.offset) @ np.array(bone.matrix).T
        for i in frames:
            parts = fitted.frames[i].parts
            for joint, limit in limits.items():
                finger = parts[tracks[f'j_{joint}_le_3']]
                point = relative_pose(parts[tracks[tag]], finger)[0]
                if np.linalg.norm(surface-point, axis=1).min() > limit:
                    raise ValueError(f'{joint} loses the Galil {mesh} at frame {i}')

    check_contact('magazine', 'tag_clip', range(19, 26), {'thumb': .85, 'mid': .88})
    check_contact('magazine', 'tag_clip', range(53, 67), {'thumb': .35, 'mid': .55})
    if empty:
        check_contact('slider', 'tag_bolt_animate', range(85, 95), {'mid': .55, 'ring': .72})
    clip = bones['tag_clip']
    grips, lips, turns = [], [], []
    for frame in fitted.frames[60:67]:
        parts = frame.parts
        mag = parts[tracks['tag_clip']]
        grips.append(relative_pose(mag, parts[tracks['j_wrist_le']])[0])
        seat, axes = relative_pose(parts[tracks['tag_weapon']], mag)
        lips.append(clip.matrix @ (seat - clip.offset + axes @ FEED_LIP) - FEED_LIP)
        turns.append(axes)
    np.testing.assert_allclose(grips, np.broadcast_to(grips[0], np.shape(grips)), atol=.001)
    if np.any(np.diff(np.array(lips)[:, 2]) <= 0):
        raise ValueError('Galil magazine backs out or stalls before seating')
    np.testing.assert_allclose(np.array(lips)[1:, :2], 0, atol=.05)
    for start, end in zip(turns[1:-1], turns[2:]):
        if (np.trace(start.T @ end) - 1) / 2 < np.cos(np.radians(6)):
            raise ValueError('Galil magazine snaps into the well')
    np.testing.assert_allclose(seat, clip.offset, atol=.005)
    np.testing.assert_allclose(axes, np.array(clip.matrix).T, atol=.002)


def check_hamr(model, fitted):
    tracks = {part.name.lower(): i for i, part in enumerate(fitted.parts)}
    after = [frame.parts for frame in fitted.frames]
    bones = {b.name: b for b in model.bones}
    surfaces = {}
    for mesh in model.meshes:
        if mesh.name not in ('magazine', 'spare', 'slider'):
            continue
        binding = {'magazine':'tag_clip', 'spare':'tag_ext_mag_animate',
                   'slider':'tag_bolt_animate'}[mesh.name]
        bone = bones[binding]
        weights = [(model.bones.index(bone), 1.)]
        if any(v.weights != weights for v in mesh.verts):
            raise ValueError(f'Incorrect {mesh.name} binding')
        surfaces[binding] = (np.array([v.offset for v in mesh.verts])-bone.offset) @ np.array(bone.matrix).T
    for i, frame in enumerate(after):
        if 36 <= i <= 69:
            key = 'tag_ext_mag_animate' if i < 58 else 'tag_clip'
            for joint, limit in (('thumb', .55), ('mid', 1.0), ('pinky', .95)):
                point = relative_pose(frame[tracks[key]], frame[tracks[f'j_{joint}_le_3']])[0]
                if np.linalg.norm(surfaces[key]-point, axis=1).min() > limit:
                    raise ValueError(f'{joint} lost the HAMR drum on frame {i}')
        if i in (0, len(after)-1):
            spare = frame[tracks['tag_ext_mag_animate']]
            vertices = surfaces['tag_ext_mag_animate'] @ spare.matrix + spare.offset
            if (vertices @ [.75, 0., 1.]).max() >= 0:
                raise ValueError('Spare drum visible at idle')
        if i in (57, 58, 59):
            main = frame[tracks['tag_clip']]
            spare = frame[tracks['tag_ext_mag_animate']]
            centers = []
            for key, pose in (('tag_clip',main), ('tag_ext_mag_animate',spare)):
                vertices = surfaces[key] @ pose.matrix + pose.offset
                centers.append(vertices.mean(axis=0))
            np.testing.assert_allclose(main.matrix, spare.matrix, atol=.0001)
            a, b = centers
            np.testing.assert_allclose(a/a[0], b/b[0], atol=.045)
            if i == 58 and np.linalg.norm(a-b) > .25:
                raise ValueError('Drums do not overlap at the handoff')


def check_arms(animation):
    tracks = {p.name.lower(): i for i, p in enumerate(animation.parts)}
    for side in ('le', 'ri'):
        joints = [tracks['j_'+joint+'_'+side] for joint in ('shoulder','elbow','wrist')]
        points = np.array([[frame.parts[j].offset for j in joints] for frame in animation.frames])
        lengths = np.linalg.norm(np.diff(points,axis=1),axis=2)
        np.testing.assert_allclose(lengths, np.broadcast_to(lengths[0],lengths.shape),atol=.001)
        np.testing.assert_allclose(points[-1],points[0],atol=.001)


def check_carry(model, animations):
    drum = next(mesh for mesh in model.meshes if mesh.name == 'magazine')
    xyz = np.array([v.offset for v in drum.verts])
    # Exclude the feed tower from the cylindrical envelope.
    radius = np.max(np.abs(xyz[:, 1]))
    center_z = xyz[:, 2].min() + radius
    rear, front = xyz[:, 0].min(), xyz[:, 0].max()
    grip = None
    for action, anim in animations.items():
        tracks = {part.name.lower(): i for i, part in enumerate(anim.parts)}
        sleeves = [i for name, i in tracks.items() if name.startswith('j_sleeve') and name.endswith('_le')]
        if not sleeves or anim.notes:
            raise ValueError(f'Invalid Revolter {action} sleeve tracks or sound notes')
        for index, frame in enumerate(anim.frames):
            body = frame.parts[tracks['tag_weapon']]
            wrist = relative_pose(body, frame.parts[tracks['j_wrist_le']])[0]
            if grip is None:
                grip = wrist
            np.testing.assert_allclose(wrist, grip, atol=.05)
            x, y, z = np.array([relative_pose(body, frame.parts[i])[0] for i in sleeves]).T
            separation = np.maximum(np.maximum(rear-x, x-front), np.hypot(y, z-center_z)-radius)
            if separation.min() < .10:
                raise ValueError(f'Support sleeve intersects drum on {action} frame {index}')
        print(f'Revolter {action} grip and sleeve clearance verified over {len(anim.frames)} frames')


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
        if name.startswith('fd_relay18_upgraded_ads_'):
            from tools.revolter import aim
            ads = aim(lower=name.endswith('_down'))
        else:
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
    rigs = {}
    generated = {}
    if len(models) == 2:
        if GALIL.exists():
            from tools.galil import GalilRig
            rigs[0] = (GalilRig(), GALIL)
            weapon.update(GalilRig.transfer)
        if HAMR.exists():
            from tools.hamr import HamrRig
            rigs[1] = (HamrRig(), HAMR)
        else:
            generated.update(drum_reloads(tools))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for index, (rig, archive) in rigs.items():
            generated.update(rig.assets(tools, archive, MODELS))
            view = tmp/rig.view.name
            view.write_bytes(generated[rig.view])
            models[index] = xmodel.Model.FromFile_Bin(str(view))
            if index == 1:
                animations = {}
                for action in ('idle', 'fire', 'ads_fire'):
                    name = f'{rig.weapon}_{action}.XANIM_BIN'
                    path = tmp/name
                    path.write_bytes(generated[Path('xanim_export/fd')/name])
                    animations[action] = xanim.Anim.FromFile_Bin(str(path))
                check_carry(models[index], animations)
        for action in ('reload', 'reloadEmpty'):
            empty = action == 'reloadEmpty'
            suffix = 'reload_empty' if empty else 'reload'
            stock = folder/f'vm_ap9_{suffix}.XANIM_BIN'
            for index, current in enumerate(models):
                settings = rifle(True) if index else weapon
                filename = settings[action+'Anim']+'.XANIM_BIN'
                path = Path('xanim_export/fd')/filename
                if path in generated:
                    dest = tmp/filename
                    dest.write_bytes(generated[path])
                elif args.model_dir.resolve() in (ROOT/'rifle', MODELS) or args.model_dir.name == 'stock':
                    dest = stock
                else:
                    dest = args.model_dir/f'fd04_{suffix}.XANIM_BIN'
                print(dest.stem, end=' ')
                animation = xanim.Anim.FromFile_Bin(str(dest))
                if index in rigs:
                    rig, archive = rigs[index]
                    with ZipFile(archive) as source:
                        original = rig.read_motion(source, suffix, tmp)
                    check_hand_tracks(original, animation, galil=index == 0)
                    if index:
                        check_hamr(current, animation)
                    else:
                        check_galil(current, animation, empty)
                elif index:
                    check_drum(current, xanim.Anim.FromFile_Bin(str(stock)), animation)
                elif dest.name.startswith('fd04_'):
                    check_arms(animation)
                check(current, animation, settings[action+'Time'], settings[action+'AddTime'], empty)
