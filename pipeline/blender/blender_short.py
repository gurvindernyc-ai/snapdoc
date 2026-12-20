# Vertical Short from Blender stills: Ken Burns + marine snow + grain, Ep3 audio (VO + music)
import sys, os, subprocess, math, random
import numpy as np, cv2
sys.path.insert(0, '/home/claude')
import render as R
from render import text_img, sentence_spans, sstep
from make_shorts import caption_imgs, fit

SW, SH, FPS = 1080, 1920, 30
R.W, R.H = SW, SH
SRC = '/home/claude/ep3/Life_at_the_Bottom_of_the_World.mp4'
OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/shorts/short_blender_colonies.mp4'
IMG = '/home/claude/blend/out/{}_final.png'

S05 = dict(start=57.4667, lead=0.8, vo=20.608, text=None)
S06 = dict(start=79.8667, lead=0.8, vo=18.7733, text=None)
import importlib.util as _iu
_sp = _iu.spec_from_file_location('ep3script', '/home/claude/ep3/script.py'); SC = _iu.module_from_spec(_sp); _sp.loader.exec_module(SC)
TXT = dict(SC.SCENES)
t0 = S05['start'] + 0.4
t_end = S06['start'] + S06['lead'] + S06['vo'] + 1.6
T = t_end - t0
spans = []
for d, sid in ((S05, 's05_colonies'), (S06, 's06_chemo')):
    for s, a, b in sentence_spans(TXT[sid], d['vo']):
        spans.append((s, d['start'] + d['lead'] + a - t0, d['start'] + d['lead'] + b - t0))
caps = caption_imgs(spans)

# shot list: (image, start, end, zoom0, zoom1, (cx0, cy0), (cx1, cy1))  centers in source-normalised coords
SH_LIST = [
    ('descent', 0.0, 5.6, 1.00, 1.10, (0.50, 0.50), (0.52, 0.56)),
    ('close', 5.6, 10.6, 1.04, 1.16, (0.50, 0.55), (0.52, 0.48)),
    ('clams', 10.6, 15.2, 1.12, 1.02, (0.50, 0.60), (0.50, 0.55)),
    ('wide', 15.2, 20.8, 1.00, 1.12, (0.50, 0.50), (0.55, 0.58)),
    ('lowangle', 20.8, 26.0, 1.10, 1.00, (0.45, 0.55), (0.55, 0.52)),
    ('hover', 26.0, 31.4, 1.00, 1.10, (0.50, 0.45), (0.46, 0.50)),
    ('close', 31.4, 36.4, 1.35, 1.55, (0.55, 0.30), (0.50, 0.26)),
    ('wide', 36.4, T, 1.18, 1.00, (0.52, 0.55), (0.50, 0.50)),
]
XF = 0.45
src = {n: cv2.imread(IMG.format(n)) for n in set(s[0] for s in SH_LIST)}
for n, im in src.items():
    assert im is not None, n

