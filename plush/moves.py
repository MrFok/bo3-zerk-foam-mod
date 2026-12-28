"""Make the bear's own moves: a waddle for every stock zombie walk, run and sprint, a hug for every standing attack.

Each move keeps the stock file's name, length, travel and hit frames, so speed and damage stay as they were.
Nothing else is taken from the stock files.

uv run --no-project --python 3.11 --with numpy --with lz4 python -B plush/moves.py
"""
import argparse
import re
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / ".build")]
from PyCoD import xanim as xa
from PyCoD import xmodel as xm

OUT = HERE / "moves"
MODEL = HERE / "fd_teddy.XMODEL_BIN"
NAMES = re.compile(r"ai_zombie_base_((walk|run|sprint)_a[du]_v\d+|fast_sprint_\d+|((fwd|walk|run)_)?a[du]_attack_v\d)", re.I)
LIBRARIES = ["C:/Program Files (x86)/Steam/steamapps"] + [f"{drive}:/SteamLibrary/steamapps" for drive in "CDEFG"]
PLACES = [Path(library, f"common/Call of Duty Black Ops III{suffix}/xanim_export/ai/zombie") for library in LIBRARIES for suffix in (" 455130", "")]
SOURCE = next((p for p in PLACES if p.is_dir()), PLACES[0])

# The bear faces -Y, its left is +X, up is +Z. Arm directions are for the left arm: upper arm, then forearm.
RELAXED = np.array([[0.66, -0.16, -0.73], [0.42, -0.62, -0.66]])
WIDE = np.array([[0.93, -0.18, -0.05], [0.80, -0.42, 0.42]])
OPEN = np.array([[0.90, -0.36, 0.22], [0.66, -0.62, 0.42]])
HUG = np.array([[0.50, -0.86, 0.02], [-0.52, -0.85, 0.05]])


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def turn(axis, degrees):
    x, y, z = unit(axis)
    a = np.deg2rad(degrees)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def basis(along, side):
    """Columns: the limb's direction, the side axis made square to it, and their cross product."""
    a = unit(along)
    s = unit(np.asarray(side, float) - a * np.dot(side, a))
    return np.column_stack([a, s, np.cross(a, s)])


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def mix(a, b, w):
    return a + (b - a) * w


class Skeleton:
    def __init__(self, path=MODEL):
        self.bones = xm.Model.FromFile_Bin(str(path), split_meshes=False).bones
        self.index = {b.name: i for i, b in enumerate(self.bones)}
        self.place = np.array([b.offset for b in self.bones])
        self.axes = np.array([b.matrix for b in self.bones], float)

    def leg(self, hip, tag, start, body, goal, pitch):
        """Thigh, shin and foot rotations that put the ankle on its goal, with the knee to the front."""
        knee, ankle, at = self.index["J_Knee" + tag], self.index["J_Ankle" + tag], self.place
        thigh, shin = at[knee] - at[hip], at[ankle] - at[knee]
        a, b = np.linalg.norm(thigh), np.linalg.norm(shin)
        reach = np.clip(np.linalg.norm(goal - start), abs(a - b) + 1, a + b - 0.05)
        line, side = unit(goal - start), body @ [1, 0, 0]
        ahead = unit(np.cross(line, side))
        ahead = -ahead if ahead[1] > 0 else ahead
        c = (a * a + reach * reach - b * b) / (2 * a * reach)
        joint = a * (line * c + ahead * np.sqrt(max(0, 1 - c * c)))
        return (basis(joint, side) @ basis(thigh, [1, 0, 0]).T,
                {knee: basis(line * reach - joint, side) @ basis(shin, [1, 0, 0]).T, ankle: turn([1, 0, 0], pitch)})

    def arm(self, shoulder, tag, chest, directions):
        elbow, wrist, at = self.index["J_Elbow" + tag], self.index["J_Wrist" + tag], self.place
        upper, fore = (unit(v) for v in directions * [-1 if tag == "_RI" else 1, 1, 1])
        rest = at[elbow] - at[shoulder], at[wrist] - at[elbow]
        hinge, bent = np.cross(*rest), np.cross(upper, fore)
        return (chest @ basis(upper, bent) @ basis(rest[0], hinge).T,
                {elbow: chest @ basis(fore, bent) @ basis(rest[1], hinge).T})

    def pose(self, p):
        """Rotation and place of every bone. p comes from waddle()."""
        at = self.place
        spin, spot, fixed = [np.eye(3)] * len(self.bones), at.copy(), {}
        for i, bone in enumerate(self.bones):
            up, name, tag = bone.parent, bone.name, bone.name[-3:]
            if up < 0:
                continue
            spin[i], spot[i] = spin[up], spot[up] + spin[up] @ (at[i] - at[up])
            if name == "J_MainRoot":
                spin[i], spot[i] = p["hips"], at[i] + p["shift"]
            elif name in p["bends"]:
                spin[i] = spin[up] @ p["bends"][name]
            elif name in ("J_Hip_LE", "J_Hip_RI"):
                spin[i], more = self.leg(i, tag, spot[i], spin[up], *p["feet"][tag == "_RI"])
                fixed.update(more)
            elif name in ("J_Shoulder_LE", "J_Shoulder_RI"):
                spin[i], more = self.arm(i, tag, spin[self.index["J_Spine4"]], p["arms"][tag == "_RI"])
                fixed.update(more)
            elif i in fixed:
                spin[i] = fixed[i]
        return np.array(spin), spot


