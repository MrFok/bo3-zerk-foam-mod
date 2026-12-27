"""Stampede studio lighting, cameras and registered reference comparison."""

from math import cos, radians, sin, tan
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector
import numpy as np
from PIL import Image, ImageDraw

from .materials import cavity
from .specs import ANCHORS, CALIBRATION, HEEL, INCH, LENGTH, P, PALETTE, REFERENCE, TOP

WIDTH, HEIGHT = 1920, 1040
SPAN = 32
MID = (TOP - 12.85) / 2
BACKGROUND = (26, 26, 26)
PULL = Vector((0, 0, -5.5))


def aim(obj, focus, direction, distance):
    obj.location = (Vector(focus) + direction * distance) * INCH
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()


def setup(scene, points, gate):
    studio = bpy.data.collections.new("STUDIO")
    scene.collection.children.link(studio)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64 if gate >= 2 else 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 9
    scene.cycles.transmission_bounces = 6
    scene.cycles.adaptive_threshold = 0.018
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    world = bpy.data.worlds.new("Neutral studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.42, 0.42, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    for name, location, watts, size in [
        ("Key", (21, -24, 21), 23, 23),
        ("Fill", (2, 19, 25), 20, 20),
        ("Strip", (-10, 14, 22), 6.6, 19),
        ("Rear bounce", (-12, -5, -8), 3.9, 13),
    ]:
        data = bpy.data.lights.new(name, "AREA")
        data.energy = watts * 0.36
        data.size = INCH * size
        data.shape = "RECTANGLE"
        data.size_y = INCH * size * 0.58
        light = bpy.data.objects.new(name, data)
        studio.objects.link(light)
        target = (14, 0, -3)
        aim(light, target, Vector(location) - Vector(target), 1)
    views = {}
    directions = dict(
        ortho_left=(0, 1, 0),
        ortho_right=(0, -1, 0),
        hero_fl=(0.79, 1, 0.34),
        hero_rr=(-0.77, -1, 0.31),
        closeup_breech=(0.10, -1, 0.14),
    )
    if gate >= 2:
        rear, front = (Vector(ANCHORS[key][0]) for key in ("rear_aim", "front_aim"))
        yaw, pitch = radians(-3), radians(-1)
        directions.update(
            fp_hip=(-cos(yaw), -sin(yaw), -tan(pitch)),
            fp_ads=rear - front,
            mag_pulled=(0.58, -1, -0.19),
            clip_clear=(0.34, -1, 0.26),
            clip_counter=(-0.34, 1, 0.26),
        )
    if gate >= 3:
        directions.update(
            top_down=(0, 0, 1),
            rear_34=(-1, 0.54, 0.62),
            rear_straight=(-1, 0, 0),
        )
    for name, direction in directions.items():
        cam = bpy.data.cameras.new(name)
        cam.clip_start = 0.002
        obj = bpy.data.objects.new(name, cam)
        studio.objects.link(obj)
        direction = Vector(direction).normalized()
        if name.startswith("ortho"):
            cam.type = "ORTHO"
            cam.ortho_scale = SPAN * INCH
            aim(obj, (LENGTH / 2, 0, MID), direction, 45)
        elif name in ("fp_ads", "fp_hip"):
            cam.sensor_fit = "HORIZONTAL"
            cam.sensor_width = 36
            cam.lens = 26.85 if name == "fp_ads" else 21.96
            eye = (2.77, rear.y, rear.z) if name == "fp_ads" else (2.5, 4.2, 3.9)
            aim(obj, eye, direction, 0)
        elif name == "top_down":
            cam.type = "ORTHO"
            cam.ortho_scale = SPAN * INCH
            obj.location = Vector((LENGTH / 2, 0, 45)) * INCH
        elif name == "rear_straight":
            cam.lens = 34
            # Keep the optical axis through the peep and frame the magazine below it.
            cam.shift_y = -0.31
            aim(obj, (-7, 0, rear.z), direction, 0)
        elif name.startswith("clip_"):
            cam.lens = 68
            aim(obj, (16.02, 0, -7.1), direction, 25.6)
        elif name.startswith("hero") or name in ("mag_pulled", "rear_34"):
            cam.lens = 54 if name == "rear_34" else 58
            orient = (-direction).to_track_quat("-Z", "Y")
            vertices = points
            if name == "mag_pulled":
                vertices = points + [
                    Vector(corner) / INCH + PULL for obj in clip_objects() for corner in obj.bound_box
                ]
            inverse = orient.inverted()
            local = np.array([tuple(inverse @ p) for p in vertices])
            center = (local.min(0) + local.max(0)) / 2
            for _ in range(4):
                offsets = local - center
                extent = np.maximum(abs(offsets[:, 0]), abs(offsets[:, 1]) * 1.6)
                distance = np.max(offsets[:, 2] + extent * cam.lens / 18 / 0.91)
                projected = offsets[:, :2] * distance / (distance - offsets[:, 2, None])
                center[:2] += 0.5 * (projected.min(0) + projected.max(0))
            aim(obj, orient @ Vector(center), direction, distance)
        else:
            cam.lens = 75
            aim(obj, (13.45, -1.15, -0.17), direction, 20.9)
        views[name] = obj
    return views


