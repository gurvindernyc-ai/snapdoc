# Hadal Stories S34 "A Robot Found a Golden Orb 2 Miles Down. It Was Part of Something Much Bigger" - vertical Short (1080x1920, 30 fps).
# Blender 3D shots (labelled reconstructions, simplified models) + a DNA-test motion graphic,
# bm_george narration, sound design, burned captions. Facts: research.md (2027-01-01 Golden Orb fact-check table).
import sys, os, json, math, subprocess, numpy as np, cv2, soundfile as sf
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/snapdoc/pipeline')
import render as R
from render import text_img
import importlib.util as _iu
_sp = _iu.spec_from_file_location('go_script', '/home/claude/snapdoc/pipeline/goldenorb/script.py'); _m = _iu.module_from_spec(_sp); _sp.loader.exec_module(_m)
SCENES, CAPTXT = _m.SCENES, _m.CAPTXT
SW, SH, FPS = 1080, 1920, 30; R.W, R.H = SW, SH
B = '/home/claude/yt'; OUT = '/home/claude/snapdoc/media/s34_golden_orb.mp4'; VO = f'{B}/vo_go'; AN = f'{B}/anim_go'
GAP = 0.3; t = 0.3; T0 = {}; T1 = {}
for sid, _ in SCENES:
    d = sf.info(f'{VO}/{sid}.wav').duration; T0[sid] = t; T1[sid] = t + d; t += d + GAP
END = T1['g6'] + 2.0; NFR = int(END * FPS)
def at(sid, word):
    txt = dict(SCENES)[sid]; return T0[sid] + (T1[sid] - T0[sid]) * txt.index(word) / len(txt)
A2q = at('g2', 'An egg'); A2r = at('g2', 'A dead'); A3 = at('g3', 'The first'); A3b = at('g3', 'Then they'); A4 = at('g4', 'with tentacles')
A5 = at('g5', 'The animal'); A5b = at('g5', 'Dead')
SEG = [('find', 0.0, T0['g2'] - 0.05), ('close', T0['g2'] - 0.05, T0['g3'] - 0.05), ('collect', T0['g3'] - 0.05, A3 - 0.1), ('dna', A3 - 0.1, T0['g4'] - 0.05),
       ('anemone', T0['g4'] - 0.05, A5 - 0.1), ('gone', A5 - 0.1, T0['g6'] - 0.05), ('end', T0['g6'] - 0.05, END)]
print('END', round(END, 2), [(n, round(a, 2), round(b, 2)) for n, a, b in SEG])
TEST = os.environ.get('TEST')
GAMMA = {'find': 1.15, 'close': 1.1, 'collect': 1.15, 'anemone': 1.15, 'gone': 1.15}
NRAW = 28
CROP = {}
def clip(shot, dur, rev=False):
    raw = NRAW / 6.0; k = (dur + 0.6) / raw; tag = shot + ('_rev' if rev else '')
    vf = f'{CROP.get(shot, "")}setpts={k:.3f}*PTS,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale={SW}:{SH}:flags=lanczos,unsharp=5:5:0.5,eq=contrast=1.06:saturation=1.08:gamma={GAMMA[shot]},format=bgr24'
    if rev: vf = 'reverse,' + vf
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '6', '-i', f'{AN}/{shot}/%04d.jpg', '-vf', vf,
                    '-f', 'rawvideo', '-pix_fmt', 'bgr24', f'{AN}/{tag}.raw'], check=True)
    return np.memmap(f'{AN}/{tag}.raw', np.uint8, 'r').reshape(-1, SH, SW, 3)
DUR = {n: b - a for n, a, b in SEG}
if os.environ.get('NOCLIP'):
    CL = {n: np.zeros((2, SH, SW, 3), np.uint8) + 25 for n in ('find', 'close', 'collect', 'anemone', 'gone', 'end')}
else:
    CL = {'find': clip('find', DUR['find']), 'close': clip('close', DUR['close']), 'collect': clip('collect', DUR['collect']),
          'anemone': clip('anemone', DUR['anemone'] + 0.4), 'gone': clip('gone', DUR['gone'] + DUR['anemone'] + 0.4), 'end': clip('find', DUR['end'], rev=True)}
def ss(a, b, x): return R.sstep(a, b, x)
# ---------- DNA-test card ----------
import cairocffi as cairo
CYAN = (0.55, 0.88, 1.0); GOLD = (1.0, 0.78, 0.35); RED = (1.0, 0.45, 0.4); GREEN = (0.55, 0.95, 0.65)
def ctext(c, txt, x, y, size, col=(1, 1, 1), a=1.0, bold=False, anchor='l'):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    w = c.text_extents(txt)[4]; x = x - w / 2 if anchor == 'c' else (x - w if anchor == 'r' else x)
    c.move_to(x + 2, y + 2); c.set_source_rgba(0, 0, 0, 0.6 * a); c.show_text(txt); c.move_to(x, y); c.set_source_rgba(*col, a); c.show_text(txt)
