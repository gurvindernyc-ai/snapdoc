# Ep10 sound mix: deep drone + water bed + illustrative beaked-whale pulses (FM upsweeps slowed into human hearing,
# synced to the on-screen spectrogram ticks) + narration with ducking -> film_audio.wav
import sys, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/snapdoc/pipeline/beaked')
from script import SCENES
B = '/home/claude/bw'; SR = 24000
TL = json.load(open(f'{B}/timeline.json')); T0, T1, END = TL['T0'], TL['T1'], TL['END']
N = int((END + 0.5) * SR); t = np.arange(N) / SR; rng = np.random.default_rng(0)
def env(a, b, d=2.0): return np.clip((t - a) / d, 0, 1) * np.clip((b - t) / d, 0, 1)
mix = np.zeros(N)
drone = (0.05 * np.sin(2 * np.pi * 46 * t) + 0.028 * np.sin(2 * np.pi * 69.3 * t + 1) + 0.016 * np.sin(2 * np.pi * 92.5 * t + 2)) * (0.7 + 0.3 * np.sin(2 * np.pi * t / 17))
deep = env(T0['s01'], T0['s04'], 2.0) + env(T0['s06'], T0['s11'], 3.0) + env(T0['s19'], END, 3.0)
drone += np.clip(deep, 0, 1) * (0.035 * np.sin(2 * np.pi * 34.6 * t) + 0.012 * np.sin(2 * np.pi * 51.9 * t + 0.5))
noise = rng.normal(size=N)
water = sosfilt(butter(2, [80, 600], 'bandpass', fs=SR, output='sos'), noise); water /= np.abs(water).max()
surf = sosfilt(butter(2, [300, 2500], 'bandpass', fs=SR, output='sos'), rng.normal(size=N)); surf /= np.abs(surf).max()
mix += drone * 0.9 + water * 0.03 * (0.6 + 0.4 * np.sin(2 * np.pi * t / 7))
mix += surf * 0.025 * env(T0['s14'], T0['s17'], 2.0) * (0.5 + 0.5 * np.sin(2 * np.pi * t / 3.1))   # surface wash during the search scenes
def pulse(f0, f1, dur=0.006, gain=0.2):
    L = int(dur * SR); tt = np.arange(L) / SR
    ph = 2 * np.pi * (f0 * tt + (f1 - f0) * tt ** 2 / (2 * dur))
    e = np.sin(np.pi * tt / dur) ** 2
    return np.sin(ph) * e * gain
for tm, kind in json.load(open(f'{B}/clicks.json')):
    p = pulse(1800, 4200, 0.006, 0.20) if kind == 'bw43' else pulse(1500, 4600, 0.007, 0.16)
    tail = np.convolve(p, np.exp(-np.arange(int(0.03 * SR)) / (0.006 * SR)) * 0.05)[:len(p) + int(0.03 * SR)]
    i = int(tm * SR)
    if 0 <= i < N - len(tail): mix[i:i + len(tail)] += tail[:N - i] + np.pad(p, (0, len(tail) - len(p)))
# title hit and DNA reveal hit
for tm, g in ((T0['s03'] + 9.6, 0.25), (T0['s17'] + 4.6, 0.2)):
    i = int(tm * SR); L = int(3 * SR); tt = np.arange(L) / SR
    mix[i:i + L] += np.sin(2 * np.pi * 41 * tt) * np.exp(-tt * 1.2) * g
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{B}/vo/{sid}.wav'); assert sr == SR
    i = int(T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.5 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip(t / 0.6, 0, 1) * np.clip((END - t) / 1.5, 0, 1)
mix = mix / max(1e-6, np.abs(mix).max()) * 0.89
sf.write(f'{B}/film_audio.wav', mix, SR); print('audio ok', round(END, 1))
