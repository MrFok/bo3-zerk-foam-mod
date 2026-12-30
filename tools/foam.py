"""BO3 weapon data generation. Only source GDTs can be converted."""
import argparse
import csv
import json
import math
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BO3 = ROOT / 'bo3'
MOD = BO3 / 'mods' / 'fd_relay'
FIELDS = json.loads(Path(__file__).with_name('fields.json').read_text())
PROFILES = {
    'light': (6800, 9, 1.42, (25, 178, 245)),
    'elite': (8000, 12, 2, (26, 89, 238)),
    'mega': (5600, 15, 2.8, (209, 37, 44))
}
PLAYER_SHOT = 87
PLAYER_RELOAD = {'reload': 93, 'reload_empty': 95}
CLASSES = {'smg':'light', 'pistol':'light', 'rifle':'elite', 'mg':'elite',
           'spread':'mega', 'pistol spread':'mega'}
WEAPON = 'fd_relay18'
UPGRADE = WEAPON + '_upgraded'
RANGES = ('maxDamageRange', 'damageRange2', 'damageRange3', 'damageRange4', 'damageRange5', 'minDamageRange')
DAMAGE = ('damage', 'damage2', 'damage3', 'damage4', 'damage5', 'minDamage')


def write(path, content):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(content, encoding='utf-8')


def effect_fields(kind):
    prefix = 'fd_' + kind
    shot = prefix + '_shot'
    result = dict(tracerType=prefix, enemyTracerType=prefix, underwaterTracerType=prefix,
                  fireSound=shot, fireSoundPlayer=shot+'_plr', whizbySound=prefix+'_pass',
                  normalImpactsSoundsTable=prefix+'_impact', exitImpactsSoundsTable=prefix+'_impact',
                  normalImpactsFxTable='', exitImpactsFxTable='',
                  viewFlashEffect='', worldFlashEffect='', viewShellEjectEffect='',
                  worldShellEjectEffect='', shellCasing='', shellCasingPlayer='')
    for key in ('loopFireSound','loopFireEndSound','startFireSound','killcamStartFireSound',
                'suppressedRapidLoopFireSound','fireBurstSound'):
        result[key] = result[key+'Player'] = ''
    result.update(loopFireSoundLeft='',loopFireSoundPlayerLeft='')
    return result


def rifle(upgraded=False):
    name = UPGRADE if upgraded else WEAPON
    attrs = effect_fields('elite')
    attrs.update(weaponType='bullet', weaponClass='rifle', fireType='Full Auto', fireTime='0.1',
                 fireDelay=0, clipSize=99 if upgraded else 24,
                 startAmmo=4 if upgraded else 5, maxAmmo=4 if upgraded else 10, ammoCountClipRelative=1,
                 displayName='Revolter 99' if upgraded else 'Zerk Relay-24',
                 parentWeaponName=name, ammoName=name, clipName=name,
                 gunModel=name+'_view', worldModel=name+'_world', worldClipModel='',
                 attachViewModel5='', attachWorldModel5='', hideTags='',
                 reloadAnim=name+'_reload', reloadEmptyAnim=name+'_reload_empty',
                 reloadTime=1.8, reloadEmptyTime=2.3, reloadAddTime=1.3, reloadEmptyAddTime=1.3,
                 raiseSoundPlayer='fd_spin', firstRaiseSoundPlayer='fd_spin')
    if upgraded:
        attrs.update(zip(RANGES, (100, 101, 1000, 1001, 1500, 1501)))
        attrs.update(dict.fromkeys(DAMAGE, 175))
        attrs.update(locHead=4,
                     adsUpAnim=name+'_ads_up', adsDownAnim=name+'_ads_down',
                     adsFireAnim='vm_ap9_fire_ads_hybrid', adsLastShotAnim='vm_ap9_fire_ads_hybrid',
                     adsTransInTime=0.18, adsTransOutTime=0.18, sprintOutTime=0.21,
                     adsZoom1_focalLength=30, adsZoom2_focalLength=30, adsZoom3_focalLength=30,
                     adsZoom1_fStop=120, adsZoom2_fStop=120, adsZoom3_fStop=120,
                     adsDofStart=0, adsDofEnd=0.1)
        for stance in ('ads', 'hip'):
            for axis in ('Pitch', 'Yaw'):
                attrs[stance+'GunKick'+axis+'Min'] = -6
                attrs[stance+'GunKick'+axis+'Max'] = 6
            attrs.update({stance+'ViewKickPitchMin': -30, stance+'ViewKickPitchMax': 33,
                          stance+'ViewKickYawMin': -33, stance+'ViewKickYawMax': 24,
                          stance+'ViewKickMinMagnitude': 6 if stance == 'ads' else 12})
    else:
        # At 40 units per meter, the Relay loses 10 damage every 6 m from 15 to 45 m.
        attrs.update(zip(RANGES, (600, 840, 1080, 1320, 1560, 1800)))
        attrs.update(zip(DAMAGE, (120, 110, 100, 90, 80, 70)))
        attrs.update(locHead=3.5, adsTransInTime=0.25, adsTransOutTime=0.25, sprintOutTime=0.3)
    for key, cue in [('reloadSound','reload'),('reloadEmptySound','reload_empty'),('emptyFireSound','empty')]:
        attrs[key] = 'fd_' + cue
        attrs[key+'Player'] = 'fd_'+cue+'_plr'
    return attrs


