# Hadal Stories S27 "Where Space Stations Go to Die" - vertical Short (1080x1920, 30 fps).
# Map (real coastlines, Basemap/GSHHS, Lambert equal-area centred on Point Nemo) -> to-scale ISS vs nearest-land graphic ->
# 3D re-entry (reconstruction) -> deorbit-area map -> 3D descent to the abyssal plain with depth counter. Narration bm_george, sound design, burned captions.
import sys, json, math, subprocess, textwrap, numpy as np, cv2, soundfile as sf, cairocffi as cairo
from scipy.signal import butter, sosfilt
sys.path.insert(0, '/home/claude/snapdoc/pipeline'); sys.path.insert(0, '/home/claude/snapdoc/pipeline/nemo')
import render as R
from render import text_img
import importlib.util as _iu
_sp = _iu.spec_from_file_location('nemo_script', '/home/claude/snapdoc/pipeline/nemo/script.py'); _m = _iu.module_from_spec(_sp); _sp.loader.exec_module(_m); SCENES = _m.SCENES
SW, SH, FPS = 1080, 1920, 30; R.W, R.H = SW, SH
B = '/home/claude/pn'; OUT = '/home/claude/snapdoc/media/s27_point_nemo.mp4'
# ---------- timeline ----------
GAP = 0.35; t = 0.3; T0 = {}; T1 = {}
for sid, _ in SCENES:
    d = sf.info(f'{B}/vo/{sid}.wav').duration; T0[sid] = t; T1[sid] = t + d; t += d + GAP
END = T1['n5'] + 1.6; NFR = int(END * FPS)
print('END', round(END, 2))
# ---------- 3D clips (8 fps frames -> stretched, motion-interpolated 30 fps) ----------
def clip(shot, dur):
    raw = 40 / 8.0; k = dur / raw; mp4 = f'{B}/anim/{shot}.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '8', '-i', f'{B}/anim/{shot}/%04d.jpg', '-vf',
                    f'setpts={k:.3f}*PTS,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale={SW}:{SH}:flags=lanczos,format=bgr24',
                    '-f', 'rawvideo', '-pix_fmt', 'bgr24', f'{B}/anim/{shot}.raw'], check=True)
    a = np.fromfile(f'{B}/anim/{shot}.raw', np.uint8); return a.reshape(-1, SH, SW, 3)
import os
TEST = os.environ.get('TEST')
if TEST:
    RE = np.zeros((2, SH, SW, 3), np.uint8) + 30; DE = RE
else:
    RE = clip('reentry', T0['n4'] - T0['n3'] + 0.2)
    DE = clip('descent', END - T0['n5'] + 0.2)
# ---------- map ----------
from mpl_toolkits.basemap import Basemap
NEMO = (-123.3933, -48.8767)
ISL = [('Ducie Island', (-124.7833, -24.6667), 'Pitcairn Islands'), ('Motu Nui', (-109.4533, -27.2017), 'Easter Island'), ('Maher Island', (-126.3667, -72.9667), 'Antarctica')]
MW, MH = 7.2e6, 12.8e6
m = Basemap(projection='laea', lon_0=NEMO[0], lat_0=NEMO[1] + 1.5, width=MW, height=MH, resolution='i')
POLYS = []
for xy, typ in zip(m.coastpolygons, m.coastpolygontypes):
    if typ != 1: continue
    xs_, ys_ = xy
    if max(xs_) - min(xs_) > 0.8 * MW and max(ys_) - min(ys_) > 0.8 * MH: continue   # skip the map-frame artefact
    POLYS.append(list(zip(xs_, ys_)))
SEGS = [list(seg) for seg in m.coastsegs]
def mp(lon, lat, zoom=1.0):
    x, y = m(lon, lat); cx, cy = m(*NEMO)
    s = SW / MW * zoom
    return SW / 2 + (x - cx) * s, SH * 0.47 - (y - cy) * s
