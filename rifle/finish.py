"""Surface response for the Relay's molded plastic, steel, grip and foam."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from geometry import PALETTE, TILES, GROUND, FILL
from zerk import artwork, plot

SIZE = 2048


def relief_field(name, w, h, rng):
    def grain(pixel):
        base = rng.normal(127, 36, (max(2, h//pixel), max(2, w//pixel)))
        plane = Image.fromarray(base.clip(0, 255).astype('uint8')).resize((w, h), Image.Resampling.BICUBIC)
        return (np.asarray(plane, dtype=np.float32)-127)/36

    micro, speck, flow = grain(1), grain(3), grain(25)
    if name == 'grip':
        y, x = np.mgrid[0:h, 0:w]
        distance = ((((x + 4*(y//6)) % 9-4)/3.3)**2 + (((y%6)-3)/2.7)**2)
        dots = np.maximum(0, 1-distance)**1.4
        return dots*10 + micro*2.5, dots*12 + speck*6, dots*1.12 + micro*.17
    if name in ('rubber', 'bore'):
        return micro*3+speck*1.6, speck*7+flow*3, micro*.13+speck*.09
    if name == 'foam':
        pores = np.minimum(0, speck-.15)
        return pores*17+micro*9, micro*8+pores*10, micro*.28+pores*.54
    if name in ('chrome', 'steel'):
        lines = rng.normal(0, 1, (h, 1))
        return lines*6+micro*2, flow*5+lines*9, lines*.08+micro*.024
    scratches = Image.new('L', (w, h))
    pen = ImageDraw.Draw(scratches)
    for _ in range(w*h//3400):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        pen.line((x, y, x+rng.uniform(-25, 25), y+rng.uniform(-10, 10)),
                 int(rng.uniform(40, 200)), width=1)
    wear = np.asarray(scratches.filter(ImageFilter.GaussianBlur(.43)), dtype=float)/255
    soft = name in ('blue', 'navy', 'ink', 'mist')
    return (micro*1.1 + speck*.75 + flow*.85 + wear*19,
            micro*3 + speck*4 + flow*4 - wear*39,
            micro*(.046 if soft else .023) + speck*.03 + flow*.03 - wear*.21)


def textures(folder):
    colors = dict(PALETTE)
    colors.update(ink=('111827',87), navy=('253548',102), rubber=('222732',48),
                  blue=('163d99',174), azure=('1255c0',158), steel=('677582',154),
                  fire=('ff5609',194), tangerine=('ff7918',182), chrome=('9baab5',218),
                  foam=('1276d6',34), grip=('222b38',64), snow=('eef1e9',148))
    image = Image.new('RGB', (SIZE,SIZE))
    gloss = Image.new('L', image.size)
    spec = np.zeros((SIZE,SIZE), dtype=np.float32)
    height = np.zeros_like(spec)
    rng = np.random.default_rng(184)
    art = artwork()
    for key, rect in TILES.items():
        x,y,w,h = [i*2 for i in rect]
        material = GROUND.get(key, key)
        color, shine = colors[material]
        color = '#' + color
        region = np.s_[y:y+h,x:x+w]
        mask = (x, y, x+w, y+h)
        image.paste(color, mask)
        gloss.paste(shine, mask)
        if key in art:
            plot(image, gloss, (x,y,w,h), art[key], color, shine, FILL[key])
            ink = np.asarray(gloss.crop(mask)) != shine
            rise = Image.fromarray(np.uint8(ink)*255).filter(ImageFilter.GaussianBlur(1.5))
            height[region] = np.asarray(rise, dtype=float) / 255 * (.84 if key == 'model' else .135)
        tint, polish, profile = relief_field(material, w, h, rng)
        base = np.asarray(image.crop(mask), dtype=float) + tint[:,:,None]
        image.paste(Image.fromarray(base.clip(0,255).astype('uint8')), mask)
        reflectance = np.asarray(gloss.crop(mask), dtype=float) + polish
        gloss.paste(Image.fromarray(reflectance.clip(0,255).astype('uint8')), mask)
        spec[region] = dict(foam=21, chrome=167, steel=97, grip=39, rubber=35).get(material, 56)
        height[region] += profile
    dy, dx = np.gradient(height)
    normals = np.stack([-dx, dy, np.ones_like(dx)], axis=2)
    normals /= np.linalg.norm(normals, axis=2, keepdims=True)
    outputs = dict(c=image, g=gloss, n=Image.fromarray(np.uint8(127.5+127.5*normals)),
                   s=Image.fromarray(np.uint8(spec)))
    for suffix, atlas in outputs.items():
        atlas.convert('RGB').save(folder/f'fd_relay18_{suffix}.tga')
