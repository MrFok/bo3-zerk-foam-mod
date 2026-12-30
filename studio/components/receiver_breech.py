from math import cos, pi, radians, sin, tan

from ..mesh import box, cyl, fillet, lathe, loft, panel, rect, spring, sweep, tube
from ..modifiers import cut
from ..specs import C, H, HALF_WIDTH, K, O, P, S, Y


def build():
    flank = HALF_WIDTH["receiver"]
    crown = HALF_WIDTH["receiver_top"]

    def section(x, width, top, ridge, shoulder, floor):
        half = [
            (top - 0.07, ridge),
            (top, ridge - 0.055),
            (top, ridge - 0.16),
            (width, shoulder),
            (width, floor + 0.16),
            (width - 0.17, floor),
        ]
        return x, fillet(half + [(-y, z) for y, z in reversed(half)], 0.038, 3)

    sections = [
        section(4.15, 0.74, 0.46, 0.46, 0.10, -0.92),
        section(4.55, 0.96, 0.52, 0.98, 0.31, -0.92),
        section(4.91, flank, 0.52, 1.21, 0.42, -0.95),
        section(5.30, flank, 0.52, 1.21, 0.42, -0.95),
        section(6.12, flank, crown, 1.21, 0.42, -0.95),
        section(7.85, flank, crown, 1.21, 0.42, -0.95),
        section(8.68, flank, crown, 1.21, 0.42, -2.67),
        section(9.18, flank, crown, 1.21, 0.42, -2.85),
        section(17.32, flank, crown, 1.21, 0.42, -2.85),
        section(17.39, 0.99, 0.56, 1.16, 0.39, -2.79),
    ]
    shell = loft("D Receiver", Y, sections, "X", 0)
    cut(shell, box("D well tool", Y, 14.382, 17.8, -0.65, 0.65, -3, -1.28, None))
    cut(shell, box("D split", Y, 5.12, 13.48, -0.0065, 0.0065, 1.204, 1.27, None))
    finial()
    jam_door(shell)
    left(shell)
    breech(shell)
    hub(shell)
    for side in (-1, 1):
        markings(shell, side)
        panel(
            "D Shoulder molding",
            Y,
            [(4.96, 0.20), (9.73, 0.20), (10.53, -0.05), (10.64, -0.18), (9.69, 0.04), (5.11, 0.04)],
            side * 1.04,
            side * 1.083,
            0.014,
            0.055,
        )


def finial():
    profile = [(4.05, 0.25), (4.55, 0.25), (4.60, 0.94), (4.42, 0.84), (4.12, 0.53), (4.05, 0.41)]
    panel("D Spine socket", S, profile, -0.64, 0.64, 0.036, 0.054)
    crest = [(4.07, 0.40), (4.18, 0.41), (4.60, 0.91), (4.58, 0.98), (4.41, 0.90), (4.07, 0.54)]
    for i in range(-2, 3):
        y = i * 0.241
        panel("D Spine slat", S, crest, y - 0.11, y + 0.11, 0.013, 0.034)


def jam_door(shell):
    cut(shell, box("D track relief", Y, 13.45, 17.25, -0.72, 0.72, 1.012, 1.4, None))
    cut(shell, box("D hatch recess", Y, 13.45, 17.25, -0.58, 0.58, 0.85, 1.4, None))
    box("D Jam door track", C, 13.46, 17.24, -0.575, 0.575, 0.846, 0.884, 0.008)
    arch = [
        (-0.56, 0.88),
        (-0.56, 0.993),
        (-0.50, 1.07),
        (-0.24, 1.195),
        (-0.14, 1.21),
        (0.14, 1.21),
        (0.24, 1.195),
        (0.50, 1.07),
        (0.56, 0.993),
        (0.56, 0.88),
    ]
    stations = [13.50] + [13.73 + 0.305 * i for i in range(11)] + [17.20]
    door = loft("D Jam door", O, [(x, arch) for x in stations], "X", 0.005)
    for side in (-1, 1):
        for i in range(11):
            x = 13.88 + 0.305 * i
            for offset in (0.285, 0.370, 0.455):
                y = side * offset
                vent = fillet(rect(x - 0.075, x + 0.075, y - 0.028, y + 0.028), 0.026, 4)
                cut(door, panel("D vent", O, vent, 0.86, 1.24, None, axis="Z"))
    lip = [(-0.54, 0.96), (-0.54, 1.10), (-0.31, 1.292), (0.31, 1.292), (0.54, 1.10), (0.54, 0.96)]
    panel("D Jam door pull", O, lip, 13.51, 13.665, 0.032, 0.047, "X")


