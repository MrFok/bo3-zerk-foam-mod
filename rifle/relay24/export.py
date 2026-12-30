"""Game meshes for the Zerk Relay-24 and Revolter 99. Run with Blender's bpy 4.3."""

from math import cos, sin, pi, sqrt
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from PIL import Image

OUT = Path(__file__).resolve().parent
BASE = OUT.parents[1]
sys.path[:0] = [str(BASE), str(BASE / ".build")]
from PyCoD import xmodel as xm
from studio.mesh import box, cyl, lathe, panel, sweep
from studio.specs import INCH, C, H, K, O, R
from tools.revolter import EYE

BLUE = "mat_cobalt_abs"
WHITE = "mat_elite_white"
SLATE = "mat_slate_abs"
BEAD = "mat_sight_bead"
OPTIC_Z = 1.98 + (EYE[2] - 6.30243) * 5.48 / (6.30243 - 1.60243)
OPTIC_LENGTH = .81
OPTIC_RADIUS = .75
OPTIC_REAR = EYE[0] + .38 - (5.77 - 4.015) * .78 * OPTIC_LENGTH


def optic_x(along):
    return OPTIC_REAR + (along - 4.015) * .78 * OPTIC_LENGTH


BOLT = [(-0.4, 0.50), (0.64, 0.50), (0.58, 0.26), (0.09, 0.07),
        (0.32, 0.07), (-0.22, -0.22), (0.42, -0.22), (0.31, -0.50),
        (-0.64, -0.50), (-0.58, -0.26), (-0.09, -0.07), (-0.32, -0.07),
        (0.22, 0.22), (-0.45, 0.22)]
bpy.ops.wm.open_mainfile(filepath=str(OUT / "Relay.blend"))
master = bpy.data.collections["MASTER"]


def visible():
    return [
        o
        for o in master.all_objects
        if o.type == "MESH" and not o.hide_render and o.active_material.name != "mat_clear_pc"
    ]


