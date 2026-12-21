# Ep7 sound mix: deep drone + synthesized sperm-whale-style clicks synced to on-screen pulses + narration with ducking; captions
import sys, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/sw'); sys.path.insert(0, '/home/claude/snapdoc/pipeline/spermwhale')
import film as F
from script import SCENES
SR = 24000; B = '/home/claude/sw'
N = int((F.END + 0.5) * SR); t = np.arange(N) / SR; rng = np.random.default_rng(0)
def env(a, b, d=2.0): return np.clip((t - a) / d, 0, 1) * np.clip((b - t) / d, 0, 1)
mix = np.zeros(N)
# drone: low layered tones with slow swell, darker in the deep scenes
drone = (0.05 * np.sin(2 * np.pi * 49 * t) + 0.03 * np.sin(2 * np.pi * 73.4 * t + 1) + 0.018 * np.sin(2 * np.pi * 98.1 * t + 2)) * (0.7 + 0.3 * np.sin(2 * np.pi * t / 19))
deep = env(F.T0['s04'], F.T1['s12'], 3.0) + env(F.T0['s17'], F.END, 3.0)
drone += deep * (0.035 * np.sin(2 * np.pi * 36.7 * t) + 0.012 * np.sin(2 * np.pi * 55.0 * t + 0.5))
noise = rng.normal(size=N)
water = sosfilt(butter(2, [80, 600], 'bandpass', fs=SR, output='sos'), noise); water /= np.abs(water).max()
mix += drone * 0.9 + water * 0.03 * (0.6 + 0.4 * np.sin(2 * np.pi * t / 7))
# click synth: broadband transient + multipulse (decaying echoes ~4 ms apart, like the nose's internal reflections)
def click(gain=1.0, ipi=0.0042, bright=1.0):
    L = int(0.03 * SR); tt = np.arange(L) / SR; out = np.zeros(L)
    n = rng.normal(size=L)
    band = sosfilt(butter(2, [1500, min(11000, 6000 * bright)], 'bandpass', fs=SR, output='sos'), n)
    for k, a in enumerate((1.0, 0.45, 0.18)):
        i0 = int(k * ipi * SR); seg = band[:L - i0] * np.exp(-tt[:L - i0] * 900)
        out[i0:] += a * seg
    thump = np.sin(2 * np.pi * 420 * tt) * np.exp(-tt * 300) * 0.6
    out += thump
    return out / np.abs(out).max() * gain
EV = json.load(open(f'{B}/partA.mp4.clicks.json')) + json.load(open(f'{B}/partB.mp4.clicks.json'))
for tm, kind in EV:
    g = {'click': 0.22, 'buzz': 0.12, 'coda': 0.17}[kind]
    c = click(g, bright=1.3 if kind == 'buzz' else 1.0); i = int(tm * SR)
    if 0 <= i < N: mix[i:i + len(c)] += c[:N - i]
# the buzz: dense click train (~every 20 ms) once the whale closes in, matching the on-screen strip
for tm in np.arange(F.T0['s11'] + 7.0, F.T1['s11'] - 0.3, 0.02):
    c = click(0.07 * (0.6 + 0.4 * rng.random()), bright=1.4); i = int(tm * SR); mix[i:i + len(c)] += c[:N - i]
# hook: one big click right on the first word, and the title hit
for tm, g in ((F.T0['s01'] + 0.05, 0.45), (F.T0['s08'] + 0.4, 0.4)):
    c = click(g); i = int(tm * SR); mix[i:i + len(c)] += c
i = int((F.T0['s01'] + F.dur['s01'] + 0.3) * SR); L = int(3 * SR); tt = np.arange(L) / SR
mix[i:i + L] += np.sin(2 * np.pi * 44 * tt) * np.exp(-tt * 1.2) * 0.25
# MG head diagram: the click inside the head
for tm, g in ((F.T0['s06'] + 7.6, 0.4),): c = click(g); i = int(tm * SR); mix[i:i + len(c)] += c
# narration with ducking
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{B}/vo/{sid}.wav'); assert sr == SR
    i = int(F.T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.5 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip(t / 0.6, 0, 1) * np.clip((F.END - t) / 1.5, 0, 1)
mix = mix / max(1e-6, np.abs(mix).max()) * 0.89
sf.write(f'{B}/film_audio.wav', mix, SR)
# captions (SRT)
def ts(x):
    h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60; return f'{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)) % 1000:03d}'
out = []; n = 1; CAPS = []
for sid, text in SCENES:
    words = text.replace('...', ',').split(); d = sf.info(f'{B}/vo/{sid}.wav').duration
    chunks = []; cur = []
    for w_ in words:
        cur.append(w_)
        if len(' '.join(cur)) > 38 or w_.endswith(('.', '?', ':')): chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    tot = sum(len(' '.join(c)) for c in chunks); t0 = F.T0[sid]
    for c in chunks:
        dd = d * len(' '.join(c)) / tot
        out.append(f'{n}\n{ts(t0)} --> {ts(t0 + dd - 0.05)}\n{" ".join(c)}\n'); CAPS.append((t0, t0 + dd - 0.05, ' '.join(c))); n += 1; t0 += dd
open(f'{B}/captions.srt', 'w').write('\n'.join(out)); json.dump(CAPS, open(f'{B}/caps.json', 'w'))
print('audio+captions ok', round(F.END, 1), len(EV), 'clicks')
