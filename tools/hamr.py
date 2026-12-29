"""Fit Skye's local BO2 HAMR reloads to the Revolter's BO3 view rig."""
import hashlib
import tempfile
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from PyCoD import xanim, xmodel

ARCHIVE_SHA256 = '403d12a860899b558e26960d035d226097b5762790a2a9ec6f5b556e393ecd96'
SOURCE = 'Skye_BO2_HAMR/xanim_export/skye_ports/t6_hamr'
FRAMES = {'reload': 115, 'reload_empty': 137}
VIEW = Path('model_export/fd/fd_relay18_upgraded_view.XMODEL_BIN')
PARK = np.array([0., 0., -26.])
# Offsets from the HAMR weapon origin in its bind pose.
GRIP = np.array([-1.45, 0., -2.15])
SOCKET = np.array([4.075, 0., -1.544])


def read_motion(archive, action, folder):
    name = f'am_t6_hamr_{action}.xanim_bin'
    path = folder/name
    path.write_bytes(archive.read(f'{SOURCE}/{name}'))
    motion = xanim.Anim.FromFile_Bin(str(path))
    if motion.framerate != 30 or len(motion.frames) != FRAMES[action]:
        raise ValueError(f'Unexpected HAMR {action} timing')
    return motion


def prepare_view(model):
    bones = {b.name: b for b in model.bones}
    meshes = {m.name: m for m in model.meshes}
    drum = meshes['magazine']
    for vertex in drum.verts:
        x,y,z = vertex.offset
        vertex.offset = (4.98+(x-4.98)*1.18, 1.12*y, .6+(z-.6)*1.12 if z < .6 else z)
    for vertex in meshes['slider'].verts:
        x,y,z = vertex.offset
        vertex.offset = (x+3.8, y+.4-.64*max(0., (1.4-y)/.36), z)
    # The AP9's extended magazine is a sibling of tag_clip. Keep the second
    # drum below the view in all the stock idle, firing and ADS animations.
    spare = deepcopy(drum)
    spare.name = 'spare'
    bone = deepcopy(bones['tag_clip'])
    bone.name = 'tag_ext_mag_animate'
    for v in spare.verts:
        v.weights = [(len(model.bones), 1.)]
        v.offset = tuple(v.offset + PARK)
    for face in spare.faces:
        face.mesh_id = len(model.meshes)
    model.bones.append(bone)
    model.meshes.append(spare)


def ramp(start, end, frame):
    t = min(1.,max(0.,(frame-start)/(end-start)))
    return t*t*(3-2*t)


