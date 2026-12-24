# Hadal Stories Ep10 compositor: Blender 3D clips + motion graphics (cairo) + burned captions -> film_video.mp4
# Usage: python3 film.py [part a b]   (renders seconds a..b; default whole film)  |  python3 film.py still <t> <out.jpg>
import os, sys, math, json, subprocess, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/beaked')
from script import SCENES
B = '/home/claude/bw'
W, H, FPS = 1920, 1080, 30
GAP = 0.7
dur = {sid: sf.info(f'{B}/vo/{sid}.wav').duration for sid, _ in SCENES}
EXTRA = {'s03': 3.6, 's10': 0.8, 's12': 0.6, 's16': 0.6, 's18': 0.9, 's20': 0.8}
T0 = {}; t = 0.8
for sid, _ in SCENES:
    T0[sid] = t; t += dur[sid] + GAP + EXTRA.get(sid, 0)
END = t + 7.0
T1 = {sid: T0[sid] + dur[sid] + GAP + EXTRA.get(sid, 0) for sid, _ in SCENES}
TITLE = (T0['s03'] + dur['s03'] + 0.4, T1['s03'])

def ss(a, b, x):
    if b == a: return float(x >= b)
    x = min(max((x - a) / (b - a), 0), 1); return x * x * (3 - 2 * x)
def fade(x, a, b, d=0.6): return ss(a, a + d, x) * (1 - ss(b - d, b, x))
WHITE = (0.95, 0.96, 0.98); GOLD = (1.0, 0.78, 0.3); CYAN = (0.45, 0.88, 1.0); RED = (1.0, 0.45, 0.38); DIM = (0.62, 0.68, 0.76); GREEN = (0.45, 1.0, 0.65)

def text(c, s, x, y, size, col=WHITE, a=1.0, bold=True, center=True, box=False, light=False):
    if a <= 0.003: return
    c.select_font_face('Inter Light' if light else 'Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    wdt = c.text_extents(s)[4]; xx = x - wdt / 2 if center else x
    if box:
        c.set_source_rgba(0.0, 0.02, 0.05, 0.62 * a); c.rectangle(xx - 20, y - size * 1.0, wdt + 40, size * 1.42); c.fill()
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(xx, y); c.text_path(s); c.set_source_rgba(0, 0, 0, 0.55 * a); c.set_line_width(max(2, size / 9)); c.stroke_preserve()
    c.set_source_rgba(*col, a); c.fill()
    return wdt

# ---------------- 3D clips (8 fps renders, stretched 2x and motion-interpolated to 30 fps) ----------------
class Clip:
    def __init__(self, name):
        self.path = f'{B}/anim/{name}.mp4'; self.cap = None; self.idx = -1; self.cur = None
        self.n = int(cv2.VideoCapture(self.path).get(cv2.CAP_PROP_FRAME_COUNT)) if os.path.exists(self.path) else 0
    def frame(self, i):
        if self.n == 0: return np.full((432, 768, 3), 12, np.uint8)
        i = max(0, min(self.n - 1, i))
        if self.cap is None or i < self.idx: self.cap = cv2.VideoCapture(self.path); self.idx = -1
        while self.idx < i:
            ok, im = self.cap.read()
            if not ok: break
            self.cur = im; self.idx += 1
        return self.cur
CL = {}
def clip(name, u, zoom=1.0, cx=0.5, cy=0.5, bright=1.0):
    """u: seconds into the 30 fps clip"""
    if name not in CL: CL[name] = Clip(name)
    im = CL[name].frame(int(u * FPS)).astype(np.float32) / 255
    h, w = im.shape[:2]
    if zoom > 1.0:
        zw, zh = w / zoom, h / zoom; x0 = (w - zw) * cx; y0 = (h - zh) * cy
        M = np.float32([[W / zw, 0, -x0 * W / zw], [0, H / zh, -y0 * H / zh]])
        im = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC)
    else: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
    im = np.clip((im - 0.01) * 1.25 * bright, 0, 1) ** 0.92     # lift the dark renders a little
    return im
def clip_len(name):
    if name not in CL: CL[name] = Clip(name)
    return CL[name].n / FPS

# ---------------- maps from real coastlines (GSHHS via basemap) ----------------
MAPS = {}
def map_layer(key):
    if key in MAPS: return MAPS[key]
    from mpl_toolkits.basemap import Basemap
    if key == 'socal': box = (-127.5, 26.0, -105.5, 36.2)
    else: box = (-162.6, 17.6, -152.9, 22.6)
    m = Basemap(projection='merc', llcrnrlon=box[0], llcrnrlat=box[1], urcrnrlon=box[2], urcrnrlat=box[3], resolution='h')
    sx = W / (m.urcrnrx - m.llcrnrx); sy = H / (m.urcrnry - m.llcrnry); s_ = min(sx, sy)
    ox = (W - (m.urcrnrx - m.llcrnrx) * s_) / 2; oy = (H - (m.urcrnry - m.llcrnry) * s_) / 2
    def P(lon, lat):
        x, y = m(lon, lat); return ox + (x - m.llcrnrx) * s_, H - (oy + (y - m.llcrnry) * s_)
    polys = []
    for xy, typ in zip(m.coastpolygons, m.coastpolygontypes):
        if typ != 1: continue
        xs, ys = xy; pts = [(ox + (x - m.llcrnrx) * s_, H - (oy + (y - m.llcrnry) * s_)) for x, y in zip(xs, ys)]
        polys.append(pts)
    MAPS[key] = (polys, P); return MAPS[key]