def draw_map(c, zoom, a=1.0):
    g = cairo.LinearGradient(0, 0, 0, SH); g.add_color_stop_rgb(0, 0.010, 0.04, 0.075); g.add_color_stop_rgb(1, 0.004, 0.018, 0.04)
    c.set_source(g); c.paint()
    c.set_source_rgba(0.45, 0.7, 0.9, 0.05); c.set_line_width(1)
    for lon in range(-170, -70, 10):
        c.new_path()
        for k, lat in enumerate(np.linspace(-85, 0, 60)):
            x, y = mp(lon, lat, zoom); (c.move_to if k == 0 else c.line_to)(x, y)
        c.stroke()
    for lat in range(-80, 0, 10):
        c.new_path()
        for k, lon in enumerate(np.linspace(-180, -60, 80)):
            x, y = mp(lon, lat, zoom); (c.move_to if k == 0 else c.line_to)(x, y)
        c.stroke()
    for xy in POLYS:
        c.new_path()
        for k, (x, y) in enumerate(xy):
            cx, cy = m(*NEMO); s = SW / MW * zoom
            px, py = SW / 2 + (x - cx) * s, SH * 0.47 - (y - cy) * s
            (c.move_to if k == 0 else c.line_to)(px, py)
        c.close_path(); c.set_source_rgba(0.12, 0.15, 0.17, a); c.fill()
    cx, cy = m(*NEMO); s_ = SW / MW * zoom
    for seg in SEGS:
        c.new_path()
        for k, (x, y) in enumerate(seg):
            px, py = SW / 2 + (x - cx) * s_, SH * 0.47 - (y - cy) * s_
            (c.move_to if k == 0 else c.line_to)(px, py)
        c.set_source_rgba(0.45, 0.85, 1.0, 0.75 * a); c.set_line_width(2); c.stroke()
def surf():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH); return s, cairo.Context(s)
def to_bgr(s):
    a = np.frombuffer(s.get_data(), np.uint8).reshape(SH, SW, 4); return a[..., :3].copy()
def ctext(c, txt, x, y, size, col=(1, 1, 1), a=1.0, bold=False, anchor='l'):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    w = c.text_extents(txt)[4]
    if anchor == 'c': x -= w / 2
    if anchor == 'r': x -= w
    c.move_to(x + 2, y + 2); c.set_source_rgba(0, 0, 0, 0.6 * a); c.show_text(txt)
    c.move_to(x, y); c.set_source_rgba(*col, a); c.show_text(txt)
def ss(a, b, x): return R.sstep(a, b, x)
GOLD = (1.0, 0.78, 0.35); CYAN = (0.55, 0.88, 1.0)
def map_frame(tt):
    s, c = surf()
    zoom = 0.85 + 0.06 * ss(T0['n1'], T1['n1'], tt)
    draw_map(c, zoom)
    nx, ny = mp(*NEMO, zoom)
    for k, (name, (lo, la), sub) in enumerate(ISL):
        st = T0['n1'] + 2.6 + 0.5 * k; u = ss(st, st + 1.4, tt)
        if u <= 0: continue
        ix, iy = mp(lo, la, zoom)
        pts = [mp(NEMO[0] + (lo - NEMO[0]) * f, NEMO[1] + (la - NEMO[1]) * f, zoom) for f in np.linspace(0, u, 40)]
        c.new_path(); c.move_to(*pts[0])
        for p in pts[1:]: c.line_to(*p)
        c.set_source_rgba(*CYAN, 0.85); c.set_line_width(3); c.set_dash([14, 10]); c.stroke(); c.set_dash([])
        if u > 0.98:
            c.arc(ix, iy, 9, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.95); c.fill()
            dx = -1 if name == 'Ducie Island' else 1
            ox = ix + (-24 if dx < 0 else 24); anc = 'r' if dx < 0 else 'l'
            if name == 'Maher Island': ox, anc = ix + 24, 'l'
            ctext(c, name, ox, iy - 4, 32, a=ss(st + 1.4, st + 1.8, tt), bold=True, anchor=anc)
            ctext(c, sub, ox, iy + 32, 24, col=(0.75, 0.85, 0.9), a=ss(st + 1.4, st + 1.8, tt), anchor=anc)
    # distance badge
    ba = ss(T0['n1'] + 4.6, T0['n1'] + 5.2, tt)
    if ba > 0:
        ctext(c, '2,688 km', nx + 40, ny + 120, 64, col=CYAN, a=ba, bold=True)
        ctext(c, 'to the nearest land', nx + 40, ny + 162, 26, col=(0.8, 0.9, 0.95), a=ba)
    pr = 0.5 + 0.5 * math.sin(tt * 4)
    c.arc(nx, ny, 26 + 22 * pr, 0, 2 * math.pi); c.set_source_rgba(*GOLD, 0.25 * (1 - pr)); c.fill()
    c.arc(nx, ny, 13, 0, 2 * math.pi); c.set_source_rgba(*GOLD, 1); c.fill()
    ctext(c, 'POINT NEMO', nx - 30, ny - 40, 44, col=GOLD, bold=True, anchor='r')
    ctext(c, "48°52.6′S  123°23.6′W", nx - 30, ny - 6, 24, col=(0.9, 0.85, 0.7), anchor='r')
    ctext(c, 'Map: GSHHS coastlines · distances: NOAA', 40, SH - 40, 22, col=(0.7, 0.78, 0.82), a=0.8)
    return to_bgr(s)