def retarget(motion, idle, model):
    names = [p.name.lower() for p in motion.parts]
    target = [p.name.lower() for p in idle.parts]
    rest = dict(zip(target, idle.frames[0].parts))
    bones = {b.name: b for b in model.bones}
    clip = bones['tag_clip']
    seat = np.array(clip.offset) + GRIP
    bind = np.array(clip.matrix)
    first = dict(zip(names, motion.frames[0].parts))
    mag_basis = np.array(first['tag_clip'].matrix)
    camera = np.array(first['tag_camera'].offset)
    align = rest['tag_weapon'].offset - GRIP - first['tag_weapon'].offset
    frames = []
    for i, frame in enumerate(motion.frames):
        source = dict(zip(names, frame.parts))
        # Frame the knock-out and palm strike without changing either hand pose.
        show = ramp(4, 24, i) - ramp(87, 99, i)
        lift = ramp(59, 76, i) - ramp(87, 99, i)
        shift = align + [0., .68*show, .85*show+1.85*lift]
        weapon = source['tag_weapon']
        rotation = np.array(weapon.matrix).T
        origin = weapon.offset + shift
        body = origin + rotation @ GRIP
        pose = {}
        for name, part in source.items():
            if name.startswith('j_') or name in ('tag_weapon_left','tag_weapon_right'):
                pose[name] = xanim.FramePart(part.offset + shift, part.matrix)
            elif name in rest:
                pose[name] = xanim.FramePart(part.offset - camera, part.matrix)
        for name, part in rest.items():
            if name.startswith('j_sleeve'):
                parent = 'j_elbow_'+name[-2:]
                turn = np.array(pose[parent].matrix).T @ rest[parent].matrix
                offset = pose[parent].offset + turn @ np.subtract(part.offset, rest[parent].offset)
                pose[name] = xanim.FramePart(offset, part.matrix @ turn.T)
            elif name not in pose or name in ('tag_weapon','tag_weapon_right','tag_sights_on'):
                local = np.subtract(part.offset, rest['tag_weapon'].offset)
                pose[name] = xanim.FramePart(body+rotation@local, part.matrix@rotation.T)
        pose['tag_ads'] = rest['tag_ads']
        bolt = rotation.T @ np.subtract(source['j_bolt'].offset, weapon.offset)
        stroke = bolt[0] - (first['j_bolt'].offset[0]-first['tag_weapon'].offset[0])
        pose['tag_bolt_animate'] = xanim.FramePart(
            body + rotation @ (np.array(bones['tag_bolt_animate'].offset)+[stroke,0,0]), rotation.T)

        # The old drum uses the weapon pivot. The incoming one uses the
        # attachment socket. Both must finish on the same Revolter bind pose.
        old, new = source['tag_clip'], source['tag_clip1']
        old_turn = np.array(old.matrix).T @ mag_basis
        new_turn = np.array(new.matrix).T @ mag_basis
        outgoing = old.offset + shift + old_turn @ seat
        held = np.array([-.13, .15, -1.5])
        lock = ramp(68, 76, i)
        incoming = new.offset + shift + new_turn @ ((1-lock)*held + lock*(seat-SOCKET))
        # Zombies can see both feed towers at the bottom of the swing.
        # Pass the binding behind the held drum along the viewing ray, with
        # one frame of overlap so interpolation never leaves an empty hand.
        if i < 57:
            pose['tag_clip'] = xanim.FramePart(outgoing, bind@old_turn.T)
        elif i == 57:
            pose['tag_clip'] = xanim.FramePart(incoming*1.38, bind@new_turn.T)
        else:
            pose['tag_clip'] = xanim.FramePart(incoming, bind@new_turn.T)
        if 36 <= i <= 59:
            depth = {58: 1.01, 59: 1.38}.get(i, 1.)
            pose['tag_ext_mag_animate'] = xanim.FramePart(incoming*depth - new_turn@PARK, bind@new_turn.T)
        else:
            pose['tag_ext_mag_animate'] = xanim.FramePart(body + rotation@clip.offset, bind@rotation.T)
        out = xanim.Frame(i)
        out.parts = [pose[name] for name in target]
        frames.append(out)
    result = xanim.Anim()
    result.parts = idle.parts
    result.frames = frames
    result.framerate = motion.framerate
    return result


def drum_assets(tools, archive, models):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError('Expected the original Skye_BO2_HAMR.zip for the Revolter reloads')
    idle = xanim.Anim.FromFile_Bin(str(tools/'xanim_export/t7_viewmodels/ap9/vm_ap9_idle.XANIM_BIN'))
    model = xmodel.Model.FromFile_Bin(str(models/VIEW.name))
    prepare_view(model)
    with tempfile.TemporaryDirectory() as tmp, ZipFile(archive) as source:
        folder = Path(tmp)
        model.WriteFile_Bin(str(folder/VIEW.name), version=6)
        assets = {VIEW: (folder/VIEW.name).read_bytes()}
        for action in FRAMES:
            motion = read_motion(source, action, folder)
            anim = retarget(motion, idle, model)
            path = folder/f'fd_relay18_upgraded_{action}.XANIM_BIN'
            anim.WriteFile_Bin(str(path), version=4)
            assets[Path('xanim_export/fd')/path.name] = path.read_bytes()
    return assets