def draw_map(c, key, a, t):
    polys, P = map_layer(key)
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.012, 0.05, 0.09); g.add_color_stop_rgb(1, 0.004, 0.02, 0.045)
    c.set_source(g); c.paint_with_alpha(a)
    c.set_source_rgba(0.45, 0.7, 0.9, 0.05 * a); c.set_line_width(1)
    for k in range(0, W, 80): c.move_to(k, 0); c.line_to(k, H)
    for k in range(0, H, 80): c.move_to(0, k); c.line_to(W, k)
    c.stroke()
    for pts in polys:
        c.new_path(); c.move_to(*pts[0])
        for p in pts[1:]: c.line_to(*p)
        c.close_path(); c.set_source_rgba(0.10, 0.13, 0.15, a); c.fill_preserve(); c.set_source_rgba(0.45, 0.85, 1.0, 0.75 * a); c.set_line_width(2); c.stroke()
    return P

# ---------------- spectrogram motion graphic (illustration from published pulse parameters) ----------------
def spectro(c, t, a, x0, y0, w, h, pulses, f_lo, f_hi, fmax=100, label=True, hearing=False, peak=None, col=CYAN):
    if a <= 0: return
    c.set_source_rgba(0.0, 0.03, 0.06, 0.75 * a); c.rectangle(x0, y0, w, h); c.fill()
    c.set_source_rgba(*DIM, 0.6 * a); c.set_line_width(2); c.move_to(x0, y0); c.line_to(x0, y0 + h); c.line_to(x0 + w, y0 + h); c.stroke()
    def fy(f): return y0 + h - h * f / fmax
    for f in range(0, fmax + 1, 20):
        c.set_source_rgba(*DIM, 0.25 * a); c.set_line_width(1); c.move_to(x0, fy(f)); c.line_to(x0 + w, fy(f)); c.stroke()
        text(c, f'{f}', x0 - 16, fy(f) + 8, 22, DIM, a * 0.8, bold=False, center=False) if False else None
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(22); c.set_source_rgba(*DIM, 0.85 * a)
        e = c.text_extents(f'{f}'); c.move_to(x0 - 14 - e[4], fy(f) + 8); c.show_text(f'{f}')
    c.save(); c.translate(x0 - 70, y0 + h / 2); c.rotate(-math.pi / 2); text(c, 'kHz', 0, 0, 24, DIM, a * 0.9, bold=False); c.restore()
    if hearing:
        ha = a * ss(0, 1, hearing)
        c.set_source_rgba(1.0, 0.78, 0.3, 0.16 * ha); c.rectangle(x0, fy(20), w, fy(0) - fy(20)); c.fill()
        text(c, 'HUMAN HEARING  (up to ~20 kHz)', x0 + 20, fy(20) + 36, 26, GOLD, ha, center=False)
    if peak is not None:
        pa = a * ss(0, 1, peak)
        c.set_source_rgba(*GREEN, 0.7 * pa); c.set_dash([10, 8]); c.set_line_width(2); c.move_to(x0, fy(43)); c.line_to(x0 + w, fy(43)); c.stroke(); c.set_dash([])
        text(c, 'PEAK ≈ 43 kHz', x0 + w - 230, fy(43) - 14, 28, GREEN, pa, center=False)
    for (tp, xp) in pulses:   # each pulse: a short upsweep, drawn as a slanted bright stroke with a glow, fading with age
        age = t - tp
        if age < 0 or age > 3.5: continue
        al = a * (1 - age / 3.5) ** 1.3; px = x0 + xp * w
        for lw, aa in ((16, 0.08), (8, 0.22), (3, 1.0)):
            g = cairo.LinearGradient(px, fy(f_lo), px + 10, fy(f_hi)); g.add_color_stop_rgba(0, *col, 0.0); g.add_color_stop_rgba(0.55, *col, aa * al); g.add_color_stop_rgba(1, *col, 0.1 * al)
            c.set_source(g); c.set_line_width(lw); c.move_to(px, fy(f_lo)); c.line_to(px + 10, fy(f_hi)); c.stroke()
    if label: text(c, 'ILLUSTRATION FROM PUBLISHED PULSE PARAMETERS · NOT A RECORDING', x0 + w / 2, y0 + h + 52, 20, DIM, a * 0.8, bold=False)
CLICKS = []   # (time, kind) for the sound mix
def train(t0, t1, ipi, seed=0, jitter=0.15):
    rng = np.random.default_rng(seed); out = []; tt = t0
    while tt < t1: out.append(tt); tt += ipi * (1 + jitter * rng.uniform(-1, 1))
    return out

