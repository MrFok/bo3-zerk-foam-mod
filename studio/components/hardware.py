from mathutils import Vector
from mathutils.bvhtree import BVHTree
from ..mesh import cyl, lathe, panel
from ..modifiers import cut
from ..specs import CAPTIVE, H, INCH, K, SCREWS


def surface(obj):
    return BVHTree.FromPolygons(
        [v.co / INCH for v in obj.data.vertices], [p.vertices[:] for p in obj.data.polygons]
    )


def case_screw(name, axis, u, v, rim, bore):
    radius = 0.68 * bore
    cyl(name + " • seat", K, axis, u, v, rim + 1.16 * bore, rim + 1.45 * bore, bore - 0.001, 0.003, 32)
    head = lathe(
        name,
        H,
        axis,
        u,
        v,
        [
            (rim + 0.72 * bore, radius * 0.56),
            (rim + 0.78 * bore, radius * 0.85),
            (rim + 0.88 * bore, radius),
            (rim + 1.20 * bore, radius),
        ],
        0.003,
        32,
    )
    cross = []
    for i in range(4):
        for a, b in ((0.15, 0.15), (0.15, 0.72), (-0.15, 0.72)):
            for _ in range(i):
                a, b = -b, a
            cross.append((u + radius * a, v + radius * b))
    cut(head, panel("H cutter", H, cross, rim + 0.56 * bore, rim + 1.05 * bore, None, axis=axis))


def install(surfaces, name, axis, u, v, origin):
    direction = Vector((1, 0, 0) if axis == "X" else (0, 1, 0))
    hits = [
        (hit.dot(direction), obj)
        for obj, bvh in surfaces.items()
        if (hit := bvh.ray_cast(origin, direction)[0]) is not None and (axis == "X" or hit.y < 0)
    ]
    if not hits:
        raise ValueError(f"{name} misses the shell at {(u, v)}")
    face, owner = min(hits, key=lambda h: h[0])
    rim = face + 0.002
    if owner.name == "D Receiver" and v > 0.8:
        # At the hatch the shoulder is only 0.13 inches thick along the screw axis.
        bore = 0.078
    elif owner.name.startswith("C Frame boss"):
        bore = 0.093
    elif owner.name.startswith(("A ", "E ", "F ")) or v > 0.42:
        bore = 0.102
    else:
        bore = 0.124

    def cutter():
        return cyl("H cutter", K, axis, u, v, rim - bore, rim + 1.42 * bore, bore, None, 32)

    tool = cutter()
    volume = surface(tool)
    layers = [obj for obj, bvh in surfaces.items() if obj != owner and volume.overlap(bvh)]
    cut(owner, tool)
    for obj in layers:
        cut(obj, cutter())
    case_screw(name, axis, u, v, rim, bore)


def build(master):
    surfaces = {obj: surface(obj) for obj in master.all_objects}
    for i, (x, z) in enumerate(SCREWS, 1):
        install(surfaces, f"H Case {i:02}", "Y", x, z, Vector((x, -3, z)))
    x, y, z = CAPTIVE
    install(surfaces, "H Captive", "X", y, z, Vector((x - 1, y, z)))
