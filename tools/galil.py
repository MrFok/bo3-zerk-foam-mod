"""Fit the BO2 Galil magazine rock and overhand charge to Zerk Relay-24."""
import numpy as np

from PyCoD import xanim
from tools.bo2 import ReloadRig, ramp

SOCKET = np.array([4.212, .015, .279])
FEED_LIP = np.array([.55, 0., 3.5])  # Center of the opening in tag_clip space.


class GalilRig(ReloadRig):
    donor = 'Galil'
    weapon = 'fd_relay18'
    checksum = 'aa5245a5faf6418faabbe6c4f331926c9855494bf547326ba6b757f7f2fd764a'
    frames = {'reload': 91, 'reload_empty': 114}
    # The magazine finishes rocking into its socket on frame 66 in both takes.
    transfer = {'reloadAddTime': 1.32, 'reloadEmptyAddTime': 1.35}
    grip = np.array([-1.15, 0., -1.9])

    def prepare_view(self, model):
        slider = next(mesh for mesh in model.meshes if mesh.name == 'slider')
        # Turn the molded left tab to the right and extend its stem to the rail.
        for v in slider.verts:
            x,y,z = v.offset
            v.offset = (12.77-x, 1.54-2.2*y, 4.59+1.32*(z-4.17))
        for face in slider.faces:
            for corner in face.indices:
                x,y,z = corner.normal
                normal = np.array([-x,-y/2.2,z/1.32])
                corner.normal = tuple(normal/np.linalg.norm(normal))

    def framing(self, i):
        show = ramp(2, 16, i) - ramp(68, 78, i)
        return [0., .3*show, .55*show]

    def magazines(self, i, source, pose, shift, rotation, clip, mag_basis):
        mag = source['tag_clip']
        turn = np.array(mag.matrix).T @ mag_basis
        # Skye's slot 5 offset follows the weapon, even as the clip turns.
        pivot = mag.offset + shift + rotation @ SOCKET
        seat = np.array(clip.offset) + self.grip
        carry = ramp(18, 23, i) - ramp(61, 66, i)
        local = seat - SOCKET + carry*np.array([.48, 0., .25])
        pose['tag_clip'] = xanim.FramePart(pivot + turn @ local, clip.matrix @ turn.T)

    @staticmethod
    def insertion(i, weapon, clip, mag):
        # Guide the feed lip clear of the rim before pushing along the well.
        body = np.array(weapon.matrix).T
        socket = body @ np.array(clip.matrix).T
        seat = weapon.offset + body @ clip.offset
        old = np.array(mag.matrix).T
        lip = mag.offset + old @ FEED_LIP
        depth = 2.25 * (ramp(54, 60, i) - ramp(60, 66, i))
        lip += (seat + socket @ FEED_LIP - lip) * ramp(56, 64, i)
        lip -= socket[:, 2] * depth
        # Project the blended axes back onto a rigid rotation.
        u, _, vt = np.linalg.svd(old + (socket - old) * ramp(55, 67, i))
        axes = u @ vt
        return lip - axes @ FEED_LIP, axes

    def retarget(self, motion, idle, model, *, empty: bool) -> xanim.Anim:
        anim = super().retarget(motion, idle, model, empty=empty)
        clip = next(b for b in model.bones if b.name == 'tag_clip')
        names = [part.name.lower() for part in anim.parts]
        grasp = dict(zip(names, anim.frames[60].parts))
        held = grasp['tag_clip']
        grip = held.matrix @ (grasp['j_wrist_le'].offset - held.offset)
        correction = np.zeros(3)
        for i in range(55, 70):
            pose = dict(zip(names, anim.frames[i].parts))
            weapon, mag = pose['tag_weapon'], pose['tag_clip']
            old = np.array(mag.matrix).T
            position, axes = mag.offset, old
            if i < 66:
                position, axes = self.insertion(i, weapon, clip, mag)

            # Move the whole support arm with the magazine, then ease out on release.
            if 60 <= i <= 66:
                correction = grip - old.T @ (pose['j_wrist_le'].offset - mag.offset)
            turn = axes @ old.T
            anchor = position + axes @ correction * (1 - ramp(66, 70, i))
            for name, part in pose.items():
                if name == 'tag_weapon_left' or (name.startswith('j_') and 'le' in name.split('_')):
                    part.offset = anchor + turn @ (part.offset - mag.offset)
                    part.matrix = part.matrix @ turn.T
            mag.offset, mag.matrix = position, axes.T
        return anim

    def fit_charge(self, i, pose):
        if not 71 < i < 106:
            return
        charge = ramp(71, 80, i) - ramp(95, 106, i)
        lift = ramp(76, 91, i) - ramp(95, 106, i)
        weapon = pose['tag_weapon']
        axes = np.array(weapon.matrix)
        angle = np.radians(13 * charge)
        c, s = np.cos(angle), np.sin(angle)
        tilt = axes.T @ [[1,0,0], [0,c,s], [0,-s,c]] @ axes
        pivot = weapon.offset.copy()
        for name, part in pose.items():
            if name.startswith('j_') or name == 'tag_weapon_left':
                part.offset = part.offset + [0.,0.,2.65*lift]
            elif name.startswith(('tag_weapon','tag_clip','tag_bolt','tag_sights','tag_mag','tag_bullet','tag_ext','tag_fast')):
                part.offset = pivot + tilt @ (part.offset-pivot) + [0.,0.,2.65*lift]
                part.matrix = part.matrix @ tilt.T

        # The original bolt lags the fingers during the pull. Keep the center
        # of the tab between them until release, then use the donor return.
        if 86 <= i <= 94:
            bolt = pose['tag_bolt_animate']
            fingers = (pose['j_index_le_3'].offset + pose['j_thumb_le_3'].offset) / 2
            delta = (fingers-bolt.offset) @ axes[0] - 2.66
            bolt.offset += axes[0] * delta
