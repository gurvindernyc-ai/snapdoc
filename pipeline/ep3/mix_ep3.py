import json, math, numpy as np, soundfile as sf
from scipy.signal import fftconvolve, lfilter, resample_poly
import sys; sys.path.insert(0, '.')
sys.path.insert(0, '/home/claude/ep3')
from render3 import scene_plan
from render import sentence_spans

SR = 48000
plan = scene_plan(); TOT = sum(p['T'] for p in plan); N = int(TOT * SR) + SR
r = np.random.default_rng(7)
t = np.arange(N) / SR
def st(sid): return next(p for p in plan if p['sid'] == sid)['start']

def hz(n): return 440 * 2 ** ((n - 69) / 12)
def lp(x, fc):
    a = math.exp(-2 * math.pi * fc / SR); return lfilter([1 - a], [1, -a], x)
def saw(f, ph=0.0):
    x = (t * f + ph) % 1.0; return 2 * x - 1

# chords per scene (MIDI notes), D minor colour
CH = dict(s01_open=[38, 50, 53, 57, 62], s02_title=[34, 46, 53, 58, 62], s03_hadal=[41, 53, 57, 60, 64],
          s04_expedition=[43, 50, 55, 58, 62], s05_colonies=[36, 48, 52, 55, 62], s06_chemo=[38, 50, 53, 57, 60],
          s07_record=[34, 46, 50, 53, 57], s08_feathers=[38, 45, 50, 53, 58], s09_ancient=[36, 48, 52, 55, 60],
          s10_close=[41, 48, 53, 57, 64, 69])
pad = np.zeros((N, 2))
for i, p in enumerate(plan):
    a, b = p['start'], p['start'] + p['T']
    env = np.clip((t - (a - 1.5)) / 3.0, 0, 1) * np.clip(((b + 1.5) - t) / 3.0, 0, 1)
    idx = np.nonzero(env > 0)[0]
    if len(idx) == 0: continue
    sl = slice(idx[0], idx[-1] + 1); tt = t[sl]
    deep = i in (0, 1, 4, 5, 7, 8)
    fc = 500 if deep else 900
    for k, n in enumerate(CH[p['sid']]):
        f = hz(n)
        for side, det in ((0, -0.12), (1, 0.12)):
            v = sum(np.sin(2 * np.pi * f * (1 + det * j / 100) * tt + j * 1.3) * 0.5 + (2 * ((tt * f * (1 + det * j / 90) + j * .37) % 1) - 1) * 0.25 for j in (-1, 0, 1))
            v = lp(lp(v, fc + 300 * math.sin(k)), fc)
            lfo = 0.75 + 0.25 * np.sin(2 * np.pi * (0.05 + 0.013 * k) * tt + k + side)
            pad[sl, side] += v * lfo * env[sl] * (0.9 if k == 0 else 0.55) / 6
# sub drone
sub = np.sin(2 * np.pi * hz(26) * t) * 0.35 + np.sin(2 * np.pi * hz(38) * t) * 0.18
deepenv = np.interp(t, [0, st('s03_hadal'), st('s05_colonies'), st('s09_ancient') + 6, st('s10_close') + 8, TOT], [0.8, 0.7, 1, 1, 0.3, 0.1])
pad += (sub * deepenv)[:, None]
# shimmer at surface sections
sh = sum(np.sin(2 * np.pi * hz(n) * t) for n in (81, 86, 88)) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.3 * t))
shenv = np.interp(t, [0, 3, st('s02_title') + 2, st('s03_hadal') + 2, st('s10_close') + 9, st('s10_close') + 14, TOT], [0, 0, 0.6, 0, 0, 0.9, 0.5])
pad[:, 0] += sh * shenv * 0.035; pad[:, 1] += np.roll(sh, 900) * shenv * 0.035

fx = np.zeros((N, 2))
def add(sig, at, gain=1.0, pan=0.0):
    i = int(at * SR); j = min(N, i + len(sig))
    if i >= N: return
    fx[i:j, 0] += sig[:j - i] * gain * (1 - pan) ; fx[i:j, 1] += sig[:j - i] * gain * (1 + pan)
