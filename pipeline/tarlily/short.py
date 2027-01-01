# Hadal Stories S33 "They Went Looking for a Shipwreck 2 km Down. It Was Made of Asphalt" - vertical Short (1080x1920, 30 fps).
# Sidescan-style illustration (from a top-down 3D render) + Blender 3D shots (labelled reconstructions, simplified models),
# bm_george narration, sound design, burned captions. Facts: research.md (2026-12-31 table, re-checked 2027-01-01 against
# the NOAA EX1402L3 Dive 12 summary).
import sys, os, json, math, subprocess, numpy as np, cv2, soundfile as sf
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/snapdoc/pipeline')
import render as R
from render import text_img
import importlib.util as _iu
_sp = _iu.spec_from_file_location('tl_script', '/home/claude/snapdoc/pipeline/tarlily/script.py'); _m = _iu.module_from_spec(_sp); _sp.loader.exec_module(_m)
SCENES, CAPTXT = _m.SCENES, _m.CAPTXT
SW, SH, FPS = 1080, 1920, 30; R.W, R.H = SW, SH
B = '/home/claude/yt'; OUT = '/home/claude/snapdoc/media/s33_tar_lily.mp4'
GAP = 0.3; t = 0.3; T0 = {}; T1 = {}
for sid, _ in SCENES:
    d = sf.info(f'{B}/vo/{sid}.wav').duration; T0[sid] = t; T1[sid] = t + d; t += d + GAP
END = T1['t6'] + 2.0; NFR = int(END * FPS)
def at(sid, word):
    txt = dict(SCENES)[sid]; return T0[sid] + (T1[sid] - T0[sid]) * txt.index(word) / len(txt)
A1 = at('t1', 'Sixty'); A1b = at('t1', 'in two'); A2 = at('t2', 'Within'); A3 = at('t3', 'Tar rising'); A3b = at('t3', 'curved')
A4 = at('t4', 'Tube'); A5 = at('t5', 'Another')
SEG = [('sonar', 0.0, T0['t2'] - 0.05), ('descent', T0['t2'] - 0.05, T0['t3'] - 0.05), ('reveal', T0['t3'] - 0.05, T0['t4'] - 0.05),
       ('worms', T0['t4'] - 0.05, T0['t5'] - 0.05), ('pair', T0['t5'] - 0.05, T0['t6'] - 0.05), ('end', T0['t6'] - 0.05, END)]
print('END', round(END, 2), [(n, round(a, 2), round(b, 2)) for n, a, b in SEG])
TEST = os.environ.get('TEST')
GAMMA = {'descent': 1.25, 'reveal': 1.2, 'worms': 1.1, 'pair': 1.45}
NRAW = 28
CROP = {'pair': 'crop=iw*0.7:ih*0.7:iw*0.15:ih*0.2,'}
def clip(shot, dur, rev=False):
    raw = NRAW / 6.0; k = (dur + 0.6) / raw; tag = shot + ('_rev' if rev else '')
    vf = f'{CROP.get(shot, "")}setpts={k:.3f}*PTS,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale={SW}:{SH}:flags=lanczos,unsharp=5:5:0.5,eq=contrast=1.06:saturation=1.08:gamma={GAMMA[shot]},format=bgr24'
    if rev: vf = 'reverse,' + vf
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '6', '-i', f'{B}/anim/{shot}/%04d.jpg', '-vf', vf,
                    '-f', 'rawvideo', '-pix_fmt', 'bgr24', f'{B}/anim/{tag}.raw'], check=True)
    return np.memmap(f'{B}/anim/{tag}.raw', np.uint8, 'r').reshape(-1, SH, SW, 3)
DUR = {n: b - a for n, a, b in SEG}
if os.environ.get('NOCLIP'):
    CL = {n: np.zeros((2, SH, SW, 3), np.uint8) + 25 for n in ('descent', 'reveal', 'worms', 'pair', 'end')}
