from math import cos, pi, radians, sin, tan
from ..mesh import box, cyl, fillet, lathe, loft, panel, rect, spring, sweep, tube
from ..modifiers import cut, seam
from ..specs import B, C, H, K, O, P, S, W, Y


def build():
    profile = [
        (-1.13, 1.25),
        (1.13, 1.25),
        (1.35, 0.97),
        (1.35, -2.53),
        (1.08, -2.85),
        (-1.08, -2.85),
        (-1.35, -2.53),
        (-1.35, 0.97),
    ]
    sections = [(3.64, profile)]
    for i in range(5):
        angle = i * pi / 8
        inset = 0.055 * (1 - cos(angle))
        shoulder = [(y * (1 - inset / 1.35), z - (z + 0.80) * inset / 2.05) for y, z in profile]
        sections.append((17.335 + 0.055 * sin(angle), shoulder))
    shell = loft("D Receiver", Y, sections, "X", 0.007)
    cut(shell, panel("D tool", Y, [(3, 0.09), (5.36, 1.53), (3, 1.53)], -1.6, 1.6, None))
    cut(shell, box("D well tool", Y, 14.382, 17.8, -0.65, 0.65, -3, -1.28, None))
    cut(shell, box("D door tool", Y, 11.4, 16.5, -0.62, 0.62, 1.09, 1.35, None))
    box("D Jam door seal", C, 11.41, 16.49, -0.61, 0.61, 1.087, 1.16, 0.016)
    box("D Jam door", Y, 11.46, 16.44, -0.56, 0.56, 1.135, 1.235, 0.023)
    seam(shell, 4.8, 17.5, 1.25)
    left(shell)
    breech(shell)
    hub(shell)
    for s in (-1, 1):
        markings(shell, s)
        panel(
            "D Shoulder molding",
            Y,
            [
                (3.76, 0.41),
                (4.86, 0.95),
                (9.10, 0.95),
                (10.70, 0.53),
                (10.70, 0.19),
                (9.74, -0.14),
                (4.36, -0.14),
                (4.12, -0.52),
                (3.76, -0.52),
            ],
            1.30 * s,
            1.455 * s,
            0.051,
        )
        box("D Shoulder rib", Y, 4.37, 9.77, s * 1.43, s * 1.50, 0.12, 0.27, 0.032)
        box("D Heel trim", Y, 14.13, 17.34, s * 1.21, s * 1.37, -2.74, -2.59, 0.025)


def outline(name, outer, inner, a, b):
    rings = [
        [(x, y, z) for x, z in path] for path, y in ((outer, a), (outer, b), (inner, b), (inner, a))
    ]
    return sweep(name, K, rings, 0.001, loop=True)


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


def lettering(word, mat, project, s, depth, gap):
    widths = [max(u for u, v in GLYPHS[c]) for c in word]
    offset = -(sum(widths) + gap * (len(word) - 1)) / 2
    for c, width in zip(word, widths):
        points = [project(offset + u, v - 5) for u, v in GLYPHS[c]]
        glyph = panel(f"D {word} {c}", mat, points, s * depth, s * (depth + 0.010), 0.0015)
        if c == "R":
            hole = [(3, 6), (6.1, 6), (6.7, 6.5), (6.7, 7.3), (6.1, 7.8), (3, 7.8)]
            loop = [project(offset + u, v - 5) for u, v in hole]
            cut(glyph, panel("D counter", mat, loop, s * (depth - 0.01), s * (depth + 0.02), None))
        offset += width + gap


def markings(shell, s):
    # Screen right is -X on the left flank and +X on the right.
    def place(x, z):
        return 15.70 - s * x, -1.42 + tan(radians(11)) * x + z

    def oval(a, b):
        return [place(a * cos(i * pi / 48), b * sin(i * pi / 48)) for i in range(96)]

    cut(shell, panel("D pad tool", Y, oval(1.24, 0.465), s * 1.31, s * 1.48, None))
    outline("D Cartouche line", oval(1.205, 0.435), oval(1.168, 0.396), s * 1.307, s * 1.317)

    def bold(u, v):
        x = 0.047 * u + 0.020 * v
        return place(x, v * (0.056 - 0.022 * (abs(x) / 1.02) ** 4))

    lettering("NERF", K, bold, s, 1.307, 1.0)
    cut(shell, box("D submark tool", Y, 14.70, 16.60, s * 1.332, s * 1.42, -2.46, -2.13, None, 0.05))

    def micro(u, v):
        return 15.65 - s * (u * 0.022 + v * 0.004), -2.295 + v * 0.021

    lettering("N-STRIKE", Y, micro, s, 1.331, 1.55)