def dna_frame(tt):
    a0 = SEG[3][1]; s = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH); c = cairo.Context(s)
    g = cairo.LinearGradient(0, 0, 0, SH); g.add_color_stop_rgb(0, 0.02, 0.03, 0.05); g.add_color_stop_rgb(1, 0.0, 0.01, 0.02); c.set_source(g); c.paint()
    for k in range(40):                                   # a faint double helix behind the card
        y = 300 + k * 30 + (tt * 40) % 30; ph = k * 0.5 + tt * 1.5
        for sgn in (1, -1):
            x = SW / 2 + sgn * 220 * math.sin(ph); c.arc(x, y, 7, 0, 2 * math.pi); c.set_source_rgba(*GOLD, 0.18); c.fill()
    ctext(c, 'AT THE SMITHSONIAN', SW / 2, 470, 40, col=CYAN, bold=True, anchor='c', a=ss(a0, a0 + 0.4, tt))
    rows = [('DNA barcoding', False, a0 + 0.2, 'inconclusive'), ('Whole genome', True, A3b + 0.1, 'giant anemone DNA')]
    for k, (lab_, ok, ta, sub) in enumerate(rows):
        y = 720 + k * 220; al = ss(ta, ta + 0.35, tt)
        if al <= 0: continue
        c.set_source_rgba(1, 1, 1, 0.08 * al); c.rectangle(110, y - 90, SW - 220, 170); c.fill()
        ctext(c, lab_, 170, y, 62, bold=True, a=al, col=(1, 1, 1) if ok else (0.85, 0.88, 0.9)); ctext(c, sub, 172, y + 56, 36, a=al, col=GOLD if ok else (0.7, 0.75, 0.8))
        c.set_line_width(12); c.set_line_cap(cairo.LINE_CAP_ROUND)
        if ok:
            c.move_to(SW - 250, y - 20); c.line_to(SW - 215, y + 15); c.line_to(SW - 150, y - 55); c.set_source_rgba(*GREEN, al); c.stroke()
        else:
            c.move_to(SW - 245, y - 55); c.line_to(SW - 165, y + 20); c.move_to(SW - 165, y - 55); c.line_to(SW - 245, y + 20); c.set_source_rgba(*RED, al); c.stroke()
    ctext(c, 'Source: NOAA (22 Apr 2026); Auscavitch et al., PeerJ (24 Dec 2026)', 40, SH - 40, 22, col=(0.7, 0.78, 0.82), a=0.85)
    return np.frombuffer(s.get_data(), np.uint8).reshape(SH, SW, 4)[..., :3].copy()