def stride(speed):
    """Ground covered by a left and a right step together."""
    return 28 + 0.36 * speed


def waddle(phase, speed, length, amount, arms, style):
    """One moment of the walk. phase: 0 to 1 is a left and a right step. amount: 0 stands still, 1 is the full walk."""
    quick = np.clip((speed - 40) / 110, 0, 1)
    stance = mix(0.62, 0.42, quick)  # share of the time that a foot is on the ground
    beat = 2 * np.pi * (phase - stance / 2)
    lean, late, hop, swing = np.cos(beat), np.cos(beat - 0.55), np.cos(2 * beat), np.sin(beat)  # lean 1: weight on the left foot
    roll = mix(8.5, 6.5, quick) * style["roll"] * amount
    reach = length * stance / 2 * amount
    feet, turned = [], []
    for side, start in ((1, 0), (-1, 0.5)):
        f = (phase + start) % 1
        if f < stance:
            y, z, pitch = mix(-reach, reach, f / stance), 0, 0
        else:
            s = (f - stance) / (1 - stance)
            y, z = mix(reach, -reach, smooth(s)), np.sin(np.pi * s) * mix(4.5, 7, quick) * amount
            pitch = np.sin(2 * np.pi * s) * mix(12, 24, quick) * amount
        feet.append((np.array([side * 5.2, 2.6 + y, 4.78 + z]), pitch))
        a = np.array(arms, float)
        a[:, 1] += side * swing * mix(0.16, 0.26, quick) * amount
        a[:, 2] += (0.10 * hop - side * late * 0.20 * style["flap"]) * amount
        turned.append(a)
    return {
        "shift": np.array([1.7 * lean * amount, 0, -1.5 - 1.7 * quick * amount + mix(0.5, 1.3, quick) * hop * amount]),
        "hips": turn([0, 0, 1], 7 * swing * amount) @ turn([0, 1, 0], roll * lean) @ turn([1, 0, 0], 7 * quick * amount),
        "bends": {"J_SpineLower": turn([0, 0, 1], -5 * swing * amount),
                  "J_SpineUpper": turn([0, 1, 0], -0.25 * roll * lean),
                  "J_Neck": turn([1, 0, 0], -5 * quick * amount),
                  "J_Head": turn([0, 1, 0], 0.55 * roll * late) @ turn([1, 0, 0], 2 * hop * amount)},
        "feet": feet, "arms": turned}


def squeeze(frames, hits, rest):
    """Arms, forward lean and head tilt for every frame. The arms close on the frame that hurts."""
    calm, wide, tight = (rest, 0, 0), (OPEN, -5, 5), (HUG, 9, 12)
    keys = []
    for i, hit in enumerate(hits):
        gap = hit - (hits[i - 1] if i else -99)
        if gap < 32:  # already hugging: loosen a little and squeeze again
            keys.append((hit - gap * 0.4, tuple(mix(a, b, 0.45) for a, b in zip(tight, wide))))
        else:
            if i:
                keys.append((hits[i - 1] + 9, tight))
            elif hit > 14:
                keys.append((0, calm))
            keys.append((max(0, hit - min(9, 0.6 * hit)), wide))
        keys.append((hit, tight))
    left = frames - 1 - hits[-1]
    keys += [(hits[-1] + 0.45 * left, tight), (frames - 1, tuple(mix(a, b, smooth(left / 20)) for a, b in zip(tight, calm)))]
    out = []
    for t in range(frames):
        k = max((j for j, (at, _) in enumerate(keys) if at <= t), default=0)
        (start, a), (end, b) = keys[k], keys[min(k + 1, len(keys) - 1)]
        w = smooth((t - start) / (end - start)) if end > start else 0
        out.append([mix(x, y, w) for x, y in zip(a, b)])
    return out