# ---------------- captions ----------------
CAPS = []
for sid, txt in SCENES:
    words = txt.split(); chunks = []; cur = []
    for w_ in words:
        cur.append(w_)
        if len(' '.join(cur)) > 44 or w_.endswith(('.', '?', ':')): chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    m_ = []
    for c_ in chunks:
        if m_ and len(' '.join(c_)) < 14 and len(' '.join(m_[-1] + c_)) < 58: m_[-1] = m_[-1] + c_
        else: m_.append(c_)
    chunks = m_
    tot = sum(len(' '.join(c_)) + 4 for c_ in chunks); tt = T0[sid]
    for c_ in chunks:
        dd = dur[sid] * (len(' '.join(c_)) + 4) / tot; CAPS.append((tt, tt + dd - 0.04, ' '.join(c_))); tt += dd
def captions(c, t):
    for a_, b_, s in CAPS:
        if a_ <= t < b_:
            text(c, s, W / 2, H - 58, 40, WHITE, 1.0, box=True); return

# ---------------- pulse schedules (shared with the audio mix) ----------------
P01 = train(T0['s01'] + 0.2, T0['s02'] + 2.0, 0.42, 1)
P12 = train(T0['s12'] + 1.0, T1['s12'] - 0.4, 0.55, 2)
P19 = train(T0['s19'] + 9.5, T1['s21'] + 1.0, 0.6, 3, 0.25)
for p in P01: CLICKS.append((p, 'bw43'))
for p in P12: CLICKS.append((p, 'bw43'))
for p in P19: CLICKS.append((p, 'bwc'))

def tag(c, s, t, a):
    text(c, s, 48, 64, 24, (0.82, 0.88, 0.95), a * 0.9, bold=False, center=False)
def src(c, s, a):
    text(c, s, W - 48 - 0, 64, 22, DIM, a * 0.85, bold=False, center=False) if False else None
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(22); e = c.text_extents(s)
    c.set_source_rgba(*DIM, 0.85 * a); c.move_to(W - 48 - e[4], 64); c.show_text(s)

def scene_rel(sid, t): return t - T0[sid]
def active(t):
    cur = SCENES[0][0]
    for sid, _ in SCENES:
        if t >= T0[sid] - 0.001: cur = sid
    return cur

