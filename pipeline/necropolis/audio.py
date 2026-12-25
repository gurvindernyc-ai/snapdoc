# Ep11 sound mix: deep drone + water bed + submersible hum (descent) + soft sonar pings + title/reveal hits + narration with ducking
import sys, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/snapdoc/pipeline/necropolis')
from script import SCENES
B = '/home/claude/wg'; SR = 24000
TL = json.load(open(f'{B}/timeline.json')); T0, T1, END = TL['T0'], TL['T1'], TL['END']
N = int((END + 0.5) * SR); t = np.arange(N) / SR; rng = np.random.default_rng(0)
def env(a, b, d=2.0): return np.clip((t - a) / d, 0, 1) * np.clip((b - t) / d, 0, 1)
mix = np.zeros(N)
drone = (0.05 * np.sin(2 * np.pi * 41 * t) + 0.026 * np.sin(2 * np.pi * 61.5 * t + 1) + 0.014 * np.sin(2 * np.pi * 82 * t + 2)) * (0.7 + 0.3 * np.sin(2 * np.pi * t / 19))
deep = env(T0['s01'], T0['s04'], 2.0) + env(T0['s07'], T0['s14'], 3.0) + env(T0['s20'], END, 3.0)
drone += np.clip(deep, 0, 1) * (0.034 * np.sin(2 * np.pi * 30.8 * t) + 0.012 * np.sin(2 * np.pi * 46.2 * t + 0.5))
water = sosfilt(butter(2, [80, 600], 'bandpass', fs=SR, output='sos'), rng.normal(size=N)); water /= np.abs(water).max()
hum = sosfilt(butter(2, [90, 260], 'bandpass', fs=SR, output='sos'), rng.normal(size=N)); hum /= np.abs(hum).max()
mix += drone * 0.9 + water * 0.03 * (0.6 + 0.4 * np.sin(2 * np.pi * t / 7))
mix += (hum * 0.05 + 0.02 * np.sin(2 * np.pi * 118 * t)) * env(T0['s02'], T1['s02'], 1.5)          # submersible thrusters during the descent
def ping(tm, f=1150, g=0.09):
    i = int(tm * SR); L = int(2.5 * SR)
    if i + L >= N: return
    tt = np.arange(L) / SR; p = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3.2) * g
    p += 0.4 * np.roll(p, int(0.35 * SR)) * (tt > 0.35)          # one faint echo
    mix[i:i + L] += p
for tm in list(np.arange(T0['s01'] + 0.3, T0['s03'], 6.5)) + list(np.arange(T0['s07'], T0['s08'], 5.0)) + list(np.arange(T0['s20'] + 1.0, END - 4, 7.0)):
    ping(tm)
for tm, g in ((T0['s03'] + 10.8, 0.26), (T0['s08'] + 0.2, 0.18), (T0['s14'] + 11.5, 0.16), (T0['s16'] + 5.0, 0.2)):   # title, "still being eaten", new species, oldest date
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