def fields(values):
    def escape(x):
        return str(x).replace('\\','\\\\').replace('"','\\"')
    return ''.join(f'\t\t"{k}" "{escape(v)}"\n' for k,v in values.items())


def definition(name, asset, values, parent=False):
    kind = f'[ "{asset}" ]' if parent else f'( "{asset}.gdf" )'
    return f'\t"{name}" {kind}\n\t{{\n' + fields(values) + '\t}\n'


def motion(name, source, *, loop=False):
    return definition(name, 'xanim', dict(filename=source+'.XANIM_BIN',
        model=r'weapons_t7\ap9_gremlin\wpn_t7_smg_ap9_skeleton.XMODEL_BIN',
        type='relative', looping=int(loop), useBones=0))


def sprite(name, color):
    w, h = 256, 64
    buf = bytearray(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,w,h,32,8))
    for j in range(h):
        for i in range(w):
            y = (j+.5-h/2)/20
            x = (i+.5)/w
            radius = math.hypot(y,max(0,x-.895)*14)
            opacity = max(0,min(1, (1-radius)*16, (x-.04)*95))
            shade = .73+.27*math.sqrt(max(0,1-y*y))
            rgb = (255,111,12) if x>.80 else color
            if .775<x<=.8:
                shade *= .63
            buf.extend([*(round(v*shade) for v in rgb[::-1]),round(255*opacity)])
    path = BO3/'texture_assets'/'fd'/(name+'.tga')
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(buf)


def image(name, file, semantic='diffuseMap'):
    return definition(name,'image',dict(baseImage=file,semantic=semantic,imageType='Texture',
                      type='image',compressionMethod='compressed high color' if semantic in ('effectMap','diffuseMap') else 'compressed',
                      coreSemantic={'glossMap':'Linear1ch','normalMap':'Normal','specularMap':'sRGB3ch'}.get(semantic,'sRGB3chAlpha'),
                      colorSRGB=0,streamable=0,clampU=1,clampV=1))


