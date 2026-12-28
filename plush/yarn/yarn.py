"""Build the friendly yarn ball that stands in for the rolling ball monster.

uv run --no-project --python 3.11 --with numpy --with scipy --with numba --with pillow python -B plush/yarn/yarn.py

Units are inches, the centre is (0, 0, 0): +X is the face, +Y the ball's left, +Z up.
"""
import os
import sys
import tempfile
from pathlib import Path

for name in ("NUMBA_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(name, "4")
# Compiled helpers of the shared scripts stay out of the repo.
os.environ.setdefault("NUMBA_CACHE_DIR", str(Path(tempfile.gettempdir(), "fd_yarn_numba")))

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / ".build")]
from PyCoD import xmodel as xm
from paint import SIZE, blend, even, strands, surface
from preview import render
from shape import ramp, unit
from teddy import arrays, exact, read

NAME = "fd_yarn"
MODEL = HERE / f"{NAME}.XMODEL_BIN"
LIMIT = 9000

CORE = 15.2
FLOOR = 15.4    # bottom of the grooves of a strand lying on nothing
BULGE = 0.75    # height of a strand above its grooves
STEP = 0.75     # one winding on top of another
WIDE = 2.75     # strand width
MIDDLE = 17.0   # radius at which widths are measured

CORAL, RED, PEACH, CREAM = (224, 86, 68), (201, 58, 56), (246, 150, 118), (252, 205, 164)
# Each winding: its axis, the colour of every strand, and who lies on top (more is higher).
BANDS = [
    dict(axis=(-0.04, 0.0, 1.0), colors=[CORAL] * 6, rank=(0.0, 9.0)),
    dict(axis=(0.12, 0.72, 0.68), colors=[CORAL, PEACH, PEACH, CORAL, RED], rank=(3.0, 0.0)),
    dict(axis=(0.1, -0.76, 0.64), colors=[RED, CORAL, CORAL, RED, CORAL], rank=(2.0, 0.0)),
    dict(axis=(0.68, 0.5, -0.54), colors=[CORAL, CREAM, CREAM, CORAL], rank=(4.0, 0.0)),
    dict(axis=(-0.25, 0.96, -0.12), colors=[RED, CORAL, RED, CORAL, RED], rank=(1.0, 0.0)),
]

EYE = dict(y=5.1, z=3.3, radius=3.35, seat=17.55)
# The button from its middle to the back of its rim: (distance from the middle, height).
BUTTON = np.array([(0, 0.62), (0.7, 0.63), (1.45, 0.68), (2.05, 0.8), (2.45, 1.12), (2.85, 1.2),
                   (3.18, 1.0), (3.35, 0.55), (3.35, 0.0), (3.1, -1.1)])
HOLES = [(sx * 0.62, sy * 0.52) for sx in (-1, 1) for sy in (-1, 1)]
SMILE = dict(z=0.2, radius=4.7, spread=0.78)  # an arc on the face, centre height and size
THREAD = (78, 30, 30)
STITCH = (236, 188, 146)


def cover(band, d):
    """1 where the winding lies over direction d, fading to 0 at its edges."""
    half = len(band["colors"]) * WIDE / 2 / MIDDLE
    angle = np.arcsin(np.clip(d @ unit(band["axis"]), -1, 1))
    return ramp(half - np.abs(angle), -0.09, 0.09)


def above(i, j, d):
    """1 where winding i lies on top of winding j."""
    rank = [BANDS[k]["rank"][0] + BANDS[k]["rank"][1] * d[..., 0] for k in (i, j)]
    return ramp(rank[0] - rank[1], -0.35, 0.35)


def floor(i, d):
    """Radius of the grooves of winding i: it rides over whatever it crosses."""
    rise = sum(cover(band, d) * above(i, j, d) for j, band in enumerate(BANDS) if j != i)
    rise = np.minimum(STEP * rise, 2.6)
    # An even cushion for the face: it sits two windings up, everything else at most one.
    front = ramp(d[..., 0], 0.62, 0.84)
    target = 2 * STEP if i == 0 else np.minimum(rise, STEP)
    return FLOOR + rise + (target - rise) * front


