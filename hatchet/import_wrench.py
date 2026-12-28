"""Convert the supplied BO3 frontend build's Wrench tracks to Mod Tools input."""
import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / '.build')]
from PyCoD import xanim, xmodel
import build

FRONTEND = 'cad8ed9716424ad5cbeaabcdf8d8e7bc4e13c22679c409e4d0a371d56e0f3efb'
SKELETON = 'weapons_t7/ap9_gremlin/wpn_t7_smg_ap9_skeleton.XMODEL_BIN'
OUT = ROOT / 'hatchet' / 'motion'
# Reused bone tables in this specific frontend build, keyed by stream reference.
TABLES = {
    0x1a96f21: 'melee_in', 0x1a92981: 'melee_miss', 0x1ab4329: 'crawl_f',
    0x1ab2915: 'crawl_in', 0x1aca635: 'mantle_over_l', 0x1aab301: 'putaway',
    0x1aad1a5: 'sprint_in', 0x1ae2c9d: 'swim_uw_in', 0x1aa4cf9: 'pullout',
}


def unpack(path):
    data = path.read_bytes()
    offset = 0x248
    zone = bytearray()
    while offset + 16 <= len(data):
        size, raw, block, pos = struct.unpack_from('<4I', data, offset)
        if not raw:
            offset = (offset // 0x800000 + 1) * 0x800000
            continue
        if pos != offset or raw > 0x381b0 or not 0 < size <= block:
            raise ValueError(f'Invalid fastfile block at {offset} in {path}')
        chunk = zlib.decompress(data[offset+16:offset+16+size])
        assert len(chunk) == raw
        zone.extend(chunk)
        offset += 16 + block
    assert len(zone) == struct.unpack_from('<Q', data, 144)[0]
    return zone


class Stream:
    def __init__(self, data, offset, size):
        self.data = data
        self.pos = offset
        self.end = offset + size

    def take(self, dtype, n=1):
        result = np.frombuffer(self.data, dtype, n, self.pos)
        self.pos += result.nbytes
        assert self.pos <= self.end
        return result

    def one(self, dtype):
        return int(self.take(dtype)[0])


def interpolate(keys, samples, frames, quaternion=False):
    assert keys[0] == 0 and np.all(np.diff(keys) > 0)
    if quaternion:
        assert np.max(abs(np.linalg.norm(samples, axis=1) - 1)) < .003
        samples[1:] *= np.cumprod(np.where((samples[:-1]*samples[1:]).sum(axis=1)<0, -1, 1))[:, None]
    return np.column_stack([np.interp(frames, keys, axis) for axis in samples.T])


def decode(data, name, tables):
    label = name.encode() + b'\0'
    start = data.index(label) - 248
    off = start + 248 + len(label)
    nr, ns, ni, nb, nf, nx = struct.unpack_from('<6I', data, start+8)
    length, _, loop = struct.unpack_from('<HHB', data, start+32)
    none, two, moving, static2, fixed, normal, precise, constant, zero, count = struct.unpack_from('<10H', data, start+48)
    assert not any([two, static2, ni, nx]) and none + moving + fixed == count
    short_keys = struct.unpack_from('<I', data, start+72)[0]
    reference = struct.unpack_from('<Q', data, start+104)[0]
    notes = struct.unpack_from('<I', data, start+200)[0]
    if reference == 2**64-1:
        n = struct.unpack_from('<I', data)[0]
        strings = [b''] + data[48+8*n:48+8*n+300000].split(b'\0', n)
        bones = [strings[k].decode() for k in struct.unpack_from(f'<{count}I', data, off)]
        tables[name.removeprefix('vm_wrench_')] = bones
        off += count * 4
    else:
        ref = reference & 0xffffffff
        bones = tables[TABLES[ref]] if ref in TABLES else tables[ref]
    assert len(bones) == count
    # The flourish has an additional shutdown notification.
    off += 16 * (notes + (name == 'vm_wrench_taunt'))
    parts = []
    for size in (nb, ns*2, nf*4, short_keys*2, nr):
        parts.append(Stream(data, off, size))
        off += size
    byte, short, floats, rotations, random = parts
    frames = np.arange(length+1)
    xyz = np.zeros((count, length+1, 3))
    quat = np.zeros((count, length+1, 4))
    quat[:, :, 3] = 1

    def times():
        amount = short.one('<u2') + 1
        return (short.take('<u2', amount) if length >= 256 else byte.take('u1', amount)).astype(int)

    for index in range(none, none+moving):
        keys = times()
        samples = rotations.take('<f2', 4*len(keys)).astype(float).reshape(-1, 4)
        quat[index] = interpolate(keys, samples, frames, True)
    if fixed:
        quat[-fixed:] = short.take('<f2', fixed*4).reshape(-1, 1, 4)
    for i in range(normal+precise+constant):
        index = byte.one('u1')
        minimum = floats.take('<f4', 3)
        if i >= normal + precise:
            xyz[index] = minimum
            continue
        keys = times()
        span = floats.take('<f4', 3)
        values = random.take('u1', 3*len(keys)) if i < normal else rotations.take('<u2', 3*len(keys))
        xyz[index] = interpolate(keys, minimum+values.reshape(-1, 3)*span, frames)
    byte.take('u1', zero)
    assert all(p.pos == p.end for p in parts)
    norm = np.linalg.norm(quat, axis=2, keepdims=True)
    assert np.max(abs(norm-1)) < .05
    quat /= norm
    assert np.max(abs(xyz)) < 200
    return bones, xyz, quat, loop, data[start+68]


def bake(model, bones, xyz, quat, mode):
    from scipy.spatial.transform import Rotation

    frames = xyz.shape[1]
    anim = xanim.Anim()
    anim.framerate = 30
    anim.frames = [xanim.Frame(i) for i in range(frames + (mode == 6))]
    poses = {}
    for bone in model.bones:
        key = bone.name.lower()
        if key in bones:
            idx = bones.index(key)
            pos = xyz[idx]
            rot = Rotation.from_quat(quat[idx]).as_matrix()
        elif key in ('tag_view', 'tag_torso', 'tag_cambone', 'tag_ads'):
            pos = np.zeros((frames, 3))
            rot = np.broadcast_to(np.eye(3), (frames, 3, 3))
        else:
            continue
        if bone.parent >= 0:
            parent = model.bones[bone.parent].name.lower()
            pp, pr = poses[parent]
            pos = pp + (pr @ pos[:, :, None])[:, :, 0]
            rot = pr @ rot
        poses[key] = pos, rot
        if len(bones) <= 2:
            if key not in ('tag_view', 'tag_torso'):
                continue
        elif key == 'tag_view':
            continue
        anim.parts.append(xanim.PartInfo(bone.name))
        if mode == 6:
            anim.frames[0].parts.append(xanim.FramePart((0, 0, 0), np.eye(3)))
        for frame, point, matrix in zip(anim.frames[-frames:], pos, rot):
            frame.parts.append(xanim.FramePart(point, matrix.T))
    return anim


def main(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != FRONTEND:
        raise ValueError('Expected the supplied core_frontend_patch.ff build')
    tools = build.DEFAULT
    if not (tools / 'model_export' / SKELETON).is_file():
        tools = tools.with_name(tools.name + ' 455130')
    model = xmodel.Model.FromFile_Bin(str(tools / 'model_export' / SKELETON))
    data = unpack(path)
    tables = {0x19bd47d: ['tag_torso'], 0x19bd4b9: ['tag_camera', 'tag_torso']}
    OUT.mkdir(exist_ok=True)
    info = {}
    for match in re.finditer(rb'vm_wrench_([a-z_]+)\0', data):
        suffix = match[1].decode()
        bones, xyz, quat, loop, mode = decode(data, 'vm_wrench_' + suffix, tables)
        result = bake(model, bones, xyz, quat, mode)
        file = OUT / ('zk_wrench_' + suffix + '.XANIM_BIN')
        result.WriteFile_Bin(str(file))
        checked = xanim.Anim.FromFile_Bin(str(file))
        assert len(checked.frames) == len(result.frames)
        assert len(checked.parts) == len(result.parts)
        info[suffix] = [xyz.shape[1]-1, loop, mode]
    assert len(info) == 49
    (OUT / 'clips.json').write_text(json.dumps(info, indent=2) + '\n')
    print(len(info), 'Wrench motions baked and read back.')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
