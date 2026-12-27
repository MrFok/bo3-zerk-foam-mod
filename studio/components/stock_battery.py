from math import cos, pi, sin
from ..mesh import box, cyl, fillet, loft, panel, rect
from ..modifiers import cut, seam
from ..specs import C, G, H, K, R, T, Y


def build():
    frame = panel(
        "F Rear chassis",
        C,
        [
            (0.27, 0.06),
            (0.83, 0.34),
            (1.72, 0.34),
            (1.94, 0.29),
            (3.51, 0.29),
            (3.77, 0.48),
            (5.27, 0.48),
            (5.27, -2.74),
            (4.18, -3.04),
            (1.86, -3.04),
            (1.48, -3.89),
            (0.53, -3.89),
            (0.27, -3.22),
        ],
        -1.12,
        1.12,
        0.045,
        0.105,
    )
    cut(frame, box("F Sling", C, 1.95, 3.35, -1.3, 1.3, -0.35, 0.15, None, 0.115))
    seam(frame, 1.95, 3.53, 0.29)
    box("F Sling screw land", C, 2.36, 2.74, -1.15, -0.93, -0.62, -0.165, 0.024, 0.18)
    collar = box("F Battery collar", C, 0.85, 3.58, -1.65, 1.65, -2.65, -0.67, 0.042, 0.21)
    box("F Tray", Y, 2.94, 5.18, -1.32, 1.32, -2.70, -0.58, 0.081)
    panel(
        "F Cheek bolster",
        C,
        [(0.22, -0.61), (0.22, 0.08), (0.73, 0.42), (1.68, 0.42), (1.93, -0.04), (1.93, -0.61)],
        -1.29,
        1.29,
        0.064,
        0.092,
    )
    panel(
        "F Toe",
        C,
        [(0.24, -2.52), (1.97, -2.52), (1.92, -3.03), (1.52, -3.95), (0.49, -3.95)],
        -1.22,
        1.22,
        0.055,
        0.11,
    )
    cyl("F Tie bar", H, "X", 0, -3.325, 1.65, 4.15, 0.125, 0.016)
    panel(
        "F Brace",
        Y,
        [
            (3.81, -2.71),
            (7.24, -2.71),
            (6.88, -3.32),
            (6.94, -3.60),
            (9.67, -5.33),
            (9.66, -6.27),
            (9.15, -6.58),
            (9.03, -6.58),
            (8.76, -6.04),
            (3.81, -3.50),
        ],
        -0.62,
        0.62,
        0.058,
        0.115,
    )
    skid = [
        (3.75, -3.33),
        (9.17, -6.10),
        (9.03, -6.58),
        (8.90, -6.58),
        (8.52, -6.18),
        (3.75, -3.63),
    ]
    groove = skid[:2] + [(x, z + 0.02) for x, z in skid[2:]]
    loft(
        "F Skid",
        C,
        [(-0.50, skid), (-0.016, skid), (0, groove), (0.016, skid), (0.50, skid)],
        bevel=0.009,
    )
    for s in (-1, 1):
        box("F Cheek rib", H, 1.92, 3.65, s * 1.10, s * 1.15, 0.17, 0.28, 0.022)
        panel(
            "F Gusset",
            C,
            [(8.88, -6.49), (9.48, -6.49), (9.74, -5.30), (9.33, -5.12)],
            s * 0.51,
            s * 0.69,
            0.03,
            0.066,
        )
        panel(
            "F Brace facet",
            Y,
            [(4.16, -3.48), (6.74, -3.48), (9.30, -5.32), (9.04, -6.12)],
            s * 0.59,
            s * 0.706,
            0.016,
            0.07,
        )
        panel(
            "F Skid trim",
            H,
            [(4.65, -4.07), (8.06, -5.89), (8.06, -5.76), (4.65, -3.94)],
            s * 0.48,
            s * 0.65,
            0.028,
        )
        box("F Release pin", H, 3.74, 4.66, s * 0.53, s * 0.89, -3.17, -2.81, 0.06, 0.13)
        cut(
            collar,
            box("F Pocket tool", C, 0.973, 3.02, s * 1.525, s * 1.76, -2.53, -0.805, None, 0.141),
        )
        box("F Rear recess", K, 0.981, 3.01, s * 1.52, s * 1.566, -2.52, -0.815, 0.018, 0.136)
        shape = [(1.16, -1.21), (1.84, -1.21), (1.75, -1.85), (1.50, -2.17), (1.25, -1.85)]
        panel("F Shield", G, shape, s * 1.565, s * 1.569, 0.0008, 0.048)
        panel(
            "F Shield inset",
            C,
            [(1.5 + (x - 1.5) * 0.82, -1.6 + (z + 1.6) * 0.85) for x, z in shape],
            s * 1.568,
            s * 1.572,
            0.0008,
            0.037,
        )
        panel(
            "F Chevron",
            G,
            [(1.30, -1.41), (1.5, -1.58), (1.7, -1.41), (1.50, -1.87)],
            s * 1.571,
            s * 1.575,
            0.0008,
        )
        pod(s)
    buttplate()


def pod(s):
    sections = []
    for i in range(11):
        angle = i * pi / 20
        y = 1.35 + 0.85 * sin(angle)
        inset = 0.34 * (1 - cos(angle))
        section = fillet(rect(3.02 + inset, 9.35 - inset, -2.82 + inset, -0.67 - inset), 0.62 - inset)
        sections.append((s * y, section))
    sections.insert(0, (s * 1.04, sections[0][1]))
    body = loft("F D-cell pod", Y, sections, bevel=0.013)
    cut(body, box("F tool", Y, 3.85, 8.49, s * 2.136, s * 2.31, -2.17, -1.31, None, 0.18))
    box("F Service panel", Y, 3.90, 8.44, s * 2.13, s * 2.175, -2.125, -1.355, 0.017, 0.14)
    cut(body, box("F tool", Y, 3.39, 8.94, s * 2.095, s * 2.31, -1.788, -1.744, None))
    box("F Panel crease", Y, 3.88, 8.48, s * 2.141, s * 2.192, -1.79, -1.731, 0.014)
    for x in (3.99, 8.09):
        box("F Panel key", Y, x, x + 0.25, s * 2.15, s * 2.20, -1.70, -1.58, 0.019, 0.042)


def buttplate():
    def edge(z):
        if z > -0.56:
            return 0.035 + 0.22 * ((z + 0.56) / 0.74) ** 2
        if z < -2.58:
            return 0.035 + 0.46 * ((z + 2.58) / 1.37) ** 2
        return 0.035 + 0.015 * (1 - ((z + 1.57) / 1.01) ** 2)

    for name, mat, low, high, grooves, depth, width in [
        ("F Lower rubber", R, -3.91, -2.57, 5, 0.88, 1.19),
        ("F Butt pad", T, -2.58, -0.55, 8, 1.22, 1.18),
        ("F Upper rubber", R, -0.56, 0.11, 3, 0.84, 1.21),
    ]:
        profile = [(depth, low), (edge(low), low)]
        for i in range(grooves):
            center = low + (high - low) * (i + 0.5) / grooves
            for dz, recess in [(-0.055, 0), (-0.032, 0.068), (0.032, 0.068), (0.055, 0)]:
                z = center + dz
                profile.append((edge(z) + recess, z))
        profile.extend([(edge(high), high), (depth, high)])
        panel(name, mat, profile, -width, width, 0.014)
