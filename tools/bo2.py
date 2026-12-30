"""Adapt local Skye BO2 reloads to the BO3 view rig without editing hand poses."""
import hashlib
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from PyCoD import xanim, xmodel


def ramp(start: int, end: int, frame: int) -> float:
    t = min(1.,max(0.,(frame-start)/(end-start)))
    return t*t*(3-2*t)


class ReloadRig(ABC):
    donor: str
    weapon: str
    checksum: str
    frames: dict[str, int]
    grip: np.ndarray

    @property
    def view(self) -> Path:
        return Path('model_export/fd')/f'{self.weapon}_view.XMODEL_BIN'

    def read_motion(self, archive: ZipFile, action: str, folder: Path) -> xanim.Anim:
        source = f't6_{self.donor.lower()}'
        name = f'am_{source}_{action}.xanim_bin'
        path = folder/name
        path.write_bytes(archive.read(f'Skye_BO2_{self.donor}/xanim_export/skye_ports/{source}/{name}'))
        motion = xanim.Anim.FromFile_Bin(str(path))
        if motion.framerate != 30 or len(motion.frames) != self.frames[action]:
            raise ValueError(f'Unexpected {self.donor} {action} timing')
        return motion

    def assets(self, tools: Path, archive: Path, models: Path) -> dict[Path, bytes]:
        if hashlib.sha256(archive.read_bytes()).hexdigest() != self.checksum:
            raise ValueError(f'Expected the original Skye_BO2_{self.donor}.zip for {self.weapon}')
        idle = xanim.Anim.FromFile_Bin(str(tools/'xanim_export/t7_viewmodels/ap9/vm_ap9_idle.XANIM_BIN'))
        model = xmodel.Model.FromFile_Bin(str(models/self.view.name))
        self.prepare_view(model)
        with tempfile.TemporaryDirectory() as tmp, ZipFile(archive) as source:
            folder = Path(tmp)
            path = folder/self.view.name
            model.WriteFile_Bin(str(path), version=6)
            assets = {self.view: path.read_bytes()}
            for action in self.frames:
                motion = self.read_motion(source, action, folder)
                anim = self.fit_motion(action, motion, idle, model)
                path = folder/f'{self.weapon}_{action}.XANIM_BIN'
                anim.WriteFile_Bin(str(path), version=4)
                assets[Path('xanim_export/fd')/path.name] = path.read_bytes()
        return assets

    def fit_motion(self, action, motion, idle, model):
        return self.retarget(motion, idle, model, empty=action == 'reload_empty')

    @abstractmethod
    def prepare_view(self, model):
        """Fit the controls to the donor without changing the world model."""

    @abstractmethod
    def framing(self, i):
        """Translate the complete pose to fit the BO3 camera."""

    @abstractmethod
    def magazines(self, i, source, pose, shift, rotation, clip, mag_basis):
        """Bind the magazine tracks in the donor's coordinate system."""

    def fit_charge(self, i, pose):
        """Optional alignment of the empty-only charging gesture."""

    def retarget(self, motion, idle, model, *, empty: bool, carry=False) -> xanim.Anim:
        names = [p.name.lower() for p in motion.parts]
        target = [p.name.lower() for p in idle.parts]
        rest = dict(zip(target, idle.frames[0].parts))
        bones = {b.name: b for b in model.bones}
        clip = bones['tag_clip']
        first = dict(zip(names, motion.frames[0].parts))
        mag_basis = np.array(first['tag_clip'].matrix)
        camera = np.array(first['tag_camera'].offset)
        align = rest['tag_weapon'].offset - self.grip - first['tag_weapon'].offset
        frames = []
        for i, frame in enumerate(motion.frames):
            source = dict(zip(names, frame.parts))
            shift = align if carry else align + self.framing(i)
            weapon = source['tag_weapon']
            rotation = np.array(weapon.matrix).T
            body = weapon.offset + shift + rotation @ self.grip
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

            self.magazines(i, source, pose, shift, rotation, clip, mag_basis)
            if empty:
                self.fit_charge(i, pose)
            out = xanim.Frame(i)
            out.parts = [pose[name] for name in target]
            frames.append(out)
        result = xanim.Anim()
        result.parts = idle.parts
        result.frames = frames
        result.framerate = motion.framerate
        return result