else:
    CL = {'descent': clip('descent', DUR['descent']), 'reveal': clip('reveal', DUR['reveal']), 'worms': clip('worms', DUR['worms']),
          'pair': clip('pair', DUR['pair']), 'end': clip('descent', DUR['end'], rev=True)}
def ss(a, b, x): return R.sstep(a, b, x)
# ---------- sidescan-style illustration (made from the top-down render; NOT the real sonar record) ----------
raw = cv2.imread(f'{B}/anim/sonar/0001.jpg', cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255
raw = cv2.resize(raw, (SW, SH))
rng0 = np.random.default_rng(3)
son = cv2.GaussianBlur(raw, (0, 0), 10) * 1.6
son = son * (0.75 + 0.5 * rng0.random((SH, SW)).astype(np.float32))                       # speckle
son = cv2.GaussianBlur(son, (0, 0), 1.5)
son += np.clip(cv2.resize(rng0.random((SH // 24, SW // 3)).astype(np.float32), (SW, SH)), 0, 1) * 0.08   # along-track striping
son = np.clip(son, 0, 1)
lut = np.zeros((256, 3), np.float32)
for i in range(256):
    v = i / 255; lut[i] = (np.clip(v * 0.55, 0, 1) * 255 * 0.35, np.clip(v * 1.2, 0, 1) * 255 * 0.78, np.clip(v * 1.6, 0, 1) * 255)   # BGR amber
SON = lut[(son * 255).astype(np.uint8)].astype(np.uint8)
ys_, xs_ = np.where(raw > 0.45)                                                          # where the bright targets are
TGT_Y0, TGT_Y1 = int(np.percentile(ys_, 2)), int(np.percentile(ys_, 98)); TGT_X = int(np.median(xs_))
def sonar_frame(tt):
    sweep = (0.7 + 0.3 * ss(0.0, 1.0, tt)) * SH            # waterfall display fills from the top (half drawn on the first frame)
    z = 0.74 * (1.0 + 0.06 * tt / max(1e-3, DUR['sonar'])); DY = 160
    M = cv2.getRotationMatrix2D((SW / 2, SH / 2), 0, z); M[1, 2] += DY; fr = cv2.warpAffine(SON, M, (SW, SH), borderMode=cv2.BORDER_REFLECT)
    def yp(y): return int((y - SH / 2) * z + SH / 2 + DY)
    def xp(x): return int((x - SW / 2) * z + SW / 2)
    top = yp(0) + 2
    if top > 0: fr[:top] = cv2.resize(SON[10:150], (SW, top))          # plain seabed above the image
    fr[int(sweep):] = (fr[int(sweep):] * 0.08).astype(np.uint8)
    if sweep < SH: cv2.line(fr, (0, int(sweep)), (SW, int(sweep)), (120, 220, 255), 3)
    for x in range(60, SW, 160): cv2.line(fr, (x, 0), (x, SH), (40, 70, 90), 1)
    b = ss(A1 - 0.2, A1 + 0.3, tt)                         # ~60 m bracket along the target
    if b > 0:
        x = xp(TGT_X) + 260; y0 = yp(TGT_Y0); y1 = yp(TGT_Y1)
        col = tuple(int(c * b) for c in (120, 220, 255))
        cv2.line(fr, (x, y0), (x, y1), col, 4); cv2.line(fr, (x - 20, y0), (x + 20, y0), col, 4); cv2.line(fr, (x - 20, y1), (x + 20, y1), col, 4)
        im = text_img('≈ 60 m', 'Black', 64, color=(255, 220, 120), display=True); R.blend(fr, im, x - im.shape[1] - 30, (y0 + y1) // 2 - im.shape[0] // 2, b)
    c2 = ss(A1b, A1b + 0.3, tt)
    if c2 > 0:
        for k, (yy_, lab_) in enumerate(((TGT_Y0 + 180, 'PIECE 1'), (TGT_Y1 - 250, 'PIECE 2'))):
            im = text_img(lab_, 'Bold', 44, color=(255, 255, 255)); R.blend(fr, im, xp(TGT_X) - 420, yp(yy_), c2)
    R.blend(fr, SONTAG, 40, 60); R.blend(fr, SONLAB, (SW - SONLAB.shape[1]) // 2, SH - 330)
    return fr
# ---------- overlays ----------
def fit(im, maxw=1000):
    if im.shape[1] <= maxw: return im
    k = maxw / im.shape[1]; return cv2.resize(im, (maxw, int(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
H1 = fit(text_img('ON SONAR:', 'Black', 92, display=True)); H2 = fit(text_img('A SHIPWRECK?', 'Black', 140, color=(255, 200, 120), display=True))
SONTAG = text_img('SIDESCAN TARGET · GULF OF MEXICO', 'SemiBold', 30, color=(160, 225, 255), spacing=2)
SONLAB = text_img('ILLUSTRATION OF A SIDESCAN IMAGE · NOT THE REAL RECORD', 'Medium', 22, color=(210, 220, 230))
RECON = text_img('3D RECONSTRUCTION · NOT REAL FOOTAGE · SIMPLIFIED MODELS', 'Medium', 22, color=(210, 220, 230))
LOCK = R.brand_lockup(); SUBL = text_img('Full documentaries on the channel', 'Regular', 34, color=(205, 228, 240))
def lab(big, small, a, b, y=980, col=(120, 225, 255)):
    return (fit(text_img(big, 'Black', 80, color=col, display=True), 980), fit(text_img(small, 'SemiBold', 30, color=(225, 235, 245), spacing=2), 980), a, b, y)
LABELS = [lab('APRIL 2014', 'NOAA ROBOT DEEP DISCOVERER · 1,930 m DOWN', T0['t2'] + 0.2, A2 - 0.05, y=330),
          lab('NOT MADE BY PEOPLE', 'CLEAR "WITHIN MINUTES" · NOAA DIVE SUMMARY', A2 + 0.2, T1['t2'] + 0.2, col=(255, 255, 255), y=330),
          lab('ASPHALT', 'A FLOWER OF TAR ON THE SEAFLOOR', T0['t3'] + 0.9, A3 - 0.05, col=(255, 210, 140), y=330),
          lab('LAYERED PETALS', 'THE RISING ASPHALT LOST ITS GASES IN SEAWATER', A3b - 0.3, T1['t3'] + 0.2, y=330),
          lab('"TAR LILY"', "THE TEAM'S NICKNAME", T0['t4'] + 0.1, A4 - 0.05, col=(255, 210, 140), y=330),
          lab('TUBE WORMS', 'LAMELLIBRANCHIA · GROWING FROM A CRACK', A4 + 0.1, T1['t4'] + 0.2, y=330),
          lab('PIECE 2', 'A SECOND, LESS FLOWER-LIKE TAR LILY', A5 - 0.3, T1['t5'] + 0.25, col=(255, 210, 140), y=330),
          lab('NO SHIP', 'THE WHOLE TARGET WAS ASPHALT', T0['t6'] + 0.1, END - 2.3, col=(255, 255, 255), y=330)]
SRC = {'descent': 'Dive: NOAA Okeanos Explorer EX1402L3, Dive 12 (24 Apr 2014)', 'reveal': 'Petals and layering: NOAA EX1402L3 Dive 12 summary',
       'worms': 'Lamellibranchia in a crack: NOAA EX1402L3 Dive 12 summary', 'pair': 'Second tar lily: NOAA EX1402L3 Dive 12 summary',
       'end': 'Source: NOAA Ocean Exploration'}
SRCI = {k: text_img(v, 'Regular', 22, color=(190, 200, 210)) for k, v in SRC.items()}
SRCI['sonar'] = text_img('Target: ~60 m, two parts, ~5 m relief (NOAA EX1402L3 Dive 12 summary)', 'Regular', 22, color=(190, 200, 210))
CAPS = []
for sid, _ in SCENES:
    words = CAPTXT[sid].split(); chunks = []; cur = []
    for w_ in words:
        cur.append(w_)
        if len(' '.join(cur)) > 22 or (w_.endswith(('.', '?', ':', ',')) and len(' '.join(cur)) > 9): chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    tot = sum(len(' '.join(c_)) + 3 for c_ in chunks); d = T1[sid] - T0[sid]; tt = T0[sid]
    for c_ in chunks:
        dd = d * (len(' '.join(c_)) + 3) / tot; CAPS.append((tt, tt + dd, ' '.join(c_))); tt += dd
CIMG = {}
def cap_img(s_):
    if s_ not in CIMG: CIMG[s_] = fit(text_img(s_, 'Bold', 64, color=(255, 255, 255)), 980)
    return CIMG[s_]
rng = np.random.default_rng(5); grains = [cv2.resize(rng.normal(0, 3.0, (SH // 2, SW // 2)).astype(np.float32), (SW, SH)) for _ in range(6)]
yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
VIG = np.clip(1 - 0.5 * (((xx - SW / 2) / (SW * 0.75)) ** 2 + ((yy - SH / 2) / (SH * 0.62)) ** 2), 0.3, 1)[:, :, None]
# ---------- render ----------
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', f'{B}/s33_v.mp4'], stdin=subprocess.PIPE)
FRAMES = [int(float(x) * FPS) for x in TEST.split(',')] if TEST else range(NFR)
XF = 0.35
def seg_frame(i, tt):
    n, a, b = SEG[i]
    if n == 'sonar':
        fr = sonar_frame(tt); R.blend(fr, SRCI[n], 30, SH - 50); return fr
    arr = CL[n]; k = min(len(arr) - 1, int((tt - a) * FPS)); fr = np.array(arr[k], dtype=np.float32)
    fr = np.clip(fr * VIG + grains[int(tt * FPS) % 6][:, :, None], 0, 255).astype(np.uint8)
    R.blend(fr, RECON, (SW - RECON.shape[1]) // 2, SH - 330); R.blend(fr, SRCI[n], 30, SH - 50)
    return fr
for f in FRAMES:
    tt = f / FPS
    i = max(k for k, s_ in enumerate(SEG) if s_[1] <= tt + 1e-6)
    fr = seg_frame(i, tt)
    if i + 1 < len(SEG) and tt > SEG[i][2] - XF:
        al = ss(SEG[i][2] - XF, SEG[i][2], tt); fr = cv2.addWeighted(fr, 1 - al, seg_frame(i + 1, tt), al, 0)
    ha = 1 - ss(A1 - 0.5, A1 - 0.1, tt)                      # hook title, first frame on
    if ha > 0:
        fr[:620] = (fr[:620].astype(np.float32) * (1 - 0.45 * ha)).astype(np.uint8)
        R.blend(fr, H1, (SW - H1.shape[1]) // 2, 200, ha); R.blend(fr, H2, (SW - H2.shape[1]) // 2, 200 + H1.shape[0] + 6, ha)
    for big, small, a, b, ly in LABELS:
        al = ss(a, a + 0.4, tt) * (1 - ss(b - 0.35, b, tt))
        if al > 0:
            bw = max(big.shape[1], small.shape[1]) + 60; bh = big.shape[0] + small.shape[0] + 56
            x0, y0 = max(0, (SW - bw) // 2), ly - 24
            fr[y0:y0 + bh, x0:x0 + bw] = (fr[y0:y0 + bh, x0:x0 + bw] * (1 - 0.55 * al)).astype(np.uint8)
            R.blend(fr, big, (SW - big.shape[1]) // 2, ly, al); R.blend(fr, small, (SW - small.shape[1]) // 2, ly + big.shape[0] + 10, al)
    for a_, b_, s_ in CAPS:
        if a_ <= tt < b_:
            im = cap_img(s_); R.blend(fr, im, (SW - im.shape[1]) // 2, 1420)
    ab = ss(END - 2.0, END - 1.5, tt)
    if ab > 0: R.blend(fr, LOCK, (SW - LOCK.shape[1]) // 2, 1180, ab); R.blend(fr, SUBL, (SW - SUBL.shape[1]) // 2, 1300, ab)
    fr = (fr.astype(np.float32) * min(1.0, (END - tt) / 0.5)).astype(np.uint8)   # no fade-in: the first frame is the hook
    if TEST: cv2.imwrite(f'{B}/test_{f}.jpg', cv2.resize(fr, (360, 640))); continue
    enc.stdin.write(fr.tobytes())
enc.stdin.close(); enc.wait()
if TEST: sys.exit()
# ---------- audio ----------
SR = 24000; N = int(END * SR); t = np.arange(N) / SR; rng = np.random.default_rng(1)
def env(a, b, d=1.0): return np.clip((t - a) / d, 0, 1) * np.clip((b - t) / d, 0, 1)
noise_ = rng.normal(size=N)
drone = 0.05 * np.sin(2 * np.pi * 41 * t) + 0.03 * np.sin(2 * np.pi * 61.5 * t + 1) + 0.014 * np.sin(2 * np.pi * 82 * t + 2) + 0.01 * np.sin(2 * np.pi * 97.4 * t)
hiss = sosfilt(butter(2, [250, 1800], 'bandpass', fs=SR, output='sos'), noise_); hiss /= np.abs(hiss).max()
rumble = sosfilt(butter(2, 80, 'low', fs=SR, output='sos'), noise_); rumble /= np.abs(rumble).max()
thr = sosfilt(butter(2, [400, 900], 'bandpass', fs=SR, output='sos'), noise_); thr /= np.abs(thr).max()   # ROV thrusters
mix = drone + hiss * 0.03 + rumble * 0.12 * (env(SEG[1][1], SEG[2][1], 0.8) + env(SEG[4][1], END, 1.0))
mix += thr * 0.035 * (env(SEG[1][1], SEG[1][2], 0.8) + env(SEG[4][1], SEG[4][2], 0.5)) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * t))
# sidescan "ticks": one soft click per scan line while the waterfall fills
for tm in np.arange(0.05, 1.6, 0.08):
    i = int(tm * SR); L_ = int(0.03 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 3200 * tt_) * np.exp(-tt_ * 200) * 0.04)[:N - i]
for tm in list(np.arange(1.8, SEG[1][1], 2.2)) + list(np.arange(SEG[5][1] + 0.4, END - 1.0, 2.4)):   # sonar pings
    i = int(tm * SR); L_ = int(1.8 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 1180 * tt_) * np.exp(-tt_ * 3.6) * 0.05)[:N - i]
for tm, g in ((0.02, 0.24), (SEG[1][1] - 0.1, 0.16), (A2, 0.2), (SEG[2][1] - 0.1, 0.16), (SEG[4][1] - 0.1, 0.18), (SEG[5][1] - 0.1, 0.2)):   # low hits
    i = int(tm * SR); L_ = int(3 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 34 * tt_) * np.exp(-tt_ * 1.3) * g)[:N - i]
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{B}/vo/{sid}.wav'); i = int(T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.5 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip((END - t) / 0.8, 0, 1); mix = mix / np.abs(mix).max() * 0.89
sf.write(f'{B}/s33_audio.wav', mix, SR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{B}/s33_v.mp4', '-i', f'{B}/s33_audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-shortest', '-movflags', '+faststart', OUT], check=True)
json.dump({'T0': T0, 'T1': T1, 'END': END, 'SEG': SEG}, open('/home/claude/snapdoc/pipeline/tarlily/s33_timeline.json', 'w'))
print('S33 OK', OUT, round(END, 2))
