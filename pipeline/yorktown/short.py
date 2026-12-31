# Hadal Stories S32 "Why Is There a Car 5 km Under the Pacific?" - vertical Short (1080x1920, 30 fps).
# Blender 3D shots (labelled reconstructions, simplified models) + to-scale depth graphic + "thrown overboard" graphic,
# bm_george narration, sound design, burned captions. Facts: research.md, 2026-12-29 fact-check table + 2026-12-31 additions.
import sys, os, json, math, subprocess, numpy as np, cv2, soundfile as sf, cairocffi as cairo
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/snapdoc/pipeline'); sys.path.insert(0, '/home/claude/snapdoc/pipeline/yorktown')
import render as R
from render import text_img
import importlib.util as _iu
_sp = _iu.spec_from_file_location('yk_script', '/home/claude/snapdoc/pipeline/yorktown/script.py'); _m = _iu.module_from_spec(_sp); _sp.loader.exec_module(_m)
SCENES, CAPTXT = _m.SCENES, _m.CAPTXT
SW, SH, FPS = 1080, 1920, 30; R.W, R.H = SW, SH
B = '/home/claude/yt'; OUT = '/home/claude/snapdoc/media/s32_yorktown_car.mp4'
GAP = 0.3; t = 0.3; T0 = {}; T1 = {}
for sid, _ in SCENES:
    d = sf.info(f'{B}/vo/{sid}.wav').duration; T0[sid] = t; T1[sid] = t + d; t += d + GAP
END = T1['y6'] + 1.8; NFR = int(END * FPS)
def at(sid, word):   # time at which the narration of `sid` reaches `word` (proportional to characters)
    txt = dict(SCENES)[sid]; return T0[sid] + (T1[sid] - T0[sid]) * txt.index(word) / len(txt)
Y1_2 = at('y1', 'And'); Y2_2 = at('y2', 'It lies'); Y3_2 = at('y3', 'In the final'); Y4_2 = at('y4', 'The plate')
Y5_2 = at('y5', 'To try'); Y5_3 = at('y5', 'The car'); Y6_2 = at('y6', "It's still")
SEG = [('reveal', 0.0, Y1_2), ('carrier', Y1_2, Y2_2), ('depth', Y2_2, T0['y3'] - 0.05), ('shaft', T0['y3'] - 0.05, T0['y4'] - 0.05),
       ('car', T0['y4'] - 0.05, T0['y5'] - 0.05), ('overboard', T0['y5'] - 0.05, T0['y6'] - 0.05), ('end', T0['y6'] - 0.05, END)]
print('END', round(END, 2), [(n, round(a, 2), round(b, 2)) for n, a, b in SEG])
TEST = os.environ.get('TEST')
GAMMA = {'reveal': 1.35, 'carrier': 1.0, 'shaft': 1.3, 'car': 1.2}
NRAW = 28
CROP = {'car': 'crop=iw*0.78:ih*0.78:iw*0.14:ih*0.12,', 'reveal': 'crop=iw*0.9:ih*0.9:iw*0.05:ih*0.06,'}
def clip(shot, dur, rev=False, slow=1.0):
    raw = NRAW / 6.0; k = (dur + 0.6) / raw * slow; tag = shot + ('_rev' if rev else '')
    crop = CROP.get(shot, '')
    vf = f'{crop}setpts={k:.3f}*PTS,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale={SW}:{SH}:flags=lanczos,unsharp=5:5:0.5,eq=contrast=1.06:saturation=1.08:gamma={GAMMA[shot]},format=bgr24'
    if rev: vf = 'reverse,' + vf
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '6', '-i', f'{B}/anim/{shot}/%04d.jpg', '-vf', vf,
                    '-f', 'rawvideo', '-pix_fmt', 'bgr24', f'{B}/anim/{tag}.raw'], check=True)
    return np.memmap(f'{B}/anim/{tag}.raw', np.uint8, 'r').reshape(-1, SH, SW, 3)
DUR = {n: b - a for n, a, b in SEG}
if TEST and os.environ.get('NOCLIP'):
    CL = {n: np.zeros((2, SH, SW, 3), np.uint8) + 25 for n in ('reveal', 'carrier', 'shaft', 'car', 'end')}
else:
    CL = {'reveal': clip('reveal', DUR['reveal']), 'carrier': clip('carrier', DUR['carrier']), 'shaft': clip('shaft', DUR['shaft']),
          'car': clip('car', DUR['car']), 'end': clip('reveal', DUR['end'], rev=True)}
