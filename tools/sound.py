from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, iirpeak, lfilter, sosfilt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'bo3' / 'sound_assets' / 'fd'
OUT.mkdir(parents=True, exist_ok=True)
RATE, source = wavfile.read(ROOT / 'sources' / 'zip-6.wav')
assert RATE == 48000
source = source.mean(axis=1) / 32768
rng = np.random.default_rng(1800)


def index(ms):
    return int(round(ms * RATE / 1000))


def scale(x, gain=1):
    return x * gain / np.max(np.abs(x))


def blend(*events):
    y = np.zeros(max(index(t) + len(x) for t, x in events))
    for t, x in events:
        i = index(t)
        y[i:i+len(x)] += x
    return y


def envelope(x, attack=.35, release=7):
    y = x.copy()
    y[:index(attack)] *= np.linspace(0, 1, index(attack))
    y[-index(release):] *= np.linspace(1, 0, index(release))
    return y


def tune(x, rate):
    return np.interp(np.arange(0, len(x), rate), np.arange(len(x)), x)


def band(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], btype='bandpass', fs=RATE, output='sos'), x)


def snap(x, freq, quality):
    b, a = iirpeak(freq, quality, fs=RATE)
    return scale(lfilter(b, a, x))


def foley(start, end):
    return scale(envelope(source[index(start):index(end)], 1, 9))


def air(ms, decay, lo, hi):
    t = np.arange(index(ms)) / 48
    x = band(rng.standard_normal(len(t)), lo, hi) * np.exp(-t / decay)
    return scale(envelope(x))


def write(name, x, peak):
    y = envelope(scale(x, peak), .12, 5)
    wavfile.write(OUT / (name + '.wav'), RATE, np.rint(32767 * y).astype('<i2'))
    return y


clack, catch, slide, latch = [foley(a,b) for a,b in
                             [(758,882),(1950,2048),(2721,2830),(2851,2990)]]
flywheel = foley(80,735)


def dart(pitch, mass, variant):
    r = pitch * rng.uniform(.967, 1.033)
    t = np.arange(index(220)) / RATE
    crack = tune([clack, slide, catch, clack][variant], r * .93)
    trigger = air(74, 6, 1500, 9700)
    shell = air(137, 17, 340, 3050)
    pressure = air(210, 29, 74, 295)
    punch = np.sin(2*np.pi*r*(81*t + 2.4*(1-np.exp(-92*t)))) * np.exp(-47*t)
    pop = snap(shell, 720*r, 6) + .58*snap(shell, 1780*r, 8)
    return blend((0, trigger*.42), (0, .57*shell), (1, punch*.78*mass),
                 (1, .48*pressure*mass), (3, pop*.29), (0, .88*crack),
                 (17, .19*air(115, 29, 550, 6500)), (39, .16*tune(latch, 1.38*r)),
                 (50, .09*air(185, 58, 150, 2700)))


banks = {}
for kind, pitch, weight in [('light',1.26,.64), ('elite',1,1), ('mega',.76,1.28)]:
    banks[kind] = [write(f'{kind}_{i+1}', dart(pitch, weight, i), .78) for i in range(4)]
    for i in range(3):
        hit = blend((0, air(78, 7, 540, 3800)), (0, .83*air(115, 17, 130, 620)),
                    (6, .48*tune(catch, pitch*(1.1 + i*.12))))
        write(f'{kind}_hit_{i+1}', hit, .41)
    write(kind+'_pass', air(170, 110, 730*pitch, 7200)*np.hanning(index(170)), .18)

t = np.arange(index(390)) / RATE
motor = np.sin(2*np.pi*(560*t - 6*(1-np.exp(-42*t))))
spin = write('spin', blend((0,.8*tune(flywheel,1.64)), (0, envelope(motor+.41*motor**3,52,94))), .075)
dry = write('empty', blend((0, latch), (43,.43*tune(catch,1.4))), .37)
release = blend((0, slide*.9), (58, tune(catch,.85)), (87,.35*air(200,83,800,4100)))
seat = blend((0,envelope(air(176,140,310,5100),107,32)*.45), (111,tune(clack,.8)),
             (169,.66*latch),(111,.65*air(140,17,93,365)))
prime = blend((0, air(122,42,1200,7900)*.55), (22,catch*.74), (132,tune(slide,.83)))
tactical = write('reload', blend((445,release),(1140,seat),(1370,spin*.78)),.65)
empty = write('reload_empty', blend((445,release),(1140,seat),(1725,prime),(1870,spin*.9)),.65)


def squeak(ms, pitch, bend):
    """A squeezed toy: the reed jumps up, wobbles, then sags as the air runs out."""
    t = np.arange(index(ms)) / index(ms)
    freq = pitch * (1 + bend*np.sin(np.pi*np.minimum(t*1.5, 1)) - .3*t**2 + .012*np.sin(2*np.pi*ms*.034*t))
    phase = 2*np.pi*np.cumsum(freq)/RATE
    reed = sum(np.sin(k*phase)/k**1.25 for k in range(1, 7))
    breath = band(np.random.default_rng(ms).standard_normal(len(t)), 1800, 7000)
    return (reed + .22*breath) * np.minimum(t*22, 1) * (1-t)**.6


# Every variant of one name has the same length, so a test can recognise it in game.
for i, pitch in enumerate((980, 1120, 1260)):
    write(f'squeak_{i+1}', squeak(270, pitch, .34), .42)
    write(f'squeak_big_{i+1}', squeak(390, pitch*.72, .5), .5)


def burst(kind, count, delay):
    return blend(*[(delay*i,banks[kind][i%4]) for i in range(count)])


demo = blend((0,spin),(380,burst('elite',1,100)),(885,burst('elite',3,100)),
             (1570,burst('elite',14,100)), (3150,empty), (5510,burst('elite',5,100)))
for name, data in [('Relay-18',demo),('Dart-comparison',blend(
        (50,burst('light',6,80)),(1170,burst('elite',6,100)),(2470,burst('mega',4,167))))]:
    wavfile.write(ROOT/(name+'.wav'), RATE, np.rint(32767*scale(data,.88)).astype('<i2'))
