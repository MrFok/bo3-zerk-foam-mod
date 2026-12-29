"""Game meshes for the Zerk Relay-24 and Revolter 99. Run with Blender's bpy 4.3."""

from math import cos, sin, pi
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from PIL import Image

OUT = Path(__file__).resolve().parent
BASE = OUT.parents[1]
sys.path[:0] = [str(BASE), str(BASE / ".build")]
from PyCoD import xmodel as xm
from studio.mesh import box, cyl, lathe, panel, tube
from studio.specs import INCH, C, H, K, O, R

BLUE = "mat_cobalt_abs"
WHITE = "mat_elite_white"
SLATE = "mat_slate_abs"
BEAD = "mat_sight_bead"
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
            bolt = [(-0.4, 0.50), (0.64, 0.50), (0.58, 0.26), (0.09, 0.07),
                    (0.32, 0.07), (-0.22, -0.22), (0.42, -0.22), (0.31, -0.50),
                    (-0.64, -0.50), (-0.58, -0.26), (-0.09, -0.07), (-0.32, -0.07),
                    (0.22, 0.22), (-0.45, 0.22)]
            panel("G Inlaid bolt", WHITE, [(y, z + h) for y, h in bolt],
                  17.49, 17.55, 0.012, 0.016, "X")


def scope():
    # The AP9 upper optic track raises the view-model sight line by 0.4 game units.
    z = 1.98 + 0.4 * 5.48 / (6.30243 - 1.60243)

    # Flare the bore along the rays from the ADS eye to the front rim.
    rear, front = 8.98, 10.73

    def bore(x):
        return 0.503 + (x - rear) * (0.708 - 0.503) / (front - rear)

    def ring(name, material, a, b, outer):
        edge = min(0.018, (b - a) / 4)
        profile = [(a, outer - edge), (a + edge, outer), (b - edge, outer),
                   (b, outer - edge), (b, bore(b) + 0.026), (a, bore(a) + 0.026)]
        lathe("C Optic " + name, material, "X", 0, z, profile, 0, 96 if a == rear else 64, True)

    # Stand the liner proud of both end faces so the rings cannot fight for depth.
    a, b = rear - 0.008, front + 0.008
    lathe("C Optic liner", K, "X", 0, z,
          [(a, bore(a) + 0.032), (b, bore(b) + 0.032),
           (b, bore(b)), (a, bore(a))], 0, 96, True)
    ring("eyecup", R, rear, 9.24, 0.618)
    ring("index", O, 9.23, 9.31, 0.602)
    ring("sleeve", BLUE, 9.30, 9.55, 0.626)
    ring("trim", WHITE, 9.54, 9.62, 0.644)
    ring("turret", SLATE, 9.61, 10.18, 0.711)
    ring("collar", C, 10.17, 10.26, 0.733)
    ring("bell", BLUE, 10.25, 10.51, 0.753)
    ring("trim", WHITE, 10.50, 10.57, 0.761)
    ring("rim", O, 10.56, front, 0.776)

    box("C Clamp", SLATE, 10.001, 11.11, -0.47, 0.47, 1.466, 1.663, 0.044)
    box("C Saddle", C, 9.47, 10.21, -0.346, 0.346, 1.555, 1.776, 0.054)
    for x in (10.19, 10.91):
        for side in (-1, 1):
            cyl("C Mount bolt", H, "Y", x, 1.565, 0.46 * side, 0.501 * side, 0.068, 0.009)
    cyl("C Elevation dial", C, "Z", 9.90, 0, z + 0.65, z + 0.84, 0.24, 0.026)
    cyl("C Elevation insert", O, "Z", 9.90, 0, z + 0.83, z + 0.879, 0.18, 0.012)
    cyl("C Windage dial", C, "Y", 9.90, z, 0.65, 0.827, 0.224, 0.023)
    cyl("C Windage insert", BLUE, "Y", 9.90, z, 0.82, 0.87, 0.16, 0.013)
    cyl("C Optic dot outline", K, "X", 0, z, 10.61, 10.619, 0.0265, 0, 32)
    cyl("C Optic dot", BEAD, "X", 0, z, 10.60, 10.607, 0.022, 0, 32)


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

    def transform(v):
        x, y, z = v / INCH
        return (seat[0] + (x - 16) * 0.78, y * 0.86, sight + (z - 1.98) * sz)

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
        o = obj.evaluated_get(graph)
        material = 1 if illuminated and obj.name == "C Optic dot" else 0
        idx = 1 if o.get("bone") == "tag_clip" else 2 if o.name.startswith("C Moving") else 0
        mesh = model.meshes[idx]
        weight = names.index(roles[idx])
        base = len(mesh.verts)
        data = o.data
        matrix = o.matrix_world
        normal_matrix = matrix.to_3x3().inverted().transposed()
        for v in data.vertices:
            x, y, z = transform(matrix @ v.co)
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
                normal = Vector((a / 0.78, b / 0.86, c / sz)).normalized()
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
            if obj.name.startswith(removed):
                obj.hide_render = True
        drum()
        scope()
        bpy.context.view_layer.update()
        objects = visible()
    export("view", 0.145, (4.952, 1.60243), 6.30243, upgraded)
    export("world", 0.055, (4.303, 1.391), 5.49, upgraded)