def profile(u):
    """Rounded cross section of a strand, u from -1 to 1."""
    low = np.sqrt(1 - 0.96 ** 2)
    return (np.sqrt(1 - (0.96 * np.clip(u, -1, 1)) ** 2) - low) / (1 - low)


class Mesh:
    """Collects grids of quads. attr is (along in inches, across, piece) for the painter."""

    def __init__(self):
        self.xyz, self.normals, self.uv, self.attr, self.faces, self.kind = [], [], [], [], [], []
        self.count = 0

    def grid(self, kind, xyz, normals, pixels, attr, keep=None):
        """Arrays of rows x columns. Seen from outside, columns run right and rows run down."""
        rows, cols = xyz.shape[:2]
        at = self.count + np.arange(rows * cols).reshape(rows, cols)
        a, b, c, d = at[:-1, :-1], at[1:, :-1], at[1:, 1:], at[:-1, 1:]
        tri = np.stack([np.stack([a, b, c], -1), np.stack([a, c, d], -1)], -2)
        if keep is not None:
            tri = tri[keep]
        self.faces.append(tri.reshape(-1, 3))
        self.kind += [kind] * len(self.faces[-1])
        for out, values in ((self.xyz, xyz), (self.normals, normals), (self.attr, attr)):
            out.append(values.reshape(-1, 3))
        self.uv.append(pixels.reshape(-1, 2) / SIZE)
        self.count += rows * cols

    def done(self):
        xyz, normals, uv, attr = (np.concatenate(x) for x in (self.xyz, self.normals, self.uv, self.attr))
        faces, kind = np.concatenate(self.faces), np.array(self.kind)
        a, b = xyz[faces[:, 1]] - xyz[faces[:, 0]], xyz[faces[:, 2]] - xyz[faces[:, 0]]
        solid = np.linalg.norm(np.cross(a, b), axis=1) > 0.004
        faces, kind = faces[solid], kind[solid]
        used, faces = np.unique(faces, return_inverse=True)
        return xyz[used], unit(normals[used]), faces.reshape(-1, 3), uv[used], attr[used], kind


def rect(box, across, along):
    """Pixel positions of a grid inside (left, top, width, height)."""
    x, y, w, h = box
    u, v = np.meshgrid(x + along * w, y + across * h)
    return np.stack([u, v], -1)


def winding(mesh, i, k, piece, box):
    """One strand: a ring round the ball, rounded on top. Parts under other strands are left out."""
    band = BANDS[i]
    a = unit(band["axis"])
    # The join of the ring goes to the side facing back and down.
    e1 = unit(np.array([-1, 0, -0.5]) - a * (a @ [-1, 0, -0.5]))
    e2 = np.cross(a, e1)
    step = WIDE / MIDDLE
    middle = (k - (len(band["colors"]) - 1) / 2) * step
    segments = int(round(38 * np.cos(middle)))
    length = 2 * np.pi * MIDDLE * np.cos(middle)

    def direction(t, u):
        lat = (middle - u * step / 2)[..., None]
        return np.cos(lat) * (np.cos(t)[..., None] * e1 + np.sin(t)[..., None] * e2) + np.sin(lat) * a

    def point(t, u):
        d = direction(t, u)
        return d * (floor(i, d) + BULGE * profile(u))[..., None]

    across = np.array([-1, -0.74, 0, 0.74, 1.0])
    rows = (across + 1) / 2 * 0.86 + 0.07
    skirt = np.zeros(len(across), bool)
    if k == len(band["colors"]) - 1:
        across, rows, skirt = np.r_[-1, across], np.r_[0, rows], np.r_[True, skirt]
    if k == 0:
        across, rows, skirt = np.r_[across, 1], np.r_[rows, 1], np.r_[skirt, True]
    t, u = np.meshgrid(np.linspace(0, 2 * np.pi, segments + 1), across)
    soft = np.clip(u, -0.93, 0.93)
    normals = np.cross(point(t, soft + 0.02) - point(t, soft - 0.02), point(t + 0.01, soft) - point(t - 0.01, soft))
    normals = unit(normals)
    normals *= np.sign(np.sum(normals * direction(t, u), axis=-1))[..., None]
    xyz = point(t, u)
    xyz[skirt] = direction(t[skirt], u[skirt]) * CORE
    # A wall faces away from the strand, across it.
    wall = direction(t[skirt], u[skirt] + 0.02) - direction(t[skirt], u[skirt] - 0.02)
    normals[skirt] = unit(wall) * np.sign(u[skirt])[..., None]

    # A quad is hidden when every sample of it is under a winding that rides higher.
    f = np.linspace(0, 1, 4)
    ts = t[0, :-1, None] + np.diff(t[0])[:, None] * f
    us = across[:-1, None] + np.diff(across)[:, None] * f
    d = direction(ts[None, :, None, :] + 0 * us[:, None, :, None], us[:, None, :, None] + 0 * ts[None, :, None, :])
    under = np.zeros(d.shape[:-1], bool)
    for j, other in enumerate(BANDS):
        if j != i:
            under |= (cover(other, d) > 0.97) & (floor(j, d) > floor(i, d) + BULGE - 0.08)
    keep = ~under.all((2, 3))

    pixels = rect(box, rows, np.linspace(0, 1, segments + 1))
    attr = np.stack([t / (2 * np.pi) * length, u, np.full(t.shape, piece)], -1)
    mesh.grid("yarn", xyz, normals, pixels, attr, keep)