def devices():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            for device in prefs.devices:
                device.use = device.type == backend
            if any(d.use for d in prefs.devices):
                yield backend
        except (TypeError, RuntimeError) as exc:
            print(backend, exc)
    yield "CPU"


def overlay(side, alpha, out):
    butt, muzzle, bore = CALIBRATION[side]
    scale = abs(muzzle - butt) / LENGTH
    x0, x1 = sorted((butt, muzzle))
    y0, y1 = round(bore - TOP * scale) - 6, round(bore - HEEL * scale) + 8
    ref = Image.open(REFERENCE).convert("RGB").crop((0, y0, 600, y1))
    # Inverse image transform from reference pixel centers to the original elevation.
    k = WIDTH / SPAN / scale
    alpha = alpha.transform(
        ref.size,
        Image.Transform.AFFINE,
        (k, 0, WIDTH / 2 - k * (x0 + x1) / 2, 0, k, HEIGHT / 2 + k * (y0 - bore) + WIDTH / SPAN * MID),
        Image.Resampling.BILINEAR,
    )
    model = np.asarray(alpha) > 127
    rgb = np.asarray(ref, dtype=float)
    yy, xx = np.indices(model.shape)
    x = (xx + 0.5 - butt) * LENGTH / (muzzle - butt)
    z = (bore - yy - y0 - 0.5) / scale
    # Suppress the reference's near-neutral charcoal radial gradient.
    target = (np.ptp(rgb, axis=2) > 10) | (rgb.max(2) > 43) | (rgb.max(2) < 19)
    excluded = ((x > 14.06) & (x < 18.30) & (z < -3.49)) | ((x > 18.30) & (x < 22.28) & (z < -2.74))
    region = (x > -0.25) & (x < LENGTH + 0.25) & (z > HEEL - 0.20) & (z < TOP + 0.2) & ~excluded
    model &= region
    mask = Image.fromarray((target & region).astype("uint8")).copy()
    ImageDraw.floodfill(mask, (300, round(bore - y0)), 2)
    target = np.asarray(mask) == 2
    iou = (model & target).sum() / (model | target).sum()

    def bounds(mask):
        rows, cols = np.nonzero(mask)
        return int(np.ptp(cols) + 1), int(np.ptp(rows) + 1)

    mw, mh = bounds(model)
    rw, rh = bounds(target)
    metrics = (
        f"{side} model {mw}x{mh} ref {rw}x{rh} width {mw/rw:.4f} "
        f"height {mh/rh:.4f} area {mw*mh/(rw*rh):.4f} IoU {iou:.4f}"
    )
    print(metrics, flush=True)
    rgb[model] = 0.5 * rgb[model] + 0.5 * np.array([33, 196, 255])
    rgb[excluded] = 0.27 * rgb[excluded] + 0.73 * np.array(BACKGROUND)
    rgb[excluded & ((xx + yy) % 7 == 0)] += 26
    result = Image.fromarray(rgb.astype("uint8")).resize((1200, 2 * ref.height))
    canvas = Image.new("RGB", (result.width, result.height + 40), BACKGROUND)
    canvas.paste(result)
    ImageDraw.Draw(canvas).text(
        (30, result.height + 10),
        metrics + "    /    Cyan 50%     Hatch excluded",
        fill="white",
        font_size=17,
    )
    canvas.save(out / f"stampede_overlay_{side}.png")


def clip_objects():
    return [obj for obj in bpy.data.collections["MASTER"].all_objects if obj["bone"] == "tag_clip"]


def save_master(scene, hero, root):
    scene.camera = hero
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
    scene.render.film_transparent = False
    nodes, link = scene.world.node_tree.nodes, scene.world.node_tree.links.new
    backdrop = nodes.new("ShaderNodeBackground")
    backdrop.label = "Charcoal #1A1A1A"
    backdrop.inputs[0].default_value = (0.04066, 0.04066, 0.04066, 1)
    mix = nodes.new("ShaderNodeMixShader")
    link(nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], mix.inputs[0])
    link(nodes["Background"].outputs[0], mix.inputs[1])
    link(backdrop.outputs[0], mix.inputs[2])
    link(mix.outputs[0], nodes["World Output"].inputs[0])
    scene.render.filepath = "//renders/stampede_hero_fl.png"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "Stampede-ECS.blend"), compress=True)
    scene.render.film_transparent = True