def warnings(shell):
    cut(shell, box("D warning tool", Y, 12.1, 14.1, 1.322, 1.43, 0.36, 0.81, None, 0.052))
    for x in (13.73, 13.10, 12.47):
        outside = fillet(rect(x - 0.29, x + 0.29, 0.399, 0.771), 0.033)
        inside = fillet(rect(x - 0.273, x + 0.273, 0.416, 0.754), 0.016)
        outline("D L Warning frame", outside, inside, 1.319, 1.328)
    outline(
        "D L Caution",
        [(13.54, 0.45), (13.92, 0.45), (13.73, 0.73)],
        [(13.59, 0.475), (13.87, 0.475), (13.73, 0.685)],
        1.319,
        1.328,
    )
    box("D L Warning stroke", K, 13.713, 13.747, 1.319, 1.328, 0.551, 0.63, 0.001)
    cyl("D L Warning dot", K, "Y", 13.73, 0.518, 1.319, 1.328, 0.017, 0.001, 16)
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
        [(13.1 + x, 0.585 + z) for x, z in eye],
        [(13.1 + x * 0.8, 0.585 + z * 0.73) for x, z in eye],
        1.319,
        1.328,
    )
    cyl("D L Pupil", K, "Y", 13.1, 0.585, 1.319, 1.328, 0.052, 0.001, 24)
    panel(
        "D L Strikeout",
        K,
        [(12.91, 0.46), (12.95, 0.46), (13.29, 0.71), (13.25, 0.71)],
        1.318,
        1.33,
        0.001,
    )
    for side in (-1, 1):
        page = [(0.01, 0.465), (0.085, 0.49), (0.2, 0.49), (0.2, 0.70), (0.085, 0.70), (0.01, 0.675)]
        outline(
            "D L Manual",
            [(12.47 + side * x, z) for x, z in page],
            [(12.47 + side * (0.022 + x * 0.79), 0.585 + (z - 0.585) * 0.8) for x, z in page],
            1.319,
            1.328,
        )