def assets():
    data = []
    for kind,(speed,length,width,color) in PROFILES.items():
        name = 'fd_'+kind
        sprite(name,color)
        data.append(image(name+'_c',f'texture_assets\\fd\\{name}.tga','effectMap'))
        data.append(definition(name+'_mat','material',
            dict(template='material.template',materialCategory='Effect',
                 materialType='effect_lit_emissive_blend',surfaceType='<none>',scaleRGB=1.6,
                 colorMap=name+'_c',alphaRevealMap='$white_reveal')))
        tracer = dict(configstringFileType='TRACER',type='Laser',drawInterval=1,
                      beamWidth=width,beamLength=length,speed=speed,material=name+'_mat',
                      screwDist=500,screwRadius=0,curvePoints=2,curveRadius=6,
                      fadeTime=0,fadeScale=1,texRepeatRate=1)
        tracer.update({f'color{channel}{i}':1 for i in range(5) for channel in 'RGBA'})
        data.append(definition(name,'tracer',tracer))
        data.append(definition(name+'_surface','surfacesounddef',
                               dict.fromkeys(FIELDS['surface'],name+'_hit')))
        data.append(definition(name+'_body','entitysoundimpacts',
                               dict.fromkeys(FIELDS['entity'],name+'_hit')))
        data.append(definition(name+'_impact','impactsoundstable',
                    dict(surfaceSoundTable=name+'_surface',entitySoundImpacts=name+'_body',
                         victimSoundImpacts='')))
    data.append(image(WEAPON+'_c',f'model_export\\fd\\{WEAPON}_c.tga'))
    data.append(image(WEAPON+'_g',f'model_export\\fd\\{WEAPON}_g.tga','glossMap'))
    data.append(image(WEAPON+'_n',f'model_export\\fd\\{WEAPON}_n.tga','normalMap'))
    data.append(image(WEAPON+'_s',f'model_export\\fd\\{WEAPON}_s.tga','specularMap'))
    data.append(definition(WEAPON,'material',dict(template='material.template',materialCategory='Geometry',
        materialType='lit_weapon',colorMap=WEAPON+'_c',cosinePowerMap=WEAPON+'_g',surfaceType='plastic',
        normalMap=WEAPON+'_n',specColorMap=WEAPON+'_s',
        fixedGloss=0,glossSurfaceType='<custom>',glossRangeMin=0,glossRangeMax=13,
        colorTint='1 1 1 1')))
    data.append(definition(WEAPON+'_dot','material',dict(template='material.template',
        materialCategory='Geometry', materialType='emissive_add', surfaceType='glass', colorMap=WEAPON+'_c',
        colorTint='0.45 1 0.42 1', scaleRGB=6)))
    for action in ('reload', 'reload_empty'):
        for weapon, source in ((WEAPON, fr't7_viewmodels\ap9\vm_ap9_{action}'),
                               (UPGRADE, fr'fd\{UPGRADE}_{action}')):
            data.append(motion(weapon+'_'+action, source))
    for action in ('ads_up', 'ads_down'):
        data.append(motion(UPGRADE+'_'+action, fr'fd\{UPGRADE}_{action}'))
    for weapon in (WEAPON, UPGRADE):
        for suffix in ('view','world'):
            name = weapon+'_'+suffix
            data.append(definition(name,'xmodel',dict(filename=f'fd\\{name}.xmodel_bin',type='animated')))
        data.append(definition(weapon,'smg_standard_mp',rifle(weapon == UPGRADE),parent=True))
    write(BO3/'source_data'/'fd_relay.gdt','{\n'+''.join(data)+'}\n')


def player_shot_level(path):
    """Match the energy of a -18 LUFS burst at the Relay's 600 RPM cadence."""
    from scipy.io import wavfile
    from scipy.signal import lfilter

    rate, samples = wavfile.read(path)
    if rate != 48000 or samples.ndim != 1 or samples.dtype != 'int16' or not samples.any():
        raise ValueError(f'Expected a non-silent 48 kHz mono PCM16 shot at {path}')
    # BS.1770 K-weighting at 48 kHz. Count the full tail, even when it
    # overlaps the next dart, then divide by the time between shots.
    shelf = lfilter([1.53512486, -2.69169619, 1.19839281],
                    [1., -1.69065929, .73248077], samples / 32768.)
    weighted = lfilter([1., -2., 1.], [1., -1.99004745, .99007225], shelf)
    energy = (weighted @ weighted) / (rate * .1)
    level = -.691 + 10 * math.log10(energy)
    return round(PLAYER_SHOT - 18 - level)


