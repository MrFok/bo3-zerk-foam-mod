"""Export the compact ZERK study with Blender Python 4.3 and PyCoD."""

import sys
from pathlib import Path

import bpy
from PIL import Image
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / '.build'))
from PyCoD import xmodel as xm

PRINT = 'Zerk / Cobalt pad print'
NAME = 'zk_ripper'
SIZE = 2048
TILE = SIZE // 4


def atlas(materials):
    maps = {key: Image.new('RGB', (SIZE, SIZE)) for key in 'cgns'}
    ink = Image.open(ROOT / 'studio/family/zerk-wordmark.png').convert('RGBA')
    ink = ink.resize((176, round(176 * ink.height / ink.width)), Image.Resampling.LANCZOS)
    for i, mat in enumerate(materials):
        x, y = i % 4 * TILE, i // 4 * TILE
        rgb = tuple(round(255 * c ** (1 / 2.2)) for c in mat.diffuse_color[:3])
        rubber = mat.name in ('Cross-linked foam', 'Molded TPE', 'Orange rubber', 'mat_grip_rubber')
        colors = dict(c=rgb, g=(82 if rubber else 142,) * 3, n=(128, 128, 255), s=(25 if rubber else 51,) * 3)
        for key, color in colors.items():
            maps[key].paste(color, (x, y, x + TILE, y + TILE))
        if mat.name == PRINT:
            maps['c'].paste(ink, (x + 168, y + 64 - ink.height // 2), ink)
    for key, image in maps.items():
        image.save(HERE / f'{NAME}_{key}.tif', compression='tiff_lzw')


def model(objects, materials, world):
    result = xm.Model()
    bone = xm.Bone('tag_weapon', -1)
    bone.offset = (0, 0, 0)
    bone.matrix = list(map(tuple, Matrix.Identity(3)))
    result.bones = [bone]
    result.materials = [xm.Material(NAME, 'Phong', {'color': NAME + '_c.tif'})]
    mesh = xm.Mesh('hatchet')
    result.meshes = [mesh]
    # The builder transforms the view mesh into the Wrench grip before linking.
    basis = Matrix.Diagonal((-1.0, -1.0, 1.0) if world else (-1.0, 1.0, -1.0))
    grip = Vector((0.26, 0.0, -6.45))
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
            mat = materials.index(obj.active_material)
            if tri.area < 1e-12:
                continue
            face = xm.Face(0, 0)
            axis = max(range(3), key=lambda d: abs(tri.normal[d]))
            sign = 1 if tri.normal.y < 0 else -1
            for j, loop in enumerate(reversed(tri.loops)):
                vid = data.loops[loop].vertex_index
                co = coords[vid]
                if vid not in ids:
                    ids[vid] = len(mesh.verts)
                    v = xm.Vertex(tuple(basis @ (co - grip)))
                    v.weights = [(0, 1.0)]
                    mesh.verts.append(v)
                normal = (normals @ data.corner_normals[loop].vector).normalized()
                if obj.active_material.name == PRINT and axis == 1:
                    u = 0.5 + sign * (co.x + 1.34233) * 176 / (2.33 * TILE)
                    v = 0.125 - (co.z - 4.18356) * 176 / (2.33 * TILE)
                else:
                    if obj.active_material.name == PRINT:
                        mat = next(i for i, m in enumerate(materials) if m.name == 'mat_elite_white')
                    u, v = 0.5 + co[int(axis == 0)] / 28, 0.5 - co[1 if axis == 2 else 2] / 28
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
    print(variant, len(mesh.verts), len(mesh.faces))


if __name__ == '__main__':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'studio/out/axe/Zerk-Hatchet.blend'))
    objects = [o for o in bpy.data.collections['MASTER'].all_objects if o.type == 'MESH']
    materials = sorted({o.active_material for o in objects}, key=lambda m: m.name)
    assert len(materials) <= 16
    atlas(materials)
    for o in objects:
        mod = o.modifiers.new('Game LOD', 'DECIMATE')
        mod.use_collapse_triangulate = True
        # BO3 rejects edges shorter than 0.001 game inches.
        o.modifiers.new('Game weld', 'WELD').merge_threshold = 0.0025 * 0.0254
        o.modifiers.new('Final weld', 'WELD').merge_threshold = 0.0014 * 0.0254
    for world in (False, True):
        model(objects, materials, world)
