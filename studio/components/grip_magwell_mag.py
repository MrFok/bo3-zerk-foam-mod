from math import cos, pi, sin
from random import Random

from ..mesh import box, cyl, fillet, lathe, loft, panel, rect, spring, tube
from ..modifiers import cut, seam
from ..specs import C, CLIP, DART_Z, F, H, HALF_WIDTH, HEEL, O, P, R


def build():
    guard = panel(
        "E Guard",
        C,
        [(11.35, -2.5), (14.39, -2.5), (14.39, -3.61), (14.13, -3.98), (11.64, -3.98), (11.35, -3.69)],
        -0.54,
        0.54,
        0.056,
        0.19,
    )
    cut(guard, box("E aperture", C, 11.75, 13.65, -0.68, 0.68, -3.72, -2.88, None, 0.19))
    seam(guard, 11.51, 14.2, -3.98, outward=-1)
    arc = [(12.16 + 0.15 * (i / 10) ** 2, -3.28 + 0.04 * i) for i in range(-10, 11)]
    back = [(11.78 + 0.21 * (i / 10) ** 2, -3.28 + 0.04 * i) for i in range(10, -11, -1)]
    trigger = panel("E Trigger", O, arc + [(12.32, -2.76), (11.93, -2.76)] + back, -0.24, 0.24, 0.023)
    for i in (-1, 0, 1):
        x, z = 11.95 + 0.045 * i**2, -3.29 + 0.235 * i
        cut(trigger, cyl("E Trigger tool", O, "Y", x, z, -0.35, 0.35, 0.052, None, 32))
    box("E Release pivot", C, 13.68, 14.12, -0.60, 0.60, -4.17, -3.48, 0.022, 0.17)
    for s in (-1, 1):
        panel(
            "E Trigger ridge",
            O,
            arc + [(x - 0.055, z) for x, z in reversed(arc)],
            s * 0.21,
            s * 0.265,
            0.01,
        )
        panel(
            "E Release housing",
            C,
            [(13.32, -2.75), (14.40, -2.75), (14.40, -3.69), (13.57, -3.69), (13.32, -3.48)],
            s * 0.39,
            s * 0.69,
            0.04,
            0.085,
        )
        box("E Release", O, 13.50, 14.06, s * 0.68, s * 0.768, -3.49, -3.13, 0.026, 0.072)
        for i in range(3):
            x = 13.62 + i * 0.135
            box("E Paddle rib", O, x, x + 0.048, s * 0.76, s * 0.794, -3.43, -3.19, 0.009)
    well = HALF_WIDTH["well"]
    inner = CLIP[2] + 0.025
    for name, x, end, width, z, top in [
        ("Socket", 14.36, 17.68, well, -3.85, -2.68),
        ("Skirt", 14.30, 17.76, well, -3.85, -3.68),
        ("Waist", 14.32, 17.73, well - 0.01, -3.255, -3.145),
    ]:
        outer = box(
            "E " + name, O, x, end, -width, width, z, top, 0.009 if name == "Socket" else 0.018, 0.032
        )
        cut(outer, box("E tool", O, 14.38, 17.666, -inner, inner, -4, -2.58, None))
        if name == "Socket":
            for s in (-1, 1):
                cut(outer, box("E tool", O, 14.2, 17.85, (well - 0.04) * s, 0.9 * s, -4, -2.79, None))
    for s in (-1, 1):
        for x in (14.72, 16.02, 17.32):
            panel(
                "E Well rib",
                O,
                [
                    (x - 0.055, -3.72),
                    (x + 0.055, -3.72),
                    (x + 0.055, -2.95),
                    (x + 0.12, -2.84),
                    (x + 0.12, -2.76),
                    (x - 0.055, -2.76),
                ],
                (well - 0.06) * s,
                (well - 0.005) * s,
                0.015,
            )
    grip()
    magazine()