def aliases():
    dest = BO3/'share/raw/sound/aliases/fd_relay.csv'
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('w', newline='') as file:
        writer = csv.DictWriter(file, FIELDS['alias'])
        writer.writeheader()

        def cue(key, sample, volume, local=False, shot=False):
            row = dict(Name='fd_'+key,Storage='loaded',FileSpec='fd\\'+sample+'.wav',
                       Bus='BUS_FX',VolumeGroup='grp_foley',DuckGroup='snp_foley',
                       VolMin=volume,VolMax=volume,DistMin=0 if local else 80,DistMaxDry=2400,
                       DistMaxWet=2400,ReverbSend=30,CenterSend=0,PanType='2d' if local else '3d',
                       Pan='front' if local else 'default',DryMinCurve='allon' if local else 'defaultmin',
                       DryMaxCurve='default',WetMinCurve='alloff',WetMaxCurve='default',
                       LimitCount=16,LimitType='priority',EntityLimitCount=4,EntityLimitType='oldest',
                       PitchMin=-28,PitchMax=28,PriorityMin=60,PriorityMax=90,
                       PriorityThresholdMin=.25,PriorityThresholdMax=1,Looping='nonlooping',
                       Probability=1,Timescale='yes',Pauseable='yes',
                       NeverPlayTwice='no')
            if shot:
                row.update(VolumeGroup='grp_weapon' if local else 'grp_weapon_3p',
                           DuckGroup='snp_wpn_1p_shot' if local else 'snp_wpn_3p')
            writer.writerow(row)

        for kind in PROFILES:
            for i in range(1,5):
                sample = f'{kind}_{i}'
                level = player_shot_level(BO3/'sound_assets/fd'/(sample+'.wav'))
                cue(kind+'_shot',sample,73,shot=True)
                cue(kind+'_shot_plr',sample,level,local=True,shot=True)
            for i in range(1,4):
                cue(kind+'_hit',kind+'_hit_'+str(i),66)
            cue(kind+'_pass',kind+'_pass',64)
        cue('empty','empty',67)
        cue('empty_plr','empty',73,True)
        for action, level in PLAYER_RELOAD.items():
            cue(action,action,67)
            cue(action+'_plr',action,level,True)
        cue('spin','spin',73,True)


def convert(source, profile=None):
    """Apply sound and tracer changes only to concrete bullet weapons and their local children."""
    block = re.compile(r'(?m)^[ \t]*"([^"]+)"\s*([(\[])\s*"([^"]+)"\s*[)\]]\s*\{([^{}]*)\}')
    matches = list(block.finditer(source))
    by_name = {m[1]:m for m in matches}
    changed = {}
    skipped_children = []

    def rewrite(m):
        chain, values = [], {}
        cursor = m
        while cursor[2] == '[':
            if cursor[3] not in by_name or cursor[1] in chain:
                return m[0]
            chain.append(cursor[1])
            cursor = by_name[cursor[3]]
        if cursor[3] != 'bulletweapon.gdf':
            return m[0]
        for node in [cursor, *(by_name[n] for n in reversed(chain))]:
            values.update(re.findall(r'(?m)^[ \t]*"(\w+)"\s+"([^"]*)"',node[4]))
        if values.get('weaponType','bullet') != 'bullet' or values.get('weaponClass') not in CLASSES:
            if chain:
                skipped_children.append(m[3])
            return m[0]
        kind = profile or CLASSES[values['weaponClass']]
        changed[m[1]] = kind
        patch = effect_fields(kind)
        cleaned = re.sub(r'(?m)^[ \t]*"(\w+)"[ \t]+"(?:\\.|[^"\\])*"[ \t]*\r?\n?',
                         lambda line:'' if line[1] in patch else line[0],m[4])
        return m[0][:m.start(4)-m.start()] + cleaned.rstrip()+'\n'+fields(patch)+'\t}'

    result = block.sub(rewrite,source)
    if any(name in changed for name in skipped_children):
        raise ValueError('A non-bullet child inherits from a converted weapon. Split the family before converting.')
    return result, changed


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--convert',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--profile',choices=PROFILES)
    args = parser.parse_args()
    if args.convert:
        if not args.out or args.out.exists():
            parser.error('Supply a new file with --out')
        text, report = convert(args.convert.read_text(encoding='utf-8-sig'),args.profile)
        if not report:
            parser.error('No supported bullet weapon in this file')
        write(args.out,text)
        print(json.dumps(report,indent=2))
    else:
        assets()
        aliases()
