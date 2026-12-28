# Hadal Stories S29 "The Deepest Shipwreck on Earth" - vertical Short (1080x1920, 30 fps).
# Blender 3D shots (labelled reconstructions, simplified ship model) + to-scale depth graphic + crew graphic,
# bm_george narration, sound design, burned captions. Facts: research.md, 2026-12-28 fact-check table.
import sys, os, json, math, subprocess, numpy as np, cv2, soundfile as sf, cairocffi as cairo
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/snapdoc/pipeline'); sys.path.insert(0, '/home/claude/snapdoc/pipeline/sammyb')
import render as R
from render import text_img
import importlib.util as _iu
_sp = _iu.spec_from_file_location('sb_script', '/home/claude/snapdoc/pipeline/sammyb/script.py'); _m = _iu.module_from_spec(_sp); _sp.loader.exec_module(_m); SCENES = _m.SCENES
SW, SH, FPS = 1080, 1920, 30; R.W, R.H = SW, SH
B = '/home/claude/sb'; OUT = '/home/claude/snapdoc/media/s29_deepest_shipwreck.mp4'
GAP = 0.3; t = 0.4; T0 = {}; T1 = {}
for sid, _ in SCENES:
    d = sf.info(f'{B}/vo/{sid}.wav').duration; T0[sid] = t; T1[sid] = t + d; t += d + GAP
END = T1['w5'] + 1.8; NFR = int(END * FPS)
def sent_split(sid, k_chars):   # time at which the narration of `sid` reaches character k (proportional)
    txt = dict(SCENES)[sid]; return T0[sid] + (T1[sid] - T0[sid]) * k_chars / len(txt)
w1 = dict(SCENES)['w1']; W1_S2 = sent_split('w1', w1.index('Six')); W1_S3 = sent_split('w1', w1.index('More'))
w2 = dict(SCENES)['w2']; W2_S2 = sent_split('w2', w2.index('In October')); W2_S3 = sent_split('w2', w2.index('Its captain'))
w3 = dict(SCENES)['w3']; W3_S2 = sent_split('w3', w3.index('The survivors'))
w4 = dict(SCENES)['w4']; W4_S2 = sent_split('w4', w4.index('It lies'))
# visual segments: (name, start, end)
SEG = [('reveal', 0.0, W1_S2 + 0.2), ('depth', W1_S2 + 0.2, T0['w2'] - 0.05), ('torpedo', T0['w2'] - 0.05, W2_S2), ('holes', W2_S2, T0['w3'] - 0.05),
       ('crew', T0['w3'] - 0.05, T0['w4'] - 0.05), ('split', T0['w4'] - 0.05, T0['w5'] - 0.05), ('end', T0['w5'] - 0.05, END)]
print('END', round(END, 2), [(n, round(a, 2), round(b, 2)) for n, a, b in SEG])
TEST = os.environ.get('TEST')
GAMMA = {'reveal': 1.45, 'split': 1.3, 'torpedo': 1.1, 'holes': 1.0}
def clip(shot, dur, nraw, rev=False):
    raw = nraw / 6.0; k = (dur + 0.6) / raw; tag = shot + ('_rev' if rev else '')
    vf = f'setpts={k:.3f}*PTS,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale={SW}:{SH}:flags=lanczos,unsharp=5:5:0.5,eq=contrast=1.06:saturation=1.08:gamma={GAMMA[shot]},format=bgr24'
    if rev: vf = 'reverse,' + vf
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '6', '-i', f'{B}/anim/{shot}/%04d.jpg', '-vf', vf,
                    '-f', 'rawvideo', '-pix_fmt', 'bgr24', f'{B}/anim/{tag}.raw'], check=True)
    return np.memmap(f'{B}/anim/{tag}.raw', np.uint8, 'r').reshape(-1, SH, SW, 3)
DUR = {n: b - a for n, a, b in SEG}
if TEST:
    CL = {n: np.zeros((2, SH, SW, 3), np.uint8) + 25 for n in ('reveal', 'torpedo', 'holes', 'split', 'end')}
else:
    CL = {'reveal': clip('reveal', DUR['reveal'], 36), 'torpedo': clip('torpedo', DUR['torpedo'], 32), 'holes': clip('holes', DUR['holes'], 32),
          'split': clip('split', DUR['split'], 32), 'end': clip('reveal', DUR['end'], 36, rev=True)}