def render(t):
    """returns BGR uint8 frame at time t"""
    sid = active(t); r = scene_rel(sid, t)
    bg = np.zeros((H, W, 3), np.float32); recon = 0.0
    # ---- 3D background per scene ----
    def use(name, u, **kw):
        nonlocal bg; bg = clip(name, u, **kw)
    if sid in ('s01', 's02'): pass
    elif sid == 's03': use('abyss', t - T0['s03'])
    elif sid == 's04': use('glide', r * 0.95); recon = 1
    elif sid == 's05': pass
    elif sid == 's06': use('dive', 3.0 + r * 1.2); recon = 1
    elif sid == 's07':
        if r > 5.2: use('spade', (r - 5.2) * 0.8); recon = 1
    elif sid == 's08': use('spade', (T0['s08'] - T0['s07'] - 5.2 + r) * 0.8); recon = 1
    elif sid == 's09': pass
    elif sid == 's10': use('spade', clip_len('spade') - 1.0, bright=0.55); recon = 1
    elif sid == 's11': use('seamount', r * 0.62)
    elif sid in ('s12', 's13', 's14'): pass
    elif sid == 's15': use('surface', r * 0.62, bright=0.72); recon = 1
    elif sid == 's16': use('surface', (T0['s16'] - T0['s15']) * 0.62 + r * 0.32, bright=0.72); recon = 1
    elif sid == 's17': pass
    elif sid == 's18': use('ginkgo', r * 1.0); recon = 1
    elif sid == 's19':
        if r > 9.0: use('seamount', 8.0 + (r - 9.0) * 0.5)
    elif sid == 's20': use('seamount', 8.0 + (T0['s20'] - T0['s19'] - 9.0 + r) * 0.5)
    elif sid == 's21': use('abyss', 5.0 + r * 0.8, bright=0.8)
    # fade from black at scene starts that cut between worlds
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
    buf[..., :3] = np.clip(bg * 255, 0, 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
    sa = 1.0
    # ---- motion graphics ----
    if sid == 's01':
        spectro(c, t, fade(t, T0['s01'], T1['s02'] + 0.3, 0.8) * (1 - ss(T0['s02'] + 2.0, T0['s02'] + 3.5, t)), 260, 200, 1400, 600, [(p, (p - T0['s01']) / 9.0 % 1.0) for p in P01], 30, 58)
    if sid == 's02':
        a = ss(T0['s02'] + 2.0, T0['s02'] + 3.5, t)
        spectro(c, t, fade(t, T0['s01'], T1['s02'] + 0.3, 0.8) * (1 - a), 260, 200, 1400, 600, [(p, (p - T0['s01']) / 9.0 % 1.0) for p in P01], 30, 58)
        if a > 0:
            P = draw_map(c, 'socal', a, t)
            x, y = P(-118.8, 33.0)
            for k in range(3):
                ph = ((t - T0['s02'] - 3.5) * 0.6 + k / 3) % 1
                c.set_source_rgba(*CYAN, a * (1 - ph) * 0.8); c.set_line_width(3); c.arc(x, y, 30 + 150 * ph, 0, 6.283); c.stroke()
            text(c, 'Southern California', *P(-117.2, 34.9), 30, DIM, a, bold=False)
            text(c, 'Pacific Ocean', *P(-122.0, 30.0), 30, DIM, a, bold=False)
            text(c, 'deep water off southern California', x, y + 230, 28, WHITE, a * 0.9, bold=False)
            b = ss(T0['s02'] + 6.5, T0['s02'] + 7.5, t)
            text(c, 'BW43', W / 2, 260, 150, CYAN, b); text(c, 'BW = beaked whale   ·   43 = peak frequency, kHz', W / 2, 330, 30, WHITE, b * 0.9, bold=False)
            src(c, 'Baumann-Pickering et al., PLOS ONE (2014)', a)
    if sid == 's03':
        ta = fade(t, TITLE[0], TITLE[1] + 0.2, 0.7)
        if ta > 0:
            c.set_source_rgba(0, 0, 0, 0.45 * ta); c.paint()
            text(c, 'HEARD,', W / 2, 470, 120, WHITE, ta); text(c, 'NEVER SEEN', W / 2, 610, 120, CYAN, ta)
            text(c, 'The beaked whales and the mystery sounds of the deep', W / 2, 690, 34, DIM, ta, bold=False)
    if sid == 's04':
        q = fade(t, T0['s04'] + dur['s04'] - 6.5, T1['s04'], 0.6)
        text(c, '“the largest, least-known animals left on the planet”', W / 2, 860, 46, WHITE, q, box=True)
        text(c, 'Robert Pitman, Oregon State University Marine Mammal Institute (Live Science, 2025)', W / 2, 930, 26, DIM, q, bold=False)
    if sid == 's05':
        a = fade(t, T0['s05'], T1['s05'], 0.6)
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.03, 0.14, 0.22); g.add_color_stop_rgb(0.3, 0.008, 0.04, 0.08); g.add_color_stop_rgb(1, 0.0, 0.005, 0.015); c.set_source(g); c.paint_with_alpha(a)
        X0, X1, Y0, Y1 = 260, 1660, 210, 900
        def dy(d): return Y0 + (Y1 - Y0) * d / 3000
        for d in (0, 1000, 2000, 3000):
            c.set_source_rgba(*DIM, 0.25 * a); c.set_line_width(1); c.move_to(X0, dy(d)); c.line_to(X1, dy(d)); c.stroke()
            text(c, f'{d:,} m', X0 - 20 - 0, dy(d) + 9, 26, DIM, a, bold=False, center=False) if False else None
            c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(26); e = c.text_extents(f'{d:,} m'); c.set_source_rgba(*DIM, a); c.move_to(X0 - 20 - e[4], dy(d) + 9); c.show_text(f'{d:,} m')
        text(c, 'SURFACE', X1 + 20, dy(0) + 9, 24, DIM, a, bold=False, center=False)
        # dive 1: depth record 2,992 m (drawn as a schematic V), dive 2: duration 222 min (time axis below)
        u = ss(T0['s05'] + 3.0, T0['s05'] + 8.0, t)
        pts = [(X0, dy(0)), (X0 + 120, dy(150)), (X0 + 420, dy(2700)), (X0 + 520, dy(2992)), (X0 + 640, dy(2800)), (X0 + 900, dy(300)), (X0 + 980, dy(0))]
        n = int(u * 60)
        if n > 1:
            c.set_source_rgba(*CYAN, a); c.set_line_width(5); c.move_to(*pts[0])
            for k in range(1, n + 1):
                f = k / 60 * (len(pts) - 1); i = min(int(f), len(pts) - 2); fr = f - i
                c.line_to(pts[i][0] + (pts[i + 1][0] - pts[i][0]) * fr, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * fr)
            c.stroke()
        b = ss(T0['s05'] + 6.5, T0['s05'] + 7.5, t)
        c.set_source_rgba(*GOLD, b * a); c.arc(X0 + 520, dy(2992), 10, 0, 6.283); c.fill()
        text(c, '2,992 m', X0 + 560, dy(2992) - 30, 64, GOLD, b * a, center=False); text(c, 'deepest recorded dive, Cuvier\'s beaked whale', X0 + 560, dy(2992) + 16, 28, WHITE, b * a, bold=False, center=False)
        cc = ss(T0['s05'] + 8.5, T0['s05'] + 9.5, t); mins = int(222 * ss(T0['s05'] + 8.5, T0['s05'] + 12.0, t))
        text(c, f'{mins} min', X1 - 260, 420, 110, CYAN, cc * a); text(c, 'longest recorded dive', X1 - 260, 475, 30, WHITE, cc * a, bold=False)
        text(c, '≈ 3 h 42 min on one breath', X1 - 260, 525, 30, DIM, cc * a * ss(T0['s05'] + 11.5, T0['s05'] + 12.5, t), bold=False)
        src(c, 'NOAA Fisheries; Schorr et al. 2014; Quick et al. 2020', a)
    if sid == 's07':
        a = fade(t, T0['s07'], T0['s07'] + 5.6, 0.6)
        if a > 0:
            c.set_source_rgba(0.004, 0.015, 0.03, a); c.paint()
            for k in range(3):
                x = W / 2 + (k - 1) * 360; y = 500; ka = a * ss(T0['s07'] + 0.6 + k * 0.5, T0['s07'] + 1.4 + k * 0.5, t)
                rng_ = np.random.default_rng(10 + k); n_ = 11; pts = []
                for j in range(n_):
                    ang = 2 * math.pi * j / n_; rr = (110 if j % 2 == 0 else 70) * rng_.uniform(0.7, 1.15)
                    pts.append((x + rr * math.cos(ang) * 1.25, y + rr * math.sin(ang) * 0.6))
                c.set_source_rgba(0.85, 0.82, 0.74, 0.85 * ka); c.move_to(*pts[0])
                for p_ in pts[1:]: c.line_to(*p_)
                c.close_path(); c.fill()
                c.set_source_rgba(0.55, 0.5, 0.44, ka); c.set_line_width(2)
                for j in range(3): c.move_to(x - 60 + 40 * j, y - 30 + 10 * j); c.line_to(x - 20 + 40 * j, y + 25 - 5 * j)
                c.stroke()
            text(c, '3 partial skulls', W / 2, 700, 64, WHITE, a); text(c, 'New Zealand and Chile · about 140 years', W / 2, 760, 32, DIM, a, bold=False)
            text(c, 'Illustrative shapes', W / 2, 820, 22, DIM, a * 0.7, bold=False)
    if sid == 's08':
        a = fade(t, T0['s08'] + 0.3, T1['s08'], 0.6)
        text(c, 'December 2010 · Opape Beach, New Zealand', 120, 850, 40, WHITE, a, center=False, box=True)
        text(c, 'mother and calf · first logged as Gray\'s beaked whales · DNA: spade-toothed', 120, 915, 28, DIM, a * ss(T0['s08'] + 6.0, T0['s08'] + 7.0, t), bold=False, center=False)
        src(c, 'Thompson et al., Current Biology (2012)', a)
    if sid == 's09':
        a = fade(t, T0['s09'], T1['s09'], 0.6)
        c.set_source_rgba(0.004, 0.015, 0.03, a); c.paint()
        text(c, 'July 2024 · Taiari Mouth, Otago, New Zealand · 5 m male', W / 2, 150, 40, WHITE, a)
        # schematic whale outline
        c.save(); c.translate(W / 2, 500); c.set_line_width(4); c.set_source_rgba(*CYAN, 0.8 * a)
        c.move_to(-760, 0); c.curve_to(-600, -40, -300, -150, 100, -140); c.curve_to(400, -130, 560, -90, 640, -40); c.curve_to(700, -30, 760, -10, 800, 0)
        c.curve_to(740, 20, 640, 40, 560, 70); c.curve_to(300, 140, -300, 120, -600, 30); c.close_path(); c.stroke()
        c.move_to(-760, 0); c.line_to(-900, -6); c.move_to(-760, 0); c.line_to(-900, 6); c.stroke()
        c.restore()
        n9 = int(9 * ss(T0['s09'] + 8.0, T0['s09'] + 11.0, t) + 0.001)
        for k in range(n9):
            x = W / 2 + 80 - k * 52; y = 520 + 14 * math.sin(k * 1.3)
            c.set_source_rgba(*GOLD, 0.9 * a); c.arc(x, y, 22, 0, 6.283); c.fill(); text(c, str(k + 1), x, y + 9, 24, (0.1, 0.08, 0.02), a)
        b = ss(T0['s09'] + 10.5, T0['s09'] + 11.5, t)
        text(c, '9 stomach chambers', W / 2 - 130, 640, 44, GOLD, a * b)
        d = ss(T0['s09'] + 13.0, T0['s09'] + 14.0, t)
        c.set_source_rgba(*GREEN, a * d); c.arc(W / 2 + 700, 488, 8, 0, 6.283); c.fill(); c.arc(W / 2 + 660, 482, 8, 0, 6.283); c.fill()
        c.set_line_width(2); c.move_to(W / 2 + 680, 470); c.line_to(W / 2 + 600, 330); c.stroke()
        text(c, 'tiny vestigial teeth in the upper jaw', W / 2 + 460, 310, 34, GREEN, a * d)
        text(c, 'Schematic, not to scale', W / 2, 820, 22, DIM, a * 0.7, bold=False)
        src(c, 'NZ Department of Conservation, Dec 2024', a)
    if sid == 's10':
        a = fade(t, T0['s10'], T1['s10'], 0.5)
        text(c, '7', W / 2 - 320, 560, 260, WHITE, a); text(c, 'ever identified', W / 2 - 320, 640, 36, DIM, a, bold=False)
        b = a * ss(T0['s10'] + 2.4, T0['s10'] + 3.2, t)
        text(c, '0', W / 2 + 320, 560, 260, CYAN, b); text(c, 'seen alive at sea', W / 2 + 320, 640, 36, DIM, b, bold=False)
        src(c, 'Smithsonian (2024); Nautilus (2025)', a)
    if sid == 's11':
        a = fade(t, T0['s11'] + 4.0, T1['s11'], 0.6)
        text(c, '24 recording sites  ·  ~11 years of sound', W / 2, 180, 52, WHITE, a, box=True)
        text(c, 'Autonomous seafloor recorders across the North Pacific', W / 2, 245, 30, DIM, a, bold=False)
        tag(c, 'Recorder: generic 3D illustration', t, fade(t, T0['s11'], T1['s11']))
        src(c, 'Baumann-Pickering et al., PLOS ONE (2014)', a)
    if sid == 's12':
        a = fade(t, T0['s12'], T1['s12'], 0.6)
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.006, 0.025, 0.05); g.add_color_stop_rgb(1, 0.0, 0.004, 0.012); c.set_source(g); c.paint_with_alpha(a)
        spectro(c, t, a, 300, 170, 1320, 640, [(p, ((p - T0['s12']) / 10.0) % 1.0) for p in P12], 28, 60,
                hearing=(t - T0['s12'] - 9.5) / 1.0, peak=(t - T0['s12'] - 6.0) / 1.0)
        text(c, 'What you hear: slowed down into human hearing', W / 2, 135, 30, GOLD, a * ss(T0['s12'] + 15.0, T0['s12'] + 16.0, t), bold=False)
    if sid == 's13':
        a = fade(t, T0['s13'], T1['s13'], 0.6)
        c.set_source_rgba(0.004, 0.015, 0.03, a); c.paint()
        text(c, '2014: THE BEST GUESS', W / 2, 170, 56, WHITE, a)
        for k, (sig, sp, note, t_in) in enumerate((('BW43', "Perrin's beaked whale?", 'known from 6 animals stranded in California', 2.0),
                                                     ('Cross Seamount pulse', 'Ginkgo-toothed beaked whale?', 'a pulse recorded near Hawaii', 10.0))):
            ka = a * ss(T0['s13'] + t_in, T0['s13'] + t_in + 1.0, t); y = 380 + k * 300
            c.set_source_rgba(0.05, 0.12, 0.18, 0.8 * ka); c.rectangle(260, y - 90, 1400, 220); c.fill()
            text(c, sig, 560, y + 10, 54 if k == 0 else 40, CYAN, ka); text(c, '→', 920, y + 10, 70, WHITE, ka)
            text(c, sp, 1300, y - 5, 46, WHITE, ka); text(c, note, 1300, y + 50, 28, DIM, ka, bold=False)
        src(c, 'Baumann-Pickering et al. 2014; Pitman via Live Science 2025', a)
    if sid == 's14':
        a = fade(t, T0['s14'], T1['s14'], 0.6)
        P = draw_map(c, 'socal', a, t)
        # schematic survey area off NW Baja (approximate) + towed-array ship track
        x0, y0 = P(-118.6, 32.2); x1, y1 = P(-116.6, 30.0)
        c.set_source_rgba(*GOLD, 0.18 * a); c.rectangle(x0, y0, x1 - x0, y1 - y0); c.fill()
        c.set_source_rgba(*GOLD, 0.9 * a); c.set_line_width(2); c.set_dash([10, 6]); c.rectangle(x0, y0, x1 - x0, y1 - y0); c.stroke(); c.set_dash([])
        text(c, 'survey area (approximate)', (x0 + x1) / 2, y1 + 40, 28, GOLD, a, bold=False)
        text(c, 'Baja California', *P(-114.6, 30.4), 32, DIM, a, bold=False)
        u = ss(T0['s14'] + 2.0, T0['s14'] + 11.0, t); c.set_source_rgba(*WHITE, 0.9 * a); c.set_line_width(3)
        pts = [(x0 + (x1 - x0) * (0.1 + 0.8 * (k % 2)), y0 + (y1 - y0) * (0.12 + 0.19 * k)) for k in range(5)]
        n = int(u * 40)
        if n > 1:
            c.move_to(*pts[0])
            for k in range(1, n + 1):
                f = k / 40 * 4; i = min(int(f), 3); fr = f - i; c.line_to(pts[i][0] + (pts[i + 1][0] - pts[i][0]) * fr, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * fr)
            c.stroke()
        yr = 2020 + int(4 * ss(T0['s14'] + 1.0, T0['s14'] + 8.0, t) + 0.0001)
        text(c, str(yr), W / 2, 200, 110, WHITE, a); text(c, 'every year, the search goes back to the same slope', W / 2, 260, 30, DIM, a, bold=False)
        src(c, 'Henderson et al., Marine Mammal Science (2025)', a)
    if sid == 's15':
        a = fade(t, T0['s15'] + 3.0, T1['s15'], 0.6)
        c.set_source_rgba(0, 0.02, 0.05, 0.6 * a); c.rectangle(200, 720, 900, 230); c.fill()
        text(c, '5', 300, 860, 120, WHITE, a); text(c, 'beaked whale sightings', 300, 910, 30, DIM, a, bold=False)
        b = a * ss(T0['s15'] + 5.5, T0['s15'] + 6.5, t)
        text(c, '21', 760, 860, 120, CYAN, b); text(c, 'BW43 detections', 760, 910, 30, DIM, b, bold=False)
        src(c, 'Henderson et al., Marine Mammal Science (2025)', a)
    if sid == 's16':
        a = fade(t, T0['s16'] + 5.0, T1['s16'], 0.6)
        if a > 0:
            c.set_source_rgba(0.004, 0.02, 0.04, 0.88 * a); c.paint()
            # schematic: stern, ~20 m, whale back, bolt arc
            c.set_source_rgba(0.6, 0.66, 0.72, a); c.rectangle(160, 430, 320, 120); c.fill()
            c.set_source_rgba(0.12, 0.3, 0.4, a); c.rectangle(0, 550, W, 6); c.fill()
            c.set_source_rgba(0.35, 0.36, 0.36, a); c.save(); c.translate(1450, 556); c.scale(1, 0.28); c.arc(0, 0, 220, math.pi, 2 * math.pi); c.fill(); c.restore()
            c.set_source_rgba(0.35, 0.36, 0.36, a); c.move_to(1430, 495); c.line_to(1470, 455); c.line_to(1490, 497); c.close_path(); c.fill()
            u = ss(T0['s16'] + 6.0, T0['s16'] + 8.0, t)
            if u > 0:
                c.set_source_rgba(*GOLD, a); c.set_line_width(3); c.set_dash([12, 8]); c.move_to(480, 440)
                N_ = int(40 * u)
                for k in range(1, N_ + 1):
                    f = k / 40; c.line_to(480 + (1440 - 480) * f, 440 - 260 * 4 * f * (1 - f) + 80 * f)
                c.stroke(); c.set_dash([])
            c.set_source_rgba(*WHITE, 0.8 * a); c.set_line_width(2); c.move_to(480, 640); c.line_to(1430, 640); c.stroke()
            text(c, '≈ 20 m', 955, 690, 44, WHITE, a)
            b = ss(T0['s16'] + 9.5, T0['s16'] + 10.5, t)
            text(c, 'skin sample ≈ the size of a pencil eraser', W / 2, 220, 44, GOLD, a * b)
            d = ss(T0['s16'] + 13.5, T0['s16'] + 14.5, t)
            text(c, '+ seawater from the wake: environmental DNA', W / 2, 290, 36, CYAN, a * d, bold=False)
            text(c, 'Schematic', W / 2, 820, 22, DIM, a * 0.7, bold=False)
            src(c, 'Live Science (2025); Nautilus (2025)', a)
    if sid == 's17':
        a = fade(t, T0['s17'], T1['s17'], 0.6)
        c.set_source_rgba(0.004, 0.015, 0.03, a); c.paint()
        for k in range(46):   # DNA ladder
            x = 160 + k * 35; ph = k * 0.45 + (t - T0['s17']) * 1.4
            y1 = 300 + 60 * math.sin(ph); y2 = 300 - 60 * math.sin(ph)
            c.set_source_rgba(*CYAN, 0.35 * a); c.set_line_width(2); c.move_to(x, y1); c.line_to(x, y2); c.stroke()
            c.set_source_rgba(*CYAN, 0.9 * a); c.arc(x, y1, 5, 0, 6.283); c.fill(); c.set_source_rgba(*GOLD, 0.9 * a); c.arc(x, y2, 5, 0, 6.283); c.fill()
        b = ss(T0['s17'] + 2.2, T0['s17'] + 3.0, t)
        w_ = text(c, "Perrin's beaked whale", W / 2, 560, 56, DIM, a * b)
        st = ss(T0['s17'] + 3.0, T0['s17'] + 3.6, t)
        if w_: c.set_source_rgba(*RED, a * b); c.set_line_width(6); c.move_to(W / 2 - w_ / 2 - 10, 540); c.line_to(W / 2 - w_ / 2 - 10 + (w_ + 20) * st, 540); c.stroke()
        d = ss(T0['s17'] + 4.6, T0['s17'] + 5.4, t)
        text(c, 'Ginkgo-toothed beaked whale', W / 2, 700, 76, GREEN, a * d); text(c, 'Mesoplodon ginkgodens', W / 2, 770, 36, WHITE, a * d, bold=False)
        src(c, 'Henderson et al., Marine Mammal Science (2025)', a)
    if sid == 's18':
        a = fade(t, T0['s18'] + 6.0, T1['s18'], 0.6)
        text(c, 'First genetically confirmed alive at sea · linked to BW43', 120, 900, 38, WHITE, a, center=False, box=True)
        src(c, 'Henderson et al., Marine Mammal Science (2025)', a)
    if sid == 's19':
        a = fade(t, T0['s19'], T0['s19'] + 9.6, 0.6)
        if a > 0:
            P = draw_map(c, 'hawaii', a, t)
            ox_, oy_ = P(-157.98, 21.47); cx_, cy_ = P(-158.0, 18.86)
            text(c, 'Oahu', ox_ + 70, oy_ - 30, 32, WHITE, a)
            u = ss(T0['s19'] + 2.5, T0['s19'] + 5.0, t)
            c.set_source_rgba(*GOLD, a); c.set_line_width(2); c.set_dash([8, 6]); c.move_to(ox_, oy_ + 20); c.line_to(ox_ + (cx_ - ox_) * u, oy_ + 20 + (cy_ - oy_ - 20) * u); c.stroke(); c.set_dash([])
            if u > 0.5: text(c, '~290 km', ox_ + 70, (oy_ + cy_) / 2, 30, GOLD, a * ss(0.5, 1, u), center=False)
            b = ss(T0['s19'] + 4.5, T0['s19'] + 5.5, t)
            for k in range(3):
                ph = ((t - T0['s19']) * 0.6 + k / 3) % 1
                c.set_source_rgba(*CYAN, a * b * (1 - ph) * 0.8); c.set_line_width(3); c.arc(cx_, cy_, 20 + 110 * ph, 0, 6.283); c.stroke()
            c.set_source_rgba(*CYAN, a * b); c.arc(cx_, cy_, 9, 0, 6.283); c.fill()
            text(c, 'Cross Seamount (approximate)', cx_, cy_ + 70, 32, CYAN, a * b)
            src(c, 'McDonald et al., JASA (2009)', a)
        a2 = fade(t, T0['s19'] + 9.6, T1['s19'] + 0.2, 0.6)
        text(c, 'Recorder at 395 m · April 2005 – May 2006', 120, 180, 36, WHITE, a2, center=False, box=True)
        b2 = a2 * ss(T0['s19'] + 12.0, T0['s19'] + 13.0, t)
        text(c, 'beaked-whale pulses on 270 of 356 days · almost all at night', 120, 250, 32, CYAN, b2, center=False, box=True)
        tag(c, 'Recorder: generic 3D illustration', t, a2)
    if sid == 's20':
        a = fade(t, T0['s20'], T1['s20'], 0.6)
        spectro(c, t, a * 0.85, 1180, 160, 560, 300, [(p, ((p - T0['s19']) / 6.0) % 1.0) for p in P19], 35, 100, label=False, col=(0.75, 0.9, 1.0))
        text(c, 'Cross Seamount pulse', 1460, 510, 30, WHITE, a); text(c, 'owner: unconfirmed', 1460, 552, 30, GOLD, a)
        src(c, 'Nautilus (2025); Hakai Magazine (2023)', a)
    if sid == 's21':
        a = ss(T0['s21'] + 2.5, T0['s21'] + 3.5, t)
    # end card
    if t > T1['s21'] - 0.3:
        e = ss(T1['s21'] - 0.3, T1['s21'] + 1.2, t)
        c.set_source_rgba(0, 0.005, 0.012, 0.75 * e); c.paint()
        text(c, 'We can only hear it.', W / 2, 400, 64, WHITE, e)
        text(c, 'Whales shown are 3D reconstructions. Sounds are slowed-down illustrations.', W / 2, 520, 30, DIM, e, bold=False)
        text(c, 'Sources in the description', W / 2, 575, 30, DIM, e, bold=False)
        text(c, 'Watch next: The Loudest Animal on Earth Hunts in Total Darkness', W / 2, 700, 36, CYAN, ss(T1['s21'] + 1.5, T1['s21'] + 2.5, t))
    # reconstruction tag on all 3D whale shots
    if sid in ('s15', 's16'):
        g = cairo.LinearGradient(0, 0, 0, 110); g.add_color_stop_rgba(0, 0, 0.02, 0.04, 0.55); g.add_color_stop_rgba(1, 0, 0.02, 0.04, 0); c.set_source(g); c.rectangle(0, 0, W, 110); c.fill()
    if recon and not (sid == 's10'):
        tag(c, '3D reconstruction', t, 1.0)
    if sid in ('s01', 's02') and t < T0['s02'] + 2.5:
        tag(c, 'Illustration · slowed down', t, fade(t, T0['s01'], T0['s02'] + 2.5))
    if sid == 's12': tag(c, 'Illustration · slowed down', t, 1.0)
    if t < T1['s21'] - 0.3: captions(c, t)
    surf.flush()
    out = buf[..., :3].copy()
    # global fade in/out
    k = min(1.0, t / 0.8, max(0.0, (END - t) / 1.2)); out = (out * k).astype(np.uint8) if k < 1 else out
    return out

