import sys, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/congo')
import film as F
from script import SCENES
from scipy.signal import butter, sosfilt
CG = '/home/claude/cg'
SR = 24000
N = int((F.END + 0.5) * SR); mix = np.zeros(N); rng = np.random.default_rng(0)
t = np.arange(N) / SR
def env(a, b, d=2.0): return np.clip((t - a) / d, 0, 1) * np.clip((b - t) / d, 0, 1)
# low drone, darker and lower once we go under the sea
drone = (0.05 * np.sin(2 * np.pi * 55 * t) + 0.03 * np.sin(2 * np.pi * 82.4 * t + 1) + 0.018 * np.sin(2 * np.pi * 110.3 * t + 2)) * (0.7 + 0.3 * np.sin(2 * np.pi * t / 23))
deep = env(F.T0['s10'], F.T1['s15'], 3.0)
drone += deep * (0.045 * np.sin(2 * np.pi * 38.9 * t) + 0.015 * np.sin(2 * np.pi * 58.3 * t + 0.5))
mix += drone * 0.9
noise = rng.normal(size=N)
# river roar (white water) where the river is full
roar = sosfilt(butter(4, [120, 2500], 'bandpass', fs=SR, output='sos'), noise); roar /= np.abs(roar).max()
renv = env(F.T0['s02'], F.T0['s04'] + 3.0, 1.5)
mix += roar * 0.07 * renv
# draining rumble during drain segments
rumble = sosfilt(butter(4, [40, 300], 'bandpass', fs=SR, output='sos'), noise); rumble /= np.abs(rumble).max()
seg = [(0.8, F.T1['s01'] - 0.4), (F.T0['s04'] + 1.5, F.T0['s04'] + 9.5), (F.T0['s05'] + 2.0, F.T0['s05'] + 14.0),
       (F.T0['s09'] + 6.0, F.T0['s09'] + 13.0), (F.T0['s10'] + 0.5, F.T0['s10'] + 9.5), (F.T0['s16'] + 0.5, F.T1['s16'] - 1.0)]
denv = sum(env(a, b, 0.8) for a, b in seg)
mix += rumble * 0.22 * denv
# turbulent water + bubbles under the blind-fish scene
turb = sosfilt(butter(2, [200, 1200], 'bandpass', fs=SR, output='sos'), noise); turb /= np.abs(turb).max()
mix += turb * 0.05 * env(F.T0['s07'], F.T1['s08'], 1.0) * (0.6 + 0.4 * np.sin(2 * np.pi * t / 3.1))
for k in range(90):
    p = rng.uniform(F.T0['s07'], F.T1['s08']); i = int(p * SR); L = int(0.06 * SR); tt = np.arange(L) / SR
    f0 = rng.uniform(500, 1400); b = np.sin(2 * np.pi * (f0 + 3000 * tt) * tt) * np.exp(-tt * 60) * 0.04
    mix[i:i + L] += b[:max(0, min(L, N - i))]
# the avalanche: a long rising low rumble while the front runs; hard hits at the two cable breaks
aenv = env(F.T0['s11'] + 9.0, F.T0['s12'] + 18.0, 2.0) * np.clip((t - F.T0['s11'] - 9.0) / 25.0, 0.2, 1.0)
av = sosfilt(butter(4, [25, 180], 'bandpass', fs=SR, output='sos'), rng.normal(size=N)); av /= np.abs(av).max()
mix += av * 0.35 * aenv
for p in (F.T0['s12'] + 0.5, F.T0['s12'] + 7.0):
    i = int(p * SR); L = int(1.6 * SR); tt = np.arange(L) / SR
    hit = (np.sin(2 * np.pi * 52 * tt) * 0.3 + rng.normal(size=L) * 0.08) * np.exp(-tt * 3.0)
    mix[i:i + L] += hit[:max(0, min(L, N - i))]
# sonar pings at the deepest reach and in the clam scene
for a, b in ((F.T0['s05'] + 16.0, F.T0['s05'] + 22.0), (F.T0['s14'] + 1.0, F.T1['s14'])):
    for p in np.arange(a, b, 6.0):
        i = int(p * SR); L = int(2.2 * SR); tt = np.arange(L) / SR
        ping = np.sin(2 * np.pi * 1320 * tt) * np.exp(-tt * 2.8) * 0.05
        mix[i:i + L] += ping[:max(0, min(L, N - i))]
# title hit
i = int(F.T1['s01'] * SR); L = int(3 * SR); tt = np.arange(L) / SR
mix[i:i + L] += (np.sin(2 * np.pi * 48 * tt) * np.exp(-tt * 1.2) * 0.25)
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{CG}/vo/{sid}.wav'); assert sr == SR
    i = int(F.T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.45 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip(t / 0.6, 0, 1) * np.clip((F.END - t) / 1.5, 0, 1)
mix = mix / max(1e-6, np.abs(mix).max()) * 0.89
sf.write(f'{CG}/film_audio.wav', mix, SR)
def ts(x):
    h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60; return f'{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)) % 1000:03d}'
out = []; n = 1
for sid, text in SCENES:
    words = text.split(); d = sf.info(f'{CG}/vo/{sid}.wav').duration
    chunks = []; cur = []
    for w_ in words:
        cur.append(w_)
        if len(' '.join(cur)) > 38 or w_.endswith(('.', '?', ':')): chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    tot = sum(len(' '.join(c)) for c in chunks); t0 = F.T0[sid]
    for c in chunks:
        dd = d * len(' '.join(c)) / tot
        out.append(f'{n}\n{ts(t0)} --> {ts(t0 + dd - 0.05)}\n{" ".join(c)}\n'); n += 1; t0 += dd
open(f'{CG}/captions.srt', 'w').write('\n'.join(out))
print('audio+captions ok', round(F.END, 1))