def surface_radius(p):
    """Outer radius of the face winding under direction p."""
    d = unit(p)
    step = WIDE / MIDDLE
    lat = np.arcsin(np.clip(d @ unit(BANDS[0]["axis"]), -1, 1))
    u = 2 * np.mod(lat / step, 1) - 1  # six strands, so their edges fall on whole steps
    return floor(0, d) + BULGE * profile(u)


def tube(mesh, kind, path, radius, box, sides=7, piece=0):
    """A round thread along the path."""
    along = unit(np.gradient(path, axis=0))
    n1 = unit(np.cross(along, unit(path + [0.01, 0.02, 0.03])))
    n2 = np.cross(along, n1)
    angle = np.linspace(0, 2 * np.pi, sides + 1)
    normals = np.cos(angle)[:, None, None] * n1 + np.sin(angle)[:, None, None] * n2
    xyz = path + normals * np.asarray(radius)[None, :, None]
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    attr = np.stack([np.broadcast_to(length, xyz.shape[:2]),
                     np.broadcast_to(angle[:, None] / (2 * np.pi), xyz.shape[:2]), np.full(xyz.shape[:2], piece)], -1)
    mesh.grid(kind, xyz, normals, rect(box, angle / (2 * np.pi), length / length[-1]), attr)


def eye_frame(side):
    """Seat of a button and its right, up and out directions."""
    out = unit([np.sqrt(EYE["seat"] ** 2 - EYE["y"] ** 2 - EYE["z"] ** 2), side * EYE["y"], EYE["z"]])
    seat = out * EYE["seat"]
    out = unit(out + [0.7, 0, 0])  # turned a little toward whoever is in front
    right = unit(np.cross([0, 0, 1], out))
    return seat, np.array([right, np.cross(out, right), out])


def button(mesh, side, centre, sides=26):
    seat, frame = eye_frame(side)
    r, h = BUTTON.T
    slope = unit(np.gradient(BUTTON, axis=0))
    far = np.r_[0, np.cumsum(np.hypot(*np.diff(BUTTON, axis=0).T))]
    angle = np.linspace(0, 2 * np.pi, sides + 1)
    ring = np.stack([np.cos(angle), np.sin(angle)], 1)
    local = np.dstack([r[:, None, None] * ring[None], np.broadcast_to(h[:, None], (len(r), sides + 1))])
    normal = np.dstack([-slope[:, 1, None, None] * ring[None],
                        np.broadcast_to(slope[:, 0, None], (len(r), sides + 1))])
    pixels = centre + (far / far[-1] * 228)[:, None, None] * ring[None] * [1, -1]
    attr = np.dstack([local[..., 0], local[..., 1], np.full(local.shape[:2], side)])
    mesh.grid("button", seat + local @ frame, normal @ frame, pixels, attr)