def drum():
    from studio.modifiers import cut

    # The short feed tower follows tag_clip. The cassette axis is parallel to the darts.
    box("G Feed tower", O, 14.48, 17.53, -0.49, 0.49, -5.16, -1.66, 0.078)
    box("G Catch", C, 14.40, 17.63, -0.56, 0.56, -4.03, -3.75, 0.056)
    for s in (-1, 1):
        box("G Guide", SLATE, 14.78, 17.29, 0.48 * s, 0.54 * s, -4.74, -4.14, 0.028)
    x, z = 16.04, -7.06
    shoulder = [(-1.32, -5.04), (-0.67, -4.38), (-0.53, -4.04),
                (0.53, -4.04), (0.67, -4.38), (1.32, -5.04)]
    panel("G Feed transition", O, shoulder, 14.66, 17.42, 0.074, 0.14, "X")
    cyl("G Parting seam", C, "X", 0, z, 15.94, 16.14, 2.46, 0.022, 96)

    def polar(radius, angle):
        return radius * cos(angle), z + radius * sin(angle)

    def arc(radius, half_width, angle, span, steps):
        angles = [angle + span * (2 * i / steps - 1) for i in range(steps + 1)]
        points = []
        for sign in (1, -1):
            points.extend(polar(radius + sign * half_width, a) for a in angles)
            a = angles[-1]
            y, h = polar(radius, a)
            for i in range(1, 10):
                offset = a + i * pi / 10
                points.append((y + sign * half_width * cos(offset), h + sign * half_width * sin(offset)))
            angles.reverse()
        return points

    for s in (-1, 1):
        def depth(d):
            return x + s * d

        lathe("G Winding shell", O, "X", 0, z,
              [(depth(0.022), 2.50), (depth(0.71), 2.50), (depth(0.83), 2.56),
               (depth(1), 2.56), (depth(1.24), 2.49)], 0, 256)
        pad = [(15.01, -0.22), (15.32, -0.61), (16.76, -0.61), (17.07, -0.22),
               (17.07, 0.22), (16.76, 0.61), (15.32, 0.61), (15.01, 0.22)]
        panel("G Side bolster", O, [(u, z + h) for u, h in pad], s * 2.33, s * 2.58, 0.065, 0.22)
        panel("G Grip pad", R, [(x + (u - x) * 0.85, z + h * 0.77) for u, h in pad],
              s * 2.52, s * 2.64, 0.046, 0.20)
        for u in (15.68, 16.04, 16.40):
            box("G Grip tread", SLATE, u - 0.063, u + 0.063, s * 2.60, s * 2.67,
                z - 0.30, z + 0.30, 0.022, 0.06)

        def mold(name, mat, profile, bevel, sides=72):
            return lathe("G " + name, mat, "X", 0, z,
                         [(depth(d), r) for d, r in profile], bevel, sides, True)

        mold("Bumper", R, [(1.03, 2.51), (1.10, 2.625), (1.28, 2.625),
                           (1.40, 2.52), (1.40, 2.35), (1.03, 2.35)], 0.04, 96)
        mold("Cover rim", BLUE, [(1.22, 2.47), (1.41, 2.50), (1.56, 2.37),
                                (1.56, 2.09), (1.44, 1.98), (1.22, 1.98)], 0.044, 96)
        for a in (0, pi):
            panel("G Rim inlay", WHITE, arc(2.235, 0.083, a, 1.12, 56),
                  depth(1.52), depth(1.58), 0.018, axis="X")

        panel("G Feed apron", BLUE, [(-0.96, -5.04), (-0.46, -4.30), (0.46, -4.30),
                                     (0.96, -5.04), (0.49, -5.24), (-0.49, -5.24)],
              depth(1.21), depth(1.60), 0.05, 0.16, "X")
        for a in (pi / 2, -pi / 2):
            y, h = polar(2.29, a)
            cyl("G Screw well", C, "X", y, h, depth(1.52), depth(1.615), 0.148, 0.019, 40)
            cyl("G Fastener", H, "X", y, h, depth(1.58), depth(1.628), 0.091, 0.01, 32)
            box("G Screw slot", K, depth(1.62), depth(1.638),
                y - 0.055, y + 0.055, h - 0.014, h + 0.014, 0.004)

        cover = mold("Cassette", BLUE, [(1.25, 2.11), (1.46, 2.11), (1.46, 1.25),
                                         (1.56, 1.09), (1.56, 1.00), (1.25, 1.00)], 0.03, 96)
        cyl("G Spool bed", C, "X", 0, z, depth(1.19), depth(1.32), 2.06, 0.02, 80)
        if s < 0:
            for a in (0, pi):
                cut(cover, panel("G Window tool", K, arc(1.62, 0.24, a, 0.86, 36),
                                 depth(1.15), depth(1.65), None, axis="X"))
                for i in range(-3, 4):
                    angle = a + i * 0.29
                    vane = [polar(r, angle + offset) for r, offset in
                            [(1.33, -0.04), (1.89, -0.03), (1.89, 0.03), (1.33, 0.04)]]
                    panel("G Rotor vane", SLATE, vane, depth(1.28), depth(1.37), 0.025, 0.02, "X")
            mold("Follower", O, [(1.29, 1.68), (1.35, 1.68), (1.35, 1.50), (1.29, 1.50)], 0.016)
            cyl("G Ratchet", SLATE, "X", 0, z, 14.57, 14.77, 0.91, 0.055, 128)
            mold("Thumb recess", R, [(1.43, 0.81), (1.51, 0.81), (1.51, 0.68),
                                     (1.43, 0.68)], 0.022, 104)
            handle = [(-0.93, -0.31), (-0.74, -0.66), (0.93, 0.31), (0.74, 0.66)]
            panel("G Winding handle", O, [(y, z + h) for y, h in handle],
                  14.39, 14.66, 0.075, 0.19, "X")
            cyl("G Winding pivot", O, "X", 0, z, 14.37, 14.64, 0.32, 0.048)
            cyl("G Pivot pin", C, "X", 0, z, 14.35, 14.40, 0.152, 0.016)
        else:
            cyl("G Axle cap", O, "X", 0, z, 17.29, 17.52, 0.91, 0.056, 128)
            panel("G Inlaid bolt", WHITE, [(y, z + h) for y, h in BOLT],
                  17.49, 17.55, 0.012, 0.016, "X")