def ss(a, b, x): return R.sstep(a, b, x)
CYAN = (0.55, 0.88, 1.0); GOLD = (1.0, 0.78, 0.35); RED = (1.0, 0.45, 0.4); GREEN = (0.55, 0.95, 0.65)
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
def carrier_icon(c, x, y, s, col, a):
    c.new_path(); c.move_to(x - 44 * s, y + 2 * s); c.line_to(x + 40 * s, y + 2 * s); c.line_to(x + 32 * s, y + 12 * s); c.line_to(x - 38 * s, y + 12 * s); c.close_path()
    c.set_source_rgba(*col, a); c.fill(); c.rectangle(x - 50 * s, y - 2 * s, 100 * s, 4 * s); c.fill(); c.rectangle(x + 8 * s, y - 12 * s, 10 * s, 10 * s); c.fill()
# ---------- to-scale depth graphic: surface -> Titanic 3,800 m -> Yorktown ~5,075 m ----------
D_TOP, D_BOT = 380, 1290
def dy(m): return D_TOP + (D_BOT - D_TOP) * m / 6000.0
def depth_frame(tt):
    a0 = SEG[2][1]; s, c = surf()
    g = cairo.LinearGradient(0, D_TOP, 0, D_BOT); g.add_color_stop_rgb(0, 0.05, 0.20, 0.30); g.add_color_stop_rgb(0.25, 0.015, 0.06, 0.10); g.add_color_stop_rgb(1, 0.0, 0.008, 0.016)
    c.set_source_rgb(0.0, 0.006, 0.012); c.paint(); c.rectangle(0, D_TOP, SW, D_BOT - D_TOP + 400); c.set_source(g); c.fill()
    c.move_to(0, D_TOP); c.line_to(SW, D_TOP); c.set_source_rgba(*CYAN, 0.7); c.set_line_width(3); c.stroke()
    ctext(c, 'SURFACE', 60, D_TOP - 18, 28, col=CYAN, bold=True); c.set_line_width(1)
    for m in range(1000, 6001, 1000):
        y = dy(m); c.move_to(60, y); c.line_to(130, y); c.set_source_rgba(1, 1, 1, 0.35); c.stroke(); ctext(c, f'{m:,} m', 140, y + 9, 24, col=(0.75, 0.82, 0.88))
    u = ss(a0 + 0.2, a0 + 2.4, tt); dm = 5075 * u; xL = 800
    c.move_to(xL, D_TOP); c.line_to(xL, dy(dm)); c.set_source_rgba(1, 1, 1, 0.5); c.set_dash([8, 8]); c.set_line_width(2); c.stroke(); c.set_dash([])
    if dm >= 3800:
        y = dy(3800); ship_icon(c, xL, y - 14, 1.6, (0.75, 0.78, 0.8), 0.95); c.move_to(300, y); c.line_to(SW - 60, y); c.set_source_rgba(1, 1, 1, 0.25); c.stroke()
        ctext(c, 'Titanic', 380, y - 10, 40, bold=True); ctext(c, '≈ 3,800 m', 380, y + 32, 30, col=(0.8, 0.86, 0.9))
    if u > 0.99:
        y = dy(5075); carrier_icon(c, xL, y - 14, 1.6, GOLD, 1.0); c.move_to(300, y); c.line_to(SW - 60, y); c.set_source_rgba(*GOLD, 0.5); c.stroke()
        ctext(c, 'USS Yorktown', 300, y - 14, 44, col=GOLD, bold=True); ctext(c, '≈ 5,075 m  (16,650 ft)', 300, y + 34, 30, col=(1.0, 0.88, 0.65))
        b = ss(a0 + 2.6, a0 + 3.2, tt)
        if b > 0: ctext(c, 'MORE THAN 3 MILES DOWN', SW / 2 + 60, dy(5075) + 215, 50, col=GOLD, bold=True, anchor='c', a=b)
    else:
        ctext(c, f'{int(dm):,} m', xL + 30, dy(dm) + 10, 44, col=(0.85, 0.93, 1.0), bold=True)
    ctext(c, 'Drawn to scale · Depths: NHHC (Yorktown found 1998 at 16,650 ft), NOAA', 40, SH - 40, 22, col=(0.7, 0.78, 0.82), a=0.85)
    return to_bgr(s)