def stock(path):
    """What must stay the same for the game: length, ground covered by each frame, and the marks for hits and steps."""
    anim = xa.Anim.FromFile_Bin(str(path))
    root = [p.name.upper() for p in anim.parts].index("TAG_ORIGIN")
    at = np.array([f.parts[root].offset for f in anim.frames])
    ahead = np.array(anim.frames[0].parts[root].matrix[0])
    return anim.framerate, anim.frames[0].frame, (at - at[0]) @ ahead, [(int(n.frame - anim.frames[0].frame), n.string) for n in anim.notes]


def move(skeleton, name, rate, travel, notes):
    """The new move, one (axes, places) for each frame, and its marks."""
    frames = len(travel)
    speed = travel[-1] * rate / (frames - 1)
    rng = np.random.default_rng(zlib.crc32(re.sub("_a[du]_", "_", name).encode()))
    style = {"roll": rng.uniform(0.85, 1.2), "flap": rng.uniform(0.7, 1.3)}
    rest = WIDE if "_au_" in name else RELAXED
    marks = [(f, text) for f, text in notes if text == "zombie_melee"]
    if marks:
        # The feet follow the ground covered, and stand when the stock attack stands.
        pace = np.clip(np.gradient(np.maximum.accumulate(travel)) * rate, 0, None)
        pace = np.convolve(np.pad(pace, 3, "edge"), np.ones(7) / 7, "valid")
        brisk = max(speed, 40)
        poses = []
        for t, (arms, bend, tilt) in enumerate(squeeze(frames, [f for f, _ in marks], rest)):
            p = waddle(max(travel[t], 0) / stride(brisk) + 0.31, brisk, stride(brisk), float(smooth(pace[t] / 30)), arms, style)
            p["shift"][0] += 1.2 * np.sin(2 * np.pi * t / (frames - 1))  # never frozen while it stands
            p["arms"] = [arms, arms]
            for bone, turned in (("J_SpineUpper", turn([1, 0, 0], bend)), ("J_SpineLower", turn([1, 0, 0], bend / 2)), ("J_Head", turn([0, 1, 0], tilt))):
                p["bends"][bone] = turned @ p["bends"][bone]
            poses.append(p)
    else:
        cycles = max(1, round(travel[-1] / stride(speed)))
        length = travel[-1] / cycles
        travel = np.linspace(0, travel[-1], frames)
        poses = [waddle(cycles * t / (frames - 1), speed, length, 1.0, rest, style) for t in range(frames)]
        size = "large" if any("large" in text for _, text in notes) else "small"
        marks = [(round((frames - 1) * (c + half) / cycles), f"footstep_{foot}_{size}")
                 for c in range(cycles) for half, foot in ((0, "left"), (0.5, "right"))]
    out = []
    for p, gone in zip(poses, travel):
        spin, spot = skeleton.pose(p)
        out.append((np.einsum("bij,bkj->bki", spin, skeleton.axes), spot + [0, -gone, 0]))
    return out, marks


def save(path, skeleton, rate, first, poses, marks):
    anim = xa.Anim()
    anim.version, anim.framerate = 3, rate
    anim.parts = [xa.PartInfo(b.name) for b in skeleton.bones]
    for t, (axes, spot) in enumerate(poses):
        frame = xa.Frame(first + t)
        nudged = np.clip(axes + np.sign(axes) * 0.25 / 32767, -1, 1)  # PyCoD truncates when it packs a matrix
        frame.parts = [xa.FramePart(tuple(s), [tuple(r) for r in m]) for s, m in zip(spot.tolist(), nudged.tolist())]
        anim.frames.append(frame)
    anim.notes = [xa.Note(first + f, text) for f, text in sorted(marks)]
    anim.WriteFile_Bin(str(path), version=3)


def make(path):
    skeleton = Skeleton()
    rate, first, travel, notes = stock(path)
    name = path.stem.lower()
    poses, marks = move(skeleton, name, rate, travel, notes)
    save(OUT / f"{name}.XANIM_BIN", skeleton, rate, first, poses, marks)
    return name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=SOURCE, help="xanim_export/ai/zombie of the Mod Tools")
    parser.add_argument("--only", default="", help="part of a name, to make just a few")
    args = parser.parse_args()
    files = sorted(p for p in args.source.rglob("*") if p.suffix.lower() == ".xanim_bin" and NAMES.fullmatch(p.stem) and args.only in p.stem.lower())
    if not files:
        sys.exit(f"No stock moves under {args.source}")
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(6) as pool:
        done = list(pool.map(make, files))
    print(len(done), "moves,", sum(p.stat().st_size for p in OUT.glob("*.XANIM_BIN")) // 1024, "KB")


if __name__ == "__main__":
    main()
