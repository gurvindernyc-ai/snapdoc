# Ep12 sound mix: deep drone that darkens with depth + water bed + soft sonar pings + hits (title, 53 months, 5,718, +1,812 m) + narration with ducking
import sys, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/snapdoc/pipeline/octopus')
from script import SCENES
B = '/home/claude/wg'; SR = 24000
TL = json.load(open(f'{B}/timeline.json')); T0, T1, END = TL['T0'], TL['T1'], TL['END']
N = int((END + 0.5) * SR); t = np.arange(N) / SR; rng = np.random.default_rng(0)
def env(a, b, d=2.0): return np.clip((t - a) / d, 0, 1) * np.clip((b - t) / d, 0, 1)
mix = np.zeros(N)
drone = (0.05 * np.sin(2 * np.pi * 41 * t) + 0.026 * np.sin(2 * np.pi * 61.5 * t + 1) + 0.014 * np.sin(2 * np.pi * 82 * t + 2)) * (0.7 + 0.3 * np.sin(2 * np.pi * t / 19))
deep = env(T0['s01'], T0['s02'], 2.0) + env(T0['s11'], T0['s13'], 3.0) + env(T0['s14'], END, 3.0)          # extra sub-bass in the deepest scenes
drone += np.clip(deep, 0, 1) * (0.034 * np.sin(2 * np.pi * 30.8 * t) + 0.012 * np.sin(2 * np.pi * 46.2 * t + 0.5))
shallow = env(T0['s03'], T1['s03'], 1.5)                                                                      # brighter, airy bed near the surface
water = sosfilt(butter(2, [80, 600], 'bandpass', fs=SR, output='sos'), rng.normal(size=N)); water /= np.abs(water).max()
hiss = sosfilt(butter(2, [600, 3000], 'bandpass', fs=SR, output='sos'), rng.normal(size=N)); hiss /= np.abs(hiss).max()
mix += drone * 0.9 * (1 - 0.6 * shallow) + water * 0.03 * (0.6 + 0.4 * np.sin(2 * np.pi * t / 7)) + hiss * 0.012 * shallow
def ping(tm, f=1150, g=0.09):
    i = int(tm * SR); L = int(2.5 * SR)
    if i + L >= N: return
    tt = np.arange(L) / SR; p = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3.2) * g
    p += 0.4 * np.roll(p, int(0.35 * SR)) * (tt > 0.35)
    mix[i:i + L] += p
for tm in list(np.arange(T0['s01'] + 0.3, T0['s02'], 5.5)) + list(np.arange(T0['s08'], T0['s09'], 6.0)) + list(np.arange(T0['s15'], T0['s16'], 6.5)) + list(np.arange(T0['s18'] + 1.0, END - 4, 7.0)):
    ping(tm)
TITLE0 = T0['s02'] + sf.info(f'{B}/vo/s02.wav').duration + 0.3
for tm, g in ((T0['s01'] + 0.05, 0.2), (TITLE0, 0.26), (T0['s06'] + 0.3, 0.2), (T0['s09'] + 0.4, 0.16), (T0['s16'] + 1.0, 0.2)):
    i = int(tm * SR); L = int(3 * SR); tt = np.arange(L) / SR
    mix[i:i + L] += np.sin(2 * np.pi * 38 * tt) * np.exp(-tt * 1.2) * g
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{B}/vo/{sid}.wav'); assert sr == SR
    i = int(T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.5 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip(t / 0.6, 0, 1) * np.clip((END - t) / 1.5, 0, 1)
mix = mix / max(1e-6, np.abs(mix).max()) * 0.89
sf.write(f'{B}/film_audio.wav', mix, SR); print('audio ok', round(END, 1))