def outline(name, outer, inner, a, b, mat=K):
    rings = [
        [(x, y, z) for x, z in path] for path, y in ((outer, a), (outer, b), (inner, b), (inner, a))
    ]
    return sweep(name, mat, rings, 0.001, loop=True)


GLYPHS = {
    "N": [(0, 0), (0, 10), (3.2, 10), (7, 4.8), (7, 10), (10, 10), (10, 0), (6.8, 0), (3, 5.2), (3, 0)],
    "E": [
        (0, 0),
        (0, 10),
        (8, 10),
        (8, 7.6),
        (3, 7.6),
        (3, 6.2),
        (7.4, 6.2),
        (7.4, 3.9),
        (3, 3.9),
        (3, 2.4),
        (8, 2.4),
        (8, 0),
    ],
    "R": [
        (0, 0),
        (0, 10),
        (7.3, 10),
        (8.6, 9.7),
        (9.4, 8.9),
        (9.7, 7.8),
        (9.7, 6.3),
        (9.2, 5.1),
        (8.4, 4.4),
        (7.1, 4),
        (10, 0),
        (6.3, 0),
        (3.8, 3.8),
        (3, 3.8),
        (3, 0),
    ],
    "F": [(0, 0), (0, 10), (8, 10), (8, 7.6), (3, 7.6), (3, 6), (7.3, 6), (7.3, 3.6), (3, 3.6), (3, 0)],
    "-": [(0, 4), (0, 6), (5, 6), (5, 4)],
    "S": [
        (0, 0),
        (0, 2.3),
        (5.7, 2.3),
        (5.7, 3.8),
        (1.3, 3.8),
        (0, 5.1),
        (0, 8.7),
        (1.3, 10),
        (8.3, 10),
        (8.3, 7.7),
        (2.7, 7.7),
        (2.7, 6.2),
        (7, 6.2),
        (8.4, 4.9),
        (8.4, 1.4),
        (7, 0),
    ],
    "T": [(0, 7.5), (0, 10), (9, 10), (9, 7.5), (6, 7.5), (6, 0), (3, 0), (3, 7.5)],
    "I": [(0, 0), (0, 10), (3, 10), (3, 0)],
    "K": [
        (0, 0),
        (0, 10),
        (3, 10),
        (3, 6.2),
        (6.3, 10),
        (10, 10),
        (5.6, 5.2),
        (10, 0),
        (6.2, 0),
        (3, 4),
        (3, 0),
    ],
}


def lettering(word, project, s, gap, *, deboss=None):
    widths = [max(u for u, v in GLYPHS[c]) for c in word]
    offset = -(sum(widths) + gap * (len(word) - 1)) / 2
    for c, width in zip(word, widths):
        points = [project(offset + u, v - 5) for u, v in GLYPHS[c]]
        if deboss is None:
            glyph = panel(f"D {word} {c}", K, points, s * 1.054, s * 1.063, 0.001)
        else:
            glyph = panel("D stamp", Y, points, s * 1.041, s * 1.08, None)
        if c == "R":
            hole = [(3, 6), (6.1, 6), (6.7, 6.5), (6.7, 7.3), (6.1, 7.8), (3, 7.8)]
            loop = [project(offset + u, v - 5) for u, v in hole]
            cut(glyph, panel("D counter", Y, loop, s * 1.03, s * 1.10, None))
        if deboss is not None:
            cut(deboss, glyph)
        offset += width + gap


def markings(shell, s):
    # Screen right is -X on the left flank and +X on the right.
    def place(x, z):
        return 15.70 - s * x, -1.42 + tan(radians(11)) * x + z

    def bold(u, v):
        x = 0.047 * u + 0.020 * v
        return place(x, v * (0.056 - 0.022 * (abs(x) / 1.02) ** 4))

    lettering("NERF", bold, s, 1.18)
    for sign in (-1, 1):
        arc = [i * pi / 64 for i in range(1, 49)]
        outside = [place(1.23 * cos(t), sign * 0.490 * sin(t)) for t in arc]
        inside = [place((1.056 + 0.066 * t) * cos(t), sign * 0.397 * sin(t)) for t in reversed(arc)]
        panel("D Cartouche sweep", K, outside + inside, s * 1.054, s * 1.063, 0.001)

    def micro(u, v):
        return 15.65 - s * (u * 0.022 + v * 0.004), -2.295 + v * 0.021

    lettering("N-STRIKE", micro, s, 1.55, deboss=shell)


