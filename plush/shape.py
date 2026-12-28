"""The bear's body: distance fields, the mesh taken from them, and the skin weights.

Units are inches in the donor's space: Z up, the bear looks along -Y, its left side is +X.
Limbs are described for the left side only and mirrored through abs(x).
"""
import numpy as np

EYE = dict(x=3.55, z=71.7, radius=1.3, height=0.8)
NOSE = np.array([0, -12.15, 68.35])
SMILE = dict(center=(0.0, 68.0), radius=2.85, spread=0.98)
PATCH = dict(center=(0.0, 42.3), size=(6.5, 8.2))
MUZZLE = (np.array([0, -8.3, 66.7]), np.array([4.9, 3.9, 3.6]))
EAR = (np.array([7.3, -0.4, 76.2]), np.array([3.9, 1.95, 3.8]))
TAIL = np.array([0, 9.9, 35.6])


def ellipsoid(p, center, radii):
    q = (p - center) / radii
    a = np.linalg.norm(q, axis=1)
    b = np.linalg.norm(q / radii, axis=1)
    return a * (a - 1) / np.maximum(b, 1e-6)


def cone(p, a, b, ra, rb):
    a, b = np.asarray(a, float), np.asarray(b, float)
    h = np.clip((p - a) @ (b - a) / np.dot(b - a, b - a), 0, 1)
    return np.linalg.norm(p - a - h[:, None] * (b - a), axis=1) - (ra + (rb - ra) * h)


