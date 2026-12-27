from math import cos, pi, sin, sqrt

from ..mesh import box, cyl, fillet, lathe, loft, panel, rect, solid, tube
from ..modifiers import cut, phillips
from ..specs import C, G, H, HALF_WIDTH, HEEL, INCH, K, O, R, S, T, Y


def build():
    upper_stock()
    battery()
    buttplate()
    toe()
    brace()


def knurl(name, a, b, z, radius, rows):
    n = 32
    verts, faces = [], []
    for i in range(rows + 1):
        x = a + (b - a) * i / rows
        for j in range(n):
            angle = 2 * j * pi / n
            r = radius - 0.011 * ((i + j) % 2)
            verts.append((x, r * cos(angle), z + r * sin(angle)))
    for i in range(rows):
        for j in range(n):
            a0, a1 = i * n + j, i * n + (j + 1) % n
            b0, b1 = a0 + n, a1 + n
            if (i + j) % 2 == 0:
                faces.extend([(a0, a1, b0), (b0, a1, b1)])
            else:
                faces.extend([(a0, a1, b1), (a0, b1, b0)])
    faces.extend([tuple(reversed(range(n))), tuple(range(rows * n, len(verts)))])
    obj = solid(name, H, verts, faces)
    obj.data.shade_flat()


def upper_stock():
    r = HALF_WIDTH["stock_tube"]
    cyl("F Stock tube", C, "X", 0, -0.36, 3.15, 4.15, r, 0.028, 64)
    trough = [(r * cos(i * pi / 32), -0.36 - r * sin(i * pi / 32)) for i in range(33)]
    trough += [(-0.70, -0.30), (-0.61, -0.30)]
    trough += [(0.57 * sin(i * pi / 32), -0.33 - 0.18 * cos(i * pi / 32)) for i in range(-16, 17)]
    trough += [(0.61, -0.30), (0.70, -0.30)]
    panel("F Sling channel", C, trough, 1.61, 3.19, 0.012, axis="X")
    knurl("F Sling rod", 1.55, 3.25, 0.16, 0.17, 36)
    for x in (1.63, 3.11):
        cyl("F Sling ferrule", H, "X", 0, 0.16, x, x + 0.06, 0.19, 0.009)
    profile = [
        (0.30 + 0.53 * (1 - cos(i * pi / 32)), 0.44 + 0.30 * sin(i * pi / 32)) for i in range(17)
    ]
    profile += [(0.91, r), (0.925, r - 0.022), (0.95, r - 0.022), (0.965, r), (1.65, r)]
    cap = lathe("F Rear dome", C, "X", 0, -0.36, profile, 0.014, 64)
    cut(cap, box("F Lug relief", C, 0.1, 0.84, -0.365, 0.365, -1.23, -0.14, None, 0.075))
    cut(cap, cyl("F Pocket tool", K, "X", 0, -0.01, 0.17, 0.51, 0.123, None, 47))
    phillips("F Rear fastener", "X", 0, -0.01, 0.281, C)
    for side in (-1, 1):
        for path in (
            [(0.17, -0.12), (0.27, 0.048), (0.51, -0.15), (0.31, -0.21)],
            [(0.40, -0.25), (0.55, -0.21), (0.60, -0.48), (0.41, -0.42)],
        ):
            vent = [(side * y, z) for y, z in path]
            cut(cap, panel("F Groove tool", C, vent, 0.19, 0.635, None, 0.026, "X"))
            panel("F Rear vent", K, vent, 0.599, 0.645, 0.005, 0.026, "X")


def bay_section(width, scale=1):
    radius = HALF_WIDTH["pods"] - 0.62
    side = []
    for i in range(-24, 25):
        t = i * pi / 48
        side.append(
            (width - radius * (1 - cos(t)), -1.66 + scale * sin(t) * (0.98 if i >= 0 else 0.99))
        )
    return (
        side
        + [(0, -1.66 + 0.94 * scale)]
        + [(-y, z) for y, z in reversed(side)]
        + [(0, -1.66 - 0.95 * scale)]
    )