def threads(mesh):
    """Two level stitches through the four holes of each button."""
    s = np.linspace(0, 1, 7)
    n = 0
    for side in (-1, 1):
        seat, frame = eye_frame(side)
        for y in (-0.52, 0.52):
            x = -0.62 + 1.24 * s
            z = 0.4 + 0.52 * np.sin(np.pi * s) ** 0.5
            path = seat + np.stack([x, np.full(len(s), y), z], 1) @ frame
            tube(mesh, "stitch", path, np.full(len(s), 0.21), (1500 + 130 * n, 1990, 120, 46), sides=6, piece=n)
            n += 1


def on_face(y, z, lift):
    """A point the given height above the face, straight back from (y, z)."""
    p = np.stack([np.sqrt(17.4 ** 2 - y ** 2 - z ** 2), y, z], 1)
    return unit(p) * (surface_radius(p) + lift)[:, None]


def smile(mesh):
    turn = np.linspace(-SMILE["spread"], SMILE["spread"], 21)
    y = SMILE["radius"] * np.sin(turn)
    z = SMILE["z"] - SMILE["radius"] * np.cos(turn)
    lift = np.full(len(turn), 0.34)
    lift[[0, -1]] = -0.1
    tube(mesh, "smile", on_face(y, z, lift), np.r_[0.28, np.full(19, 0.46), 0.28], (1420, 1560, 610, 90))
    s = np.linspace(-0.85, 0.85, 7)
    for k, i in enumerate((1, -2)):  # a short stitch holds each end
        across = np.array([np.cos(turn[i]), np.sin(turn[i])])  # along the smile
        way = np.array([-across[1], across[0]])
        lift = np.array([-0.15, 0.3, 0.55, 0.6, 0.55, 0.3, -0.15])
        tube(mesh, "smile", on_face(y[i] + s * way[0], z[i] + s * way[1], lift), np.full(7, 0.3),
             (1420 + 160 * k, 1660, 140, 60), sides=6)


def tail(mesh):
    """One loose end of yarn flopping out low on the ball's left."""
    start = unit([0.12, 0.8, -0.58])
    p = np.array([start * 15.8, start * 20.9, [3.4, 17.6, -14.8], [7.0, 13.8, -16.0]])
    s = np.linspace(0, 1, 15)[:, None]
    path = (1 - s) ** 3 * p[0] + 3 * s * (1 - s) ** 2 * p[1] + 3 * s ** 2 * (1 - s) * p[2] + s ** 3 * p[3]
    radius = np.r_[np.full(12, 0.95), 0.85, 0.6, 0.12]
    tube(mesh, "tail", path, radius, (1420, 1740, 610, 120), sides=8)


