"""Export the ZERK Rail Knife with Blender Python 4.3 and PyCoD."""

import sys
from math import radians
from pathlib import Path

import bpy
import numpy as np
from PIL import Image
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / '.build'))
from PyCoD import xmodel as xm

NAME = 'zk_rail'
SIZE = 2048
TILE = SIZE // 4


def atlas(materials):
    maps = {key: Image.new('RGB', (SIZE, SIZE)) for key in 'cgns'}
    rng = np.random.default_rng(313)
    for i, mat in enumerate(materials):
        x, y = i % 4 * TILE, i // 4 * TILE
        rgb = np.array(mat.diffuse_color[:3]) ** (1 / 2.2) * 255
        foam = mat.name in {'EVA', 'Foam bevel', 'Pressed foam'}
        rubber = mat.name in {'Navy rubber', 'Soft overmold', 'Orange rubber'}
        steel = mat.name == 'mat_hardware_steel'
        gloss, spec = (77, 24) if foam or rubber else (181, 125) if steel else (145, 48)
        grain = rng.standard_normal((TILE, TILE))
        grain *= 1.0 if foam else 0.5 if rubber else 0.09
        color = rgb * (1 + .056 * grain[..., None])
        dy, dx = np.gradient(grain)
        normal = np.stack([128 - 14*dx, 128 - 14*dy, 255 - dx*dx - dy*dy], axis=-1)
        for key, pixels in [('c', color), ('n', normal)]:
            maps[key].paste(Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8)), (x, y))
        for key, value in [('g', gloss), ('s', spec)]:
            maps[key].paste((value,)*3, (x, y, x+TILE, y+TILE))
    for key, image in maps.items():
        image.save(HERE / f'{NAME}_{key}.tif', compression='tiff_lzw')


def model(objects, materials, world):
    result = xm.Model()
    bone = xm.Bone('tag_weapon', -1)
    bone.offset = (0, 0, 0)
    bone.matrix = list(map(tuple, Matrix.Identity(3)))
    result.bones = [bone]
    result.materials = [xm.Material(NAME, 'Phong', {'color': NAME + '_c.tif'})]
    mesh = xm.Mesh('rail_knife')
    result.meshes = [mesh]
    # Match the stock view knife's +X tip and the separate world grip transform.
    basis = Matrix.Diagonal((1.29, 1.0, 1.25))
    grip = Vector((-2.42, 0.0, -0.05))
    origin = Vector((0, 0, 0))
    if world:
        basis = Matrix.Rotation(radians(119.4), 3, 'Y') @ basis
        origin = Vector((0.676, 0.0, 3.059))
    for obj in objects:
        obj.modifiers['Game LOD'].ratio = 0.085 if world else 0.225
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    for obj in objects:
        evaluated = obj.evaluated_get(graph)
        data = evaluated.data
        rot = basis @ evaluated.matrix_world.to_3x3()
        normals = rot.inverted().transposed()
        coords = [evaluated.matrix_world @ v.co / 0.0254 for v in data.vertices]
        ids = {}
        for tri in data.loop_triangles:
            mat = materials.index(obj.data.materials[tri.material_index])
            if tri.area < 1e-12:
                continue
            face = xm.Face(0, 0)
            axis = max(range(3), key=lambda d: abs(tri.normal[d]))
            for j, loop in enumerate(reversed(tri.loops)):
                vid = data.loops[loop].vertex_index
                co = coords[vid]
                if vid not in ids:
                    ids[vid] = len(mesh.verts)
                    v = xm.Vertex(tuple(origin + basis @ (co - grip)))
                    v.weights = [(0, 1.0)]
                    mesh.verts.append(v)
                normal = (normals @ data.corner_normals[loop].vector).normalized()
                u, v = 0.5 + co[int(axis == 0)] / 17, 0.5 - co[1 if axis == 2 else 2] / 17
                uv = ((mat % 4 + min(0.985, max(0.015, u))) / 4, (mat // 4 + min(0.985, max(0.015, v))) / 4)
                face.indices[j] = xm.FaceVertex(ids[vid], tuple(normal), (1.0,) * 4, uv)
            mesh.faces.append(face)
    assert 1000 < len(mesh.faces) < 32000 and len(mesh.verts) < 32000
    variant = 'world' if world else 'view'
    path = HERE / f'{NAME}_{variant}.XMODEL_BIN'
    result.WriteFile_Bin(str(path), version=6)
    check = xm.Model.FromFile_Bin(str(path))
    assert len(check.meshes[0].faces) == len(mesh.faces)
    assert all(v.weights == [(0, 1.0)] for v in check.meshes[0].verts)
    tiles = {int(v.uv[0]*4) + 4*int(v.uv[1]*4) for f in check.meshes[0].faces for v in f.indices}
    assert tiles == set(range(len(materials))), tiles
    print(variant, len(mesh.verts), len(mesh.faces))


if __name__ == '__main__':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'studio/knife/ZERK-Knife-C.blend'))
    objects = [o for o in bpy.data.collections['MASTER'].all_objects if o.type == 'MESH']
    materials = sorted({m for o in objects for m in o.data.materials}, key=lambda m: m.name)
    assert len(materials) <= 16
    atlas(materials)
    for o in objects:
        mod = o.modifiers.new('Game LOD', 'DECIMATE')
        mod.use_collapse_triangulate = True
        # Collapse slivers along the long molded channel before the BO3 mesh conversion.
        weld = 0.008 if o.name == 'A Foam' else 0.0025
        o.modifiers.new('Game weld', 'WELD').merge_threshold = weld * 0.0254
        o.modifiers.new('Final weld', 'WELD').merge_threshold = 0.0014 * 0.0254
    for world in (False, True):
        model(objects, materials, world)