if __name__ == '__main__':
    if sys.argv[1:2] == ['still']:
        cv2.imwrite(sys.argv[3], render(float(sys.argv[2]))); sys.exit()
    a, b = (float(sys.argv[2]), float(sys.argv[3])) if sys.argv[1:2] == ['part'] else (0.0, END)
    out = sys.argv[4] if len(sys.argv) > 4 else f'{B}/film_video.mp4'
    enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    n0, n1 = int(a * FPS), int(b * FPS)
    for i in range(n0, n1):
        enc.stdin.write(render(i / FPS).tobytes())
        if i % 300 == 0: print('frame', i, n1, flush=True)
    enc.stdin.close(); enc.wait(); print('VIDEO OK', out, round((n1 - n0) / FPS, 2))
    json.dump(CLICKS, open(f'{B}/clicks.json', 'w')); json.dump({'T0': T0, 'T1': T1, 'END': END}, open(f'{B}/timeline.json', 'w'))
    open(f'{B}/captions.srt', 'w').write('\n'.join(f"{i+1}\n{'%02d:%02d:%02d,%03d' % (a_//3600, a_%3600//60, a_%60, (a_%1)*1000)} --> {'%02d:%02d:%02d,%03d' % (b_//3600, b_%3600//60, b_%60, (b_%1)*1000)}\n{s}\n" for i, (a_, b_, s) in enumerate(CAPS)))