def grip():
    width = HALF_WIDTH["grip"]
    sections = [
        (-2.65, 9.32, 11.82, 0.62),
        (-2.86, 9.48, 11.81, width),
        (-3.08, 10.06, 11.73, 0.62),
        (-3.29, 10.38, 11.75, 0.595),
        (-3.55, 10.50, 11.77, 0.59),
        (-3.79, 10.40, 11.81, 0.59),
        (-4.02, 10.19, 11.98, 0.595),
        (-4.17, 10.11, 12.00, 0.595),
        (-4.44, 9.96, 11.74, 0.60),
        (-4.77, 9.80, 11.80, 0.605),
        (-5.10, 9.59, 11.51, 0.605),
        (-5.43, 9.39, 11.56, 0.60),
        (-5.76, 9.29, 11.28, 0.595),
        (-6.03, 9.20, 11.31, 0.59),
        (-6.25, 9.17, 11.19, 0.59),
    ]
    # Catmull-Rom interpolation rounds the scallops without flattening the web.
    smooth = []
    for i in range(len(sections) - 1):
        p0, p1, p2, p3 = (sections[max(0, min(k, len(sections) - 1))] for k in range(i - 1, i + 3))
        for j in range(5):
            t = j / 5
            smooth.append(
                tuple(
                    b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
                    for a, b, c, d in zip(p0, p1, p2, p3)
                )
            )
    smooth.append(sections[-1])
    loft(
        "E Palm swell", C, [(z, fillet(rect(a, b, -w, w), 0.41, 9)) for z, a, b, w in smooth], "Z", 0.03
    )
    heel = panel(
        "E Heel rim",
        C,
        [
            (9.26, -5.96),
            (11.35, -6.07),
            (11.23, -6.44),
            (10.89, HEEL),
            (10.43, HEEL),
            (10.32, -6.34),
            (9.18, -6.34),
        ],
        -width,
        width,
        0.038,
        0.068,
    )
    seam(heel, 10.48, 10.89, HEEL, outward=-1)
    for s in (-1, 1):
        panel(
            "E Grip inlay",
            R,
            [
                (10.63, -3.67),
                (11.26, -3.67),
                (11.60, -4.11),
                (11.04, -5.78),
                (10.43, -6.02),
                (9.58, -5.93),
                (9.59, -5.68),
            ],
            0.48 * s,
            0.625 * s,
            0.028,
            0.15,
        )
        panel(
            "E Grip inset",
            C,
            [(10.74, -3.94), (11.27, -4.10), (10.69, -5.81), (10.21, -5.97), (10.01, -5.68)],
            0.60 * s,
            0.642 * s,
            0.012,
            0.14,
        )
        for i in range(14):
            x, z = 10.72 - 0.046 * i, -4.18 - 0.115 * i
            end = 10.90 if s < 0 and i in (2, 3) else x + 0.39
            box("E Traction", R, x, end, 0.617 * s, width * s, z, z + 0.042, 0.011, 0.018)


def counter_wall(a, b, width):
    w = width - 0.042
    wall = box("G Counter wall", O, a + 0.10, b - 0.10, 0.435, width, -12.29, -2.12, 0.012)
    cut(wall, box("G tool", O, a + 0.19, b - 0.19, w, 0.65, -12.23, -3.91, None, 0.045))
    cut(wall, box("G tool", O, 15.85, 16.19, 0.39, 0.82, -11.20, -4.46, None, 0.165))
    box("G Counter glazing", P, 15.75, 16.29, 0.373, 0.435, -11.29, -4.36, 0.014, 0.20)
    for side in (-1, 1):
        rib = [
            (1.17, -4.01),
            (1.32, -4.01),
            (1.32, -5.58),
            (1.10, -5.86),
            (1.10, -10.67),
            (1.32, -10.95),
            (1.32, -12.19),
            (1.17, -12.19),
            (1.17, -11.04),
            (0.95, -10.76),
            (0.95, -5.77),
            (1.17, -5.49),
        ]
        panel(
            "G Shoulder rib",
            O,
            [(16.02 + side * dx, z) for dx, z in rib],
            w - 0.02,
            width,
            0.018,
            0.06,
        )
        x = 16.02 + side * 0.78
        box("G Web", O, x - 0.034, x + 0.034, w - 0.015, w + 0.032, -10.59, -5.94, 0.012, 0.03)
    for i in range(13):
        z = -10.70 + 0.497 * i
        length = 0.31 if i % 3 == 0 else 0.18
        box("G Index", O, 16.29, 16.29 + length, w - 0.008, w + 0.022, z - 0.017, z + 0.017, 0.006)

    panel(
        "G Loading arrow",
        O,
        [
            (15.04, -5.04),
            (15.47, -5.04),
            (15.47, -5.20),
            (15.76, -4.94),
            (15.47, -4.68),
            (15.47, -4.84),
            (15.04, -4.84),
        ],
        w - 0.01,
        w + 0.037,
        0.009,
    )
    panel(
        "G Capacity 1",
        O,
        [
            (16.86, -4.62),
            (17.07, -4.78),
            (17.07, -4.91),
            (16.94, -4.82),
            (16.94, -5.28),
            (16.80, -5.28),
            (16.80, -4.62),
        ],
        w - 0.01,
        w + 0.037,
        0.008,
    )
    eight = panel(
        "G Capacity 8",
        O,
        [
            (16.37, -4.62),
            (16.62, -4.62),
            (16.71, -4.71),
            (16.71, -4.87),
            (16.64, -4.94),
            (16.72, -5.02),
            (16.72, -5.19),
            (16.63, -5.28),
            (16.36, -5.28),
            (16.27, -5.19),
            (16.27, -5.02),
            (16.35, -4.94),
            (16.28, -4.87),
            (16.28, -4.71),
        ],
        w - 0.01,
        w + 0.037,
        0.008,
    )
    for z in (-4.81, -5.09):
        cut(
            eight, box("G tool", O, 16.40, 16.59, w - 0.04, w + 0.06, z - 0.082, z + 0.082, None, 0.042)
        )


