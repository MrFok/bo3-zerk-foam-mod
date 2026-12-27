"""Run with .build/blender/Scripts/python.exe -I -B studio/build.py --gate 3."""

import argparse
import math
import os
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bpy
import bmesh
from studio import cameras, materials
from studio.components import carry_handle, grip_magwell_mag, hardware, muzzle_shroud
from studio.components import receiver_breech, stock_battery
from studio.specs import ASSEMBLIES, INCH, P

OUT = Path(__file__).resolve().parent / "out"


def validate(master):
    deps = bpy.context.evaluated_depsgraph_get()
    vertices = triangles = nonfinite = nonmanifold = inverted = degenerate = 0
    points = []
    panes = []
    for obj in master.all_objects:
        mesh = obj.evaluated_get(deps).data
        vertices += len(mesh.vertices)
        triangles += len(mesh.loop_triangles)
        degenerate += sum(t.area == 0 for t in mesh.loop_triangles)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bad = sum(not e.is_manifold or not e.is_contiguous for e in bm.edges)
        negative = bm.calc_volume(signed=True) <= 0
        inverted += negative
        if bad or negative:
            print("Topology", obj.name, bad, bm.calc_volume(signed=True), flush=True)
        nonmanifold += bad
        bm.free()
        for v in mesh.vertices:
            nonfinite += sum(not math.isfinite(n) for n in v.co)
            points.append(v.co / INCH)
        if obj.active_material.name == P:
            panes.append((obj.name, obj["bone"]))
    darts = [o for o in master.all_objects if o.name.startswith("G Foam")]
    screws = [
        o
        for o in master.all_objects
        if o.name.startswith("H Case ")
        and o.name[7:].isdigit()
        and all(v.co.y < 0 for v in o.data.vertices)
    ]
    print(
        f"Objects {len(master.all_objects)} vertices {vertices} triangles {triangles} "
        f"non-manifold/inconsistent edges {nonmanifold} non-finite {nonfinite} "
        f"zero-area {degenerate} inverted {inverted} right screws {len(screws)} foam darts {len(darts)} panes {panes}",
        flush=True,
    )
    print("Bounds", [(min(p[j] for p in points), max(p[j] for p in points)) for j in range(3)])
    if (
        nonfinite
        or inverted
        or nonmanifold
        or degenerate
        or len(darts) != 18
        or len(screws) != 24
        or len(panes) < 3
    ):
        raise ValueError("Master geometry failure")
    return points


def master_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    master = bpy.data.collections.new("MASTER")
    scene.collection.children.link(master)
    for code, label in ASSEMBLIES.items():
        group = bpy.data.collections.new(code)
        group["description"] = label
        master.children.link(group)
    materials.build()
    for module in (muzzle_shroud, carry_handle, receiver_breech, grip_magwell_mag, stock_battery):
        print(module.__name__, flush=True)
        module.build()
    hardware.build(master)
    return scene, validate(master)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", type=int, choices=[1, 2, 3], required=True)
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    os.chdir(OUT)
    scene, points = master_scene()
    cameras.render(scene, points, OUT, args.gate)


if __name__ == "__main__":
    main()