def orbit_frame(tt):
    s, c = surf(); u = ss(T0['n2'], T0['n2'] + 1.2, tt)
    g = cairo.LinearGradient(0, 0, 0, SH); g.add_color_stop_rgb(0, 0.0, 0.0, 0.02); g.add_color_stop_rgb(0.62, 0.02, 0.05, 0.1); g.add_color_stop_rgb(1, 0.01, 0.06, 0.1)
    c.set_source(g); c.paint()
    rr = np.random.default_rng(3)
    for k in range(160):
        x, y = rr.uniform(0, SW), rr.uniform(0, SH * 0.6); c.arc(x, y, rr.uniform(0.6, 1.8), 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, rr.uniform(0.2, 0.8)); c.fill()
    sea = SH * 0.58; px_km = 900 / 2688.0
    c.rectangle(0, sea, SW, SH - sea); c.set_source_rgba(0.02, 0.09, 0.15, 1); c.fill()
    c.move_to(0, sea); c.line_to(SW, sea); c.set_source_rgba(*CYAN, 0.6); c.set_line_width(2); c.stroke()
    x0 = 110
    c.arc(x0, sea, 11, 0, 2 * math.pi); c.set_source_rgba(*GOLD, 1); c.fill(); ctext(c, 'Point Nemo', x0 - 10, sea + 50, 30, col=GOLD, bold=True)
    # horizontal: nearest land 2,688 km
    L = 2688 * px_km * u
    c.move_to(x0, sea - 4); c.line_to(x0 + L, sea - 4); c.set_source_rgba(*CYAN, 0.9); c.set_line_width(6); c.stroke()
    if u > 0.95:
        c.rectangle(x0 + 2688 * px_km - 4, sea - 40, 8, 40); c.set_source_rgba(1, 1, 1, 0.9); c.fill()
        ctext(c, 'nearest land', x0 + 2688 * px_km, sea - 56, 28, anchor='r'); ctext(c, '2,688 km', x0 + 2688 * px_km, sea + 50, 40, col=CYAN, bold=True, anchor='r')
    # vertical: ISS ~400 km up
    v = ss(T0['n2'] + 1.0, T0['n2'] + 2.4, tt); H_ = 400 * px_km * v
    c.move_to(x0, sea - 4); c.line_to(x0, sea - 4 - H_); c.set_source_rgba(1, 1, 1, 0.9); c.set_line_width(4); c.stroke()
    if v > 0.95:
        iy = sea - 4 - 400 * px_km
        c.rectangle(x0 - 26, iy - 5, 52, 10); c.set_source_rgba(0.9, 0.9, 0.95, 1); c.fill(); c.rectangle(x0 - 6, iy - 12, 12, 24); c.fill()
        ctext(c, 'Space station', x0 + 44, iy - 10, 30, bold=True); ctext(c, '≈ 400 km up', x0 + 44, iy + 26, 30, col=(0.85, 0.9, 1.0))
    ctext(c, 'drawn to scale', SW - 40, SH * 0.58 - 120, 24, col=(0.7, 0.78, 0.82), anchor='r', a=u)
    ctext(c, 'Distances: NOAA · ISS altitude: NASA', 40, SH - 40, 22, col=(0.7, 0.78, 0.82), a=0.8)
    return to_bgr(s)
def zone_frame(tt):
    s, c = surf(); zoom = 0.72
    draw_map(c, zoom); nx, ny = mp(*NEMO, zoom)
    u = ss(T0['n4'], T0['n4'] + 1.2, tt)
    for k in range(3):
        c.save(); c.translate(nx, ny); c.scale(1.0, 2.3); c.arc(0, 0, 150 - 40 * k, 0, 2 * math.pi); c.restore()
        c.set_source_rgba(1.0, 0.45, 0.2, 0.12 * u); c.fill()
    c.arc(nx, ny, 11, 0, 2 * math.pi); c.set_source_rgba(*GOLD, 1); c.fill()
    ctext(c, 'POINT NEMO', nx + 26, ny + 10, 36, col=GOLD, bold=True)
    ctext(c, 'International Space Station', SW / 2, 560, 46, bold=True, anchor='c', a=u)
    ctext(c, 'planned controlled re-entry after 2030', SW / 2, 612, 34, col=(1.0, 0.75, 0.55), anchor='c', a=u)
    ctext(c, 'into the uninhabited ocean around Point Nemo', SW / 2, 656, 28, col=(0.85, 0.9, 0.95), anchor='c', a=u)
    ctext(c, 'Area shown is approximate · Source: NASA ISS Transition Report (2022)', 40, SH - 40, 22, col=(0.7, 0.78, 0.82), a=0.8)
    return to_bgr(s)