def warnings(shell):
    cut(shell, box("D warning tool", Y, 12.1, 14.1, 1.052, 1.13, -0.15, 0.3, None, 0.052))
    for x in (13.73, 13.10, 12.47):
        outside = fillet(rect(x - 0.29, x + 0.29, -0.111, 0.261), 0.033)
        inside = fillet(rect(x - 0.273, x + 0.273, -0.094, 0.244), 0.016)
        outline("D L Warning frame", outside, inside, 1.050, 1.060)
    outline(
        "D L Caution",
        [(13.54, -0.06), (13.92, -0.06), (13.73, 0.22)],
        [(13.59, -0.035), (13.87, -0.035), (13.73, 0.175)],
        1.050,
        1.060,
    )
    box("D L Warning stroke", K, 13.713, 13.747, 1.050, 1.060, 0.041, 0.12, 0.001)
    cyl("D L Warning dot", K, "Y", 13.73, 0.008, 1.050, 1.060, 0.017, 0.001, 16)
    eye = [
        (-0.21, 0),
        (-0.10, 0.077),
        (0, 0.096),
        (0.10, 0.077),
        (0.21, 0),
        (0.1, -0.077),
        (0, -0.096),
        (-0.10, -0.077),
    ]
    outline(
        "D L Eye",
        [(13.1 + x, 0.075 + z) for x, z in eye],
        [(13.1 + x * 0.8, 0.075 + z * 0.73) for x, z in eye],
        1.050,
        1.060,
    )
    cyl("D L Pupil", K, "Y", 13.1, 0.075, 1.050, 1.060, 0.052, 0.001, 24)
    panel(
        "D L Strikeout",
        K,
        [(12.91, -0.05), (12.95, -0.05), (13.29, 0.2), (13.25, 0.2)],
        1.049,
        1.062,
        0.001,
    )
    for side in (-1, 1):
        page = [(0.01, -0.045), (0.085, -0.02), (0.2, -0.02), (0.2, 0.19), (0.085, 0.19), (0.01, 0.165)]
        outline(
            "D L Manual",
            [(12.47 + side * x, z) for x, z in page],
            [(12.47 + side * (0.022 + x * 0.79), 0.075 + (z - 0.075) * 0.8) for x, z in page],
            1.050,
            1.060,
        )


def left(shell):
    warnings(shell)
    cut(shell, box("D track tool", Y, 8.82, 12.31, 0.90, 1.17, -1.69, -1.01, None, 0.125))
    box("D L Conduit bed", K, 8.83, 12.30, 0.89, 0.953, -1.68, -1.02, 0.013, 0.119)
    for z in (-1.20, -1.50):
        cyl("D L Conduit", C, "X", 1.067, z, 8.76, 12.36, 0.125, 0.01)
        tube("D L Socket", C, "X", 1.067, z, 11.79, 12.22, 0.143, 0.118, 0.008)
        box("D L Socket notch", K, 11.85, 12.01, 1.193, 1.213, z - 0.029, z + 0.029, 0.005, 0.021)
    clamp("L", 10.68, -1.35, 1)
    body = [
        (12.13, -0.68),
        (13.52, -0.68),
        (13.60, -0.88),
        (13.82, -1.055),
        (13.88, -1.31),
        (13.81, -1.55),
        (13.58, -1.73),
        (13.55, -1.94),
        (12.13, -1.94),
    ]
    housing = panel("D L Switch housing", S, body, 1.024, 1.245, 0.047, 0.175)
    x, z = 12.73, -1.31
    cut(housing, cyl("D dial tool", S, "Y", x, z, 1.18, 1.41, 0.475, None))
    for h in (-0.43, 0, 0.43):
        cut(
            housing,
            box("D index", S, 13.29, 13.53, 1.214, 1.31, z + h - 0.034, z + h + 0.034, None, 0.033),
        )
    for h in (-0.232, 0.232):
        panel(
            "D L Dial key",
            S,
            [
                (13.08, z + h - 0.059),
                (13.47, z + h - 0.017),
                (13.47, z + h + 0.017),
                (13.08, z + h + 0.059),
            ],
            1.225,
            1.29,
            0.013,
        )
    lathe(
        "D L Dial bezel",
        S,
        "Y",
        x,
        z,
        [(1.176, 0.46), (1.272, 0.46), (1.333, 0.408), (1.333, 0.352), (1.288, 0.329), (1.176, 0.329)],
        0.013,
        hollow=True,
    )
    dial = cyl("D L Power", S, "Y", x, z, 1.176, 1.295, 0.319, 0.012)
    for j in range(-3, 4):
        for i in range(-3, 4):
            dx, dz = 0.088 * (i + 0.5 * (j % 2)), j * 0.077
            if dx**2 + dz**2 < 0.267**2:
                cut(dial, cyl("D dimple", S, "Y", x + dx, z + dz, 1.268, 1.32, 0.030, None, 12))
    for i in range(3):
        t = pi / 2 + i * 2 * pi / 3
        u, v = x + 0.351 * cos(t), z + 0.351 * sin(t)
        cyl("D L Dial stud", S, "Y", u, v, 1.27, 1.34, 0.067, 0.014)
        cyl("D L Dial pin", H, "Y", u, v, 1.32, 1.343, 0.033, 0.007)
    safety()


