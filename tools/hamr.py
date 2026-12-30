"""Keep the Revolter in the HAMR support grip between two-drum swaps."""
from copy import deepcopy

import numpy as np

from PyCoD import xanim
from tools.bo2 import ReloadRig, ramp

PARK = np.array([0., 0., -26.])
SOCKET = np.array([4.075, 0., -1.544])


class HamrRig(ReloadRig):
    donor = 'HAMR'
    weapon = 'fd_relay18_upgraded'
    checksum = '403d12a860899b558e26960d035d226097b5762790a2a9ec6f5b556e393ecd96'
    frames = {'reload': 115, 'reload_empty': 137, 'idle': 3, 'fire': 10, 'ads_fire': 10}
    carry = dict(idleAnim=weapon+'_idle', fireAnim=weapon+'_fire', lastShotAnim=weapon+'_fire',
                 adsFireAnim=weapon+'_ads_fire', adsLastShotAnim=weapon+'_ads_fire')
    grip = np.array([-1.45, 0., -2.15])

    def prepare_view(self, model):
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

    def fit_motion(self, action, motion, idle, model):
        if action in ('reload', 'reload_empty'):
            return super().fit_motion(action, motion, idle, model)
        fitted = self.retarget(motion, idle, model, empty=False, carry=True)
        names = [p.name.lower() for p in fitted.parts]
        weapon = names.index('tag_weapon')
        origin = fitted.frames[0].parts[weapon].offset
        for frame in fitted.frames:
            body = frame.parts[weapon]
            # Keep the sleeve outside the drum. Translate the whole support
            # chain in weapon space so the donor retains its finger poses.
            support = np.array(body.matrix).T @ [.52, .14, 0.]
            # A short foam-blaster stroke keeps the eyepiece clear during fire.
            travel = np.subtract(body.offset, origin)
            correction = -travel * (.90 if action == 'ads_fire' else .55)
            for name, part in zip(names, frame.parts):
                if name in ('tag_view','tag_torso','tag_ads','tag_camera','tag_cambone'):
                    continue
                part.offset = part.offset + correction
                if (name.startswith('j_') and '_le' in name) or name == 'tag_weapon_left':
                    part.offset += support
        return fitted

    def framing(self, i):
        show = ramp(4, 24, i) - ramp(87, 99, i)
        lift = ramp(59, 76, i) - ramp(87, 99, i)
        return [0., .68*show, .85*show+1.85*lift]

    def magazines(self, i, source, pose, shift, rotation, clip, mag_basis):
        seat = np.array(clip.offset) + self.grip
        bind = np.array(clip.matrix)
        body = pose['tag_weapon'].offset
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