def core(mesh):
    """The wound heart of the ball, seen only between strands."""
    edge = np.linspace(-1, 1, 7)
    u, v = np.meshgrid(edge, -edge)
    for k, out in enumerate(np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)])):
        up = np.array([0, 0, 1]) if out[2] == 0 else np.array([1, 0, 0])
        right = np.cross(up, out)
        d = unit(out + np.tan(u * np.pi / 4)[..., None] * right + np.tan(v * np.pi / 4)[..., None] * up)
        box = (970 + 150 * (k % 3), 1570 + 150 * (k // 3), 138, 138)
        mesh.grid("core", d * CORE, d, rect(box, (edge + 1) / 2, (edge + 1) / 2), d * CORE)


def generate():
    mesh = Mesh()
    rings = [(i, k) for i, band in enumerate(BANDS) for k in range(len(band["colors"]))]
    height = 1536 // len(rings)
    for piece, (i, k) in enumerate(rings):
        winding(mesh, i, k, piece, (8, 4 + piece * height, SIZE - 16, height - 7))
    core(mesh)
    for side, x in ((-1, 248), (1, 724)):
        button(mesh, side, np.array([x, 1795]))
    threads(mesh)
    smile(mesh)
    tail(mesh)
    data = mesh.done()
    if len(data[2]) > LIMIT:
        raise ValueError(f"{len(data[2])} triangles is over the limit of {LIMIT}")
    return data, rings


def write(path, xyz, faces, normals, uv):
    model = xm.Model(NAME)
    bone = xm.Bone("tag_origin", -1)
    bone.offset, bone.scale = (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)
    bone.matrix = exact(np.eye(3))
    model.bones.append(bone)
    mesh = xm.Mesh(NAME)
    mesh.verts = [xm.Vertex(tuple(p), [(0, 1.0)]) for p in xyz.tolist()]
    for tri in faces.tolist():
        face = xm.Face(0, 0)
        points = [xm.FaceVertex(v, tuple(normals[v].tolist()), (1.0,) * 4, tuple(uv[v].tolist())) for v in tri]
        face.indices = points[::-1]  # the format winds clockwise
        mesh.faces.append(face)
    model.meshes = [mesh]
    model.materials = [xm.Material(NAME, "Phong", {"color": f"{NAME}_c.tga"})]
    model.WriteFile_Bin(str(path), version=7)


def check(model):
    """Everything about the mesh that must hold. Returns its counts."""
    assert model.version == 7 and len(model.meshes) == 1
    assert [m.name for m in model.materials] == [NAME]
    xyz, faces, normals, weights, uv, corner = arrays(model)
    assert [(b.name, b.parent, tuple(b.offset)) for b in model.bones] == [("tag_origin", -1, (0, 0, 0))]
    assert np.allclose(model.bones[0].matrix, np.eye(3))
    for values in (xyz, weights, uv, corner):
        assert np.isfinite(values).all()
    assert len(faces) <= LIMIT
    assert np.array_equal(np.unique(faces), np.arange(len(xyz)))
    assert np.allclose(weights, 1)
    assert uv.min() >= 0 and uv.max() <= 1
    assert np.allclose(np.linalg.norm(corner, axis=2), 1, atol=2e-4)
    cross = np.cross(xyz[faces[:, 1]] - xyz[faces[:, 0]], xyz[faces[:, 2]] - xyz[faces[:, 0]])
    area = np.linalg.norm(cross, axis=1) / 2
    assert area.min() > 1e-3
    assert np.min(np.sum(cross[:, None] * corner, axis=2) / area[:, None]) > 0
    a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    assert np.min(a[:, 1] * b[:, 0] - a[:, 0] * b[:, 1]) > 1e-9
    return dict(vertices=len(xyz), triangles=len(faces))


def pixels_per_inch(xyz, faces, uv):
    """Per triangle: texels per inch along the picture's columns and rows."""
    p, t = xyz[faces], uv[faces] * SIZE
    e = p[:, 1:] - p[:, :1]
    d = t[:, 1:] - t[:, :1]
    jacobian = np.linalg.solve(d, e)  # inches per texel, rows are d/dcolumn and d/drow
    return 1 / np.maximum(np.linalg.norm(jacobian, axis=2), 1e-3)


def plies(s, across, piece, pitch, seed):
    """Twisted ply: 1 on top of a ply, 0 in the crease, plus fibres lying along it."""
    ply = np.abs(np.sin(np.pi * (s + 0.95 * across) / pitch)) ** 0.55
    spot = np.column_stack([s, across, 7.0 * piece])
    lie = np.tile(np.array([-0.69, 0.72, 0], np.float32), (len(s), 1))
    return ply, even(strands(spot, lie, 0.075, 0.28, 4, seed))


def textures(uv, xyz, faces, normals, attr, kind, rings):
    rows, cols, tri, p, normal, _ = surface(uv[faces], xyz, faces, normals, np.zeros(len(xyz)))
    q = surface(uv[faces], attr, faces, normals, np.zeros(len(xyz)))[3]
    what = kind[tri]
    color = np.zeros((len(p), 3), np.float32)
    height = np.zeros(len(p))  # inches, for the normal map
    gloss = np.full(len(p), 20.0)
    spec = np.full(len(p), 20.0)
    d = unit(p)

    m = what == "yarn"
    piece = np.rint(q[m, 2]).astype(int)
    u = np.clip(q[m, 1], -1, 1)
    across = np.arcsin(0.96 * u) / np.arcsin(0.96) * WIDE / 2 * 1.12
    band = np.array([i for i, _ in rings])[piece]
    base = np.array([BANDS[i]["colors"][k] for i, k in rings], np.float32)[piece]
    base *= (1 + 0.045 * np.sin(2.4 * piece))[:, None]
    ply, fibre = plies(q[m, 0], across, piece, 1.25, 11)
    # The shadow a higher winding throws on the one it crosses.
    dm = d[m]
    cast = np.zeros(len(dm))
    for j, other in enumerate(BANDS):
        half = len(other["colors"]) * WIDE / 2 / MIDDLE
        gap = (np.abs(np.arcsin(np.clip(dm @ unit(other["axis"]), -1, 1))) - half) * MIDDLE
        for i in range(len(BANDS)):
            if i != j:
                mine = band == i
                cast[mine] = np.maximum(cast[mine], above(j, i, dm[mine]) * np.exp(-(np.maximum(gap[mine], 0) / 0.9) ** 2))
    tone = (0.74 + 0.3 * ply) * (1 + 0.2 * (fibre - 0.5)) * (1 - 0.34 * ramp(np.abs(u), 0.66, 1.0)) * (1 - 0.34 * cast)
    color[m] = base * tone[:, None] + 26 * (ramp(fibre, 0.6, 0.95) * ply)[:, None]
    height[m] = 0.2 * ply + 0.05 * (fibre - 0.5)
    gloss[m] = 18 + 10 * ply
    spec[m] = 18 + 8 * ply

    m = what == "core"
    s = p[m] @ unit([0.5, 0.6, 0.62])
    ply, fibre = plies(s, p[m] @ unit([0.7, -0.7, 0.1]), np.zeros(m.sum()), 1.1, 23)
    color[m] = np.array(RED, np.float32) * ((0.45 + 0.3 * ply) * (1 + 0.15 * (fibre - 0.5)))[:, None]
    height[m] = 0.2 * ply

    m = what == "tail"
    ply, fibre = plies(q[m, 0], q[m, 1] * 5.9, np.zeros(m.sum()), 1.45, 31)
    color[m] = np.array(CORAL, np.float32) * ((0.72 + 0.32 * ply) * (1 + 0.2 * (fibre - 0.5)))[:, None]
    height[m] = 0.2 * ply + 0.05 * (fibre - 0.5)

    for name, shade, pitch in (("smile", THREAD, 0.55), ("stitch", STITCH, 0.3)):
        m = what == name
        twist = np.abs(np.sin(np.pi * (q[m, 0] / pitch + 2 * q[m, 1]))) ** 0.5
        color[m] = np.array(shade, np.float32) * (0.72 + 0.42 * twist)[:, None]
        height[m] = 0.07 * twist
        gloss[m] = 46
        spec[m] = 28

    # Rosy cheeks, and soft shadows where the buttons and the smile press into the yarn.
    soft = (what == "yarn") | (what == "core")
    x, y, z = p.T
    cheek = ramp(-np.hypot((np.abs(y) - 9.0) / 2.5, (z + 2.4) / 1.7), -1.3, -0.55) * (x > 0) * soft
    color = blend(color, color * 0.25 + np.array([255, 130, 158], np.float32) * 0.75, 0.85 * cheek)
    for side in (-1, 1):
        seat, frame = eye_frame(side)
        u, v, _ = ((p - seat) @ frame.T).T
        ring = np.hypot(u, v + 0.35) - EYE["radius"]
        near = soft & (ring < 2) & (x > 0)
        color[near] *= (1 - 0.45 * np.exp(-((np.maximum(ring[near], 0) / 0.65) ** 2)))[:, None]
    turn = np.clip(np.arctan2(y, SMILE["z"] - z), -SMILE["spread"], SMILE["spread"])
    gap = np.hypot(y - SMILE["radius"] * np.sin(turn), z + 0.25 - SMILE["z"] + SMILE["radius"] * np.cos(turn))
    near = soft & (x > 0) & (gap < 2)
    color[near] *= (1 - 0.3 * np.exp(-((gap[near] / 0.7) ** 2)))[:, None]

    # Black buttons: four holes, a shiny rim and a painted glint.
    m = what == "button"
    u, v = q[m, 0], q[m, 1]
    r = np.hypot(u, v) / EYE["radius"]
    hole = np.minimum.reduce([np.hypot(u - a, v - b) for a, b in HOLES])
    ink = np.array([[20, 14, 15]], np.float32) + 20 * np.exp(-((r - 0.86) / 0.09) ** 2)[:, None]
    ink = blend(ink, (112, 92, 88), ramp(-hole, -0.44, -0.37))
    ink = blend(ink, (3, 2, 2), ramp(-hole, -0.31, -0.25))
    glint = (ramp(-np.hypot(u + 1.3, v - 1.5), -0.8, -0.66) + 0.75 * ramp(-np.hypot(u - 1.55, v + 1.3), -0.3, -0.18)
             + 0.3 * np.exp(-((r - 0.86) / 0.055) ** 2) * ramp(unit(np.column_stack([u, v]) + 1e-6) @ unit([-1, 1]), 0.55, 0.95))
    color[m] = blend(ink, (250, 248, 244), np.clip(glint, 0, 1))
    height[m] = -0.12 * ramp(-hole, -0.37, -0.22)
    gloss[m] = 226
    spec[m] = 92

    field = np.zeros((SIZE, SIZE))
    valid = np.zeros((SIZE, SIZE), bool)
    density = np.zeros((SIZE, SIZE, 2))
    field[rows, cols], valid[rows, cols] = height, True
    density[rows, cols] = pixels_per_inch(xyz, faces, uv)[tri]
    near = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    field, density = field[near[0], near[1]], density[near[0], near[1]]
    dy, dx = np.gradient(field)
    bump = unit(np.stack([-dx * density[..., 0], dy * density[..., 1], np.ones_like(dx)], axis=2))

    def sheet(values):
        full = np.zeros((SIZE, SIZE, 3), np.uint8)
        values = np.clip(np.round(values), 0, 255).astype(np.uint8)
        full[rows, cols] = values if values.ndim == 2 else values[:, None]
        return Image.fromarray(full[near[0], near[1]])

    result = dict(c=sheet(color), g=sheet(gloss), s=sheet(spec),
                  n=Image.fromarray(np.uint8(np.round(127.5 + 127.5 * bump))))
    for suffix, image in result.items():
        image.save(HERE / f"{NAME}_{suffix}.tga")


def previews():
    """Pictures come from the files on disk, not from the generator's memory."""
    xyz, faces, normals, _, uv, _ = arrays(read(MODEL))
    maps = {}
    for s in "cngs":
        with Image.open(HERE / f"{NAME}_{s}.tga") as image:
            maps[s] = np.asarray(image, dtype=np.float32)
    for name, direction in dict(front=[1, 0, 0.06], side=[0.02, 1, 0.06], back=[-1, 0, 0.06]).items():
        render(xyz[faces], normals[faces], uv, maps, direction, (1100, 1100)).save(HERE / f"yarn-{name}.png")


def build():
    (xyz, normals, faces, uv, attr, kind), rings = generate()
    temp = MODEL.with_suffix(".tmp")
    write(temp, xyz, faces, normals, uv)
    print(check(read(temp)), f"reach {np.linalg.norm(xyz, axis=1).max():.2f} in")
    textures(uv, xyz, faces, normals, attr, kind, rings)
    temp.replace(MODEL)
    previews()


if __name__ == "__main__":
    build()
