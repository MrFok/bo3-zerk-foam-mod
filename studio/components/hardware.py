from mathutils import Vector
from mathutils.bvhtree import BVHTree
from ..mesh import cyl, lathe, panel
from ..modifiers import cut, phillips
from ..specs import CAPTIVE, H, INCH, K, SCREWS, T


def surface(obj):
    return BVHTree.FromPolygons(
        [v.co / INCH for v in obj.data.vertices], [p.vertices[:] for p in obj.data.polygons]
    )


def case_screw(name, x, z, rim, bore, radius):
    cyl(name + " • seat", K, "Y", x, z, rim + 0.144, rim + 0.195, bore - 0.001, 0.003, 32)
    head = lathe(
        name,
        H,
        "Y",
        x,
        z,
        [
            (rim + 0.09, radius * 0.56),
            (rim + 0.096, radius * 0.85),
            (rim + 0.109, radius),
            (rim + 0.15, radius),
        ],
        0.003,
        32,
    )
    cross = []
    for i in range(4):
        for u, v in ((0.15, 0.15), (0.15, 0.72), (-0.15, 0.72)):
            for _ in range(i):
                u, v = -v, u
            cross.append((x + radius * u, z + radius * v))
    cut(head, panel("H cutter", H, cross, rim + 0.07, rim + 0.13, None))


def build(master):
    surfaces = {obj: surface(obj) for obj in master.all_objects}
    front = {obj: min(v.co.y for v in obj.data.vertices) / INCH for obj in surfaces}
    for i, (x, z) in enumerate(SCREWS, 1):
        origin = Vector((x, -3, z))
        hits = [
            (hit.y, obj)
            for obj, bvh in surfaces.items()
            if (hit := bvh.ray_cast(origin, (0, 1, 0))[0]) is not None and hit.y < 0
        ]
        y, owner = min(hits, key=lambda h: h[0])
        rim = y + 0.002
        narrow = owner.name.startswith(("C ", "E Grip", "E Palm", "E Traction", "E Guard", "F Brace"))
        bore, radius = (0.105, 0.072) if narrow else (0.124, 0.085)
        if owner.name == "C Bridge":
            # Leave material above the bore on the narrow flat between the lip and roof.
            roof = max(v.co.z for v in owner.data.vertices) / INCH
            z = min(z, roof - bore - 0.013)

        def cutter():
            return cyl("H cutter", K, "Y", x, z, rim - 0.08, rim + 0.19, bore, None, 32)

        tool = cutter()
        volume = surface(tool)
        # Leave backing layers behind the seat intact.
        layers = [
            obj
            for obj, bvh in surfaces.items()
            if obj != owner and front[obj] < rim + 0.144 and volume.overlap(bvh)
        ]
        cut(owner, tool)
        for obj in layers:
            cut(obj, cutter())
        case_screw(f"H Case {i:02}", x, z, rim, bore, radius)
    x, y, z = CAPTIVE
    for obj in surfaces:
        if obj.name.startswith(("F Butt rib", "F Butt pad", "F Rear chassis")):
            cut(obj, cyl("H cutter", T, "X", y, z, -0.10, 0.25, 0.124, None, 32))
    phillips("H Captive", "X", y, z, x, T)