def scope():
    z = OPTIC_Z

    def tube(name, material, profile, sides=64):
        return lathe("C Optic " + name, material, "X", 0, z, profile, 0, sides, hollow=True)

    # The Distance Scope has a fluted eyepiece and a short, stepped focusing collar.
    angles = [2 * pi * i / 120 for i in range(120)]

    def sleeve(x, radius, depth):
        def flute(a):
            return radius - depth * max(0, cos(10 * a))
        return [(x, flute(a) * cos(a), z + flute(a) * sin(a)) for a in angles]

    sweep("C Optic eyepiece", SLATE, [sleeve(*p) for p in [
        (4.04, .477, 0), (4.04, .526, 0), (4.06, .553, 0),
        (4.11, .553, 0), (4.12, .543, 0), (4.15, .543, 0), (4.16, .552, 0),
        (4.23, .552, 0), (4.245, .552, .017), (4.275, .552, .029),
        (5.12, .552, .029), (5.12, .464, 0), (4.06, .464, 0)]], loop=True)
    tube("eyecup", R, [(4.015, .445), (4.015, .501), (4.034, .527), (4.054, .526),
                       (4.054, .454), (4.16, .451), (4.16, .428), (4.04, .428)])
    tube("collar", BLUE, [(5.085, .438), (5.085, .549), (5.11, .569), (5.35, .569),
                          (5.37, .552), (5.37, .539), (5.4, .54), (5.4, .551),
                          (5.43, .552), (5.705, .428), (5.705, .402), (5.1, .402)])
    tube("barrel", BLUE, [(5.62, .441), (7.78, .441), (8.51, .522),
                          (8.51, .49), (7.78, .404), (5.62, .404)])
    tube("eyecup liner", R, [(4.09, .428), (4.09, .451), (5.52, .449),
                             (5.65, .418), (5.65, .354), (5.41, .413)])
    tube("bore", R, [(5.62, .418), (7.82, .423), (8.36, .49), (8.36, .469),
                     (7.79, .389), (5.62, .354)])

    # Two unequal bands are molded into one bridge with an open gap under the tube.
    def band(name, x, end, inner, outer, flat):
        profile = [(x, inner), (x, outer-.027), (x+.032, outer),
                   (end-.032, outer), (end, outer-.027), (end, inner)]

        def section(at, radius):
            ring = []
            for a in angles[::2]:
                y, h = cos(a), sin(a)
                radius_at_angle = radius
                if radius != inner:
                    facet = max(abs(y), abs(h), .77 * abs(h) + .64 * abs(y))
                    radius_at_angle /= max(flat, facet)
                ring.append((at, y * radius_at_angle, z + h * radius_at_angle))
            return ring
        sweep("C Optic " + name, SLATE, [section(*p) for p in profile], loop=True)

    band("rear band", 5.60, 6.49, .436, .55, .88)
    band("front band", 7.91, 8.40, .473, .56, 1)
    tube("bezel", BLUE, [(7.895, .45), (7.895, .482), (7.91, .491),
                         (7.955, .491), (7.955, .452)], 96)
    panel("C Optic cradle", SLATE, [(5.60, z-.407), (5.60, z-.568), (5.90, 1.604),
          (8.14, 1.604), (8.40, z-.56), (8.40, z-.485), (7.91, z-.485),
          (7.91, 1.871), (6.49, 1.871), (6.49, z-.407)], -.51, .51, .021)
    box("C Optic rail foot", C, 5.88, 8.16, -.422, .422, 1.424, 1.621, .026)
    box("C Optic shoe", O, 6.15, 7.18, -.453, .453, 1.438, 1.612, .026)
    for side in (-1, 1):
        for x in (5.795, 6.046, 6.297, 8.052, 8.265):
            box("C Optic band inset", C, x-.082, x+.082, .543*side, .564*side,
                z-.037, z+.037, .008, .035)
            box("C Optic band pad", H, x-.065, x+.065, .558*side, .568*side,
                z-.023, z+.023, 0, .022)

    # Seat the angled dial on the curved tube without protruding into the bore.
    def dial_ring(height, radius):
        ring = []
        for a in angles[::3]:
            x, y = radius * cos(a), radius * sin(a)
            h = height if height else (sqrt(.43**2 - y*y) + .5*x) / cos(pi/6)
            ring.append((6.51 + x*cos(pi/6) + .5*h, y, z + h*cos(pi/6) - .5*x))
        return ring

    sweep("C Optic adjustment", SLATE, [dial_ring(h, r) for h, r in [
        (0, .223), (.675, .223), (.684, .216), (.704, .216), (.713, .231),
        (.855, .231), (.874, .211), (.874, .166), (.863, .155)]])

    # The objective hood slopes back underneath the lens. Its rim clears the ADS cone.
    def hood(at, radius, cut):
        return [(at - cut * max(0, .08 - sin(a)), radius*cos(a), z + radius*sin(a))
                for a in angles]

    sweep("C Optic sunshade", O, [hood(*p) for p in [
        (8.34, .474, 0), (8.34, .505, 0), (8.94, .788, 0), (9.0, .804, 0),
        (10.02, .812, .60), (10.046, .8, .60), (10.06, .79, .60),
        (10.08, .79, .60), (10.085, .801, .60), (10.135, .797, .60),
        (10.16, .79, .60), (10.16, .77, .60), (10.12, .765, .60),
        (9.44, .745, 0), (9.11, .713, 0), (8.4, .493, 0)]], loop=True)
    for side in (-1, 1):
        panel("C Optic molded bolt", O, [(9.48 - side*u*.414, z+.058+h*.414) for u, h in BOLT],
              side*.755, side*.821, .009)
    tube("objective", C, [(8.28, .463), (8.28, .475), (9.11, .732), (9.44, .756),
                          (9.44, .684), (9.36, .647), (9.02, .593)], 96)
    tube("retaining lip", O, [(8.09, .436), (8.11, .47), (8.19, .485),
                              (8.19, .449), (8.12, .43)], 96)
    tube("focus seat", K, [(8.91, .59), (9.4, .667), (9.4, .639),
                           (9.375, .632), (9.33, .629), (9.28, .63), (8.91, .576)], 96)
    distance = optic_x(9.3035) - EYE[0]
    radius = distance * .00503 / (OPTIC_RADIUS * (6.30243-1.60243)/5.48)
    cyl("C Optic dot outline", K, "X", 0, z, 9.31, 9.319, radius*1.36, 0, 48)
    cyl("C Optic dot", BEAD, "X", 0, z, 9.30, 9.307, radius, 0, 48)


