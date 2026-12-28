"""Write the plush stuffing texture and effects under bo3/. Run again after changing a number below."""
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BO3 = Path(__file__).resolve().parent.parent/'bo3'
FLAT = (0, 1, 1, 1)


def tuft(rng, size=256):
    """One cotton clump: soft lobes with loose curly fibres around them."""
    mask = Image.new('L', (size*2, size*2))
    draw = ImageDraw.Draw(mask)
    for _ in range(16):
        x, y, r = rng.gauss(size, size*.21), rng.gauss(size, size*.19), rng.uniform(.17, .3)*size
        draw.ellipse((x-r, y-r, x+r, y+r), fill=235)
    mask = mask.filter(ImageFilter.GaussianBlur(size*.055))
    draw = ImageDraw.Draw(mask)
    for _ in range(90):
        angle, x, y = rng.uniform(0, 6.283), rng.gauss(size, size*.3), rng.gauss(size, size*.28)
        points = []
        for _ in range(16):
            angle += rng.uniform(-.5, .5)
            x, y = x+np.cos(angle)*size*.028, y+np.sin(angle)*size*.028
            points.append((x, y))
        draw.line(points, fill=rng.randint(110, 220), width=3)
    alpha = np.asarray(mask.resize((size, size), Image.LANCZOS), float)/255
    edge = np.hypot(*np.mgrid[-1:1:size*1j, -1:1:size*1j])
    alpha *= np.clip((.97-edge)*7, 0, 1)
    noise = Image.fromarray(np.random.default_rng(rng.randrange(9999)).integers(0, 256, (24, 24), 'uint8'))
    shade = .8+.2*np.asarray(noise.resize((size, size), Image.BICUBIC), float)/255
    # Colour is stored multiplied by alpha: the game adds it as light, even where the texture is clear.
    rgb = shade[..., None]*alpha[..., None]*np.array([255, 251, 242])
    return np.dstack([rgb, alpha*255]).clip(0, 255).astype('uint8')


def graph(name, scale, low, high=None):
    """A value over the particle's life: (time, value...) rows, picked at random between low and high."""
    rows = lambda keys: '\t\t{\n'+''.join('\t\t\t'+' '.join(f'{v:g}' for v in k)+'\n' for k in keys)+'\t\t}\n'
    return f'\t{name} {scale:g}\n\t{{\n{rows(low)}{rows(high or low)}\t}};\n'