def battery():
    w = HALF_WIDTH["pods"]
    panel("F Battery collar", C, bay_section(w), 1.10, 3.25, 0.012, axis="X")
    sections = [
        (3.25, bay_section(w)),
        (6.13, bay_section(w)),
        (6.144, bay_section(w - 0.018, 0.982)),
        (6.156, bay_section(w - 0.018, 0.982)),
        (6.17, bay_section(w)),
    ]
    for i in range(17):
        t = i * pi / 32
        width = HALF_WIDTH["receiver"] + (w - HALF_WIDTH["receiver"]) * cos(t)
        sections.append((8.40 + 0.75 * sin(t), bay_section(width, 0.60 + 0.40 * cos(t))))
    loft("F D-cell pod", Y, sections, "X", 0.003)
    for side in (-1, 1):
        shield(side)
        for z, length in ((-1.36, 0.25), (-1.94, 0.42)):
            x = 3.25 + length
            cheek(
                "F Alignment tick",
                S,
                side,
                [
                    (z - 0.062, 3.25, x - 0.04),
                    (z - 0.04, 3.25, x),
                    (z + 0.04, 3.25, x),
                    (z + 0.062, 3.25, x - 0.04),
                ],
                -0.009,
                0.014,
            )
            cheek(
                "F Alignment pip",
                H,
                side,
                [(z - 0.023, x - 0.14, x - 0.04), (z + 0.023, x - 0.14, x - 0.04)],
                0.01,
                0.028,
            )


def cheek(name, mat, side, rows, inner, outer):
    sections = []
    for z, a, b in rows:
        height = 0.98 if z >= -1.66 else 0.99
        y = 0.62 + 0.96 * sqrt(1 - ((z + 1.66) / height) ** 2)
        sections.append((z, rect(a, b, side * (y + inner), side * (y + outer))))
    loft(name, mat, sections, "Z", 0.002)


def shield(side):
    contour = [
        (-0.46, 0.014),
        (-0.41, 0.08),
        (-0.33, 0.146),
        (-0.23, 0.211),
        (-0.12, 0.266),
        (0, 0.309),
        (0.12, 0.338),
        (0.24, 0.35),
        (0.32, 0.345),
        (0.36, 0.325),
        (0.39, 0.235),
        (0.415, 0.08),
    ]
    for name, mat, scale, low, high in (
        ("F Shield", G, 1, -0.012, 0.016),
        ("F Shield inset", K, 0.905, 0.009, 0.026),
    ):
        cheek(
            name,
            mat,
            side,
            [(-1.63 + h * scale, 1.80 - r * scale, 1.80 + r * scale) for h, r in contour],
            low,
            high,
        )
    cheek("F Shield header", G, side, [(-1.45, 1.53, 2.07), (-1.425, 1.53, 2.07)], 0.022, 0.036)
    for rows in (
        [(-0.23, -0.16, -0.14), (-0.10, -0.18, -0.06), (0.028, -0.19, -0.105)],
        [(-0.23, -0.15, -0.13), (-0.10, -0.13, -0.03), (0, -0.065, 0.055), (0.135, 0.02, 0.13)],
        [(-0.15, 0.0, 0.035), (0, -0.04, 0.07), (0.135, 0.02, 0.12)],
        [(-0.15, 0.015, 0.035), (0, 0.059, 0.155), (0.135, 0.17, 0.27)],
    ):
        cheek(
            "F Shield bolt", G, side, [(-1.63 + z, 1.8 + a, 1.8 + b) for z, a, b in rows], 0.018, 0.039
        )
    shield_type(side)