def ss(a, b, x): return R.sstep(a, b, x)
CYAN = (0.55, 0.88, 1.0); GOLD = (1.0, 0.78, 0.35)
def surf():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH); return s, cairo.Context(s)
def to_bgr(s): return np.frombuffer(s.get_data(), np.uint8).reshape(SH, SW, 4)[..., :3].copy()
def ctext(c, txt, x, y, size, col=(1, 1, 1), a=1.0, bold=False, anchor='l'):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    w = c.text_extents(txt)[4]; x = x - w / 2 if anchor == 'c' else (x - w if anchor == 'r' else x)
    c.move_to(x + 2, y + 2); c.set_source_rgba(0, 0, 0, 0.6 * a); c.show_text(txt); c.move_to(x, y); c.set_source_rgba(*col, a); c.show_text(txt)
def ship_icon(c, x, y, s, col, a):
    c.new_path(); c.move_to(x - 40 * s, y); c.line_to(x + 46 * s, y); c.line_to(x + 34 * s, y + 12 * s); c.line_to(x - 36 * s, y + 12 * s); c.close_path()
    c.set_source_rgba(*col, a); c.fill(); c.rectangle(x - 10 * s, y - 12 * s, 22 * s, 12 * s); c.fill(); c.rectangle(x - 22 * s, y - 7 * s, 8 * s, 7 * s); c.fill()
# ---------- to-scale depth graphic: surface -> Titanic 3,800 m -> Sammy B 6,865 m ----------
D_TOP, D_BOT = 380, 1290
def dy(m): return D_TOP + (D_BOT - D_TOP) * m / 7000.0
def depth_frame(tt):
    a0 = SEG[1][1]; s, c = surf()
    g = cairo.LinearGradient(0, D_TOP, 0, D_BOT); g.add_color_stop_rgb(0, 0.05, 0.20, 0.30); g.add_color_stop_rgb(0.25, 0.015, 0.06, 0.10); g.add_color_stop_rgb(1, 0.0, 0.008, 0.016)
    c.set_source_rgb(0.0, 0.006, 0.012); c.paint(); c.rectangle(0, D_TOP, SW, D_BOT - D_TOP + 400); c.set_source(g); c.fill()
    c.move_to(0, D_TOP); c.line_to(SW, D_TOP); c.set_source_rgba(*CYAN, 0.7); c.set_line_width(3); c.stroke()
    ctext(c, 'SURFACE', 60, D_TOP - 18, 28, col=CYAN, bold=True)
    c.set_line_width(1)
    for m in range(1000, 7001, 1000):
        y = dy(m); c.move_to(60, y); c.line_to(130, y); c.set_source_rgba(1, 1, 1, 0.35); c.stroke(); ctext(c, f'{m:,} m', 140, y + 9, 24, col=(0.75, 0.82, 0.88))
    # descending marker
    u = ss(a0 + 0.3, a0 + 3.4, tt); dm = 6865 * u; xL = 660
    c.move_to(xL, D_TOP); c.line_to(xL, dy(dm)); c.set_source_rgba(1, 1, 1, 0.5); c.set_dash([8, 8]); c.set_line_width(2); c.stroke(); c.set_dash([])
    if dm >= 3800:
        y = dy(3800); ship_icon(c, xL, y - 14, 1.6, (0.75, 0.78, 0.8), 0.95); c.move_to(300, y); c.line_to(SW - 60, y); c.set_source_rgba(1, 1, 1, 0.25); c.stroke()
        ctext(c, 'Titanic', 380, y - 10, 40, bold=True); ctext(c, '≈ 3,800 m', 380, y + 32, 30, col=(0.8, 0.86, 0.9))
    if u > 0.99:
        y = dy(6865); ship_icon(c, xL, y - 14, 1.6, GOLD, 1.0); c.move_to(300, y); c.line_to(SW - 60, y); c.set_source_rgba(*GOLD, 0.5); c.stroke()
        ctext(c, 'Samuel B. Roberts', 250, y - 12, 40, col=GOLD, bold=True); ctext(c, '6,865 m', 250, y + 32, 30, col=(1.0, 0.88, 0.65))
        b = ss(W1_S3 + 0.2, W1_S3 + 0.8, tt); xb = 920
        if b > 0:
            c.move_to(xb, dy(3800)); c.line_to(xb, dy(3800) + (dy(6865) - dy(3800)) * b); c.set_source_rgba(*GOLD, 0.9); c.set_line_width(5); c.stroke()
            ctext(c, '+3 km', xb - 20, (dy(3800) + dy(6865)) / 2 + 14, 50, col=GOLD, bold=True, anchor='r', a=b)
    else:
        ctext(c, f'{int(dm):,} m', xL + 30, dy(dm) + 10, 44, col=(0.85, 0.93, 1.0), bold=True)
    ctext(c, 'Drawn to scale · Depths: Guinness World Records (2022), NOAA', 40, SH - 40, 22, col=(0.7, 0.78, 0.82), a=0.85)
    return to_bgr(s)
