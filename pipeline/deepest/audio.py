# Ep13 sound mix: deep drone that darkens with depth + water bed + sonar pings + metal creaks (wrecks) + hits (hook, title, bomb, implosion, bag) + narration with ducking
import sys, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/snapdoc/pipeline/deepest')
from script import SCENES
B = '/home/claude/wg'; SR = 24000
TL = json.load(open(f'{B}/timeline.json')); T0, T1, END = TL['T0'], TL['T1'], TL['END']
N = int((END + 0.5) * SR); t = np.arange(N) / SR; rng = np.random.default_rng(0)
def env(a, b, d=2.0): return np.clip((t - a) / d, 0, 1) * np.clip((b - t) / d, 0, 1)
mix = np.zeros(N)
drone = (0.05 * np.sin(2 * np.pi * 41 * t) + 0.026 * np.sin(2 * np.pi * 61.5 * t + 1) + 0.014 * np.sin(2 * np.pi * 82 * t + 2)) * (0.7 + 0.3 * np.sin(2 * np.pi * t / 19))
depthf = np.clip((t - T0['s03']) / (T0['s16'] - T0['s03']), 0, 1)          # sub-bass grows as we descend
drone += depthf * (0.04 * np.sin(2 * np.pi * 30.8 * t) + 0.014 * np.sin(2 * np.pi * 46.2 * t + 0.5))
water = sosfilt(butter(2, [80, 600], 'bandpass', fs=SR, output='sos'), rng.normal(size=N)); water /= np.abs(water).max()
mix += drone * 0.9 + water * 0.03 * (0.6 + 0.4 * np.sin(2 * np.pi * t / 7))
def ping(tm, f=1150, g=0.08):
    i = int(tm * SR); L = int(2.5 * SR)
    if i + L >= N: return
    tt = np.arange(L) / SR; p = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3.2) * g
    p += 0.4 * np.roll(p, int(0.35 * SR)) * (tt > 0.35); mix[i:i + L] += p
for tm in list(np.arange(T0['s02'] + 0.5, T0['s03'], 6.0)) + list(np.arange(T0['s14'], T0['s15'], 7.0)) + list(np.arange(T0['s19'] + 1.0, END - 4, 7.0)):
    ping(tm)
def creak(tm, g=0.05, f0=70):
    i = int(tm * SR); L = int(2.2 * SR)
    if i + L >= N: return
    tt = np.arange(L) / SR; n = sosfilt(butter(2, [f0, f0 * 6], 'bandpass', fs=SR, output='sos'), rng.normal(size=L))
    am = (0.5 + 0.5 * np.sin(2 * np.pi * (9 + 5 * tt) * tt)) * np.sin(np.pi * tt / 2.2) ** 2
    mix[i:i + L] += n / np.abs(n).max() * am * g
for tm in (T0['s03'] + 4, T0['s04'] + 6, T0['s05'] + 3, T0['s13'] + 3, T0['s13'] + 13, T0['s08'] + 5):
    creak(tm)
def hit(tm, g=0.22, f=38):
    i = int(tm * SR); L = int(3 * SR); tt = np.arange(L) / SR
    if i + L < N: mix[i:i + L] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 1.2) * g
TITLE0 = T0['s02'] + sf.info(f'{B}/vo/s02.wav').duration + 0.3
for tm, g in ((T0['s01'] + 0.05, 0.22), (TITLE0, 0.26), (T0['s09'] + 0.2, 0.2), (T0['s13'] + 0.3, 0.16), (T0['s15'] + 0.2, 0.2), (T0['s19'] + 0.2, 0.16)):
    hit(tm, g)
# implosion (Nereus): a sharp low thump + short rumble when "imploded" is said
i = int((T0['s14'] + 13.0) * SR); L = int(2.5 * SR); tt = np.arange(L) / SR
thump = sosfilt(butter(2, 180, 'lowpass', fs=SR, output='sos'), rng.normal(size=L)) * np.exp(-tt * 3.0)
mix[i:i + L] += thump / np.abs(thump).max() * 0.18 + np.sin(2 * np.pi * 32 * tt) * np.exp(-tt * 2) * 0.2
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{B}/vo/{sid}.wav'); assert sr == SR
    i = int(T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.5 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip(t / 0.3, 0, 1) * np.clip((END - t) / 1.5, 0, 1)
mix = mix / max(1e-6, np.abs(mix).max()) * 0.89
sf.write(f'{B}/film_audio.wav', mix, SR); print('audio ok', round(END, 1))
