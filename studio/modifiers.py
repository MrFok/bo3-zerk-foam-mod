from math import radians

import bpy
from .mesh import box, cyl, lathe, panel, tube
from .specs import C, H, INCH, K


def finish(obj, width):
    obj.data.shade_smooth()
    obj.data.set_sharp_from_angle(angle=radians(40))
    if width:
        bevel = obj.modifiers.new("Mold edge", "BEVEL")
        bevel.width = width * INCH
        bevel.segments = 4 if width >= 0.06 else 3
        bevel.angle_limit = radians(34)
        bevel.harden_normals = True
        bevel.use_clamp_overlap = True
    normal = obj.modifiers.new("Face weighting", "WEIGHTED_NORMAL")
    normal.keep_sharp = True


def triangulate(obj):
    obj.modifiers.new("Export diagonals", "TRIANGULATE").keep_custom_normals = True


def cut(obj, cutter):
    mod = obj.modifiers.new("Pocket", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    obj.modifiers.move(len(obj.modifiers) - 1, 0)
    for m in list(obj.modifiers)[1:]:
        m.show_viewport = False
    graph = bpy.context.evaluated_depsgraph_get()
    result = bpy.data.meshes.new_from_object(obj.evaluated_get(graph))
    obj.modifiers.remove(mod)
    for m in obj.modifiers:
        m.show_viewport = True
    old, tool = obj.data, cutter.data
    obj.data = result
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(tool)
    bpy.data.meshes.remove(old)
    result.name = obj.name
    result.shade_smooth()
    result.set_sharp_from_angle(angle=radians(40))
    return obj


def seam(obj, x, end, z, slope=0, outward=1):
    from .mesh import loft

    sections = [
        (
            t,
            [
                (y, z + slope * (t - x) + h * outward)
                for y, h in [(-0.025, 0.02), (0, -0.02), (0.025, 0.02)]
            ],
        )
        for t in (x, end)
    ]
    cut(obj, loft("H cutter", K, sections, "X", None))


def phillips(name, axis, u, v, face, mat):
    tube(name + " • recessed rim", mat, axis, u, v, face, face + 0.18, 0.151, 0.12, 0.009)
    cyl(name + " • seat", K, axis, u, v, face + 0.139, face + 0.185, 0.123, 0.003)
    head = lathe(
        name,
        H,
        axis,
        u,
        v,
        [(face + 0.061, 0.047), (face + 0.068, 0.072), (face + 0.081, 0.085), (face + 0.15, 0.085)],
        0.003,
        32,
    )
    cross = []
    for i in range(4):
        for x, y in ((0.013, 0.013), (0.013, 0.061), (-0.013, 0.061)):
            for _ in range(i):
                x, y = -y, x
            cross.append((u + x, v + y))
    cut(head, panel("H cutter", H, cross, face - 0.02, face + 0.101, None, axis=axis))
    return head


def rail(name, mat, x, end, base, crest, count, detent=C, pitch=None, width=None):
    direction = 1 if crest > base else -1
    shoulder = crest - direction * 0.16
    spine = box(name + " neck", mat, x, end, -0.28, 0.28, base, shoulder, 0.018)
    step = pitch or (end - x) / count
    w = width or step * 0.73
    for i in range(count):
        if count % 2 and i == count // 2:
            continue
        mid = (x + end) / 2 + (i - (count - 1) / 2) * step
        profile = [
            (-0.275, shoulder - 0.02 * direction),
            (0.275, shoulder - 0.02 * direction),
            (0.37, crest - 0.085 * direction),
            (0.37, crest),
            (-0.37, crest),
            (-0.37, crest - 0.085 * direction),
        ]
        panel(name + " tooth", mat, profile, mid - w / 2, mid + w / 2, 0.018, axis="X")
    mid = (x + end) / 2
    box(
        name + " lock",
        detent,
        mid - 0.09,
        mid + 0.09,
        -0.19,
        0.19,
        shoulder - 0.02 * direction,
        crest,
        0.02,
    )
    return spine