box("C Control guide", C, 11.225, 16.595, 1.114, 1.285, -0.545, -0.393, 0.039)
box("C Moving foot", C, 15.75, 16.49, 1.211, 1.454, -0.507, -0.21, 0.045)
box("C Moving shoe", O, 15.64, 16.6, 1.24, 1.56, -0.355, 0.295, 0.14)
box("C Moving lip", O, 15.815, 16.505, 1.40, 2.04, -0.405, 0.465, 0.17)
objects = visible()
materials = sorted(set(o.active_material for o in objects), key=lambda m: m.name)
assert len(materials) <= 16
tiles = {}
maps = {k: Image.new("RGB", (512, 512)) for k in "cgsn"}
for i, m in enumerate(materials):
    x, y = i % 4 * 128, i // 4 * 128
    tiles[m] = ((x + 64) / 512, (y + 64) / 512)
    color = tuple(
        round(255 * (1.055 * v ** (1 / 2.4) - 0.055 if v > 0.0031308 else 12.92 * v))
        for v in m.diffuse_color[:3]
    )
    matte = "rubber" in m.name or "foam" in m.name
    values = dict(
        c=color,
        g=(60 if matte else 145,) * 3,
        s=(18 if matte else 55,) * 3,
        n=(128, 128, 255),
    )
    for k, img in maps.items():
        img.paste(values[k], (x, y, x + 128, y + 128))