# ---------- text overlays ----------
def fit(im, maxw=1000):
    if im.shape[1] <= maxw: return im
    k = maxw / im.shape[1]; return cv2.resize(im, (maxw, int(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
H1 = fit(text_img('WHERE SPACE STATIONS', 'Black', 78, display=True)); H2 = fit(text_img('GO TO DIE', 'Black', 78, color=(255, 200, 120), display=True))
LOCK = R.brand_lockup()
RECON = text_img('3D RECONSTRUCTION · NOT REAL FOOTAGE', 'Medium', 24, color=(210, 220, 230))
O_RE1 = text_img('263+ SPACECRAFT', 'Black', 70, color=(255, 200, 120), display=True)
O_RE2 = text_img('brought down here, 1971–2018', 'SemiBold', 36)
O_RE3 = text_img('incl. Mir space station · 23 March 2001', 'Medium', 30, color=(220, 228, 235))
O_SRC_RE = text_img('Sources: BBC Future (2023) · NASA history (Mir)', 'Regular', 22, color=(190, 200, 210))
O_SRC_DE = text_img('Depth estimate: Wessel, Oceanography (2010) · seafloor is a reconstruction', 'Regular', 22, color=(190, 200, 210))
CAPS = []
for sid, txt in SCENES:
    words = txt.split(); chunks = []; cur = []
    for w_ in words:
        cur.append(w_)
        if len(' '.join(cur)) > 26 or w_.endswith(('.', '?', ':', ',')) and len(' '.join(cur)) > 12: chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    tot = sum(len(' '.join(c_)) + 3 for c_ in chunks); d = T1[sid] - T0[sid]; tt = T0[sid]
    for c_ in chunks:
        dd = d * (len(' '.join(c_)) + 3) / tot; CAPS.append((tt, tt + dd, ' '.join(c_))); tt += dd
CIMG = {}
def cap_img(s):
    if s not in CIMG: CIMG[s] = fit(text_img(s, 'Bold', 60, color=(255, 255, 255)), 980)
    return CIMG[s]
def depth_img(dm, final):
    txt = f'{int(dm):,} m' if not final else '≈ 3,650 m'
    return text_img(txt, 'Black', 88, color=(150, 225, 255), display=True)
# ---------- render ----------
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', f'{B}/s27_v.mp4'], stdin=subprocess.PIPE)
FRAMES = [int(float(x) * FPS) for x in TEST.split(',')] if TEST else range(NFR)
for f in FRAMES:
    tt = f / FPS
    if tt < T0['n2'] - GAP / 2: fr = map_frame(tt)
    elif tt < T0['n3'] - GAP / 2: fr = orbit_frame(tt)
    elif tt < T0['n4'] - GAP / 2:
        i = min(len(RE) - 1, int((tt - (T0['n3'] - GAP / 2)) * FPS)); fr = RE[i].copy()
        R.blend(fr, RECON, 30, SH - 360)
        a = ss(T0['n3'] + 3.6, T0['n3'] + 4.2, tt)
        R.blend(fr, O_RE1, (SW - O_RE1.shape[1]) // 2, 600, a); R.blend(fr, O_RE2, (SW - O_RE2.shape[1]) // 2, 690, a)
        R.blend(fr, O_RE3, (SW - O_RE3.shape[1]) // 2, 750, ss(T0['n3'] + 9.6, T0['n3'] + 10.1, tt)); R.blend(fr, O_SRC_RE, 30, SH - 50)
    elif tt < T0['n5'] - GAP / 2: fr = zone_frame(tt)
    else:
        i = min(len(DE) - 1, int((tt - (T0['n5'] - GAP / 2)) * FPS)); fr = DE[i].copy()
        R.blend(fr, RECON, 30, SH - 360)
        u = ss(T0['n5'], END - 1.4, tt); dm = 3650 * u
        di = depth_img(dm, u > 0.995); R.blend(fr, di, (SW - di.shape[1]) // 2, 620)
        lab = text_img('estimated depth at Point Nemo' if u > 0.995 else 'descending', 'Medium', 30, color=(200, 220, 235))
        R.blend(fr, lab, (SW - lab.shape[1]) // 2, 730); R.blend(fr, O_SRC_DE, 30, SH - 50)
    # dark band for hook legibility
    fr[:430] = (fr[:430].astype(np.float32) * 0.55).astype(np.uint8)
    ha = min(1.0, tt / 0.3)
    R.blend(fr, H1, (SW - H1.shape[1]) // 2, 200, ha); R.blend(fr, H2, (SW - H2.shape[1]) // 2, 200 + H1.shape[0] + 6, ha)
    for a_, b_, s_ in CAPS:
        if a_ <= tt < b_:
            im = cap_img(s_); R.blend(fr, im, (SW - im.shape[1]) // 2, 1340)
    R.blend(fr, LOCK, (SW - LOCK.shape[1]) // 2, 1640, ss(END - 2.2, END - 1.4, tt) if tt > T0['n5'] else 0.0)
    fr = (fr.astype(np.float32) * min(1.0, tt / 0.25, (END - tt) / 0.5)).astype(np.uint8)
    if TEST: cv2.imwrite(f'{B}/test_{f}.jpg', cv2.resize(fr, (360, 640))); continue
    enc.stdin.write(fr.tobytes())
enc.stdin.close(); enc.wait()
if TEST: sys.exit()
# ---------- audio ----------
SR = 24000; N = int(END * SR); t = np.arange(N) / SR; rng = np.random.default_rng(1)
def env(a, b, d=1.0): return np.clip((t - a) / d, 0, 1) * np.clip((b - t) / d, 0, 1)
noise = rng.normal(size=N)
drone = 0.05 * np.sin(2 * np.pi * 43 * t) + 0.025 * np.sin(2 * np.pi * 64.5 * t + 1) + 0.012 * np.sin(2 * np.pi * 86 * t + 2)
wind = sosfilt(butter(2, [200, 1500], 'bandpass', fs=SR, output='sos'), noise); wind /= np.abs(wind).max()
rumble = sosfilt(butter(2, 90, 'low', fs=SR, output='sos'), noise); rumble /= np.abs(rumble).max()
crack = sosfilt(butter(2, [800, 5000], 'bandpass', fs=SR, output='sos'), noise * (rng.random(N) < 0.004)); crack /= max(1e-6, np.abs(crack).max())
mix = drone * 0.8 + wind * 0.04 * (env(0, T0['n3'], 1.5) + 0.5 * env(T0['n4'], T0['n5'], 1.0))
mix += rumble * 0.22 * env(T0['n3'] - 0.2, T0['n4'], 0.8) + crack * 0.08 * env(T0['n3'] + 0.5, T0['n4'] - 0.5, 1.0)
for tm, g in ((0.05, 0.2), (T0['n3'] - 0.15, 0.28), (T0['n5'] - 0.1, 0.2)):
    i = int(tm * SR); L_ = int(3 * SR); tt_ = np.arange(L_) / SR; mix[i:i + L_] += (np.sin(2 * np.pi * 36 * tt_) * np.exp(-tt_ * 1.3) * g)[:N - i]
for tm in np.arange(T0['n5'] + 0.4, END - 1.0, 2.6):
    i = int(tm * SR); L_ = int(2 * SR); tt_ = np.arange(L_) / SR; p = np.sin(2 * np.pi * 1150 * tt_) * np.exp(-tt_ * 3.4) * 0.06; mix[i:i + L_] += p[:N - i]
vo = np.zeros(N)
for sid, _ in SCENES:
    a, sr = sf.read(f'{B}/vo/{sid}.wav'); i = int(T0[sid] * SR); vo[i:i + len(a)] += a[:N - i]
venv = np.convolve(np.abs(vo) > 0.01, np.ones(int(0.4 * SR)) / int(0.4 * SR), 'same')
mix = mix * (1 - 0.5 * np.clip(venv * 3, 0, 1)) + vo * 0.95
mix *= np.clip(t / 0.3, 0, 1) * np.clip((END - t) / 0.8, 0, 1); mix = mix / np.abs(mix).max() * 0.89
sf.write(f'{B}/s27_audio.wav', mix, SR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{B}/s27_v.mp4', '-i', f'{B}/s27_audio.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', OUT], check=True)
json.dump({'T0': T0, 'T1': T1, 'END': END}, open(f'{B}/s27_timeline.json', 'w'))
print('S27 OK', OUT, round(END, 2))
