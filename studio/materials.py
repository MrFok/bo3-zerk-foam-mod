import bpy

from .specs import F, P, PALETTE


def linear(hexcode):
    values = (v / 255 for v in bytes.fromhex(hexcode))
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values)


def cavity(mat):
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    shader = nodes["Principled BSDF"].inputs
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-920, 590)
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.012
    shade = nodes.new("ShaderNodeMapRange")
    shade.location = (-660, 590)
    shade.clamp = True
    shade.inputs["To Min"].default_value = 0.68
    shade.inputs["To Max"].default_value = 1.0
    link(ao.outputs["AO"], shade.inputs["Value"])
    tint = nodes.new("ShaderNodeMix")
    tint.location = (-350, 590)
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1.0
    tint.inputs[6].default_value = shader["Base Color"].default_value
    link(shade.outputs["Result"], tint.inputs[7])
    link(tint.outputs[2], shader["Base Color"])
    rough = nodes.new("ShaderNodeMapRange")
    rough.location = (-660, 230)
    rough.clamp = True
    base = shader["Roughness"].default_value
    rough.inputs["To Min"].default_value = min(1, base + 0.08)
    rough.inputs["To Max"].default_value = base
    link(ao.outputs["AO"], rough.inputs["Value"])
    link(rough.outputs["Result"], shader["Roughness"])


def build():
    for name, (color, metal, rough, f0, grain, strength) in PALETTE.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.diffuse_color = (*linear(color), 1)
        mat["F0"] = f0
        nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
        shader = nodes["Principled BSDF"].inputs
        shader["Base Color"].default_value = mat.diffuse_color
        shader["Metallic"].default_value = metal
        shader["Roughness"].default_value = rough
        if not metal:
            shader["IOR"].default_value = (1 + f0**0.5) / (1 - f0**0.5)
        if name == P:
            shader["IOR"].default_value = 1.58
            shader["Transmission Weight"].default_value = 0.90
            shader["Coat Weight"].default_value = 0.35
            shader["Alpha"].default_value = 1.0
            # Let the studio softboxes illuminate the mechanism through the pane.
            rays = nodes.new("ShaderNodeLightPath")
            mix = nodes.new("ShaderNodeMixShader")
            clear = nodes.new("ShaderNodeBsdfTransparent")
            rays.location = (300, 500)
            clear.location = (300, -100)
            mix.location = (570, 120)
            nodes["Material Output"].location = (810, 120)
            link(rays.outputs["Is Shadow Ray"], mix.inputs[0])
            link(nodes["Principled BSDF"].outputs[0], mix.inputs[1])
            link(clear.outputs[0], mix.inputs[2])
            link(mix.outputs[0], nodes["Material Output"].inputs[0])
        else:
            cavity(mat)
        if grain:
            tex = nodes.new("ShaderNodeTexVoronoi" if name == F else "ShaderNodeTexNoise")
            tex.location = (-650, -140)
            tex.inputs["Scale"].default_value = 1000 / grain
            coord = nodes.new("ShaderNodeTexCoord")
            coord.location = (-900, -140)
            link(coord.outputs["Object"], tex.inputs["Vector"])
            bump = nodes.new("ShaderNodeBump")
            bump.location = (-340, -140)
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = grain * 0.00025
            link(tex.outputs[0], bump.inputs["Height"])
            link(bump.outputs[0], shader["Normal"])
