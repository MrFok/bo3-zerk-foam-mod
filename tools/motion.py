"""Offline timing study using the actual view mesh and tracer art."""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'rifle'))
from render import HERE, camera, draw, xm, unit

W, H, FPS = 1280, 720, 40
info = json.loads((HERE/'rig.json').read_text())['view']
model = xm.Model.FromFile_Bin(str(HERE/'fd_relay18_view.XMODEL_BIN'))
xyz, normals, tex, parts = [], [], [], []
for mesh in model.meshes:
    for face in mesh.faces:
        for corner in face.indices:
            xyz.append(mesh.verts[corner.vertex].offset)
            normals.append(corner.normal)
            tex.append(corner.uv)
            parts.append(model.bones[mesh.verts[corner.vertex].weights[0][0]].name)
xyz = np.array(xyz)
normals = np.array(normals)
tex = np.array(tex).reshape(-1,3,2)
mag = np.array(parts) == info['bones']['mag']
bolt = np.array(parts) == info['bones']['bolt']
origin = np.array(info['geometry']['seat'])
flash = np.array(info['geometry']['flash'])
atlas = np.array(Image.open(HERE/'fd_relay18_c.tga'))
dart = Image.open(ROOT/'bo3/texture_assets/fd/fd_elite.tga')
y,x = np.mgrid[:H,:W]
glow = np.exp(-((x-540)**2+(y-300)**2*2)/280000)
bg = Image.fromarray(np.uint8([14,22,36]+glow[:,:,None]*[38,54,79]))
p = ImageDraw.Draw(bg)
for i in range(40,W,24):
    for j in range(130,590,24):
        p.point((i,j),fill=(90,115,145))
mono = ImageFont.truetype('consolab.ttf',19)
big = ImageFont.truetype('arialbi.ttf',46)
small = ImageFont.truetype('consola.ttf',17)
p.text((59,44),'ZERK RELAY-18',font=big,fill='white')
p.text((465,63),'AUTOMATIC   /   600 RPM',font=mono,fill='#bbd3e8')
p.text((1217,63),'OFFLINE MOTION TEST',font=mono,fill='#ff9844',anchor='ra')
for j in (111,610):
    p.line((59,j,1220,j),fill='#4a657a')
shots = [.38]+[.885+i*.1 for i in range(3)]+[1.57+i*.1 for i in range(14)]+[5.51+i*.1 for i in range(5)]


def ease(a,b,t):
    f = min(max((t-a)/(b-a),0),1)
    return f*f*(3-2*f)


def rot(a,b):
    c,s = math.cos(a),math.sin(a)
    u,v = math.cos(b),math.sin(b)
    return np.array([[c,-s*v,-s*u],[0,u,-v],[s,c*v,c*u]])


def frame(t):
    dt = min((t-s for s in shots if t>=s),default=10.)
    fired = sum(t>=s for s in shots)
    ammo = (18 if t<4.45 else 36)-fired
    kick = (dt/.017)*math.exp(1-dt/.017)
    reloading = ease(3.13,3.54,t)-ease(5.00,5.45,t)
    release = ease(3.63,3.92,t)
    seat = ease(3.96,4.435,t)
    pull = release-seat
    slide = ease(4.89,4.95,t)-ease(4.98,5.06,t)
    r = rot(.15*reloading+.024*kick,.25*reloading)
    cam = camera([.23+.055*math.sin(t),-1,.19+.04*math.cos(1.4*t)])
    view = cam@r
    shift = np.array(info['origin']) + [5+.45*kick,0,-1+.32*reloading]
    def project(x):
        return ((x-shift)@view.T)*[30,-30,1]+[538,334,0]
    moving = xyz.copy()
    moving[mag] = (xyz[mag]-origin)@rot(-.31*pull,0).T + origin + [1.7*pull,0,-17*pull]
    moving[bolt,0] -= 1.15*slide+.39*kick
    screen = project(moving).reshape(-1,3,3)
    _,ids,weights = draw(screen,W,H,0.)
    mask = ids>=0
    ids,w = ids[mask],weights[mask]
    uv = np.einsum('ijk,ij->ik',tex[ids],w)
    a,b = np.clip((uv*atlas.shape[0]).astype(int),0,atlas.shape[0]-1).T
    n = normals@r.T
    n[mag] = normals[mag]@rot(-.31*pull,0).T@r.T
    key = np.maximum(0,n@unit([-.42,-.7,1.]))
    rim = np.maximum(0,n@unit([.7,.65,.8]))
    light = .54+.61*key+.48*rim
    shine = np.maximum(0,n@unit([.02,-1,.61]))**18
    lit = np.einsum('ij,ij->i',light.reshape(-1,3)[ids],w)
    gloss = np.einsum('ij,ij->i',shine.reshape(-1,3)[ids],w)
    out = np.array(bg)
    out[mask] = np.clip(atlas[b,a]*lit[:,None]+gloss[:,None]*42,0,255)
    out[610:] = np.asarray(bg)[610:]
    img = Image.fromarray(out)
    mx,my,_ = project(flash)
    if dt < .055:
        dx = int(mx+dt*6250)
        dy = int(my+dt*220)
        img.paste(dart.resize((89,23)), (dx,dy-12), dart.resize((89,23)))
    p = ImageDraw.Draw(img)
    p.text((60,647),'ELITE    /    ROUND TIP',font=mono,fill='#6cd6ff')
    status = 'READY' if fired==0 else 'FIRING' if dt<.17 else 'IDLE'
    if 3.15 <= t < 5.45:
        status = 'MAG OUT' if t < 3.94 else 'MAG IN' if t < 4.68 else 'PRIME'
    p.text((617,647),status,font=mono,anchor='ma',fill='white')
    for i in range(18):
        col = '#fc8632' if i<ammo else '#425369'
        p.rectangle((850+15*i,648,860+15*i,665),fill=col)
    p.text((1217,647),f'{ammo:02d} / 18',font=mono,fill='white',anchor='ra')
    return img


if __name__=='__main__':
    if '--check' in sys.argv:
        for i in (0,64,146,171):
            frame(i/FPS).save(ROOT/f'.build/t{i}.png')
    else:
        proc = subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24',
             '-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(ROOT/'Relay-18.wav'),
             '-vf','format=yuv420p','-c:v','libx264','-crf','16','-preset','veryfast',
             '-c:a','aac','-b:a','192k','-movflags','+faststart',str(ROOT/'Relay-18.mp4')],stdin=subprocess.PIPE)
        for i in range(255):
            proc.stdin.write(frame(i/FPS).tobytes())
        proc.stdin.close()
        sys.exit(proc.wait())
