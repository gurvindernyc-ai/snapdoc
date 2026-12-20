# Generic vertical Short from Blender stills + narration + synth bed
import sys, os, subprocess, math, json
import numpy as np, cv2, soundfile as sf
sys.path.insert(0, '/home/claude')
import render as R
from render import text_img, sentence_spans, sstep
from make_shorts import caption_imgs, fit
from scipy.signal import fftconvolve

SW, SH, FPS = 1080, 1920, 30
R.W, R.H = SW, SH
cfg = json.load(open(sys.argv[1]))
OUT = cfg['out']; LEAD = 0.6
vo, sr = sf.read(cfg['vo']); vo = vo if vo.ndim == 1 else vo.mean(1)
VO_T = len(vo) / sr
T = LEAD + VO_T + 2.4
spans = [(s, LEAD + a, LEAD + b) for s, a, b in sentence_spans(cfg['text'], VO_T)]
caps = caption_imgs(spans)
SHOTS = cfg['shots']; SHOTS[-1][2] = T
XF = 0.45
class Clip:
    def __init__(self, path):
        self.cap = cv2.VideoCapture(path); self.k = -1; self.fr = None
    def get(self, k):
        while self.k < k:
            ok, f = self.cap.read()
            if not ok: break
            self.fr = f; self.k += 1
        return self.fr
clips = {}
def shot_frame(i, t):
    p, a, b = SHOTS[i][:3]
    key = (i, p)
    if key not in clips: clips[key] = Clip(p)
    u = t - a + (XF if i > 0 else 0)
    return clips[key].get(max(0, int(round(u * FPS)))).copy()