def clear_wall(a, b, w):
    section = [(a + 0.16, -w), (a + 0.16, -0.46)]
    for x in (15.08, 16.02, 16.96):
        section.extend(
            [(x - 0.0125, -0.46), (x - 0.010, -0.384), (x + 0.010, -0.384), (x + 0.0125, -0.46)]
        )
    section.extend([(b - 0.16, -0.46), (b - 0.16, -w)])
    pane = panel("G Full clear wall", P, section, -12.28, -2.12, 0.007, axis="Z")
    cut(pane, box("G tool", P, a + 0.26, b - 0.26, -0.66, -w + 0.028, -12.12, -4.14, None, 0.125))


def magazine():
    a, b, w, bottom, top = CLIP
    for x in (a, b - 0.165):
        box("G Spine", O, x, x + 0.165, -w, w, -12.3, -2.12, 0.042)
    counter_wall(a, b, w)
    clear_wall(a, b, w)
    for s in (-1, 1):
        panel(
            "G Feed lip",
            O,
            [
                (0.42 * s, -2.18),
                (w * s, -2.18),
                (w * s, -1.69),
                (0.46 * s, -1.43),
                (0.17 * s, top),
                (0.17 * s, -1.56),
                (0.39 * s, -1.74),
            ],
            14.72,
            17.51,
            0.032,
            0.092,
            "X",
        )
        box("G Glazing sill", O, 14.54, 17.51, s * 0.44, s * w, -2.36, -2.09, 0.021)
    stop = box("G Stop", O, a - 0.10, b + 0.10, -0.68, 0.68, -4.05, -3.85, 0.036)
    cut(stop, box("G tool", O, 14.53, 17.51, -0.5, 0.39, -4.12, -3.78, None))
    box("G Base lip", O, 14.28, 17.77, -0.68, 0.68, -12.49, -12.25, 0.055)
    base = panel(
        "G Bumper",
        C,
        [
            (14.28, -12.46),
            (17.77, -12.46),
            (17.77, -12.70),
            (17.62, bottom),
            (14.43, bottom),
            (14.28, -12.70),
        ],
        -0.68,
        0.68,
        0.047,
    )
    for i in range(4):
        x = 14.83 + i * 0.76
        cut(base, box("G tool", C, x, x + 0.12, -0.77, 0.77, -12.95, -12.77, None))
    cradle_top = -10.95
    seat = cradle_top
    rng = Random(18)
    for i in range(len(DART_Z), 0, -1):
        dx = rng.uniform(-0.025, 0.025)
        radius = rng.uniform(0.247, 0.250)
        z = seat + radius
        seat = z + radius
        tube(f"G Foam {i:02}", F, "X", 0, z, 14.61 + dx, 16.91 + dx, radius, 0.117, 0.01)
        dome = [(17.18 + dx + 0.24 * sin(j * pi / 24), 0.24 * cos(j * pi / 24)) for j in range(12)]
        lathe(
            f"G Tip {i:02}",
            O,
            "X",
            0,
            z,
            [(16.91 + dx, 0.235), (16.95 + dx, 0.24), *dome, (17.42 + dx, 0.006)],
            0.004,
            32,
        )
    panel(
        "G Cradle",
        O,
        [
            (14.59, -11.30),
            (17.46, -11.30),
            (17.46, cradle_top),
            (16.69, cradle_top),
            (16.54, -11.035),
            (14.97, -11.035),
            (14.82, cradle_top),
            (14.59, cradle_top),
        ],
        -0.348,
        0.348,
        0.033,
        0.055,
    )
    cyl("G Spring guide", O, "Z", 16.02, 0, -12.25, -11.30, 0.144, 0.018)
    for z in (-12.25, -11.38):
        cyl("G Guide collar", O, "Z", 16.02, 0, z, z + 0.08, 0.337, 0.013)
    spring("G Follower spring", H, "Z", 16.02, 0, -12.136, -11.414, 0.285, 0.042, 5)
