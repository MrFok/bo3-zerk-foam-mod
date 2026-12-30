"""Revolter eye relief and the two relative torso tracks used to aim it."""
from pathlib import Path
from tempfile import TemporaryDirectory

from PyCoD import xanim

EYE = (-.65, 0., 6.70243)
HIP = (7.436184, -3.415242, -7.049068)
TORSO = (-4.631834, 0., -1.376955)


def aim(lower=False):
    pose = xanim.Anim()
    pose.framerate = 60
    pose.parts = [xanim.PartInfo(name) for name in ('tag_view', 'tag_torso')]
    identity = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))
    for i in range(13):
        t = (12-i if lower else i) / 12
        # Bring the stock in after moving the sight across the screen.
        lateral = t*t*(3-2*t)
        depth = lateral * (.68 + .32*t)
        origin = [base - (hip+eye)*f for base, hip, eye, f in
                  zip(TORSO, HIP, EYE, (depth, lateral, lateral))]
        origin[2] -= .26 * 4*t*(1-t)
        frame = xanim.Frame(i)
        frame.parts = [xanim.FramePart((0., 0., 0.), identity), xanim.FramePart(origin, identity)]
        pose.frames.append(frame)
    return pose


def aim_assets():
    data = {}
    with TemporaryDirectory() as folder:
        for action in ('up', 'down'):
            path = Path(folder)/f'fd_relay18_upgraded_ads_{action}.XANIM_BIN'
            aim(lower=action == 'down').WriteFile_Bin(str(path), version=4)
            data[Path('xanim_export/fd')/path.name] = path.read_bytes()
    return data
