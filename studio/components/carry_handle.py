from math import cos, sin, tau

from mathutils import Vector

from ..mesh import box, cyl, lathe, panel, sweep, tube
from ..modifiers import cut
from ..specs import ANCHORS, C, HALF_WIDTH, K, O, S, SCREWS, Y


def top_rail(name, material, x, end, base, crest, count, detent):
    width = HALF_WIDTH["rail"]
    shoulder = crest - 0.16
    box(name + " neck", material, x, end, -0.28, 0.28, base, shoulder, 0.018)
    section = [
        (-0.275, shoulder - 0.02), (0.275, shoulder - 0.02),
        (width, crest - 0.085), (width, crest),
        (-width, crest), (-width, crest - 0.085),
    ]
    pitch = (end - x) / count
    for i in range(count):
        mid = x + pitch * (i + 0.5)
        half = pitch * 0.335
        panel(name + " tooth", material, section, mid - half, mid + half, 0.018, axis="X")
    mid = (x + end) / 2
    box(name + " lock", detent, mid - 0.09, mid + 0.09, -0.19, 0.19, shoulder - 0.02, crest, 0.02)


def frame(side):
    path = [
        (7.78, 0.56, 1.22), (8.13, 0.56, 1.22), (8.50, 0.48, 2.282),
        (17.20, 0.48, 2.282), (19.10, 0.52, 0.858), (19.25, 0.52, 0.858),
    ]
    points = [Vector((x, side * y, z)) for x, y, z in path]
    rings = []

    def section(center, tangent, row=None):
        up = tangent.cross(Vector((0, 1, 0))).normalized()
        lateral = up.cross(tangent).normalized()
        ring = []
        for j in range(32):
            angle = tau * j / 32
            radius = 0.11
            if row is not None:
                # Intersecting diagonal grooves in the molded surface.
                if (j + row) % 4 == 0 or (j - row) % 4 == 0:
                    radius -= 0.008
            ring.append(center + radius * (cos(angle) * lateral + sin(angle) * up))
        rings.append(ring)

    for i, (start, end) in enumerate(zip(points, points[1:])):
        direction = (end - start).normalized()
        if i == 0:
            section(start, direction)
        if i in (1, 3):
            spans = [(0.21, 0.84)] if i == 1 else [(0.12, 0.31), (0.49, 0.87)]
            for a, b in spans:
                rows = round((b - a) * (end - start).length / 0.022)
                for row in range(rows + 1):
                    section(start.lerp(end, a + (b - a) * row / rows), direction, row)
        if i == len(points) - 2:
            section(end, direction)
            break
        following = (points[i + 2] - end).normalized()
        bend = 0.095 if i == 3 else 0.16
        before, after = end - direction * bend, end + following * bend
        for j in range(9):
            t = j / 8
            center = before.lerp(end, t).lerp(end.lerp(after, t), t)
            section(center, direction.lerp(following, t).normalized())
    sweep("C Tubular frame", C, rings)


def clamps(s):
    panel(
        "C Rear clamp", S,
        [(7.55, 1.02), (7.58, 1.28), (7.69, 1.385), (7.94, 1.385),
         (8.05, 1.24), (8.15, 1.13), (8.15, 1.02)],
        s * 0.43, s * 0.785, 0.026, 0.065,
    )
    cyl("C Clamp boss", S, "Y", 7.81, 1.15, s * 0.67, s * 0.84, 0.145, 0.016)
    tube("C Clamp rim", S, "Y", 7.81, 1.15, s * 0.825, s * 0.855, 0.11, 0.065, 0.005)
    cyl("C Clamp seat", K, "Y", 7.81, 1.15, s * 0.827, s * 0.843, 0.068, 0.004)
    panel(
        "C Shoulder foot", S,
        [(18.69, 0.67), (18.69, 0.95), (18.87, 1.08), (19.07, 0.98),
         (19.31, 0.98), (19.39, 0.87), (19.39, 0.67)],
        s * 0.365, s * 0.675, 0.026, 0.06,
    )


def rear_sight():
    _, _, z = ANCHORS["rear_aim"][0]
    arch = panel(
        "C Rear arch", C,
        [(-0.56, 1.16), (0.56, 1.16), (0.48, 1.80), (0.40, 2.08),
         (0.29, 2.15), (-0.29, 2.15), (-0.40, 2.08), (-0.48, 1.80)],
        8.47, 8.78, 0.023, axis="X",
    )
    cut(arch, cyl("C Peep clearance", C, "X", 0, z, 8.20, 9.00, 0.36, None, 64))
    panel(
        "C Arch sill", C,
        [(8.10, 1.13), (8.10, 1.22), (8.47, 1.22), (8.76, 1.30), (8.76, 1.13)],
        -0.55, 0.55, 0.019,
    )
    panel(
        "C Sight saddle", S,
        [(-0.52, 1.02), (0.52, 1.02), (0.52, 1.16), (0.22, 1.33),
         (-0.22, 1.33), (-0.52, 1.16)],
        8.73, 10.35, 0.023, axis="X",
    )
    lathe(
        "C Rear peep", S, "X", 0, z,
        [(8.40, 0.364), (8.416, 0.38), (9.56, 0.38),
         (9.575, 0.366), (9.60, 0.366), (9.615, 0.38),
         (9.79, 0.38), (9.805, 0.366), (9.83, 0.366), (9.845, 0.38),
         (10.13, 0.38), (10.145, 0.366), (10.17, 0.366), (10.185, 0.38),
         (10.28, 0.38), (10.30, 0.36), (10.30, 0.25), (8.40, 0.25)],
        0.004, 64, True,
    )
    tube("C Orange bore", O, "X", 0, z, 8.426, 10.292, 0.252, 0.22, 0.004)
    for s in (-1, 1):
        box("C Peep lug", S, 8.40, 8.51, s * 0.345, s * 0.462, z - 0.034, z + 0.034, 0.01)


def build():
    rear_sight()
    for s in (-1, 1):
        frame(s)
        clamps(s)
    for x, z in SCREWS[:5]:
        cyl("C Frame boss", C, "Y", x, z, -0.66, -0.44, 0.141, 0.012)
    panel(
        "C Rail spine", C,
        [(8.48, 2.10), (10.31, 2.10), (10.54, 2.22), (17.26, 2.22),
         (17.26, 2.35), (8.48, 2.35)],
        -0.42, 0.42, 0.026,
    )
    top_rail("C Carry", Y, 8.54, 17.13, 2.32, 2.56, 12, O)