rng = np.random.default_rng(5); NP = 90
P = dict(x=rng.uniform(0, SW, NP), y=rng.uniform(0, SH, NP), z=rng.uniform(0.2, 1, NP), ph=rng.uniform(0, 6.28, NP))
def snow(fr, t):
    lay = np.zeros((SH // 2, SW // 2), np.uint8)
    for k in range(NP):
        z = P['z'][k]
        x = (P['x'][k] + 14 * math.sin(t * 0.4 + P['ph'][k]) + t * 6 * z) % SW
        y = (P['y'][k] - t * 22 * z) % SH
        cv2.circle(lay, (int(x / 2), int(y / 2)), max(1, int(1 + 2.2 * z)), int(70 + 120 * z), -1, cv2.LINE_AA)
    lay = cv2.resize(cv2.GaussianBlur(lay, (0, 0), 0.9), (SW, SH))
    return cv2.add(fr, (cv2.merge([lay, lay, lay]) * 0.28).astype(np.uint8))

yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
vig = np.clip(1 - 0.55 * (((xx - SW / 2) / (SW * 0.75)) ** 2 + ((yy - SH / 2) / (SH * 0.62)) ** 2), 0.25, 1)
grad = np.ones((SH, 1), np.float32); g0 = 1250
grad[g0:, 0] = 1 - 0.65 * np.clip((np.arange(g0, SH) - g0) / 380, 0, 1)
shade = (vig * grad)[:, :, None]
grains = [cv2.resize(rng.normal(0, 3.0, (SH // 2, SW // 2)).astype(np.float32), (SW, SH)) for _ in range(6)]

h1 = fit(text_img(cfg['hook'][0] or ' ', "Black", 96, color=(255, 255, 255), display=True))
h2 = fit(text_img(cfg['hook'][1] or ' ', "Black", 96, color=(120, 225, 255), display=True))
tag = text_img(cfg['tag'], "SemiBold", 24, color=(215, 230, 240), spacing=2)
lock = R.brand_lockup(); sub = text_img("Full documentaries on the channel", "Regular", 36, color=(205, 228, 240))
labels = []
for L in cfg.get('labels', []):
    big = text_img(L['big'], "Black", 92, color=(120, 225, 255), display=True)
    small = text_img(L['small'], "SemiBold", 32, color=(225, 235, 245), spacing=2)
    labels.append((big, small, L['t0'], L['t1'], L.get('y', 980)))

tmpv = OUT.replace('.mp4', '.v.mp4')
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', tmpv], stdin=subprocess.PIPE)
for f in range(int(T * FPS)):
    t = f / FPS
    i = max(i for i, s in enumerate(SHOTS) if s[1] <= t + 1e-6)
    fr = shot_frame(i, t)
    if i + 1 < len(SHOTS) and t > SHOTS[i][2] - XF:
        al = sstep(SHOTS[i][2] - XF, SHOTS[i][2], t); fr = cv2.addWeighted(fr, 1 - al, shot_frame(i + 1, t), al, 0)
    if cfg.get('snow', True): fr = snow(fr, t)
    flick = (1 + 0.025 * math.sin(t * 7.1) + 0.015 * math.sin(t * 13.3 + 1)) if cfg.get('flicker', True) else 1.0
    fr = np.clip(fr.astype(np.float32) * shade * flick + grains[f % 6][:, :, None], 0, 255).astype(np.uint8)
    if t < 0.5: fr = (fr * sstep(0, 0.5, t)).astype(np.uint8)
    ah = (1 - sstep(3.6, 4.2, t)) if cfg['hook'][0] else 0
    if ah > 0:
        R.blend(fr, h1, (SW - h1.shape[1]) // 2, 300, ah * sstep(0.2, 0.6, t))
        R.blend(fr, h2, (SW - h2.shape[1]) // 2, 300 + h1.shape[0] + 8, ah * sstep(0.4, 0.8, t))
    R.blend(fr, tag, (SW - tag.shape[1]) // 2, 150, 0.85 * sstep(0.5, 1.2, t))
    for big, small, a, b, ly in labels:
        al = sstep(a, a + 0.5, t) * (1 - sstep(b - 0.5, b, t))
        if al > 0:
            bw = max(big.shape[1], small.shape[1]) + 90; bh = big.shape[0] + small.shape[0] + 60
            x0, y0 = (SW - bw) // 2, ly - 25
            roi = fr[y0:y0 + bh, x0:x0 + bw]
            fr[y0:y0 + bh, x0:x0 + bw] = (roi * (1 - 0.55 * al)).astype(np.uint8)
            R.blend(fr, big, (SW - big.shape[1]) // 2, ly, al)
            R.blend(fr, small, (SW - small.shape[1]) // 2, ly + big.shape[0] + 10, al)
    for imgs, a, b in caps:
        if a - 0.05 <= t < b:
            al = sstep(a - 0.05, a + 0.15, t) * (1 - sstep(b - 0.15, b, t)); y = 1400
            for im in imgs:
                R.blend(fr, im, (SW - im.shape[1]) // 2, y, al); y += im.shape[0] + 8
    ab = sstep(T - 3.0, T - 2.4, t)
    if ab > 0:
        R.blend(fr, lock, (SW - lock.shape[1]) // 2, 1640, ab); R.blend(fr, sub, (SW - sub.shape[1]) // 2, 1760, ab)
    if t > T - 0.6: fr = (fr * (1 - sstep(T - 0.6, T, t))).astype(np.uint8)
    enc.stdin.write(fr.tobytes())
enc.stdin.close(); enc.wait()

# audio: narration over a dark ambient bed
AR = 48000; n = int(T * AR); tt = np.arange(n) / AR
v48 = np.interp(np.arange(int(len(vo) * AR / sr)) / AR, np.arange(len(vo)) / sr, vo)
voice = np.zeros(n); s0 = int(LEAD * AR); voice[s0:s0 + len(v48)] = v48[:n - s0]
root = cfg.get('root', 36)
def hz(m): return 440 * 2 ** ((m - 69) / 12)
bed = np.zeros(n)
for k, m in enumerate([root, root + 7, root + 12, root + 15, root + 19]):
    amp = [0.30, 0.18, 0.14, 0.09, 0.06][k]
    lfo = 0.6 + 0.4 * np.sin(2 * np.pi * (0.05 + 0.02 * k) * tt + k)
    bed += amp * lfo * (np.sin(2 * np.pi * hz(m) * tt) + 0.3 * np.sin(2 * np.pi * hz(m) * 2.003 * tt))
noise = rng.normal(0, 1, n); kern = np.exp(-np.arange(2400) / 300.0); kern /= kern.sum()
bed += 0.05 * fftconvolve(noise, kern)[:n]
boom = np.zeros(n); bl = int(2.5 * AR); boom[:bl] = np.sin(2 * np.pi * 42 * tt[:bl]) * np.exp(-tt[:bl] * 1.6) * 0.9
bed = bed * np.clip(tt / 2.0, 0, 1) * np.clip((T - tt) / 2.0, 0, 1)
env = np.convolve(np.abs(voice), np.ones(2400) / 2400, 'same'); duck = 1 - 0.65 * np.clip(env / (env.max() * 0.25 + 1e-9), 0, 1)
mix = voice * 1.0 + bed * 0.16 * duck + boom * 0.5
mix /= np.abs(mix).max() * 1.05
sf.write(OUT + '.wav', np.stack([mix, mix], 1), AR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmpv, '-i', OUT + '.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest', '-movflags', '+faststart', OUT], check=True)
os.remove(tmpv); os.remove(OUT + '.wav'); print(OUT, round(T, 1))