# ---------- "thrown overboard" graphic ----------
def overboard_frame(tt):
    a0 = SEG[5][1]; s, c = surf()
    g = cairo.LinearGradient(0, 0, 0, SH); g.add_color_stop_rgb(0, 0.01, 0.03, 0.05); g.add_color_stop_rgb(1, 0.0, 0.01, 0.02); c.set_source(g); c.paint()
    ctext(c, 'JUNE 1942 · THE SHIP IS LISTING', SW / 2, 470, 40, col=CYAN, bold=True, anchor='c', a=ss(a0, a0 + 0.5, tt))
    ctext(c, 'Thrown overboard to lighten it:', SW / 2, 560, 42, col=(0.85, 0.9, 0.95), anchor='c', a=ss(Y5_2 - 0.2, Y5_2 + 0.3, tt))
    rows = [('Anti-aircraft guns', True, Y5_2 + 0.9), ('Aircraft', True, Y5_2 + 1.9), ('The car', False, Y5_3)]
    for k, (lab_, yes, ta) in enumerate(rows):
        y = 720 + k * 170; al = ss(ta, ta + 0.35, tt)
        if al <= 0: continue
        c.set_source_rgba(1, 1, 1, 0.08 * al); c.rectangle(110, y - 80, SW - 220, 130); c.fill()
        ctext(c, lab_, 170, y + 8, 60, bold=not yes, a=al, col=(1, 1, 1) if yes else GOLD)
        c.set_line_width(12); c.set_line_cap(cairo.LINE_CAP_ROUND)
        if yes:
            c.move_to(SW - 250, y - 10); c.line_to(SW - 215, y + 25); c.line_to(SW - 150, y - 45); c.set_source_rgba(*GREEN, al); c.stroke()
        else:
            c.move_to(SW - 245, y - 45); c.line_to(SW - 165, y + 30); c.move_to(SW - 165, y - 45); c.line_to(SW - 245, y + 30); c.set_source_rgba(*RED, al); c.stroke()
    h = ss(Y5_3 + 0.4, Y5_3 + 0.9, tt)
    ctext(c, 'IT STAYED ON BOARD.', SW / 2, 1310, 70, col=GOLD, bold=True, anchor='c', a=h)
    ctext(c, 'Source: NOAA Ocean Exploration (2025)', 40, SH - 40, 22, col=(0.7, 0.78, 0.82), a=0.85)
    return to_bgr(s)