def contact_sheet(scene, shoot, out):
    sheet = Image.new("RGB", (1920, 1080), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    labels = (
        "Matte clay + cavity AO",
        "Base color",
        "Grazing light",
        "18-dart clip   /   Clear and counter sides",
    )
    for i, label in enumerate(labels):
        x, y = 960 * (i % 2), 540 * (i // 2)
        draw.text((x + 28, y + 18), f"0{i + 1}", fill="#F5BD1E", font_size=22)
        draw.text((x + 80, y + 18), label, fill="#EBEBEB", font_size=22)
    draw.line((960, 0, 960, 1080), fill="#505050")
    draw.line((0, 540, 1920, 540), fill="#505050")

    with TemporaryDirectory(dir=out) as temp:

        def panel(camera, x, y, width=768):
            frame = shoot(camera, (width, 480), Path(temp) / "panel.png")
            sheet.paste(frame, (x, y))

        layer = bpy.context.view_layer
        clay = bpy.data.materials.new("Clay")
        clay.use_nodes = True
        shader = clay.node_tree.nodes["Principled BSDF"].inputs
        shader["Base Color"].default_value = (0.45, 0.45, 0.45, 1)
        shader["Roughness"].default_value = 0.85
        cavity(clay)
        layer.material_override = clay
        panel("hero_fl", 96, 54)
        layer.material_override = None

        body = [obj for obj in bpy.data.collections["MASTER"].all_objects if obj["bone"] != "tag_clip"]
        for obj in body:
            obj.hide_render = True
        for i, name in enumerate(("clip_clear", "clip_counter")):
            panel(name, 961 + 479 * i, 594, 478)
        for obj in body:
            obj.hide_render = False

        for name, watts in (("Key", 0.8), ("Fill", 0.6), ("Strip", 12), ("Rear bounce", 0)):
            bpy.data.lights[name].energy = watts
        scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.07
        panel("hero_rr", 96, 594)

        for name in PALETTE:
            if name == P:
                continue
            mat = bpy.data.materials[name]
            nodes = mat.node_tree.nodes
            flat = nodes.new("ShaderNodeEmission")
            flat.inputs["Color"].default_value = mat.diffuse_color
            mat.node_tree.links.new(flat.outputs[0], nodes["Material Output"].inputs["Surface"])
        scene.view_settings.view_transform = "Standard"
        panel("hero_fl", 1056, 54)
    sheet.save(out / "stampede_contact_sheet.png")


def render(scene, points, root: Path, gate):
    out = root / "renders"
    out.mkdir(exist_ok=True)
    views = setup(scene, points, gate)
    backends = devices()
    backend = next(backends)
    scene.cycles.device = "CPU" if backend == "CPU" else "GPU"
    save_master(scene, views["hero_fl"], root)

    def shoot(name, size, path):
        nonlocal backend
        scene.camera = views[name]
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = str(path)
        while True:
            scene.cycles.device = "CPU" if backend == "CPU" else "GPU"
            print("Rendering", name, backend, flush=True)
            try:
                if "FINISHED" in bpy.ops.render.render(write_still=True):
                    break
            except RuntimeError as exc:
                print(exc)
            backend = next(backends)
        with Image.open(path) as png:
            rgba = png.convert("RGBA")
        alpha = rgba.getchannel("A")
        bounds = alpha.getbbox()
        if not bounds or (
            name not in ("closeup_breech", "fp_hip", "fp_ads")
            and min(bounds[0], bounds[1], alpha.width - bounds[2], alpha.height - bounds[3]) < 2
        ):
            raise ValueError(f"Invalid framing {name}: {bounds}")
        frame = Image.new("RGB", rgba.size, BACKGROUND)
        frame.paste(rgba, mask=alpha)
        if name.startswith("ortho"):
            overlay(name.split("_")[1], alpha, out)
        if name.startswith("fp_"):
            area = np.asarray(alpha).mean() / 255
            height = (bounds[3] - bounds[1]) / alpha.height
            print(f"{name} alpha area {area:.4%} height {height:.4%} bounds {bounds}", flush=True)
        return frame

    pair = Image.new("RGB", (WIDTH, HEIGHT * 2))
    for i, side in enumerate(("left", "right")):
        path = out / f"stampede_ortho_{side}.png"
        frame = shoot(f"ortho_{side}", (WIDTH, HEIGHT), path)
        frame.save(path)
        pair.paste(frame, (0, i * HEIGHT))
    pair.save(out / "stampede_ortho_pair.png")
    for name in ("hero_fl", "hero_rr", "closeup_breech"):
        path = out / f"stampede_{name}.png"
        shoot(name, (1600, 1000), path).save(path)
    if gate >= 3:
        for name, size in (
            ("top_down", (1920, 840)),
            ("rear_34", (1600, 1000)),
            ("rear_straight", (1400, 1200)),
        ):
            path = out / f"stampede_{name}.png"
            shoot(name, size, path).save(path)
    if gate >= 2:
        for name in ("fp_hip", "fp_ads"):
            path = out / f"stampede_{name}.png"
            shoot(name, (1600, 900), path).save(path)
        path = out / "stampede_mag_pulled.png"
        seated = {obj: obj.location.copy() for obj in clip_objects()}
        try:
            for obj in seated:
                obj.location += PULL * INCH
            shoot("mag_pulled", (1600, 1000), path).save(path)
        finally:
            for obj, location in seated.items():
                obj.location = location
        contact_sheet(scene, shoot, out)