for k, img in maps.items():
    img.save(OUT / f"fd_relay18_{k}.tga")


def export(kind, ratio, seat, sight, upgraded):
    model = xm.Model.FromFile_Bin(str(BASE / "rifle" / f"fd_relay18_{kind}.XMODEL_BIN"))
    model.materials[0].name = "fd_relay18"
    illuminated = upgraded and kind == "view"
    if illuminated:
        model.materials.append(xm.Material("fd_relay18_dot", "Phong", model.materials[0].images))
    names = [b.name for b in model.bones]
    roles = ["tag_weapon", "tag_clip", "tag_bolt_animate"]
    model.meshes = [xm.Mesh(s) for s in ("shell", "magazine", "slider")]
    sz = (sight - seat[1]) / 5.48

    def transform(v, sy=0.86):
        x, y, z = v / INCH
        return (seat[0] + (x - 16) * 0.78, y * sy, sight + (z - 1.98) * sz)

    model.bones[names.index("tag_flash")].offset = transform(
        bpy.data.objects["tag_flash"].matrix_world.translation
    )
    for o in objects:
        if o.name.startswith(("F Battery collar", "F Sling rod", "C Optic ")):
            continue
        mod = o.modifiers.get("Game reduction") or o.modifiers.new("Game reduction", "DECIMATE")
        if o.name.startswith(("C Moving", "C Control")):
            mod.ratio = 0.7
        elif o.name.startswith(("D Receiver", "D Service cover", "B Heat shield", "C Deck shoulder",
                                "F D-cell pod", "A Joint", "A Extended sleeve")):
            mod.ratio = ratio * 2.5
        elif o.name.startswith(("G Winding shell", "G Parting seam", "G Bumper",
                                "B Forearm", "F Brace")):
            mod.ratio = 0.145
        else:
            mod.ratio = ratio
        # Recompute corner normals on the final topology, after collapsing bevels.
        if o.modifiers.find(mod.name) > o.modifiers.find("Face weighting") >= 0:
            o.modifiers.move(o.modifiers.find(mod.name), o.modifiers.find("Face weighting"))
    graph = bpy.context.evaluated_depsgraph_get()
    for obj in objects:
        # The ADS eye sits inside the blue barrel. Leave the view sleeve open
        # behind the front bezel so the player can see past both sides.
        if illuminated and obj.name in {"C Optic bore", "C Optic eyecup liner"}:
            continue
        sleeve = illuminated and obj.name in {"C Optic barrel", "C Optic collar", "C Optic rear band"}
        o = obj.evaluated_get(graph)
        material = 1 if illuminated and obj.name == "C Optic dot" else 0
        idx = 1 if o.get("bone") == "tag_clip" else 2 if o.name.startswith("C Moving") else 0
        mesh = model.meshes[idx]
        weight = names.index(roles[idx])
        base = len(mesh.verts)
        data = o.data
        matrix = o.matrix_world
        normal_matrix = matrix.to_3x3().inverted().transposed()
        # The world and view rigs have different vertical scales. Keep both optics round.
        optic = obj.name.startswith("C Optic ")
        foot = obj.name in {"C Optic rail foot", "C Optic shoe"}
        cradle = obj.name == "C Optic cradle"
        sx = .78 * OPTIC_LENGTH if optic else .78
        sy = sz * OPTIC_RADIUS if optic else .86
        # Stretch only the lower part of the saddle down to the rail.
        height = sz * OPTIC_RADIUS if optic and not foot else sz
        if cradle:
            height = sz * (OPTIC_Z - .407*OPTIC_RADIUS - 1.604) / (OPTIC_Z - .407 - 1.604)
        for v in data.vertices:
            position = matrix @ v.co
            x, y, z = transform(position, sy)
            if optic:
                along, _, level = position / INCH
                x = seat[0] - 4.952 + optic_x(along)
                pivot = 1.604 if cradle else OPTIC_Z
                z = sight + (pivot-1.98)*sz + (level-pivot)*height
            if idx == 1 and not upgraded:
                # Keep the top seated and extend the exposed casing into the stock grip.
                below = max(0, seat[1] - z)
                z -= 0.216 * below
                x += 0.036 * below
                y *= 1.27
            point = xm.Vertex((x, y, z))
            point.weights = [(weight, 1.0)]
            mesh.verts.append(point)
        # Share UVs across neighboring triangles. A separate UV triangle on every face
        # can exceed the BO3 material vertex limit even when the mesh fits.
        points = [v.offset for v in mesh.verts[base:]]
        if not points:
            continue
        bounds = [(min(axis), max(axis)) for axis in zip(*points)]
        center = Vector([(low + high) / 2 for low, high in bounds])
        scale = (80 / 512) / max(high - low for low, high in bounds)
        coords = [(Vector(p) - center) * scale for p in points]
        tile_u, tile_v = tiles[obj.active_material]
        for tri in data.loop_triangles:
            if sleeve:
                radial = tri.center - Vector((tri.center.x, 0, OPTIC_Z * INCH))
                if tri.normal.dot(radial) < -1e-6:
                    continue
            a, b, c = (Vector(mesh.verts[base + i].offset) for i in tri.vertices)
            longest = max((a - b).length, (b - c).length, (c - a).length)
            cross = (b - a).cross(c - a)
            if cross.length <= longest * 0.00115:
                continue
            axis = max(range(3), key=lambda i: abs(cross[i]))
            u, v = (axis + 1) % 3, (axis + 2) % 3
            sign = 1 if cross[axis] > 0 else -1
            face = xm.Face(idx, material)
            corners = []
            for index, n in zip(tri.vertices, tri.split_normals):
                a, b, c = normal_matrix @ Vector(n)
                normal = Vector((a / sx, b / sy, c / height)).normalized()
                uv = tile_u + sign * coords[index][u], tile_v + coords[index][v]
                corners.append(xm.FaceVertex(base + index, tuple(normal), (1.0,) * 4, uv))
            face.indices = corners[::-1]
            mesh.faces.append(face)
    print(kind, [(m.name, len(m.verts), len(m.faces)) for m in model.meshes], flush=True)
    assert all(m.faces for m in model.meshes) and sum(len(m.verts) for m in model.meshes) < 65535
    prefix = "fd_relay18_upgraded" if upgraded else "fd_relay18"
    path = OUT / f"{prefix}_{kind}.XMODEL_BIN"
    model.WriteFile_Bin(str(path), version=6)
    saved = xm.Model.FromFile_Bin(str(path))
    for m, role in zip(saved.meshes, roles):
        assert m.faces and all(v.weights == [(names.index(role), 1.0)] for v in m.verts)


for upgraded in (False, True):
    if upgraded:
        removed = (
            "G ",
            "C Sight saddle",
            "C Hinge",
            "C Pin recess",
            "C U notch",
            "C Elevation cheek",
            "C Pivot ledge",
            "A Front tower",
            "A Adjuster",
            "A Lock",
            "A Split circular hood",
            "A Needle",
            "A Front bead",
        )
        for obj in objects:
            if obj.name.startswith("C Accessory rail tooth"):
                rear = min((obj.matrix_world @ v.co).x for v in obj.data.vertices) / INCH
                obj.hide_render = 4.952 + (rear-16)*.78 < optic_x(8.40)
            elif obj.name.startswith(removed):
                obj.hide_render = True
        drum()
        scope()
        bpy.context.view_layer.update()
        objects = visible()
    export("view", 0.145, (4.952, 1.60243), 6.30243, upgraded)
    export("world", 0.055, (4.303, 1.391), 5.49, upgraded)
