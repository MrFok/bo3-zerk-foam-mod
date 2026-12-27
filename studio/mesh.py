"""Solid construction in inches, baked into metric mesh coordinates."""

from math import acos, cos, pi, sin, tan
import bmesh
import bpy
from mathutils import Vector

from .specs import INCH


def solid(name, material, vertices, faces, bevel=0):
    from .modifiers import finish

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v * INCH for v in point) for point in vertices], [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bm.calc_volume(signed=True) < 0:
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.data.collections[name[0]].objects.link(obj)
    obj.data.materials.append(bpy.data.materials[material])
    obj["bone"] = "tag_clip" if name.startswith("G") else "tag_weapon"
    if bevel is not None:
        finish(obj, bevel)
    return obj


def fillet(points, radius, steps=6):
    if not radius:
        return points
    points = list(map(Vector, points))
    result = []
    for i, p in enumerate(points):
        a, b = points[i - 1] - p, points[(i + 1) % len(points)] - p
        half = acos(max(-1, min(1, a.normalized().dot(b.normalized())))) / 2
        d = min(a.length * 0.495, b.length * 0.495, radius / tan(half))
        center = p + (a.normalized() + b.normalized()).normalized() * d / cos(half)
        start, end = p + a.normalized() * d - center, p + b.normalized() * d - center
        for j in range(steps + 1):
            result.append(tuple(center + start.lerp(end, j / steps).normalized() * start.length))
    return result


def axis_point(axis, t, u, v):
    return {"X": (t, u, v), "Y": (u, t, v), "Z": (u, v, t)}[axis]


def sweep(name, mat, rings, bevel=0, loop=False):
    count = len(rings[0])
    assert all(len(r) == count for r in rings)
    vertices = [p for ring in rings for p in ring]
    faces = []
    for i in range(len(rings) if loop else len(rings) - 1):
        a, b = i * count, ((i + 1) % len(rings)) * count
        for j in range(count):
            k = (j + 1) % count
            faces.append((a + j, a + k, b + k, b + j))
    if not loop:
        faces.extend([tuple(reversed(range(count))), tuple(range(len(vertices) - count, len(vertices)))])
    return solid(name, mat, vertices, faces, bevel)


def loft(name, mat, sections, axis="Y", bevel=0.025):
    return sweep(
        name, mat, [[axis_point(axis, t, u, v) for u, v in section] for t, section in sections], bevel
    )


def panel(name, mat, points, a, b, bevel=0.025, radius=0, axis="Y"):
    section = fillet(points, radius)
    return loft(name, mat, [(a, section), (b, section)], axis, bevel)


def rect(x, end, z, top):
    return [(x, z), (end, z), (end, top), (x, top)]


def box(name, mat, x, end, a, b, z, top, bevel=0.025, radius=0):
    return panel(name, mat, rect(x, end, z, top), a, b, bevel, radius)


def lathe(name, mat, axis, u, v, profile, bevel=0.01, sides=48, hollow=False):
    angles = [2 * pi * i / sides for i in range(sides)]
    return sweep(
        name,
        mat,
        [
            [axis_point(axis, t, u + r * cos(angle), v + r * sin(angle)) for angle in angles]
            for t, r in profile
        ],
        bevel,
        hollow,
    )


def cyl(name, mat, axis, u, v, a, b, r, bevel=0.01, sides=48):
    return lathe(name, mat, axis, u, v, [(a, r), (b, r)], bevel, sides)


def tube(name, mat, axis, u, v, a, b, r, inner, bevel=0.01):
    return lathe(name, mat, axis, u, v, [(a, r), (b, r), (b, inner), (a, inner)], bevel, hollow=True)


def spring(name, mat, axis, u, v, a, b, radius, wire, turns):
    rings = []
    slope = (b - a) / (turns * 2 * pi)
    for i in range(turns * 48 + 1):
        t = i * 2 * pi / 48
        center = Vector(axis_point(axis, a + slope * t, u + radius * cos(t), v + radius * sin(t)))
        normal = Vector(axis_point(axis, 0, cos(t), sin(t)))
        tangent = Vector(axis_point(axis, slope, -radius * sin(t), radius * cos(t))).normalized()
        side = tangent.cross(normal)
        rings.append(
            [center + wire * (normal * cos(j * pi / 8) + side * sin(j * pi / 8)) for j in range(16)]
        )
    return sweep(name, mat, rings)