def left(shell):
    trim = panel(
        "D L selector trim",
        O,
        [(14.55, 0.62), (17.25, 0.62), (17.25, 1.15), (14.55, 1.15)],
        1.08,
        1.397,
        0.024,
    )
    for i in range(7):
        x = 14.86 + 0.32 * i
        cut(trim, box("D notch", O, x, x + 0.095, 1.26, 1.5, 0.968, 1.29, None, 0.04))
    box("D L trim fillet", O, 14.64, 17.17, 1.36, 1.437, 0.68, 0.78, 0.024)
    warnings(shell)
    cut(shell, box("D track tool", Y, 9.08, 12.16, 1.14, 1.62, -1.82, -1.035, None, 0.13))
    box("D L black track", K, 9.09, 12.15, 1.13, 1.17, -1.81, -1.045, 0.014, 0.13)
    for z in (-1.28, -1.58):
        box("D L Guide", C, 9.09, 12.12, 1.15, 1.335, z - 0.049, z + 0.049, 0.023)
    box("D L Divider", H, 10.55, 10.75, 1.16, 1.36, -1.82, -1.04, 0.021)
    housing = panel(
        "D L Octagon",
        S,
        [
            (12.09, -1.45),
            (12.36, -1.89),
            (13.51, -1.89),
            (13.77, -1.58),
            (13.77, -0.94),
            (13.62, -0.79),
            (13.83, -0.79),
            (13.83, -0.56),
            (13.43, -0.56),
            (13.33, -0.67),
            (12.36, -0.67),
            (12.09, -1.08),
        ],
        1.23,
        1.46,
        0.014,
        0.052,
    )
    for i in range(-3, 4):
        angle = radians(19 * i)
        mark = [
            (12.93 + r * cos(angle) - w * sin(angle), -1.28 + r * sin(angle) + w * cos(angle))
            for r, w in rect(0.616, 0.74 if i == 0 else 0.69, -0.018, 0.018)
        ]
        cut(housing, panel("D tick tool", S, mark, 1.422, 1.49, None))
        panel("D L Dial index", C, mark, 1.419, 1.436, 0.003)
    tube("D L Knob bezel", H, "Y", 12.93, -1.28, 1.44, 1.535, 0.586, 0.516, 0.016)
    cyl("D L Power", S, "Y", 12.93, -1.28, 1.43, 1.58, 0.53, 0.05)
    panel(
        "D L Toggle",
        S,
        [(12.48, -1.24), (13.30, -1.53), (13.38, -1.32), (12.56, -1.03)],
        1.55,
        1.72,
        0.039,
        0.06,
    )
    track = [
        (9.96, -2.33),
        (10.13, -2.49),
        (11.03, -2.49),
        (11.24, -2.59),
        (11.61, -2.59),
        (11.81, -2.42),
        (11.81, -2.21),
        (11.63, -2.04),
        (11.26, -2.04),
        (11.04, -2.14),
        (10.12, -2.14),
        (9.96, -2.26),
    ]
    cut(shell, panel("D detent tool", Y, track, 1.13, 1.55, None, 0.105))
    panel("D L Latch well", K, track, 1.12, 1.252, 0.015, 0.105)
    slide = [
        (10.22, -2.31),
        (10.34, -2.41),
        (11.11, -2.41),
        (11.32, -2.52),
        (11.56, -2.52),
        (11.70, -2.39),
        (11.70, -2.23),
        (11.56, -2.11),
        (11.32, -2.11),
        (11.11, -2.21),
        (10.34, -2.21),
    ]
    panel("D L Key slide", O, slide, 1.236, 1.391, 0.024, 0.095)
    for x, h in ((11.32, 0.126), (11.43, 0.152), (11.54, 0.126)):
        box("D L Thumb rib", O, x - 0.028, x + 0.028, 1.38, 1.436, -2.31 - h, -2.31 + h, 0.011, 0.018)


def breech(shell):
    def aperture(d):
        return fillet(rect(10.88 + d, 17.30 - d, -0.553 + d, 0.553 - d), 0.16 - d)

    # The step at the back of the pane is molded into the receiver.
    recess = [
        (-1.40, aperture(-0.08)),
        (-1.32, aperture(0)),
        (-1.294, aperture(0)),
        (-1.294, aperture(0.056)),
        (-1.28, aperture(0.062)),
        (-0.26, aperture(0.062)),
    ]
    cut(shell, loft("D glazing tool", Y, recess, bevel=None))
    box("D R Liner", C, 10.93, 17.25, -0.292, -0.255, -0.51, 0.51, 0.009, 0.12)
    box("D R Inspection pane", P, 10.89, 17.29, -1.345, -1.295, -0.543, 0.543, 0.011, 0.15)
    # The slot lips follow the outside of the moving collars (maximum radius 0.475).
    for side in (-1, 1):
        section = [
            (-1.10, 0.51),
            (-1.10, 0.388),
            (-1.055, 0.417),
            (-0.94, 0.47),
            (-0.87, 0.486),
            (-0.796, 0.492),
            (-0.722, 0.486),
            (-0.652, 0.47),
            (-0.52, 0.406),
            (-0.46, 0.365),
            (-0.285, 0.365),
            (-0.285, 0.51),
        ]
        rail = panel(
            "D R Cage rail", C, [(y, side * z) for y, z in section], 10.96, 17.20, 0.002, axis="X"
        )
        for i in range(8):
            x = 11.09 + 0.45 * i
            cut(
                rail,
                box(
                    "D cage slot", C, x, x + 0.31, -1.15, -0.90, side * 0.409, side * 0.463, None, 0.019
                ),
            )
    cyl("D R Plunger", S, "X", -0.796, 0, 10.93, 14.86, 0.18, 0.018)
    tube("D R Spring seat", C, "X", -0.796, 0, 10.93, 11.045, 0.46, 0.17, 0.011)
    spring("D R Return spring", W, "X", -0.796, 0, 11.07, 14.747, 0.405, 0.062, 12)
    parts = [
        cyl("D R tag_bolt_animate", B, "X", -0.796, 0, 14.80, 17.28, 0.42, 0.035),
        tube("D R Sled rim", H, "X", -0.796, 0, 14.77, 14.93, 0.433, 0.33, 0.014),
        tube("D R Pusher collar", O, "X", -0.796, 0, 15.65, 17.20, 0.446, 0.38, 0.024),
        box("D R Reciprocating guide", B, 15.27, 16.98, -1.266, -1.16, -0.112, 0.12, 0.023, 0.085),
        box("D R Guide land", H, 15.62, 16.77, -1.272, -1.246, -0.044, 0.05, 0.009, 0.03),
    ]
    for x, width, radius, mat in [
        (14.94, 0.096, 0.461, B),
        (15.09, 0.061, 0.441, B),
        (15.52, 0.092, 0.463, B),
        (15.69, 0.105, 0.475, O),
        (15.86, 0.057, 0.464, O),
        (17.045, 0.102, 0.473, O),
    ]:
        parts.append(tube("D R Sled rib", mat, "X", -0.796, 0, x, x + width, radius, 0.407, 0.009))
    for part in parts:
        part["bone"] = "tag_bolt_animate"