def join(a, b, k):
    h = np.maximum(k - abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def carve(a, b, k):
    return -join(-a, -b, k)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def spaced(start, stop, step):
    out = [start]
    while out[-1] < stop:
        out.append(out[-1] + step(out[-1]))
    return np.array(out, float)


class Bear:
    def __init__(self, bones, floor):
        self.bones = bones
        self.index = {b.name: i for i, b in enumerate(bones)}
        self.at = {b.name: np.array(b.offset, float) for b in bones}
        self.floor = floor
        a = self.at
        self.shoulder, self.elbow, self.wrist = (a[f"J_{n}_LE"] for n in ("Shoulder", "Elbow", "Wrist"))
        self.hip, self.knee, self.ankle = (a[f"J_{n}_LE"] for n in ("Hip", "Knee", "Ankle"))
        self.reach = unit(a["J_Mid_LE_1"] - self.wrist)
        self.paw = self.wrist + 3.3 * self.reach + [-0.35, 0, -0.1]
        curl = a["J_Mid_LE_3"] - a["J_Mid_LE_1"]
        self.palm = unit(curl - self.reach * (curl @ self.reach))
        self.arm_plane = unit(np.cross(self.elbow - self.shoulder, self.wrist - self.elbow))
        # Chubby thighs need a little more room between them than the stock legs have.
        self.leg = [self.hip + [0.75, 0, -2.5], self.knee + [0.75, 0, 0], self.ankle + [0.65, -1.4, 1.2]]
        self.foot = self.ankle + [0.75, -4.9, -0.9]

    def parts(self, p):
        """Signed distance to each soft part, before they are blended together."""
        q = np.array(p, float)
        q[:, 0] = abs(q[:, 0])
        torso = join(ellipsoid(q, [0, -0.6, 41.6], np.array([10.3, 9.9, 11.8])),
                     ellipsoid(q, [0, 0.8, 53.5], np.array([7.7, 6.8, 8.3])), 4.0)
        # Elbows sit slightly wide of the bone so the sleeve never fuses with the belly.
        bend = self.elbow + [0.6, 0, 0.3]
        arm = join(cone(q, self.shoulder + [-0.6, 0, -0.4], bend, 4.2, 3.8), cone(q, bend, self.wrist, 3.8, 3.7), 1.0)
        local = np.column_stack([(q - self.paw) @ v for v in
                                 (self.reach, self.palm, np.cross(self.reach, self.palm))])
        arm = join(arm, ellipsoid(local, 0, np.array([4.7, 3.7, 4.3])), 1.5)
        arm = join(arm, cone(q, self.paw, self.at["J_Thumb_LE_3"] + [-0.9, 0, 0.9], 2.2, 1.75), 2.2)
        leg = join(cone(q, self.leg[0], self.leg[1], 5.7, 4.9), cone(q, self.leg[1], self.leg[2], 4.9, 4.5), 1.0)
        leg = join(leg, ellipsoid(q, self.foot, np.array([4.9, 7.4, 5.5])), 2.5)
        leg = carve(leg, self.floor - q[:, 2], 1.4)
        leg = carve(leg, 0.5 - q[:, 0], 1.2)
        muzzle = ellipsoid(q, *MUZZLE)
        skull = join(ellipsoid(q, [0, -0.9, 69.8], np.array([9.7, 8.7, 8.5])),
                     ellipsoid(q, [0, -1.8, 66.6], np.array([9.3, 7.9, 6.0])), 3.0)
        r = self.ear_local(q)
        ear = carve(ellipsoid(r, 0, EAR[1]), -ellipsoid(r, np.array([0, -2.6, 0.3]), np.array([3.0, 1.9, 2.9])), 0.7)
        return dict(torso=torso, arm=arm, leg=leg, skull=skull, muzzle=muzzle, ear=ear,
                    nose=ellipsoid(q, NOSE, np.array([1.75, 1.0, 1.15])),
                    tail=ellipsoid(q, TAIL, np.array([2.7, 2.6, 2.6])),
                    neck=cone(q, [0, 0.6, 57], [0, -0.4, 65], 6.4, 6.0))

    @staticmethod
    def ear_local(q):
        """Mirrored points in the tilted frame of the ear, whose cup opens along -Y."""
        c, s = np.cos(0.42), np.sin(0.42)
        r = q - EAR[0]
        return np.column_stack([c * r[:, 0] - s * r[:, 2], r[:, 1], s * r[:, 0] + c * r[:, 2]])

    def field(self, p):
        d = self.parts(p)
        head = join(join(join(d["skull"], d["muzzle"], 1.5), d["nose"], 0.35), d["ear"], 0.9)
        body = join(join(d["torso"], d["leg"], 2.0), d["arm"], 1.5)
        body = join(join(body, d["tail"], 1.6), d["neck"], 1.5)
        return join(body, head, 1.3)

    def normals(self, p, h=0.06):
        steps = np.eye(3) * h
        return unit(np.column_stack([self.field(p + s) - self.field(p - s) for s in steps]))

    def mesh(self):
        """Dual surface of the field: even quads, so the joints fold cleanly."""
        # Finer over the face than over the limbs. The middle plane must fall on the grid.
        half = spaced(0, 26, lambda x: 0.8 if x < 11 else 1.12)
        axes = [np.r_[-half[:0:-1], half], spaced(-21, 14.5, lambda y: 0.99),
                spaced(-2.2, 84, lambda z: 1.24 if z < 59 else 0.8 if z < 73 else 0.76)]
        grid = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1)
        shape = np.array(grid.shape[:3])
        value = self.field(grid.reshape(-1, 3)).reshape(shape)
        inside = value < 0
        total = np.zeros((*(shape - 1), 3))
        count = np.zeros(shape - 1)
        quads = []
        for axis in range(3):
            u, v = (axis + 1) % 3, (axis + 2) % 3
            a = [slice(None)] * 3
            b = [slice(None)] * 3
            a[axis], b[axis] = slice(0, -1), slice(1, None)
            va, vb = value[tuple(a)], value[tuple(b)]
            edge = np.argwhere(inside[tuple(a)] != inside[tuple(b)])
            t = va[tuple(edge.T)] / (va[tuple(edge.T)] - vb[tuple(edge.T)])
            point = np.column_stack([axes[k][edge[:, k]] for k in range(3)])
            point[:, axis] += t * np.diff(axes[axis])[edge[:, axis]]
            ring = []
            for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                cell = edge.copy()
                cell[:, u] -= du
                cell[:, v] -= dv
                np.add.at(total, tuple(cell.T), point)
                np.add.at(count, tuple(cell.T), 1)
                ring.append(np.ravel_multi_index(cell.T, shape - 1))
            ring = np.column_stack(ring)
            flip = inside[tuple(a)][tuple(edge.T)]
            ring[~flip] = ring[~flip][:, ::-1]
            quads.append(ring)
        quads = np.concatenate(quads)
        used, quads = np.unique(quads, return_inverse=True)
        quads = quads.reshape(-1, 4)
        xyz = (total.reshape(-1, 3)[used] / count.ravel()[used][:, None])
        edges = np.sort(np.concatenate([quads[:, [i, (i + 1) % 4]] for i in range(4)]), axis=1)
        self.edges = np.unique(edges, axis=0)
        for _ in range(24):
            xyz = self.snap(xyz)
            normal = self.normals(xyz)
            pull = self.average(xyz) - xyz
            xyz = xyz + 0.5 * (pull - normal * np.sum(pull * normal, axis=1)[:, None])
        xyz = self.snap(self.snap(xyz))
        # Split each quad along its shorter diagonal.
        a, b, c, d = xyz[quads].transpose(1, 0, 2)
        short = np.linalg.norm(a - c, axis=1) < np.linalg.norm(b - d, axis=1)
        faces = np.where(short[:, None, None], quads[:, [[0, 1, 2], [0, 2, 3]]], quads[:, [[0, 1, 3], [1, 2, 3]]])
        return xyz, faces.reshape(-1, 3), self.normals(xyz)

    def average(self, values):
        a, b = self.edges.T
        out, n = np.zeros_like(values), np.zeros(len(values))
        for i, j in ((a, b), (b, a)):
            np.add.at(out, i, values[j])
            np.add.at(n, i, 1)
        return out / n[:, None]

    def snap(self, xyz):
        return xyz - self.normals(xyz) * self.field(xyz)[:, None]

    def eye_frame(self, side):
        p = np.array([[side * EYE["x"], -14.0, EYE["z"]]])
        for _ in range(60):
            p[:, 1] += 0.7 * self.field(p)
        out = self.normals(p)[0]
        right = unit(np.cross([0, 0, 1], out))
        return p[0], np.array([right, np.cross(out, right), out])

    def eye(self, side, segments=20):
        """A domed button, closed at the back, sunk slightly into the fur."""
        center, frame = self.eye_frame(side)
        profile = [(1.0, -0.45), (1.0, 0.1), (0.93, 0.3), (0.76, 0.5), (0.5, 0.68), (0.25, 0.77)]
        angle = np.arange(segments) * 2 * np.pi / segments
        points = [np.column_stack([EYE["radius"] * r * np.cos(angle), EYE["radius"] * r * np.sin(angle),
                                   np.full(segments, h * EYE["height"] / 0.8)]) for r, h in profile]
        points += [[[0, 0, EYE["height"]]], [[0, 0, -0.45]]]
        local = np.concatenate(points)
        faces = []
        for i in range(len(profile) - 1):
            for j in range(segments):
                a, b = i * segments + j, i * segments + (j + 1) % segments
                faces += [(a, b, b + segments), (a, b + segments, a + segments)]
        top, last = len(local) - 2, (len(profile) - 1) * segments
        for j in range(segments):
            k = (j + 1) % segments
            faces += [(last + j, last + k, top), (k, j, top + 1)]
        faces = np.array(faces)
        xyz = local @ frame + center
        normal = np.zeros_like(xyz)
        cross = np.cross(xyz[faces[:, 1]] - xyz[faces[:, 0]], xyz[faces[:, 2]] - xyz[faces[:, 0]])
        for k in range(3):
            np.add.at(normal, faces[:, k], cross)
        return xyz, faces, unit(normal)

    def weights(self, xyz):
        d = self.parts(xyz)
        out = np.zeros((len(xyz), len(self.bones)))
        left = xyz[:, 0] >= 0
        q = xyz.copy()
        q[:, 0] = abs(q[:, 0])
        z = xyz[:, 2]

        def add(name, w):
            """A '#' in the name means the bone on whichever side the point is."""
            if "#" in name:
                for side, mask in (("_LE", left), ("_RI", ~left)):
                    out[:, self.index[name.replace("#", side)]] += w * mask
            else:
                out[:, self.index[name]] += w

        def along(a, b):
            return (q - a) @ unit(b - a)

        head = np.minimum.reduce([d["skull"], d["muzzle"], d["ear"], d["nose"]])
        body = np.minimum.reduce([d["torso"], d["arm"], d["leg"], d["tail"]])
        head = ramp(body - head, -1.8, 1.6) * ramp(z, 59, 62)
        neck = 2 * (1 - head) ** 2 * head  # only where head and body blend
        add("J_Head", head)
        add("J_Neck", neck)
        rest = 1 - head - neck

        trunk = np.minimum(d["torso"], d["neck"])
        arm = rest * ramp(trunk - d["arm"], -3.0, 3.0)
        leg = (rest - arm) * ramp(trunk - d["leg"], -3.6, 3.6) * (z < 43)
        spine = rest - arm - leg

        upper = np.linalg.norm(self.elbow - self.shoulder)
        fore = np.linalg.norm(self.wrist - self.elbow)
        s = along(self.shoulder, self.elbow)
        e = along(self.elbow, self.wrist)
        # The bisector keeps the fold square to both halves of the arm.
        elbow = ramp(0.5 * (s - upper + e), -3.9, 3.9)
        clavicle = 0.55 * (1 - ramp(s, -4.0, 3.0))
        twist = 0.24 * ramp(s, 0, 5) * (1 - ramp(s, 6, 10))
        add("J_Clavicle#", arm * (1 - elbow) * clavicle)
        add("J_ShoulderTwist#", arm * (1 - elbow) * (1 - clavicle) * twist)
        add("J_Shoulder#", arm * (1 - elbow) * (1 - clavicle) * (1 - twist))
        turn = ramp(e, 0.35 * fore, 0.8 * fore)
        hand = ramp(e, fore - 1.8, fore + 1.6)
        add("J_Elbow#", arm * elbow * (1 - turn))
        add("J_WristTwist#", arm * elbow * turn * (1 - hand))
        paw = arm * elbow * turn * hand
        # The mitten: thumb bump on its own chain, the front shared by two finger chains.
        ahead = (q - self.wrist) @ self.reach
        thumb = 0.8 * ramp((q - self.paw) @ unit([-0.95, 0.1, 0.25]), 2.0, 4.6)
        add("J_Thumb#_1", paw * thumb * 0.4)
        add("J_Thumb#_2", paw * thumb * 0.6)
        paw = paw * (1 - thumb)
        first = ramp(ahead, 2.0, 6.0) * 0.85
        tips = ramp(ahead, 4.6, 8.2) * 0.75
        across = self.at["J_Pinky_LE_1"] - self.at["J_Index_LE_1"]
        across = unit(across - self.reach * (across @ self.reach))
        lane = ramp((q - self.paw) @ across, -3.4, 3.4)
        add("J_Wrist#", paw * (1 - first))
        for name, share in (("Index", 1 - lane), ("Ring", lane)):
            add(f"J_{name}#_1", paw * first * share * (1 - tips))
            add(f"J_{name}#_2", paw * first * share * tips)

        h = along(self.hip, self.knee)
        k = along(self.knee, self.ankle)
        thigh = np.linalg.norm(self.knee - self.hip)
        knee = ramp(0.5 * (h - thigh + k), -4.4, 4.4)
        root = 0.5 * (1 - ramp(h, -1, 7))
        twist = 0.62 * (1 - ramp(h, 4, 15))
        add("J_MainRoot", leg * (1 - knee) * root)
        add("J_HipTwist#", leg * (1 - knee) * (1 - root) * twist)
        add("J_Hip#", leg * (1 - knee) * (1 - root) * (1 - twist))
        ankle = ramp(8.4 - z + 0.25 * (2 - xyz[:, 1]), -2.0, 3.6)
        ball = 0.85 * ramp(-xyz[:, 1], 0.2, 4.6) * ramp(8.4 - z, 0, 4)
        add("J_Knee#", leg * knee * (1 - ankle))
        add("J_Ankle#", leg * knee * ankle * (1 - ball))
        add("J_Ball#", leg * knee * ankle * ball)

        knots = [38.0, 42.2, 46.6, 51.2]
        steps = [ramp(z, a, b) for a, b in zip(knots, knots[1:])]
        add("J_MainRoot", spine * (1 - steps[0]))
        add("J_SpineLower", spine * steps[0] * (1 - steps[1]))
        add("J_SpineUpper", spine * steps[1] * (1 - steps[2]))
        add("J_Spine4", spine * steps[2])

        for _ in range(8):
            out = 0.5 * out + 0.5 * self.average(out)
        # Treyarch's converter reports an error above four bones per point, and on tiny weights.
        # Trimming in rounds, smoothing between them, keeps the skin from creasing.
        for _ in range(4):
            out = 0.5 * out + 0.5 * self.average(out)
            np.put_along_axis(out, np.argsort(-out, axis=1)[:, 4:], 0, axis=1)
            out[out < 0.02] = 0
            out /= out.sum(1, keepdims=True)
        return out