def safety():
    profile = [
        (9.16, -2.05),
        (10.30, -2.05),
        (10.68, -1.85),
        (11.09, -1.79),
        (11.52, -1.88),
        (14.30, -2.47),
        (14.30, -3.06),
        (13.39, -2.79),
        (9.57, -2.79),
    ]
    plate = panel("D L Control plate", C, profile, 0.79, 1.109, 0.028, 0.114)
    cut(plate, box("D lever tool", C, 9.84, 11.83, 1.071, 1.22, -2.59, -2.102, None, 0.238))
    box("D L Detent", K, 9.85, 11.82, 1.067, 1.081, -2.58, -2.112, 0.004, 0.23)
    pivot = cyl("D L Safety pivot", O, "Y", 11.40, -2.35, 1.065, 1.339, 0.271, 0.009)
    cut(
        pivot,
        panel(
            "D indicator tool",
            O,
            [(11.36, -2.373), (11.57, -2.46), (11.59, -2.424), (11.38, -2.333)],
            1.314,
            1.37,
            None,
            0.018,
        ),
    )
    tail = [
        (10.11, -2.37),
        (11.28, -2.448),
        (11.29, -2.145),
        (10.83, -2.13),
        (10.40, -2.157),
        (10.11, -2.21),
    ]
    panel("D L Safety paddle", O, tail, 1.075, 1.294, 0.035, 0.06)
    for i in range(7):
        x = 10.28 + 0.101 * i
        box("D L Paddle rib", O, x, x + 0.037, 1.139, 1.264, -2.21, -2.147 + i * 0.006, 0.012)
    for x in (11.94, 12.23, 12.52):
        outline(
            "D L Safety index",
            rect(x, x + 0.24, -2.494, -2.438),
            rect(x + 0.012, x + 0.228, -2.482, -2.45),
            1.104,
            1.112,
            S,
        )


def breech(shell):
    def aperture(d):
        return fillet(rect(10.88 + d, 17.25 - d, -0.603 + d, 0.353 - d), 0.16 - d)

    recess = [
        (-1.09, aperture(-0.065)),
        (-1.026, aperture(0)),
        (-1.005, aperture(0)),
        (-1.005, aperture(0.047)),
        (-0.96, aperture(0.055)),
        (-0.13, aperture(0.055)),
    ]
    cut(shell, loft("D glazing tool", Y, recess, bevel=None))
    box("D R Liner", C, 10.92, 17.21, -0.171, -0.125, -0.557, 0.307, 0.009, 0.11)
    box("D R Inspection pane", P, 10.89, 17.24, -1.035, -1.005, -0.593, 0.343, 0.011, 0.15)
    y, z = -0.578, -0.125
    lathe(
        "D R Breech cap",
        C,
        "X",
        y,
        z,
        [(10.92, 0.397), (11.16, 0.397), (11.26, 0.35), (12.43, 0.35), (12.49, 0.319)],
        0.016,
    )
    spring("D R Return spring", C, "X", y, z, 11.16, 14.91, 0.369, 0.022, 10)
    parts = [
        cyl("D R Plunger", O, "X", y, z, 12.44, 17.22, 0.312, 0.018),
        cyl("D R Pusher collar", O, "X", y, z, 14.89, 16.07, 0.369, 0.023),
        box("D R Reciprocating guide", O, 15.83, 17.19, -0.942, -0.79, -0.331, 0.093, 0.02, 0.074),
        box("D R Guide groove", C, 16.13, 17.08, -0.948, -0.934, -0.298, -0.26, 0.005),
    ]
    for x, radius in [
        (12.56, 0.335),
        (12.72, 0.335),
        (14.74, 0.335),
        (14.92, 0.39),
        (15.09, 0.39),
        (15.86, 0.39),
        (16.86, 0.349),
    ]:
        parts.append(tube("D R Plunger rib", O, "X", y, z, x, x + 0.086, radius, 0.303, 0.008))
    for part in parts:
        part["bone"] = "tag_bolt_animate"