def element(name, material, count, life, speed, up, size, alpha, gravity, spread, spin=0, atlas='startFixed'):
    still, one = [(0, 0), (1, 0)], [(0, 1), (1, 1)]
    burst = lambda k: [(0, k), (.12, k*.55), (.4, k*.15), (1, k*.04)]
    fields = [
        f'name "{name}"', 'editorFlags useRandSize0 useRandVel0 useRandRotDelta absVel0',
        'flags spawnRelative spawnFrustumCull spawnOffsetSphere runRelToWorld', 'extraFlags',
        'spawnRange 0 2500', 'fadeInRange 0 0', 'fadeOutRange 0 0', 'spawnFrustumCullRadius 80',
        'spawnLooping 200 0', 'spawnLoopingSpawnCount 1 0', f'spawnOneShot {count[0]} {count[1]}',
        'spawnDelayMsec 0 60', f'lifeSpanMsec {life[0]} {life[1]}', 'spawnOrgX 0 0', 'spawnOrgY 0 0', 'spawnOrgZ 0 0',
        f'spawnOffsetRadius 0 {spread}', 'spawnOffsetHeight 0 0', 'spawnOffsetCylindricalAxis 0',
        'spawnAnglePitch 0 0', 'spawnAngleYaw 0 0', 'spawnAngleRoll 0 0', 'angleVelPitch 0 0', 'angleVelYaw 0 0',
        'angleVelRoll 0 0', 'initialRot 0 360', 'rotationAxis 0 0 0 1', f'gravity {gravity[0]} {gravity[1]}',
        'elasticity 0 0', 'windinfluence 0', f'atlasBehavior {atlas}', 'atlasIndex 0', 'atlasFps 0', 'atlasLoopCount 0',
        'atlasColIndexBits 0', 'atlasRowIndexBits 0', 'atlasEntryCount 0', 'atlasIndexRange 0']
    text = '{\n'+''.join(f'\t{f};\n' for f in fields)
    text += graph('velGraph0X', speed, burst(.5), burst(-.5))+graph('velGraph0Y', speed, burst(.5), burst(-.5))
    text += graph('velGraph0Z', up, burst(.5), burst(-.1))
    text += ''.join(graph(f'velGraph1{axis}', 0, still) for axis in 'XYZ')
    text += graph('rotGraph', spin, [(0, .5), (1, .1)], [(0, -.5), (1, -.1)])
    text += graph('sizeGraph0', size, [(0, .45), (.15, .7), (1, .8)], [(0, .6), (.15, .9), (1, 1)])
    text += graph('sizeGraph1', 0, one)+graph('scaleGraph', 0, one)+graph('childSizeScaleGraph', 1, one)
    text += graph('colorGraph', 1, [FLAT, (1, 1, 1, 1)])+graph('alphaGraph', 1, alpha)
    text += graph('lightIntensityGraph', 10000, one)+graph('lightRadiusGraph', 100, one)+graph('lightFovGraph', 90, one)
    text += graph('inheritParentMovementGraph', 1, one)+graph('attractorGraph', 1, one)
    tail = '''attractorLocalPosition 0 0 0;lightingFrac 0;collOffset 0 0 0;collRadius 0;fxOnImpact "";fxOnDeath "";
displacement 0;emission "";emitDist 0 0;emitDistVariance 0 0;emitDensity 1 0;emitSizeForDensity 1;attachment "";
attachmentDensity 1 0;attachmentSizeForDensity 1;trailSplitDist 100;trailScrollTime 0;trailRepeatDist 10;
trailFadeInDist 0;trailFadeOutDist 0;alphafadetimemsec 0;maxwind_mag 0;maxwind_life 0;maxwind_interval 1'''
    text += ''.join(f'\t{f.strip()};\n' for f in tail.split(';'))
    text += '\telemSpawnSound\n\t{\n\t};\n\telemFollowSound\n\t{\n\t};\n'
    tail = '''cloudDensity 1024 0;spotLightFovInnerFraction 0.5;spotLightStartRadius 36;spotLightEndRadius 196;alphaDissolve 1;
zFeather 4;falloffBeginAngle 65;falloffEndAngle 85;lfSourceDir 1 0 0;lfSourceSize 15;billboardPivot 0 0;levelOfDetail 0'''
    text += ''.join(f'\t{f.strip()};\n' for f in tail.split(';'))
    return text+f'\tbillboardSprite\n\t{{\n\t\t"{material}"\n\t}};\n}}\n'


def effect(box, *elements):
    head = f'''editorFlags;efFlags efUseBoundingBox;efPriority 40;efBoundingBoxMin -{box} -{box} -{box};efBoundingBoxMax {box} {box} {box};
occlusionQueryDepthBias 0;occlusionQueryFadeIn 0;occlusionQueryFadeOut 0;occlusionQueryScaleRange 1 0;normalsShape 0;
normalsShapeOffset 0 0 0;normalsShapeRadius 0;normalsShapeLength 0;normalsShapeAngles 0 0 0;
normalsShapeVisualizationColor 0 0 0 0;efCompletion 0;lodDefault0 0 0;lodDefault1 0 0;lodDefault2 0 0;lodDefault3 0 0'''
    text = 'iwfx 3\n\n'+''.join(f'\t{f.strip()};\n' for f in head.split(';'))+''.join(elements)
    return text.replace('\n', '\r\n').encode()


def tufts(count, speed, up, size, spread):
    return element('tufts', 'fd_tuft', count, (2200, 1200), speed, up, size, [(0, 1), (.75, 1), (1, 0)],
                   (9, 5), spread, spin=160, atlas='startRandom')


def haze(count, size, spread):
    return element('haze', 'gfx_fog_slow_sm_anim_lit', count, (500, 400), 60, 40, size,
                   [(0, .55), (.3, .35), (1, 0)], (0, 0), spread, spin=30, atlas='startRandom lerpFrames')


def main():
    rng = random.Random(18)
    cells = [tuft(rng) for _ in range(4)]
    atlas = np.vstack([np.hstack(cells[:2]), np.hstack(cells[2:])])
    Image.fromarray(atlas, 'RGBA').save(BO3/'texture_assets/fd/fd_tuft.tga')
    folder = BO3/'share/raw/fx/fd'
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'fx_stuffing_burst.efx').write_bytes(effect(150, haze((5, 2), 46, 14), tufts((60, 15), 260, 260, 9, 18)))
    (folder/'fx_stuffing_puff.efx').write_bytes(effect(80, haze((2, 1), 18, 3), tufts((9, 4), 130, 130, 5, 3)))
    # For the blood trails, stains and exit wounds that need no stand-in.
    (folder/'fx_stuffing_none.efx').write_bytes(effect(1, tufts((0, 0), 0, 0, 0, 0)))


if __name__ == '__main__':
    main()
