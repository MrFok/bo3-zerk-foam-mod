"""Original ZERK artwork. Coordinates in cap-height units, with y down."""

from PIL import Image, ImageDraw

INK = "#102557"
COBALT = "#1249d8"
ORANGE = "#ff5417"
ICE = "#f4f8ff"
CYAN = "#55deff"

# Each polygon is an outer contour followed by any counters.
LETTERS = {
    "E": (
        83,
        [
            [
                (0, 0),
                (83, 0),
                (83, 24),
                (29, 24),
                (29, 39),
                (74, 39),
                (65, 61),
                (29, 61),
                (29, 76),
                (83, 76),
                (83, 100),
                (0, 100),
            ],
        ],
    ),
    "R": (
        97,
        [
            [
                (0, 0),
                (77, 0),
                (94, 17),
                (94, 51),
                (77, 68),
                (97, 100),
                (63, 100),
                (45, 70),
                (30, 70),
                (30, 100),
                (0, 100),
            ],
            [(30, 24), (59, 24), (65, 30), (65, 41), (59, 47), (30, 47)],
        ],
    ),
    "L": (77, [[(0, 0), (29, 0), (29, 75), (77, 75), (77, 100), (0, 100)]]),
    "A": (
        104,
        [
            [(0, 100), (32, 0), (72, 0), (104, 100), (73, 100), (68, 82), (36, 82), (31, 100)],
            [(42, 60), (52, 25), (62, 60)],
        ],
    ),
    "Y": (
        98,
        [
            [(0, 0), (32, 0), (49, 36), (67, 0), (98, 0), (64, 62), (64, 100), (34, 100), (34, 62)],
        ],
    ),
    "-": (47, [[(0, 40), (47, 40), (47, 62), (0, 62)]]),
    "1": (60, [[(0, 18), (27, 0), (55, 0), (55, 100), (26, 100), (26, 32), (0, 45)]]),
    "8": (
        88,
        [
            [
                (16, 0),
                (72, 0),
                (87, 15),
                (87, 38),
                (76, 49),
                (88, 60),
                (88, 84),
                (72, 100),
                (16, 100),
                (0, 84),
                (0, 60),
                (12, 49),
                (1, 38),
                (1, 15),
            ],
            [(30, 21), (58, 21), (58, 39), (30, 39)],
            [(29, 60), (59, 60), (59, 79), (29, 79)],
        ],
    ),
}


def lettering(text, color, tracking=9):
    shapes = []
    x = 0
    for letter in text:
        width, contours = LETTERS[letter]
        paths = [[(x + u + (100 - v) * 0.21, v) for u, v in contour] for contour in contours]
        shapes.append((color, paths))
        x += width + tracking
    return shapes


def curve(start, *segments):
    points = [start]
    for ax, ay, bx, by, x, y in segments:
        x0, y0 = points[-1]
        for n in range(1, 17):
            t = n / 16
            u = 1 - t
            points.append((u**3*x0 + 3*u*u*t*ax + 3*u*t*t*bx + t**3*x,
                           u**3*y0 + 3*u*u*t*ay + 3*u*t*t*by + t**3*y))
    return points


def mark(color=INK):
    z = curve((7, 24),
        (4, 15, 10, 5, 21, 4), (44, 2, 76, 0, 94, 5),
        (105, 10, 101, 23, 92, 31), (77, 44, 55, 63, 43, 77),
        (55, 75, 72, 75, 85, 79), (94, 82, 89, 101, 82, 100),
        (64, 94, 35, 96, 16, 101), (3, 104, -1, 91, 6, 81),
        (18, 63, 45, 40, 63, 25), (44, 24, 27, 27, 14, 29),
        (10, 29, 8, 27, 7, 24))
    e = curve((118, 75),
        (119, 87, 143, 80, 153, 75), (160, 71, 166, 87, 158, 92),
        (133, 109, 91, 106, 92, 71), (92, 42, 109, 22, 138, 22),
        (158, 22, 168, 32, 165, 49), (162, 70, 134, 74, 118, 75))
    counter = curve((117, 60), (120, 37, 143, 34, 142, 46), (141, 54, 129, 59, 117, 60))
    r = curve((171, 33), (172, 22, 191, 20, 194, 27), (195, 29, 195, 33, 195, 37),
        (204, 23, 220, 19, 226, 25), (230, 30, 225, 50, 219, 50),
        (204, 47, 196, 55, 195, 73), (193, 86, 197, 97, 189, 99),
        (183, 101, 167, 104, 168, 95), (169, 76, 172, 52, 171, 33))
    k = curve((231, 8), (232, 1, 254, -4, 256, 3), (258, 14, 254, 39, 254, 54),
        (266, 45, 272, 35, 280, 24), (286, 18, 309, 23, 305, 31),
        (300, 42, 285, 54, 275, 61), (282, 70, 298, 86, 312, 92),
        (320, 96, 313, 108, 301, 108), (284, 108, 263, 88, 253, 74),
        (252, 84, 254, 96, 248, 99), (236, 103, 224, 103, 225, 95),
        (226, 76, 230, 31, 231, 8))
    def tilt(path):
        return [(x + (100-y)*.20, y - x*.031) for x, y in path]
    return [(color, [tilt(c) for c in glyph]) for glyph in [[z], [e, counter], [r], [k]]]


def signature():
    return mark("#153885")


def emblem():
    return mark("#153885")[:1]


def extents(shapes):
    coords = [point for _, contours in shapes for path in contours for point in path]
    x, y = zip(*coords)
    return min(x), min(y), max(x) - min(x), max(y) - min(y)


def svg(path, shapes, title="ZERK"):
    x, y, w, h = extents(shapes)
    output = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x:g} {y:g} {w:g} {h:g}" fill-rule="evenodd">',
        f"  <title>{title}</title>",
    ]
    for color, contours in shapes:
        d = " ".join("M" + " ".join(f"{u:g},{v:g}" for u, v in points) + "Z" for points in contours)
        output.append(f'  <path fill="{color}" d="{d}"/>')
    output.append("</svg>")
    path.write_text("\n".join(output) + "\n", encoding="utf-8")


def artwork():
    return {
        "signature": signature(),
        "model": lettering("RELAY-18", "#adc2d1", 21),
        "count": lettering("18", ICE, 12),
        "sight": mark("#afc7e2"),
        "hub": mark(ICE)[:1],
    }


def plot(image, gloss, bounds, shapes, background, shine, fill):
    x, y, w, h = bounds
    left, top, width, height = extents(shapes)
    aa = 4
    factor = aa * min((w - 40) / width, (h - 40) / height) * fill
    tile = Image.new("RGB", (w * aa, h * aa), background)
    surface = Image.new("L", tile.size, shine)
    for color, contours in shapes:
        for i, path in enumerate(contours):
            points = [
                (
                    round(w * aa / 2 + factor * (u - left - width / 2)),
                    round(h * aa / 2 + factor * (v - top - height / 2)),
                )
                for u, v in path
            ]
            ImageDraw.Draw(tile).polygon(points, fill=background if i else color)
            ImageDraw.Draw(surface).polygon(points, fill=shine if i else 182)
    for dst, src in ((image, tile), (gloss, surface)):
        dst.paste(src.resize((w, h), Image.Resampling.LANCZOS), (x, y))


if __name__ == "__main__":
    from pathlib import Path

    folder = Path(__file__).parent
    svg(folder / "zerk.svg", signature())
    svg(folder / "zerk-emblem.svg", emblem())
    svg(folder / "zerk-wordmark.svg", mark())
    svg(folder / "relay18.svg", lettering("RELAY-18", INK, 21), "Relay-18")
