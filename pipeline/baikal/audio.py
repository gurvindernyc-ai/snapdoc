import sys, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/baikal')
import film as F
from script import SCENES
SR = 24000
N = int((F.END + 0.5) * SR); mix = np.zeros(N); rng = np.random.default_rng(0)
t = np.arange(N) / SR
# drone: low layered sines with slow swell
drone = (0.05*np.sin(2*np.pi*55*t) + 0.035*np.sin(2*np.pi*82.4*t+1) + 0.02*np.sin(2*np.pi*110.3*t+2)) * (0.7 + 0.3*np.sin(2*np.pi*t/23))
# darker drone in the deep sections
def env(a, b, d=2.0):
    return np.clip((t - a)/d, 0, 1) * np.clip((b - t)/d, 0, 1)
deep = env(F.T0['s08'], F.T1['s13'], 3.0)
drone += deep * (0.04*np.sin(2*np.pi*41.2*t) + 0.015*np.sin(2*np.pi*61.7*t+0.5))
mix += drone * 0.9
# water draining rumble: filtered noise during drain segments
def lowpass(x, a):
    y = np.zeros_like(x); acc = 0.0
    for i in range(0, len(x), 1): pass
    return x
from scipy.signal import butter, sosfilt
noise = rng.normal(size=N)
rumble = sosfilt(butter(4, [40, 300], 'bandpass', fs=SR, output='sos'), noise)
seg = [(0.8, F.T1['s01']-0.6), (F.T0['s03']+5.5, F.T1['s03']), (F.T0['s04']+0.3, F.T0['s04']+4.5), (F.T0['s05']+0.3, F.T0['s05']+9.0),
       (F.T0['s12']+0.3, F.T0['s12']+7.5), (F.T0['s15']+0.5, F.T1['s15']-0.5)]
renv = sum(env(a, b, 0.8) for a, b in seg)
mix += rumble / np.abs(rumble).max() * 0.22 * renv
hiss = sosfilt(butter(2, [800, 4000], 'bandpass', fs=SR, output='sos'), noise)
mix += hiss / np.abs(hiss).max() * 0.035 * renv
# soft sonar pings in the telescope scene (flash moments) and the deepest-point reveal
for a, b in ((F.T0['s11']+2, F.T1['s11']), (F.T0['s12']+6.5, F.T0['s12']+8)):
    for p in np.arange(a, b, 6.0):
        i = int(p*SR); L = int(2.2*SR); tt = np.arange(L)/SR
        ping = np.sin(2*np.pi*1320*tt) * np.exp(-tt*2.8) * 0.05
        mix[i:i+L] += ping[:max(0, min(L, N-i))]
# bubbles in the hydrate scene
for k in range(110):
    p = rng.uniform(F.T0['s08'], F.T1['s08']); i = int(p*SR); L = int(0.06*SR); tt = np.arange(L)/SR
    f0 = rng.uniform(500, 1400); b = np.sin(2*np.pi*(f0 + 3000*tt)*tt) * np.exp(-tt*60) * 0.045
    mix[i:i+L] += b[:max(0, min(L, N-i))]
# ice creaks under the seal scene (low, sparse)
for p in np.arange(F.T0['s07']+1.5, F.T1['s07'], 4.3):
    i = int(p*SR); L = int(0.9*SR); tt = np.arange(L)/SR
    cr = np.sin(2*np.pi*(180 - 90*tt)*tt) * np.exp(-tt*4) * 0.05 * (1 + 0.5*np.sin(2*np.pi*23*tt))
    mix[i:i+L] += cr[:max(0, min(L, N-i))]
# title hit
i = int(F.T1['s01']*SR); L = int(3*SR); tt = np.arange(L)/SR
mix[i:i+L] += (np.sin(2*np.pi*48*tt) * np.exp(-tt*1.2) * 0.25)
# narration with ducking
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'/home/claude/bk/vo/{sid}.wav'); assert sr == SR
    i = int(F.T0[sid]*SR); vo[i:i+len(a)] += a[:N-i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4*SR))/int(0.4*SR), 'same')
mix = mix * (1 - 0.45*np.clip(venv*3, 0, 1)) + vo * 0.95
mix *= np.clip(t/0.6, 0, 1) * np.clip((F.END - t)/1.5, 0, 1)
mix = mix / max(1e-6, np.abs(mix).max()) * 0.89
sf.write('/home/claude/bk/film_audio.wav', mix, SR)
# captions
def ts(x):
    h = int(x//3600); m = int(x%3600//60); s = x%60; return f'{h:02d}:{m:02d}:{int(s):02d},{int(round((s-int(s))*1000)):03d}'
out = []; n = 1
for sid, text in SCENES:
    words = text.replace('...', ',').split(); d = sf.info(f'/home/claude/bk/vo/{sid}.wav').duration
    chunks = []; cur = []
    for w_ in words:
        cur.append(w_)
        if len(' '.join(cur)) > 38 or w_.endswith(('.', '?', ':')): chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    tot = sum(len(' '.join(c)) for c in chunks); t0 = F.T0[sid]
    for c in chunks:
        dd = d * len(' '.join(c)) / tot
        out.append(f'{n}\n{ts(t0)} --> {ts(t0+dd-0.05)}\n{" ".join(c)}\n'); n += 1; t0 += dd
open('/home/claude/bk/captions.srt', 'w').write('\n'.join(out))
print('audio+captions ok', round(F.END, 1))
