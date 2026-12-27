"""Build a packed Blender scene from the actual first-person XModel."""
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
RIFLE = ROOT / 'rifle'
sys.path.insert(0, str(ROOT / '.build'))
from PyCoD import xmodel

INCH = .0254
model = xmodel.Model.FromFile_Bin(str(RIFLE/'fd_relay18_view.XMODEL_BIN'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.render.engine = 'CYCLES'
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 7
scene.render.resolution_x = 2400
scene.render.resolution_y = 1350
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.world = bpy.data.worlds.new('Soft fill')
scene.world.color = (.17, .21, .30)


def link(name, data):
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    return obj


def plastic():
    mat = bpy.data.materials.new('Zerk / Molded polymer')
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    connect = mat.node_tree.links.new
    shader = nodes.get('Principled BSDF')
    shader.inputs['Coat Weight'].default_value = .09
    shader.inputs['Coat Roughness'].default_value = .28
    for suffix, y in [('c', 460), ('g', 130), ('n', -215), ('s', 820)]:
        tex = nodes.new('ShaderNodeTexImage')
        tex.location = (-850, y)
        tex.image = bpy.data.images.load(str(RIFLE/f'fd_relay18_{suffix}.tga'))
        if suffix == 'g':
            tex.image.colorspace_settings.name = 'Non-Color'
            remap = nodes.new('ShaderNodeMapRange')
            remap.location = (-450, y)
            remap.inputs['To Min'].default_value = .72
            remap.inputs['To Max'].default_value = .14
            connect(tex.outputs[0], remap.inputs[0])
            connect(remap.outputs[0], shader.inputs['Roughness'])
        elif suffix == 'n':
            tex.image.colorspace_settings.name = 'Non-Color'
            normal = nodes.new('ShaderNodeNormalMap')
            normal.location = (-450, y)
            connect(tex.outputs[0], normal.inputs['Color'])
        elif suffix == 's':
            remap = nodes.new('ShaderNodeMapRange')
            remap.location = (-450, y)
            remap.inputs['From Max'].default_value = .09
            connect(tex.outputs[0], remap.inputs[0])
            connect(remap.outputs[0], shader.inputs['Specular IOR Level'])
        else:
            connect(tex.outputs[0], shader.inputs['Base Color'])
        tex.image.pack()
        tex.image.filepath = '//rifle/' + tex.image.name
    coords = nodes.new('ShaderNodeTexCoord')
    coords.location = (-1100, -570)
    noise = nodes.new('ShaderNodeTexNoise')
    noise.location = (-850, -570)
    noise.inputs['Scale'].default_value = 3300
    noise.inputs['Detail'].default_value = 2
    bump = nodes.new('ShaderNodeBump')
    bump.location = (-450, -570)
    bump.inputs['Strength'].default_value = .22
    bump.inputs['Distance'].default_value = .00006
    connect(coords.outputs['Object'], noise.inputs[0])
    connect(noise.outputs['Fac'], bump.inputs['Height'])
    connect(normal.outputs[0], bump.inputs['Normal'])
    connect(bump.outputs[0], shader.inputs['Normal'])
    return mat


def rig():
    obj = link('Relay-18 / Action', bpy.data.armatures.new('View rig'))
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bones = []
    for src in model.bones:
        bone = obj.data.edit_bones.new(src.name)
        if src.parent >= 0:
            bone.parent = bones[src.parent]
        matrix = Matrix(src.matrix).transposed().to_4x4()
        matrix.translation = Vector(src.offset) * INCH
        bone.tail = (0, .02, 0)
        bone.matrix = matrix
        bones.append(bone)
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.data.display_type = 'STICK'
    return obj


armature = rig()
finish = plastic()
for part in model.meshes:
    data = bpy.data.meshes.new(part.name)
    corners = [c for f in part.faces for c in reversed(f.indices)]
    data.from_pydata([Vector(v.offset)*INCH for v in part.verts], [],
                     [[v.vertex for v in reversed(f.indices)] for f in part.faces])
    uv = data.uv_layers.new()
    uv.data.foreach_set('uv', [x for c in corners for x in (c.uv[0], 1-c.uv[1])])
    data.polygons.foreach_set('use_smooth', [True]*len(data.polygons))
    data.normals_split_custom_set([c.normal for c in corners])
    data.update()
    obj = link(part.name.title(), data)
    obj.parent = armature
    obj.data.materials.append(finish)
    obj.modifiers.new('Action', 'ARMATURE').object = armature
    for i, bone in enumerate(model.bones):
        indices = [k for k, v in enumerate(part.verts) if v.weights[0][0] == i]
        if indices:
            obj.vertex_groups.new(name=bone.name).add(indices, 1, 'REPLACE')


def aim(obj, position, target):
    obj.location = position
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()


center = (.139, 0, .045)
for name, pos, size, width, power, tint in [
    ('Silk', (-.20,-.55,.94), .95, .42, 14, (1,.94,.88)),
    ('Strip', (.3,.44,.55), .84, .12, 19, (.76,.89,1)),
    ('Muzzle', (.94,-.33,.21), .38, .56, 4, (1,.93,.81)),
    ('Rim', (-.57,.24,.22), .46, .13, 9, (.7,.84,1)),
]:
    lamp = link(name, bpy.data.lights.new(name, 'AREA'))
    lamp.data.shape = 'RECTANGLE'
    lamp.data.size, lamp.data.size_y, lamp.data.energy, lamp.data.color = size, width, power, tint
    aim(lamp, pos, center)

bpy.ops.mesh.primitive_plane_add(size=150, location=(0,0,-.115))
floor = bpy.context.object
floor.name = 'Studio sweep'
floor_mat = bpy.data.materials.new('Slate')
floor_mat.diffuse_color = (.055,.083,.117,1)
floor_mat.roughness = .72
floor.data.materials.append(floor_mat)


def camera(name, position, target, lens):
    cam = link(name, bpy.data.cameras.new(name))
    cam.data.lens = lens
    cam.data.clip_start = .001
    aim(cam, position, target)
    return cam


hero = camera('Product', (.92,-1.64,.56), center, 73)
detail = camera('Receiver', (-.23,-.59,.237), (.064,0,.081), 69)
scene.camera = hero
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active = armature
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.color_type = 'TEXTURE'
            space.overlay.show_overlays = False
            space.region_3d.view_perspective = 'CAMERA'
            space.region_3d.view_distance = 1.1
            space.region_3d.view_location = center
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Zerk-Relay-18.blend'), compress=True)
cycles = bpy.context.preferences.addons['cycles'].preferences
for backend in ['OPTIX', 'CUDA']:
    try:
        cycles.compute_device_type = backend
        cycles.refresh_devices()
    except TypeError:
        continue
    if any(d.type == backend for d in cycles.devices):
        for device in cycles.devices:
            device.use = device.type == backend
        scene.cycles.device = 'GPU'
        break
if '--draft' in sys.argv:
    scene.render.resolution_percentage = 50
    scene.cycles.samples = 6
for cam in (hero, detail):
    scene.camera = cam
    scene.render.filepath = str(ROOT/f'Zerk-{cam.name}.png')
    bpy.ops.render.render(write_still=True)