def shield_type(side):
    strokes = {
        "N": [(0, 0), (0, 7), (1, 7), (3, 3), (3, 7), (4, 7), (4, 0), (3, 0), (1, 4), (1, 0)],
        "-": rect(0, 3, 3, 4),
        "S": [
            (0, 0),
            (4, 0),
            (4, 4),
            (1, 4),
            (1, 6),
            (4, 6),
            (4, 7),
            (0, 7),
            (0, 3),
            (3, 3),
            (3, 1),
            (0, 1),
        ],
        "T": [(0, 6), (0, 7), (4, 7), (4, 6), (2.5, 6), (2.5, 0), (1.5, 0), (1.5, 6)],
        "R": [(0, 0), (0, 7), (4, 7), (4, 3), (2.6, 3), (4, 0), (2.8, 0), (1.4, 3), (1, 3), (1, 0)],
        "I": rect(1.3, 2.7, 0, 7),
        "K": [
            (0, 0),
            (0, 7),
            (1, 7),
            (1, 4.7),
            (3, 7),
            (4.4, 7),
            (1.6, 3.8),
            (4.4, 0),
            (3, 0),
            (1, 2.8),
            (1, 0),
        ],
        "E": [
            (0, 0),
            (0, 7),
            (4, 7),
            (4, 6),
            (1, 6),
            (1, 4),
            (3.5, 4),
            (3.5, 3),
            (1, 3),
            (1, 1),
            (4, 1),
            (4, 0),
        ],
    }
    for i, letter in enumerate("N-STRIKE"):

        def glyph(points):
            return [
                (1.8 - side * (i * 5.4 + x + z * 0.18 - 21.5) * 0.011, -1.401 + 0.012 * z)
                for x, z in points
            ]

        mark = panel("F Shield type", G, glyph(strokes[letter]), side * 1.532, side * 1.559, 0)
        if letter == "R":
            cut(mark, panel("F Counter", G, glyph(rect(1, 3, 4, 6)), side * 1.50, side * 1.60, None))
        for vertex in mark.data.vertices:
            vertex.co.y -= side * 0.33 * (vertex.co.z + 1.401 * INCH)


def buttplate():
    def pad_x(y):
        return 0.35 * (y / 1.05) ** 2

    sections = []
    for i in range(32):
        y = 1.05 * (2 * i / 31 - 1)
        x = pad_x(y) + 0.065
        sections.append((y, fillet(rect(x, 1.12, -2.65, -0.55), 0.085)))
    loft("F Butt pad", T, sections, bevel=0.026)
    for col in range(-2, 3):
        for row in range(-3, 4):
            if col == row == 0:
                continue
            z = -1.55 + 0.282 * row
            tread = []
            for j in range(-3, 4):
                y = 0.402 * col + 0.061 * j
                x = pad_x(y)
                tread.append((y, rect(x, x + 0.095, z - 0.126, z + 0.126)))
            loft("F Butt rib", O, tread, bevel=0.022)
    box("F Tray lug", O, 0.25, 0.85, -0.35, 0.35, -0.65, -0.15, 0.034, 0.085)
    for s in (-1, 1):
        bulb(s)


def bulb(side):
    radius = HALF_WIDTH["grip_bulbs"] - 1.05 - 0.044
    levels = [(-1.65 + 0.83 * sin(i * pi / 32), 0) for i in range(-16, 17) if abs(i) >= 9]
    for row in range(-3, 4):
        for dz, rise in ((-0.068, 0), (-0.030, 0.039), (0, 0.044), (0.030, 0.039), (0.068, 0)):
            levels.append((-1.65 + 0.17 * row + dz, rise))
    sections = []
    for z, rise in sorted(levels):
        r = radius * sqrt(1 - ((z + 1.65) / 0.84) ** 2)
        path = [(0.25, 0.93), (0.25, 1.05)]
        for i in range(1, 13):
            t = i * pi / 24
            path.append((0.25 + 0.34 * (1 - cos(t)), 1.05 + r * sin(t) + rise * sin(t) ** 6))
        path += [(0.70, 1.05 + r + rise), (1.15, 1.05 + r * 0.78 + rise), (1.15, 0.93)]
        sections.append((z, [(x, side * y) for x, y in path]))
    loft("F Grip bulb", T, sections, "Z", 0.003)