def hub(shell):
    lip = [(-1.38, 0.069), (-1.332, 0.014), (-1.30, 0), (-1.06, 0)]
    sections = [(y, fillet(rect(9.07 - d, 13.86 + d, -2.29 - d, -1.16 + d), 0.175 + d)) for y, d in lip]
    cut(shell, loft("D conduit tool", Y, sections, bevel=None))
    box("D R Conduit well", C, 9.06, 13.87, -1.112, -1.054, -2.30, -1.15, 0.021, 0.18)
    for x in (9.56, 10.21, 12.67, 13.32):
        box("D R Conduit web", C, x, x + 0.075, -1.17, -1.10, -2.297, -1.15, 0.012)
    for z, middle, end in [(-1.42, 10.55, 12.25), (-1.98, 10.45, 11.75)]:
        for a, b in [(9.15, middle), (end, 13.80)]:
            cyl("D R Pipe", S, "X", -1.235, z, a, b, 0.14, 0.012)
            x = a + 0.18
            while x < b - 0.12:
                tube("D R Ferrule", S, "X", -1.235, z, x, x + 0.12, 0.194, 0.134, 0.015)
                x += 0.65
    panel(
        "D R Cast web",
        S,
        [
            (10.41, -1.42),
            (11.72, -0.735),
            (12.43, -0.96),
            (12.5, -1.46),
            (11.34, -2.46),
            (10.79, -2.46),
        ],
        -1.475,
        -1.08,
        0.06,
        0.17,
    )
    for x, z, r in [(11.05, -1.78, 0.68), (11.95, -1.22, 0.48)]:
        lathe(
            "D R Drum",
            S,
            "Y",
            x,
            z,
            [(-1.20, r), (-1.49, r), (-1.54, r - 0.06), (-1.54, 0.73 * r), (-1.565, 0.68 * r)],
            0.018,
        )
        tube("D R Drum lip", S, "Y", x, z, -1.58, -1.52, 0.84 * r, 0.72 * r, 0.013)
        cyl("D R Hub inset", H, "Y", x, z, -1.578, -1.54, 0.57 * r, 0.012)
        cyl("D R Hex cap", S, "Y", x, z, -1.629, -1.56, 0.415 * r, 0.015, 6)
        cyl("D R Spindle", H, "Y", x, z, -1.641, -1.625, 0.23 * r, 0.006)
    for i in range(8):
        t = pi * i / 4
        cyl(
            "D R Ratchet lug",
            S,
            "Y",
            11.05 + 0.546 * cos(t),
            -1.78 + 0.546 * sin(t),
            -1.62,
            -1.504,
            0.081,
            0.014,
            8,
        )