# ---------- crew graphic: 224 dots, 89 fade ----------
rr = np.random.default_rng(44); LOST = set(rr.choice(224, 89, replace=False).tolist())
def crew_frame(tt):
    a0 = SEG[4][1]; s, c = surf()
    g = cairo.LinearGradient(0, 0, 0, SH); g.add_color_stop_rgb(0, 0.01, 0.03, 0.05); g.add_color_stop_rgb(1, 0.0, 0.01, 0.02); c.set_source(g); c.paint()
    cols, rows = 14, 16; sp = 50; x0 = (SW - (cols - 1) * sp) / 2; y0 = 470
    fade = ss(a0 + 0.9, a0 + 2.6, tt)
    for k in range(224):
        x = x0 + (k % cols) * sp; y = y0 + (k // cols) * sp; ap = ss(a0 + k * 0.003, a0 + 0.4 + k * 0.003, tt)
        c.arc(x, y, 14, 0, 2 * math.pi)
        if k in LOST:
            c.set_source_rgba(0.55, 0.6, 0.65, ap * (1 - 0.75 * fade)); c.set_line_width(2); c.stroke()
        else:
            c.set_source_rgba(0.9, 0.93, 0.95, ap); c.fill()
    ctext(c, '224 CREW', SW / 2, 350, 60, bold=True, anchor='c', a=ss(a0, a0 + 0.5, tt))
    ctext(c, '89 killed', SW / 2, 410, 40, col=(0.8, 0.85, 0.9), anchor='c', a=fade)
    h = ss(W3_S2, W3_S2 + 0.6, tt)
    ctext(c, '≈ 50 hours', SW / 2, y0 + rows * sp + 40, 64, col=CYAN, bold=True, anchor='c', a=h)
    ctext(c, 'on life rafts before rescue', SW / 2, y0 + rows * sp + 90, 34, col=(0.85, 0.9, 0.95), anchor='c', a=h)
    ctext(c, 'Source: BBC News (2022), U.S. Navy History and Heritage Command', 40, SH - 40, 22, col=(0.7, 0.78, 0.82), a=0.85)
    return to_bgr(s)
# ---------- overlays ----------
def fit(im, maxw=1000):
    if im.shape[1] <= maxw: return im
    k = maxw / im.shape[1]; return cv2.resize(im, (maxw, int(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
H1 = fit(text_img('THE DEEPEST SHIPWRECK', 'Black', 84, display=True)); H2 = fit(text_img('ON EARTH', 'Black', 84, color=(255, 200, 120), display=True))
RECON = text_img('3D RECONSTRUCTION · NOT REAL FOOTAGE · SIMPLIFIED SHIP MODEL', 'Medium', 22, color=(210, 220, 230))
LOCK = R.brand_lockup(); SUBL = text_img('Full documentaries on the channel', 'Regular', 34, color=(205, 228, 240))
def lab(big, small, a, b, y=980, col=(120, 225, 255)):
    return (text_img(big, 'Black', 84, color=col, display=True), text_img(small, 'SemiBold', 30, color=(225, 235, 245), spacing=2), a, b, y)
LABELS = [lab('USS SAMUEL B. ROBERTS', 'DESTROYER ESCORT · DE-413', T0['w2'] + 0.4, W2_S2 - 0.1, col=(255, 210, 140)),
          lab('25 OCTOBER 1944', 'BATTLE OFF SAMAR · PHILIPPINE SEA', W2_S2 + 0.2, W2_S3 + 0.3),
          lab('"SURVIVAL CANNOT', 'BE EXPECTED."  LCDR R. W. COPELAND', W2_S3 + 0.4, T1['w2'] + 0.2, col=(255, 255, 255)),
          lab('FOUND IN 2022', 'BY A CREWED SUBMERSIBLE', T0['w4'] + 0.3, W4_S2 - 0.1),
          lab('2 PIECES', 'ABOUT 10 m APART', W4_S2 + 0.2, T1['w4'] + 0.2),
          lab('98%', 'OF THE OCEAN FLOOR IS SHALLOWER THAN 6,000 m', T0['w5'] + 0.2, END - 2.2)]
LABELS[3] = (fit(LABELS[3][0], 960),) + LABELS[3][1:]
SRC = {'torpedo': 'Wreck details: Caladan Oceanic / EYOS (2022), BBC News', 'holes': 'Battle: U.S. Navy History and Heritage Command',
       'split': 'Wreck in two pieces ~10 m apart: EYOS Expeditions (2022)', 'end': '98%: BBC News (2022)', 'reveal': 'Depth: Guinness World Records (2022)'}
SRCI = {k: text_img(v, 'Regular', 22, color=(190, 200, 210)) for k, v in SRC.items()}
from numfix import fix
CAPS = []
CAPTXT = {'w1': "This is the deepest shipwreck ever found. 6,865 metres down. More than 3 km deeper than the Titanic.",
 'w2': "The USS Samuel B. Roberts was a small destroyer escort. In October 1944, off the Philippines, it attacked a far bigger Japanese fleet. Its captain told the crew survival could not be expected.",
 'w3': "89 of its 224 men were killed. The survivors waited about 50 hours on life rafts to be rescued.",
 'w4': "In 2022, a crewed submersible finally reached it. It lies in two pieces, shell holes in the hull, its torpedo tubes still in place.",
 'w5': "98% of the ocean floor is shallower than this."}
for sid, _ in SCENES:
    words = CAPTXT[sid].split(); chunks = []; cur = []
    for w_ in words:
        cur.append(w_)
        if len(' '.join(cur)) > 24 or (w_.endswith(('.', '?', ':', ',')) and len(' '.join(cur)) > 10): chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    tot = sum(len(' '.join(c_)) + 3 for c_ in chunks); d = T1[sid] - T0[sid]; tt = T0[sid]
    for c_ in chunks:
        dd = d * (len(' '.join(c_)) + 3) / tot; CAPS.append((tt, tt + dd, ' '.join(c_))); tt += dd
CIMG = {}
def cap_img(s_):
    if s_ not in CIMG: CIMG[s_] = fit(text_img(s_, 'Bold', 60, color=(255, 255, 255)), 980)
    return CIMG[s_]
rng = np.random.default_rng(5); grains = [cv2.resize(rng.normal(0, 3.0, (SH // 2, SW // 2)).astype(np.float32), (SW, SH)) for _ in range(6)]
yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
VIG = np.clip(1 - 0.5 * (((xx - SW / 2) / (SW * 0.75)) ** 2 + ((yy - SH / 2) / (SH * 0.62)) ** 2), 0.3, 1)[:, :, None]
# ---------- render ----------
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', f'{B}/s29_v.mp4'], stdin=subprocess.PIPE)
FRAMES = [int(float(x) * FPS) for x in TEST.split(',')] if TEST else range(NFR)
XF = 0.35
def seg_frame(i, tt):
    n, a, b = SEG[i]
    if n == 'depth': return depth_frame(tt)
    if n == 'crew': return crew_frame(tt)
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
    ha = 1 - ss(W1_S2 - 0.3, W1_S2 + 0.2, tt)
    if ha > 0:
        fr[:520] = (fr[:520].astype(np.float32) * (1 - 0.45 * ha)).astype(np.uint8)
        R.blend(fr, H1, (SW - H1.shape[1]) // 2, 250, ha * min(1, tt / 0.25)); R.blend(fr, H2, (SW - H2.shape[1]) // 2, 250 + H1.shape[0] + 8, ha * min(1, tt / 0.25))
    for big, small, a, b, ly in LABELS:
        al = ss(a, a + 0.45, tt) * (1 - ss(b - 0.4, b, tt))
        if al > 0:
            bw = max(big.shape[1], small.shape[1]) + 80; bh = big.shape[0] + small.shape[0] + 56
            x0, y0 = max(0, (SW - bw) // 2), ly - 24
            fr[y0:y0 + bh, x0:x0 + bw] = (fr[y0:y0 + bh, x0:x0 + bw] * (1 - 0.55 * al)).astype(np.uint8)
            R.blend(fr, big, (SW - big.shape[1]) // 2, ly, al); R.blend(fr, small, (SW - small.shape[1]) // 2, ly + big.shape[0] + 10, al)
    for a_, b_, s_ in CAPS:
        if a_ <= tt < b_:
            im = cap_img(s_); R.blend(fr, im, (SW - im.shape[1]) // 2, 1400)
    ab = ss(END - 2.4, END - 1.8, tt)
    if ab > 0: R.blend(fr, LOCK, (SW - LOCK.shape[1]) // 2, 1180, ab); R.blend(fr, SUBL, (SW - SUBL.shape[1]) // 2, 1300, ab)
    fr = (fr.astype(np.float32) * min(1.0, tt / 0.2, (END - tt) / 0.5)).astype(np.uint8)
    if TEST: cv2.imwrite(f'{B}/test_{f}.jpg', cv2.resize(fr, (360, 640))); continue
    enc.stdin.write(fr.tobytes())
enc.stdin.close(); enc.wait()
if TEST: sys.exit()
# ---------- audio ----------
SR = 24000; N = int(END * SR); t = np.arange(N) / SR; rng = np.random.default_rng(1)
def env(a, b, d=1.0): return np.clip((t - a) / d, 0, 1) * np.clip((b - t) / d, 0, 1)
noise = rng.normal(size=N)
drone = 0.05 * np.sin(2 * np.pi * 41 * t) + 0.03 * np.sin(2 * np.pi * 61.5 * t + 1) + 0.014 * np.sin(2 * np.pi * 82 * t + 2) + 0.01 * np.sin(2 * np.pi * 97.4 * t)
hiss = sosfilt(butter(2, [250, 1800], 'bandpass', fs=SR, output='sos'), noise); hiss /= np.abs(hiss).max()
rumble = sosfilt(butter(2, 80, 'low', fs=SR, output='sos'), noise); rumble /= np.abs(rumble).max()
creak = np.zeros(N)
for tm in (3.0, 17.5, 21.0, 35.0, 39.5):       # metal groans on the wreck shots
    i = int(tm * SR); L_ = int(1.6 * SR); tt_ = np.arange(L_) / SR; f0 = 70 + 30 * np.sin(2 * np.pi * 0.7 * tt_)
    creak[i:i + L_] += (np.sin(2 * np.pi * np.cumsum(f0) / SR) * np.sin(np.pi * tt_ / 1.6) * 0.07)[:N - i]
mix = drone + hiss * 0.03 + rumble * 0.12 * (env(0, SEG[1][1], 1.0) + env(SEG[2][1], SEG[4][1], 1.0) + env(SEG[5][1], END, 1.0)) + creak
for tm, g in ((0.05, 0.22), (SEG[1][1] - 0.1, 0.18), (SEG[4][1] - 0.1, 0.16), (SEG[6][1] - 0.1, 0.2)):
    i = int(tm * SR); L_ = int(3 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 34 * tt_) * np.exp(-tt_ * 1.3) * g)[:N - i]
for tm in list(np.arange(0.8, SEG[1][1], 2.4)) + list(np.arange(SEG[5][1] + 0.5, END - 1.0, 2.4)):   # submersible sonar pings
    i = int(tm * SR); L_ = int(1.8 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 1180 * tt_) * np.exp(-tt_ * 3.6) * 0.05)[:N - i]
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{B}/vo/{sid}.wav'); i = int(T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.5 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip(t / 0.3, 0, 1) * np.clip((END - t) / 0.8, 0, 1); mix = mix / np.abs(mix).max() * 0.89
sf.write(f'{B}/s29_audio.wav', mix, SR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{B}/s29_v.mp4', '-i', f'{B}/s29_audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-shortest', '-movflags', '+faststart', OUT], check=True)
json.dump({'T0': T0, 'T1': T1, 'END': END, 'SEG': SEG}, open(f'{B}/s29_timeline.json', 'w'))
print('S29 OK', OUT, round(END, 2))
