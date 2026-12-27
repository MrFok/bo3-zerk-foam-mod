from ..mesh import box, panel
from ..modifiers import cut, rail, seam
from ..specs import C, H, K, O, S, Y


def build():
    opening = (-0.26, 0.26, 1.24, 1.98)
    bridge = box("C Bridge", C, 9.64, 17.23, -0.54, 0.54, 2.08, 2.40, 0.055)
    seam(bridge, 9.6, 17.5, 2.08, outward=-1)
    rail("C Carry", Y, 9.81, 17.09, 2.34, 2.59, 10, O, 0.74, 0.48)
    strut = panel(
        "C Forward rake",
        C,
        [
            (16.62, 2.36),
            (16.99, 2.59),
            (19.21, 1.05),
            (19.21, 0.72),
            (18.52, 0.72),
            (18.52, 0.97),
            (17.05, 2.08),
            (16.62, 2.08),
        ],
        -0.58,
        0.58,
        0.019,
    )
    cut(strut, box("C Sight relief", C, 16.45, 19.55, *opening, None))
    for s in (-1, 1):
        cut(
            strut,
            panel(
                "C tool",
                C,
                [(17.07, 2.31), (17.17, 2.09), (18.56, 1.10), (18.79, 1.10)],
                s * 0.50,
                s * 0.70,
                None,
                0.055,
            ),
        )
        box("C Bridge lip", C, 9.74, 17.16, s * 0.50, s * 0.566, 2.22, 2.28, 0.013)
        box("C Shoulder foot", H, 18.08, 19.62, s * 0.46, s * 0.72, 0.67, 0.98, 0.048, 0.12)
    cowl = panel(
        "C Rear rake",
        C,
        [
            (8.10, 1.15),
            (8.73, 1.90),
            (9.73, 2.59),
            (10.33, 2.59),
            (10.33, 2.22),
            (9.63, 2.22),
            (9.02, 1.66),
            (9.02, 1.15),
        ],
        -0.585,
        0.585,
        0.025,
    )
    sight = panel(
        "C Rear peep",
        S,
        [(9.02, 1.08), (10.63, 1.08), (10.63, 2.22), (9.63, 2.22), (9.02, 1.66)],
        -0.585,
        0.585,
        0.024,
    )
    for obj in (sight, cowl):
        cut(obj, box("C opening", K, 7.9, 10.82, *opening, None))
    for s in (-1, 1):
        for i in range(3):
            box(
                "C Rear step",
                S,
                9.10 + 0.19 * i,
                10.55,
                s * 0.57,
                s * 0.625,
                1.36 + 0.235 * i,
                1.45 + 0.235 * i,
                0.011,
            )
    loop = panel(
        "C Deck loop", C, [(7.20, 1.12), (8.25, 1.12), (8.15, 1.33), (7.32, 1.33)], -0.32, 0.32, 0.012
    )
    cut(loop, box("C tool", C, 7.39, 8.08, -0.36, 0.36, 1.19, 1.29, None, 0.046))
    box("C Jam tab", Y, 14, 14.38, -0.32, 0.32, 1.14, 1.33, 0.035, 0.08)