def clamp(label, x, z, side):
    box(
        f"D {label} Pipe clamp",
        S,
        x - 0.121,
        x + 0.121,
        side * 1.039,
        side * 1.223,
        z - 0.322,
        z + 0.322,
        0.021,
        0.043,
    )
    for dz in (-0.213, 0.213):
        cyl(f"D {label} Clamp pin", S, "Y", x, z + dz, side * 1.207, side * 1.238, 0.057, 0.009)


def hub(shell):
    cut(shell, box("D conduit tool", Y, 8.95, 13.82, -1.15, -0.91, -1.783, -1.069, None, 0.134))
    for z in (-1.24, -1.61):
        for a, b in [(8.89, 10.96), (11.52, 13.48)]:
            cyl("D R Pipe", S, "X", -1.041, z, a, b, 0.134, 0.01)
            for i in range(-2, 3):
                t = i * pi / 6
                cyl(
                    "D R Flute",
                    S,
                    "X",
                    -1.17 + 0.129 * (1 - cos(t)),
                    z + 0.129 * sin(t),
                    a,
                    b,
                    0.013,
                    0.003,
                    12,
                )
        box("D R Pipe cap", C, 13.39, 13.775, -1.185, -0.919, z - 0.137, z + 0.137, 0.026, 0.105)
        cyl("D R Cap pin", H, "Y", 13.644, z, -1.197, -1.16, 0.059, 0.012)
    clamp("R", 12.77, -1.425, -1)
    clamp("R", 9.44, -1.425, -1)
    x, z = 11.05, -1.86
    for u, v, radius in [(11.67, -1.248, 0.561), (12.218, -1.281, 0.241), (x, z, 0.821)]:
        lathe(
            "D R Drum",
            S,
            "Y",
            u,
            v,
            [
                (-1.012, radius),
                (-1.172, radius),
                (-1.227, radius * 0.912),
                (-1.227, 0.75 * radius),
                (-1.245, 0.70 * radius),
            ],
            0.006,
        )
        if u != x:
            cyl("D R Spindle", S, "Y", u, v, -1.28, -1.211, 0.48 * radius, 0.019)
            cyl("D R Axle", H, "Y", u, v, -1.292, -1.271, 0.206 * radius, 0.008)
    tube("D R Drum lip", S, "Y", x, z, -1.267, -1.205, 0.702, 0.603, 0.011)
    tube("D R Hub ring", H, "Y", x, z, -1.251, -1.228, 0.530, 0.505, 0.006)
    spindle = lathe(
        "D R Slotted hub", S, "Y", x, z, [(-1.22, 0.31), (-1.304, 0.31), (-1.34, 0.269)], 0.011
    )
    angle = radians(-19)
    slot = [
        (x + r * cos(angle) - w * sin(angle), z + r * sin(angle) + w * cos(angle))
        for r, w in rect(-0.21, 0.39, -0.055, 0.055)
    ]
    cut(spindle, panel("D slot", S, slot, -1.39, -1.274, None, 0.05))
    for i in range(3):
        t = pi / 2 + i * 2 * pi / 3
        u, v = x + 0.593 * cos(t), z + 0.593 * sin(t)
        cyl("D R Lug seat", S, "Y", u, v, -1.278, -1.223, 0.155, 0.012)
        rings = []
        for depth, r, length, width in [
            (1.26, 0.605, 0.136, 0.118),
            (1.314, 0.701, 0.148, 0.084),
            (1.338, 0.776, 0.072, 0.04),
        ]:
            rings.append(
                [
                    (
                        x + (r + length * cos(a)) * cos(t) - width * sin(a) * sin(t),
                        -depth,
                        z + (r + length * cos(a)) * sin(t) + width * sin(a) * cos(t),
                    )
                    for a in (j * pi / 16 for j in range(32))
                ]
            )
        sweep("D R Fin lug", S, rings, 0.009)
        for dt in (-0.42, 0.42):
            cyl(
                "D R Drum stud",
                S,
                "Y",
                x + 0.42 * cos(t + dt),
                z + 0.42 * sin(t + dt),
                -1.26,
                -1.236,
                0.047,
                0.006,
            )