# ---------- overlays ----------
def fit(im, maxw=1000):
    if im.shape[1] <= maxw: return im
    k = maxw / im.shape[1]; return cv2.resize(im, (maxw, int(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
H1 = fit(text_img('2 MILES DOWN:', 'Black', 92, display=True)); H2 = fit(text_img('A GOLDEN ORB', 'Black', 140, color=(255, 200, 120), display=True))
RECON = text_img('3D RECONSTRUCTION · NOT REAL FOOTAGE · SIMPLIFIED MODELS', 'Medium', 22, color=(210, 220, 230))
LOCK = R.brand_lockup(); SUBL = text_img('Full documentaries on the channel', 'Regular', 34, color=(205, 228, 240))
def lab(big, small, a, b, y=980, col=(120, 225, 255)):
    return (fit(text_img(big, 'Black', 80, color=col, display=True), 980), fit(text_img(small, 'SemiBold', 30, color=(225, 235, 245), spacing=2), 980), a, b, y)
LABELS = [lab('GULF OF ALASKA · 3,250 m', 'NOAA ROBOT DEEP DISCOVERER · 30 AUG 2023', 0.2, T1['g1'] + 0.2, y=1060),
          lab('≈ 10 cm WIDE', 'A TORN HOLE NEAR ITS BASE', T0['g2'] + 0.1, A2q - 0.05, col=(255, 210, 140), y=330),
          lab('EGG CASE?', 'FIRST GUESSES ON THE SHIP', A2q, A2r - 0.05, col=(255, 255, 255), y=330),
          lab('DEAD SPONGE?', 'FIRST GUESSES ON THE SHIP', A2r, T1['g2'] + 0.2, col=(255, 255, 255), y=330),
          lab('COLLECTED WHOLE', 'SUCTION SAMPLER · AUG 2023', T0['g3'] + 0.1, A3 - 0.15, y=330),
          lab('RELICANTHUS DAPHNEAE', 'GIANT DEEP-SEA ANEMONE · REBUILT IN 3D', T0['g4'] + 0.1, A4 - 0.05, col=(255, 170, 210), y=330),
          lab('TENTACLES UP TO ~2 m', "IN LARGE ONES · THIS ONE'S SIZE IS UNKNOWN", A4, T1['g4'] + 0.2, y=330),
          lab('THE ORB = ITS BASE', 'THE PART THAT GRIPS THE ROCK', T0['g5'] + 0.1, A5 - 0.1, col=(255, 210, 140), y=330),
          lab('DIED? OR MOVED?', 'NOAA: NOBODY KNOWS WHICH', A5b - 0.2, T1['g5'] + 0.25, col=(255, 255, 255), y=330),
          lab('THE FOOTPRINT', 'NOT THE ANIMAL', T0['g6'] + 0.1, END - 2.3, col=(255, 210, 140), y=330)]
SRC = {'find': 'Orb: NOAA Ocean Exploration, Seascape Alaska 5 (2023)', 'close': 'Size, hole, guesses: NOAA Ocean Exploration (7 Sep 2023)',
       'collect': 'Suction sampler: NOAA (2023); PeerJ 22011 (2026)', 'anemone': 'ID: NOAA (22 Apr 2026); PeerJ 22011 · tentacle size: Daly 2006 / PeerJ',
       'gone': 'NOAA (22 Apr 2026): "It could have died or moved to a new home"', 'end': 'Sources: NOAA; Smithsonian; Auscavitch et al., PeerJ 2026'}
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
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', f'{B}/s34_v.mp4'], stdin=subprocess.PIPE)
FRAMES = [int(float(x) * FPS) for x in TEST.split(',')] if TEST else range(NFR)
XF = 0.35
XFW = {4: 0.9}                                                      # slow dissolve: the anemone fades off its base
def seg_frame(i, tt):
    n, a, b = SEG[i]
    if n == 'dna': return dna_frame(tt)
    if n == 'gone': a = SEG[4][1]                                  # same camera path as 'anemone': continue from where it is
    arr = CL[n]; k = min(len(arr) - 1, int((tt - a) * FPS)); fr = np.array(arr[k], dtype=np.float32)
    fr = np.clip(fr * VIG + grains[int(tt * FPS) % 6][:, :, None], 0, 255).astype(np.uint8)
    R.blend(fr, RECON, (SW - RECON.shape[1]) // 2, SH - 330); R.blend(fr, SRCI[n], 30, SH - 50)
    return fr
for f in FRAMES:
    tt = f / FPS
    i = max(k for k, s_ in enumerate(SEG) if s_[1] <= tt + 1e-6)
    fr = seg_frame(i, tt)
    xf = XFW.get(i, XF)
    if i + 1 < len(SEG) and tt > SEG[i][2] - xf:
        al = ss(SEG[i][2] - xf, SEG[i][2], tt); fr = cv2.addWeighted(fr, 1 - al, seg_frame(i + 1, tt), al, 0)
    ha = 1 - ss(T1['g1'] - 0.6, T1['g1'] - 0.1, tt)          # hook title, first frame on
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
mix = drone + hiss * 0.03 + rumble * 0.10 * (env(0, SEG[2][2], 1.0) + env(SEG[4][1], END, 1.0))
mix += thr * 0.04 * env(SEG[2][1], SEG[2][2], 0.4) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.5 * t))          # suction sampler
for tm in list(np.arange(0.6, SEG[1][1], 2.2)) + list(np.arange(SEG[6][1] + 0.4, END - 1.0, 2.4)):   # sonar pings
    i = int(tm * SR); L_ = int(1.8 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 1180 * tt_) * np.exp(-tt_ * 3.6) * 0.05)[:N - i]
for tm in (SEG[3][1] + 0.2, A3b + 0.1):   # ticks on the DNA card
    i = int(tm * SR); L_ = int(0.25 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 880 * tt_) * np.exp(-tt_ * 25) * 0.08)[:N - i]
for tm, g in ((0.02, 0.24), (SEG[1][1] - 0.1, 0.14), (SEG[3][1] - 0.1, 0.14), (SEG[4][1] - 0.1, 0.2), (A5, 0.2), (SEG[6][1] - 0.1, 0.18)):   # low hits
    i = int(tm * SR); L_ = int(3 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 34 * tt_) * np.exp(-tt_ * 1.3) * g)[:N - i]
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{VO}/{sid}.wav'); i = int(T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.5 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip((END - t) / 0.8, 0, 1); mix = mix / np.abs(mix).max() * 0.89
sf.write(f'{B}/s34_audio.wav', mix, SR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{B}/s34_v.mp4', '-i', f'{B}/s34_audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-shortest', '-movflags', '+faststart', OUT], check=True)
json.dump({'T0': T0, 'T1': T1, 'END': END, 'SEG': SEG}, open('/home/claude/snapdoc/pipeline/goldenorb/s34_timeline.json', 'w'))
print('S34 OK', OUT, round(END, 2))