# title boom
L = int(4 * SR); tb = np.arange(L) / SR
boom = np.sin(2 * np.pi * np.cumsum(35 + 60 * np.exp(-tb * 3)) / SR) * np.exp(-tb * 1.1)
boom += lp(r.normal(0, 1, L), 300) * np.exp(-tb * 4) * 0.6
add(boom, st('s02_title') + 1.3, 0.9)
# risers into the title and the trench
for at, dur in ((st('s02_title') - 2.2, 2.4), (st('s08_feathers') - 2.0, 2.2), (st('s10_close') - 2.0, 2.2)):
    L = int(dur * SR); tr = np.arange(L) / SR
    nz = r.normal(0, 1, L); nz = lp(nz, 1200) - lp(nz, 200)
    add(nz * (tr / dur) ** 2.5 * 0.5, at, 0.9)
# sonar pings in the deep scenes
L = int(2.5 * SR); tp = np.arange(L) / SR
ping = np.sin(2 * np.pi * 1180 * tp) * np.exp(-tp * 3.0) * np.minimum(1, tp * 400)
for sid in ('s01_open', 's04_expedition', 's07_record'):
    p = next(q for q in plan if q['sid'] == sid)
    for k in np.arange(2.5, p['T'] - 1, 6.5): add(ping, p['start'] + k, 0.10, pan=0.3 * math.sin(k))

# reverb
Lr = int(3.8 * SR); tr = np.arange(Lr) / SR
ir = np.stack([r.normal(0, 1, Lr) * np.exp(-tr * 1.6), r.normal(0, 1, Lr) * np.exp(-tr * 1.6)], 1); ir /= np.sqrt((ir ** 2).sum(0))
mus = pad + fx
wet = np.stack([fftconvolve(mus[:, c], ir[:, c])[:N] for c in range(2)], 1)
mus = mus * 0.65 + wet * 0.9
mus /= np.abs(mus).max() + 1e-9

# voice
vo = np.zeros(N); act = np.zeros(N)
for p in plan:
    x, sr = sf.read(f"/home/claude/ep3/vo/{p['sid']}.wav"); x = resample_poly(x, SR, sr)
    x = x / (np.abs(x).max() + 1e-9) * 0.9
    i = int((p['start'] + p['lead']) * SR); vo[i:i + len(x)] += x[:N - i]
    act[i:i + len(x)] = 1
# smooth activity → duck
k = int(0.35 * SR); win = np.hanning(k); win /= win.sum()
duck = np.convolve(act, win, 'same')
mg = 0.5 - 0.30 * duck
fade = np.clip(t / 2.0, 0, 1) * np.clip((TOT - t) / 3.0, 0, 1)
out = mus * (mg * fade)[:, None] + vo[:, None]
out = out[:int(TOT * SR)]
out /= np.abs(out).max() / 0.95
sf.write('/home/claude/ep3/mix.wav', out.astype(np.float32), SR)

# captions
def ts(x):
    h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60
    return f"{h:02}:{m:02}:{int(s):02},{int((s % 1) * 1000):03}"
lines, n = [], 1
for p in plan:
    for txt, a, b in sentence_spans(p['text'], p['vo']):
        lines.append(f"{n}\n{ts(p['start'] + p['lead'] + a)} --> {ts(p['start'] + p['lead'] + b)}\n{txt}\n"); n += 1
open('/home/claude/ep3/Life_at_the_Bottom_captions_en.srt', 'w').write("\n".join(lines))
print('ok', TOT)
mb = (mus * (mg * fade)[:, None]).mean(1)[:len(out)]; vv = vo[:len(out)]
on = act[:len(out)] > 0
print('music under voice dB', round(10*np.log10((mb[on]**2).mean()),1), 'voice dB', round(10*np.log10((vv[on]**2).mean()),1), 'music in gaps dB', round(10*np.log10((mb[~on]**2).mean()),1))