def toe():
    w = HALF_WIDTH["stock_toe"]
    outline = [(0.37, -2.58), (1.85, -2.58), (1.85, -3.29), (1.57, -3.95), (0.69, -3.95), (0.45, -3.32)]
    sections = []
    for i in range(-8, 9):
        y = i * w / 8
        section = [(x + 0.16 * y**2 if x < 1 else x, z) for x, z in outline]
        sections.append((y, fillet(section, 0.095)))
    def taper(z):
        return 1 - (1 - 0.66 / w) * (-2.58 - z) / (3.95 - 2.58)

    body = loft("F Toe", C, sections, bevel=0.052)
    for vertex in body.data.vertices:
        vertex.co.y *= taper(vertex.co.z / INCH)
    for row in range(5):
        z = -2.745 - row * 0.255
        for col in range(-2, 3):
            scale = taper(z)
            y = col * 0.305 * scale
            back = 0.28 + 0.04 * row + 0.055 * max(0, row - 2) + 0.16 * y**2
            panel(
                "F Heel tread",
                R,
                [
                    (back, z + 0.11),
                    (back + 0.21, z + 0.11),
                    (back + 0.30, z - 0.11),
                    (back + (0.027 if row < 2 else 0.083), z - 0.11),
                ],
                y - 0.137 * scale,
                y + 0.137 * scale,
                0.021,
            )
    knurl("F Tie bar", 1.65, 4.10, -3.28, 0.18, 50)
    for x, d in ((1.74, 1), (4.03, -1)):
        lathe(
            "F Tie socket",
            S,
            "X",
            0,
            -3.28,
            [
                (x + u * d, r)
                for u, r in ((0, 0.252), (0.22, 0.252), (0.25, 0.217), (0.30, 0.217), (0.315, 0.192))
            ],
        )


def brace():
    w = HALF_WIDTH["brace"]
    brace = panel(
        "F Brace",
        Y,
        [
            (3.80, -2.46),
            (7.08, -2.46),
            (6.75, -3.38),
            (6.82, -3.60),
            (9.515, -5.28),
            (9.28, -6.38),
            (8.91, -6.38),
            (3.80, -3.55),
        ],
        -w,
        w,
        0.008,
        0.10,
    )
    panel(
        "F Latch mount",
        C,
        [(3.18, -2.51), (3.83, -2.51), (3.83, -3.52), (3.45, -3.05), (3.18, -3.05)],
        -0.51,
        0.51,
        0.027,
        0.065,
    )
    skid = [(3.97, -3.54), (9.01, -6.29), (10.33, -6.29), (10.46, HEEL), (8.94, HEEL), (3.97, -3.84)]
    groove = skid[:3] + [(x, z + 0.018) for x, z in skid[3:]]
    loft(
        "F Skid",
        S,
        [(-0.51, skid), (-0.018, skid), (0, groove), (0.018, skid), (0.51, skid)],
        bevel=0.008,
    )
    for side in (-1, 1):
        inset = [
            (6.86, -3.85),
            (6.98, -3.81),
            (9.21, -5.19),
            (9.26, -5.31),
            (9.15, -5.43),
            (9.01, -5.40),
            (6.84, -4.04),
        ]
        cut(brace, panel("F Facet tool", Y, inset, side * 0.496, side * 0.60, None, 0.05))
        panel(
            "F Skid insert",
            S,
            [
                (5.44, -4.53),
                (5.57, -4.24),
                (6.24, -4.60),
                (6.28, -4.53),
                (7.17, -5.02),
                (7.20, -5.215),
                (8.02, -5.675),
                (8.04, -5.96),
            ],
            side * 0.46,
            side * 0.531,
            0.009,
            0.034,
        )
        latch(side)


def latch(side):
    a, b = side * 0.49, side * 0.565
    box("F Latch plate", S, 3.45, 4.15, a, b, -3.03, -2.73, 0.014, 0.15)
    plus = [(0.02, 0.02), (0.02, 0.098), (-0.02, 0.098)]
    cross = []
    for _ in range(4):
        cross.extend((3.57 + x, -2.88 + z) for x, z in plus)
        plus = [(-z, x) for x, z in plus]
    panel("F Latch cross", H, cross, side * 0.56, side * 0.586, 0.004)
    tube("F Latch ring", H, "Y", 3.997, -2.88, side * 0.558, side * 0.586, 0.103, 0.079, 0.004)
    for z in (-2.83, -2.93):
        box("F Latch pip", H, 3.72, 3.78, side * 0.56, side * 0.585, z - 0.015, z + 0.015, 0.004, 0.014)