def view(name, z, cx, cy):
    im = src[name]; h, w = im.shape[:2]
    k = SW / w * z
    M = np.float32([[k, 0, SW / 2 - cx * w * k], [0, k, SH / 2 - cy * h * k]])
    return cv2.warpAffine(im, M, (SW, SH), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

def shot_frame(i, t):
    name, a, b, z0, z1, c0, c1 = SH_LIST[i]
    u = sstep(a, b, t) * 0.7 + (t - a) / (b - a) * 0.3
    u = min(max(u, 0), 1)
    return view(name, z0 + (z1 - z0) * u, c0[0] + (c1[0] - c0[0]) * u, c0[1] + (c1[1] - c0[1]) * u)

# marine snow particles (screen space, 3 depth layers)
rng = np.random.default_rng(3)
NP = 170
P = dict(x=rng.uniform(0, SW, NP), y=rng.uniform(0, SH, NP), z=rng.uniform(0.2, 1.0, NP),
         ph=rng.uniform(0, 6.28, NP))
def snow(fr, t):
    lay = np.zeros((SH // 2, SW // 2), np.uint8)
    for k in range(NP):
        z = P['z'][k]
        x = (P['x'][k] + 14 * math.sin(t * 0.4 + P['ph'][k]) + t * 6 * z) % SW
        y = (P['y'][k] - t * 22 * z) % SH
        r = max(1, int(1 + 2.2 * z))
        cv2.circle(lay, (int(x / 2), int(y / 2)), r, int(70 + 120 * z), -1, cv2.LINE_AA)
    lay = cv2.GaussianBlur(lay, (0, 0), 0.9)
    lay = cv2.resize(lay, (SW, SH), interpolation=cv2.INTER_LINEAR)
    l3 = cv2.merge([lay, lay, lay])
    return cv2.add(fr, (l3 * 0.45).astype(np.uint8))

yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
vig = 1 - 0.55 * (((xx - SW / 2) / (SW * 0.75)) ** 2 + ((yy - SH / 2) / (SH * 0.62)) ** 2)
vig = np.clip(vig, 0.25, 1)
# bottom gradient for caption legibility
grad = np.ones((SH, 1), np.float32)
g0 = 1250
grad[g0:, 0] = 1 - 0.65 * np.clip((np.arange(g0, SH) - g0) / 380, 0, 1)
shade = (vig * grad)[:, :, None]
shade_u8 = None
grains = [rng.normal(0, 5.5, (SH // 2, SW // 2)).astype(np.float32) for _ in range(6)]
grains = [cv2.resize(g, (SW, SH)) for g in grains]

h1 = fit(text_img("LIFE FOUND", "Black", 96, color=(255, 255, 255), display=True))
h2 = fit(text_img("9.5 KM DOWN", "Black", 96, color=(120, 225, 255), display=True))
tag = text_img("3D RECONSTRUCTION  ·  BASED ON NATURE (2025)", "SemiBold", 24, color=(215, 230, 240), spacing=2)
lock = R.brand_lockup()
sub = text_img("Full documentary on the channel", "Regular", 36, color=(205, 228, 240))
depth = text_img("UP TO 9,533 m DEEP", "SemiBold", 34, color=(150, 225, 255), spacing=3)

tmpv = OUT.replace('.mp4', '.v.mp4')
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', tmpv], stdin=subprocess.PIPE)
n = int(T * FPS)
for f in range(n):
    t = f / FPS
    i = max(i for i, s in enumerate(SH_LIST) if s[1] <= t + 1e-6)
    fr = shot_frame(i, t)
    if i + 1 < len(SH_LIST) and t > SH_LIST[i][2] - XF:
        al = sstep(SH_LIST[i][2] - XF, SH_LIST[i][2], t)
        fr = cv2.addWeighted(fr, 1 - al, shot_frame(i + 1, t), al, 0)
    flick = 1 + 0.025 * math.sin(t * 7.1) + 0.015 * math.sin(t * 13.3 + 1)
    fr = snow(fr, t)
    frf = fr.astype(np.float32) * shade * flick + grains[f % 6][:, :, None]
    fr = np.clip(frf, 0, 255).astype(np.uint8)
    a_in = sstep(0, 0.5, t) if t < 1 else 1
    if t < 0.5: fr = (fr * a_in).astype(np.uint8)
    # hook
    ah = 1 - sstep(3.6, 4.2, t)
    if ah > 0:
        R.blend(fr, h1, (SW - h1.shape[1]) // 2, 300, ah * sstep(0.2, 0.6, t))
        R.blend(fr, h2, (SW - h2.shape[1]) // 2, 300 + h1.shape[0] + 8, ah * sstep(0.4, 0.8, t))
    R.blend(fr, tag, (SW - tag.shape[1]) // 2, 150, 0.85 * sstep(0.5, 1.2, t))
    if 15.6 < t < 20.6:
        R.blend(fr, depth, 70, 1180, sstep(15.6, 16.2, t) * (1 - sstep(20.0, 20.6, t)))
    for imgs, a, b in caps:
        if a - 0.05 <= t < b:
            al = sstep(a - 0.05, a + 0.15, t) * (1 - sstep(b - 0.15, b, t))
            y = 1400
            for im in imgs:
                R.blend(fr, im, (SW - im.shape[1]) // 2, y, al); y += im.shape[0] + 8
    ab = sstep(T - 3.2, T - 2.6, t)
    if ab > 0:
        R.blend(fr, lock, (SW - lock.shape[1]) // 2, 1640, ab)
        R.blend(fr, sub, (SW - sub.shape[1]) // 2, 1760, ab)
    if t > T - 0.6:
        fr = (fr * (1 - sstep(T - 0.6, T, t))).astype(np.uint8)
    enc.stdin.write(fr.tobytes())
enc.stdin.close(); enc.wait()
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmpv, '-ss', f'{t0:.3f}', '-t', f'{T:.3f}', '-i', SRC, '-map', '0:v', '-map', '1:a',
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-af', 'afade=t=out:st=%.2f:d=0.8' % (T - 0.8), '-shortest', '-movflags', '+faststart', OUT], check=True)
os.remove(tmpv); print(OUT, round(T, 1), 's')