# ---------- overlays ----------
def fit(im, maxw=1000):
    if im.shape[1] <= maxw: return im
    k = maxw / im.shape[1]; return cv2.resize(im, (maxw, int(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
H1 = fit(text_img('A CAR.', 'Black', 120, display=True)); H2 = fit(text_img('5 KM UNDER THE PACIFIC', 'Black', 76, color=(255, 200, 120), display=True))
RECON = text_img('3D RECONSTRUCTION · NOT REAL FOOTAGE · SIMPLIFIED MODELS', 'Medium', 22, color=(210, 220, 230))
LOCK = R.brand_lockup(); SUBL = text_img('Full documentaries on the channel', 'Regular', 34, color=(205, 228, 240))
def lab(big, small, a, b, y=980, col=(120, 225, 255)):
    return (fit(text_img(big, 'Black', 80, color=col, display=True), 980), fit(text_img(small, 'SemiBold', 30, color=(225, 235, 245), spacing=2), 980), a, b, y)
LABELS = [lab('USS YORKTOWN (CV-5)', 'AIRCRAFT CARRIER · BATTLE OF MIDWAY', T0['y2'] + 0.2, Y2_2 - 0.05, col=(255, 210, 140)),
          lab('APRIL 2025', 'NOAA ROBOT · FIRST LOOK INSIDE THE HANGAR DECK', T0['y3'] + 0.3, Y3_2 - 0.1),
          lab('THE FINAL MINUTES', 'OF THE DIVE · 19 APRIL 2025', Y3_2 + 0.2, T1['y3'] + 0.2),
          lab('1941 FORD SUPER DELUXE?', 'TENTATIVE IDENTIFICATION · NOAA', T0['y4'] + 0.6, Y4_2 - 0.05, col=(255, 210, 140), y=330),
          lab('"SHIP SERVICE ___ NAVY"', 'WRITTEN ON THE FRONT PLATE', Y4_2 + 0.2, T1['y4'] + 0.25, col=(255, 255, 255), y=330),
          lab('NOBODY KNOWS WHY', 'NOAA STILL ASKS THE QUESTION', T0['y6'], Y6_2 - 0.05, col=(255, 255, 255)),
          lab('PROTECTED WAR GRAVE', 'U.S. NAVY (NHHC) · FINAL RESTING PLACE OF SAILORS', Y6_2 + 0.1, END - 2.3)]
SRC = {'reveal': 'Car details: NOAA Ocean Exploration (2025)', 'carrier': 'Wreck: NHHC; NOAA Ocean Exploration (2025)',
       'shaft': 'ROV entered via the #3 elevator well: J. Delgado, Naval History (Aug 2025)', 'car': 'Tentative ID, plate, spare tire: NOAA Ocean Exploration (2025)',
       'end': 'War grave: NOAA / U.S. Navy History and Heritage Command'}
SRCI = {k: text_img(v, 'Regular', 22, color=(190, 200, 210)) for k, v in SRC.items()}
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
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', f'{B}/s32_v.mp4'], stdin=subprocess.PIPE)
FRAMES = [int(float(x) * FPS) for x in TEST.split(',')] if TEST else range(NFR)
XF = 0.35
def seg_frame(i, tt):
    n, a, b = SEG[i]
    if n == 'depth': return depth_frame(tt)
    if n == 'overboard': return overboard_frame(tt)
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
    ha = 1 - ss(Y1_2 - 0.25, Y1_2 + 0.2, tt)
    if ha > 0:
        fr[:560] = (fr[:560].astype(np.float32) * (1 - 0.45 * ha)).astype(np.uint8)
        R.blend(fr, H1, (SW - H1.shape[1]) // 2, 230, ha); R.blend(fr, H2, (SW - H2.shape[1]) // 2, 230 + H1.shape[0] + 10, ha)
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
    ab = ss(END - 2.2, END - 1.7, tt)
    if ab > 0: R.blend(fr, LOCK, (SW - LOCK.shape[1]) // 2, 1180, ab); R.blend(fr, SUBL, (SW - SUBL.shape[1]) // 2, 1300, ab)
    fr = (fr.astype(np.float32) * min(1.0, (END - tt) / 0.5)).astype(np.uint8)   # no fade-in: the first frame is the hook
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
thr = sosfilt(butter(2, [400, 900], 'bandpass', fs=SR, output='sos'), noise); thr /= np.abs(thr).max()   # ROV thrusters
creak = np.zeros(N)
for tm in (2.0, SEG[1][1] + 1.5, SEG[3][1] + 2.0, SEG[3][1] + 7.0, SEG[4][1] + 3.0, SEG[6][1] + 1.0):   # metal groans
    i = int(tm * SR); L_ = int(1.6 * SR); tt_ = np.arange(L_) / SR; f0 = 70 + 30 * np.sin(2 * np.pi * 0.7 * tt_)
    creak[i:i + L_] += (np.sin(2 * np.pi * np.cumsum(f0) / SR) * np.sin(np.pi * tt_ / 1.6) * 0.07)[:N - i]
mix = drone + hiss * 0.03 + creak + rumble * 0.12 * (env(0, SEG[2][1], 1.0) + env(SEG[3][1], SEG[5][1], 1.0) + env(SEG[6][1], END, 1.0))
mix += thr * 0.035 * (env(SEG[3][1], SEG[4][2], 0.8) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * t)))
for tm, g in ((0.02, 0.24), (SEG[1][1] - 0.1, 0.16), (SEG[2][1] - 0.1, 0.16), (SEG[5][1] - 0.1, 0.14), (Y5_3, 0.22), (SEG[6][1] - 0.1, 0.18)):   # low hits
    i = int(tm * SR); L_ = int(3 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 34 * tt_) * np.exp(-tt_ * 1.3) * g)[:N - i]
for tm in list(np.arange(0.6, SEG[1][1], 2.2)) + list(np.arange(SEG[6][1] + 0.4, END - 1.0, 2.4)):   # sonar pings
    i = int(tm * SR); L_ = int(1.8 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 1180 * tt_) * np.exp(-tt_ * 3.6) * 0.05)[:N - i]
for tm in (Y5_2 + 0.9, Y5_2 + 1.9):   # ticks on the overboard list
    i = int(tm * SR); L_ = int(0.25 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 880 * tt_) * np.exp(-tt_ * 25) * 0.08)[:N - i]
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{B}/vo/{sid}.wav'); i = int(T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.5 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip((END - t) / 0.8, 0, 1); mix = mix / np.abs(mix).max() * 0.89
sf.write(f'{B}/s32_audio.wav', mix, SR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{B}/s32_v.mp4', '-i', f'{B}/s32_audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-shortest', '-movflags', '+faststart', OUT], check=True)
json.dump({'T0': T0, 'T1': T1, 'END': END, 'SEG': SEG}, open('/home/claude/snapdoc/pipeline/yorktown/s32_timeline.json', 'w'))
print('S32 OK', OUT, round(END, 2))
