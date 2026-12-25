# Hadal Stories Ep11 compositor: Blender 3D clips + motion graphics (cairo) + burned captions -> film_video.mp4
# Usage: python3 film.py [part a b]   (renders seconds a..b; default whole film)  |  python3 film.py still <t> <out.jpg>
import os, sys, math, json, subprocess, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/necropolis')
from script import SCENES
B = '/home/claude/wg'
W, H, FPS = 1920, 1080, 30
GAP = 0.7
dur = {sid: sf.info(f'{B}/vo/{sid}.wav').duration for sid, _ in SCENES}
EXTRA = {'s03': 3.6, 's08': 0.6, 's10': 0.6, 's14': 0.8, 's16': 0.6, 's19': 0.6, 's20': 0.8}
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
    box = (88.0, -44.0, 126.0, -18.0)   # SE Indian Ocean + Western Australia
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

# ---------------- helpers for this film ----------------
def fit(name, sid, a=0.0, b=1.0, **kw):
    """map the whole scene duration onto clip fraction a..b"""
    L = clip_len(name); d = T1[sid] - T0[sid]
    return name, lambda t: (a + (b - a) * min(1, max(0, (t - T0[sid]) / d))) * max(0.01, L - 0.05), kw
def panel(c, x, y, w, h, a, col=(0.0, 0.03, 0.06), al=0.72):
    c.set_source_rgba(*col, al * a); c.rectangle(x, y, w, h); c.fill()
def label_line(c, x0, y0, x1, y1, s, a, col=WHITE, size=30, right=True):
    if a <= 0: return
    c.set_source_rgba(*col, 0.9 * a); c.set_line_width(2); c.move_to(x0, y0); c.line_to(x1, y1); c.stroke()
    c.arc(x0, y0, 5, 0, 6.283); c.fill()
    text(c, s, x1 + (12 if right else -12), y1 + 10, size, col, a, center=False, box=True) if right else None
    if not right:
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size); wd = c.text_extents(s)[4]
        text(c, s, x1 - 12 - wd, y1 + 10, size, col, a, center=False, box=True)
def dark_bg(c, a=1.0):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.012, 0.04, 0.07); g.add_color_stop_rgb(1, 0.002, 0.01, 0.02)
    c.set_source(g); c.paint_with_alpha(a)
def counter(v, u): return int(round(v * ss(0, 1, u)))

PLAN = {   # scene -> (clip, start fraction, end fraction, kwargs); None = motion graphics only
 's01': ('find', 0.55, 1.0, {'zoom': 1.45, 'cx': 0.45, 'cy': 0.95}), 's02': ('descend', 0.0, 1.0, {}), 's03': ('field', 0.0, 0.55, {}),
 's04': ('sink', 0.0, 1.0, {}), 's07': ('field', 0.55, 1.0, {}), 's08': ('fall', 0.0, 0.15, {}),
 's09': ('fall', 0.15, 0.62, {}), 's10': ('fall', 0.62, 1.0, {}), 's11': ('minke', 0.0, 1.0, {'bright': 0.78}),
 's12': ('find', 0.3, 0.75, {'zoom': 1.3, 'cx': 0.45, 'cy': 0.9}), 's13': ('find', 0.75, 1.0, {'zoom': 1.7, 'cx': 0.42, 'cy': 1.0}),
 's17': ('field', 0.2, 0.45, {'bright': 0.8}), 's21': ('field', 0.45, 0.9, {'bright': 0.85}),
}
RECON = {'s01', 's03', 's04', 's07', 's08', 's09', 's10', 's11', 's12', 's13', 's17', 's21'}

def render(t):
    sid = active(t); r = scene_rel(sid, t)
    bg = np.zeros((H, W, 3), np.float32)
    if sid in PLAN:
        name, a_, b_, kw = PLAN[sid]; nm, f_, kw2 = fit(name, sid, a_, b_, **kw); bg = clip(nm, f_(t), **kw2)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
    buf[..., :3] = np.clip(bg * 255, 0, 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
    if sid not in PLAN: dark_bg(c)
    D = T1[sid] - T0[sid]; A = fade(t, T0[sid], T1[sid], 0.5)

    if sid == 's01':
        a = ss(T0['s01'] + 0.0, T0['s01'] + 0.5, t)
        text(c, 'DEPTH', 120, 150, 30, DIM, a, center=False)
        text(c, f"{counter(7002, ss(T0['s01'] - 0.3, T0['s01'] + 0.7, t)):,} m", 120, 240, 92, GOLD, a, center=False)
        text(c, 'Indian Ocean', 120, 300, 34, WHITE, a * ss(T0['s01'] + 1.2, T0['s01'] + 2.0, t), center=False)
    if sid == 's02':
        text(c, 'FEBRUARY 2023', 120, 200, 64, WHITE, fade(t, T0['s02'] + 0.3, T1['s02'], 0.5), center=False, box=True)
        text(c, 'Crewed submersible Fendouzhe', 120, 280, 40, CYAN, fade(t, T0['s02'] + 2.2, T1['s02'], 0.5), center=False, box=True)
        text(c, 'Dordrecht Deep · Diamantina Zone', 120, 345, 40, CYAN, fade(t, T0['s02'] + 5.5, T1['s02'], 0.5), center=False, box=True)
        text(c, 'first whale remains: 7,002 m', 120, 410, 40, GOLD, fade(t, T0['s02'] + 10.0, T1['s02'], 0.5), center=False, box=True)
        src(c, 'Peng et al., Nature (2026)', A)
    if sid == 's03':
        text(c, 'nearly 500 whales', W / 2, 330, 72, WHITE, fade(t, T0['s03'] + 1.6, TITLE[0] - 0.2, 0.5), box=True)
        text(c, 'some about 5 million years old', W / 2, 420, 48, GOLD, fade(t, T0['s03'] + 3.6, TITLE[0] - 0.2, 0.5), box=True)
        e = fade(t, TITLE[0], TITLE[1], 0.6)
        if e > 0:
            c.set_source_rgba(0, 0.005, 0.012, 0.55 * e); c.paint()
            text(c, 'THE WHALE GRAVEYARD', W / 2, 520, 110, WHITE, e)
            text(c, '7 km under the Indian Ocean', W / 2, 600, 44, CYAN, e, bold=False)
    if sid == 's04':
        stages = [('Scavengers', 'months'), ('Worms & crabs on the leftovers', 'months to years'), ('Bacteria in the bones', 'up to decades')]
        for k, (s1, s2) in enumerate(stages):
            a = A * ss(T0['s04'] + 4.0 + 3.2 * k, T0['s04'] + 4.8 + 3.2 * k, t)
            x = 110 + k * 590; y = 760
            panel(c, x, y, 540, 150, a)
            text(c, s1, x + 24, y + 58, 34, WHITE, a, center=False); text(c, s2, x + 24, y + 112, 32, GOLD, a, center=False)
            if k < 2 and a > 0: text(c, '›', x + 560, y + 92, 60, DIM, a)
        src(c, 'NOAA; Smith & Baco (2003)', A)
    if sid == 's05':
        X0, Y0, Y1 = 520, 150, 900
        def dy(d): return Y0 + (Y1 - Y0) * d / 7500
        a = A
        c.set_source_rgba(*DIM, 0.8 * a); c.set_line_width(3); c.move_to(X0, Y0); c.line_to(X0, Y1); c.stroke()
        for d in range(0, 7501, 1000):
            c.move_to(X0 - 14, dy(d)); c.line_to(X0, dy(d)); c.stroke(); text(c, f'{d:,} m', X0 - 30 - 0, dy(d) + 10, 26, DIM, a, bold=False, center=False) if False else None
            c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(26); e_ = c.text_extents(f'{d:,} m'); c.set_source_rgba(*DIM, a); c.move_to(X0 - 24 - e_[4], dy(d) + 9); c.show_text(f'{d:,} m')
        b = a * ss(T0['s05'] + 2.5, T0['s05'] + 3.5, t)
        c.set_source_rgba(*CYAN, 0.18 * b); c.rectangle(X0 + 4, dy(0), 760, dy(4000) - dy(0)); c.fill()
        text(c, 'where most known whale falls lie', X0 + 40, dy(2000) + 12, 38, CYAN, b, center=False)
        b = a * ss(T0['s05'] + 6.0, T0['s05'] + 7.0, t)
        c.set_source_rgba(*WHITE, b); c.set_line_width(3); c.move_to(X0, dy(4204)); c.line_to(X0 + 760, dy(4204)); c.stroke()
        text(c, 'previous deepest: 4,204 m (South Atlantic)', X0 + 40, dy(4204) + 50, 36, WHITE, b, center=False)
        b = a * ss(T0['s05'] + 9.0, T0['s05'] + 10.0, t)
        c.set_source_rgba(*GOLD, b); c.move_to(X0, dy(6789)); c.line_to(X0 + 760, dy(6789)); c.stroke()
        text(c, 'Diamantina Zone: 6,789 m (still being eaten)', X0 + 40, dy(6789) - 18, 36, GOLD, b, center=False)
        src(c, 'Peng et al., Nature (2026)', a)
    if sid == 's06':
        a = A
        P = draw_map(c, 'io', a, t)
        px, py = P(115.86, -31.95); c.set_source_rgba(*WHITE, a); c.arc(px, py, 7, 0, 6.283); c.fill(); text(c, 'Perth', px + 60, py - 18, 30, WHITE, a)
        text(c, 'AUSTRALIA', *P(122.0, -25.0), 40, DIM, a)
        u = ss(T0['s06'] + 1.5, T0['s06'] + 5.0, t)
        pts = [P(101.36 + (112.5 - 101.36) * k / 40, -33.63 - 1.3 * k / 40 + 0.25 * math.sin(k / 6)) for k in range(41)]
        n_ = max(2, int(41 * u))
        for lw, al in ((22, 0.15), (6, 1.0)):
            c.set_source_rgba(*GOLD, al * a); c.set_line_width(lw); c.move_to(*pts[0])
            for p_ in pts[1:n_]: c.line_to(*p_)
            c.stroke()
        if u > 0.3:
            b = a * ss(0.3, 0.6, u); dx_, dy_ = P(101.36, -33.63)
            for k in range(3):
                ph = ((t - T0['s06']) * 0.6 + k / 3) % 1
                c.set_source_rgba(*CYAN, b * (1 - ph) * 0.8); c.set_line_width(3); c.arc(dx_, dy_, 12 + 70 * ph, 0, 6.283); c.stroke()
            text(c, 'Dordrecht Deep', dx_ - 10, dy_ + 70, 32, CYAN, b)
        mx_, my_ = pts[20]
        text(c, 'Diamantina Zone · ~1,200 km (approximate)', mx_, my_ + 75, 34, GOLD, a * ss(T0['s06'] + 4.0, T0['s06'] + 5.0, t))
        text(c, '32 dives · 4,600–7,000 m', W / 2, 160, 48, WHITE, a * ss(T0['s06'] + 8.0, T0['s06'] + 9.0, t), box=True)
        src(c, 'Coastlines: GSHHS · Peng et al., Nature (2026)', a)
    if sid == 's07':
        u = ss(T0['s07'] + 0.2, T0['s07'] + 2.5, t)
        text(c, f'{counter(485, u)}', 160, 300, 140, WHITE, A, center=False, box=True)
        text(c, 'sites with whale remains', 160, 370, 40, WHITE, A, center=False, box=True)
        b = A * ss(T0['s07'] + 4.5, T0['s07'] + 5.5, t)
        text(c, 'up to 759 per km²', 160, 480, 64, GOLD, b, center=False, box=True)
        src(c, 'Peng et al., Nature (2026)', A)
    if sid == 's08':
        text(c, '5 still being eaten', W / 2, 200, 72, GOLD, A, box=True)
    if sid == 's09':
        text(c, '6,789 m', 120, 170, 80, GOLD, fade(t, T0['s09'] + 0.3, T1['s09'], 0.5), center=False, box=True)
        text(c, 'deepest living whale fall ever recorded', 120, 240, 38, WHITE, fade(t, T0['s09'] + 5.5, T1['s09'], 0.5), center=False, box=True)
        label_line(c, 960, 560, 1250, 400, 'white bacterial mats', fade(t, T0['s09'] + 10.0, T1['s09'], 0.5))
        label_line(c, 880, 600, 1250, 470, 'Osedax: worms that bore into bone', fade(t, T0['s09'] + 12.5, T1['s09'], 0.5), (1.0, 0.55, 0.5))
        text(c, '3 vertebrae of a beaked whale', 120, H - 170, 34, DIM, fade(t, T0['s09'] + 1.5, T1['s09'], 0.5), center=False, box=True)
    if sid == 's10':
        label_line(c, 700, 760, 520, 880, 'brittle stars', fade(t, T0['s10'] + 0.5, T1['s10'], 0.5), right=False)
        label_line(c, 1180, 820, 1400, 900, 'clams that run on chemical energy', fade(t, T0['s10'] + 2.0, T1['s10'], 0.5))
        text(c, 'up to 2,840 animals per m²', 120, 190, 56, GOLD, fade(t, T0['s10'] + 4.5, T1['s10'], 0.5), center=False, box=True)
        text(c, 'most species may be new to science', 120, 260, 38, WHITE, fade(t, T0['s10'] + 8.5, T1['s10'], 0.5), center=False, box=True)
    if sid == 's11':
        text(c, 'Antarctic minke whale', 120, 170, 60, WHITE, fade(t, T0['s11'] + 1.0, T1['s11'], 0.5), center=False, box=True)
        text(c, '5-metre skeleton · ID from ear bones + DNA', 120, 235, 36, CYAN, fade(t, T0['s11'] + 2.5, T1['s11'], 0.5), center=False, box=True)
        b = fade(t, T0['s11'] + 7.0, T1['s11'], 0.5)
        if b > 0:
            panel(c, W - 420, 130, 300, 560, b)
            c.set_source_rgba(0.3, 0.75, 1.0, 0.45 * b); c.rectangle(W - 400, 150, 260, 36); c.fill()
            text(c, 'feeds: top ~150 m', W - 270, 230, 28, CYAN, b)
            c.set_source_rgba(*DIM, b); c.set_line_width(2); c.set_dash([6, 6]); c.move_to(W - 270, 250); c.line_to(W - 270, 600); c.stroke(); c.set_dash([])
            text(c, 'found: the abyss', W - 270, 650, 28, GOLD, b)
    if sid == 's12':
        text(c, 'FOSSILS', 120, 180, 80, WHITE, fade(t, T0['s12'] + 2.5, T1['s12'], 0.5), center=False, box=True)
        text(c, 'beaked-whale beaks (rostra)', 120, 250, 40, CYAN, fade(t, T0['s12'] + 4.5, T1['s12'], 0.5), center=False, box=True)
        text(c, 'black crust of iron + manganese', 120, 315, 40, GOLD, fade(t, T0['s12'] + 7.5, T1['s12'], 0.5), center=False, box=True)
    if sid == 's13':
        text(c, 'among the densest bones', 120, 180, 60, WHITE, fade(t, T0['s13'] + 3.5, T1['s13'], 0.5), center=False, box=True)
        text(c, 'of any living animal', 120, 250, 60, WHITE, fade(t, T0['s13'] + 3.5, T1['s13'], 0.5), center=False, box=True)
        src(c, 'Peng et al., Nature (2026)', A)
    if sid == 's14':
        text(c, '43 fossils studied', W / 2, 150, 60, WHITE, A)
        cards = [('Andrews\' beaked whale', 'living', CYAN, 3.5), ('Strap-toothed whale', 'living', CYAN, 3.5), ('Pterocetus benguelae', 'extinct', DIM, 7.0),
                 ('Izikoziphius rossi', 'extinct', DIM, 7.0), ('Pterocetus diamantinae', 'NEW SPECIES · extinct', GOLD, 11.5), ('one baleen whale', '', DIM, 2.0)]
        for k, (nm_, st_, col_, tt_) in enumerate(cards):
            a = A * ss(T0['s14'] + tt_, T0['s14'] + tt_ + 0.8, t); x = 160 + (k % 3) * 540; y = 260 + (k // 3) * 300
            panel(c, x, y, 500, 240, a); c.set_source_rgba(*col_, 0.9 * a); c.rectangle(x, y, 8, 240); c.fill()
            text(c, nm_, x + 30, y + 90, 36, WHITE, a, center=False, light=False); text(c, st_, x + 30, y + 150, 30, col_, a, center=False)
            if k < 5: text(c, 'beaked whale', x + 30, y + 200, 24, DIM, a, center=False, bold=False)
        src(c, 'Peng et al., Nature (2026)', A)
    if sid == 's15':
        X0, X1, Y0, Y1 = 260, 1660, 300, 820
        a = A
        c.set_source_rgba(*DIM, 0.8 * a); c.set_line_width(2); c.move_to(X0, Y0); c.line_to(X0, Y1); c.line_to(X1, Y1); c.stroke()
        text(c, 'seawater strontium signature', X0, Y0 - 30, 34, CYAN, a, center=False)
        text(c, 'millions of years ago  →  today', (X0 + X1) / 2, Y1 + 60, 30, DIM, a)
        u = ss(T0['s15'] + 1.0, T0['s15'] + 6.0, t); n_ = 120
        c.set_source_rgba(*CYAN, a); c.set_line_width(5)
        for k in range(int(n_ * u)):
            x = X0 + (X1 - X0) * k / n_; y = Y1 - 60 - (Y1 - Y0 - 120) * (k / n_) ** 1.4 - 18 * math.sin(k / 9)
            (c.move_to if k == 0 else c.line_to)(x, y)
        c.stroke()
        tag(c, 'Illustrative curve, not real data', t, a)
    if sid == 's16':
        X0, X1, Y = 200, 1720, 600
        a = A
        def mx(ma): return X1 - (X1 - X0) * ma / 5.5
        c.set_source_rgba(*DIM, a); c.set_line_width(3); c.move_to(X0, Y); c.line_to(X1, Y); c.stroke()
        for ma in range(0, 6):
            c.move_to(mx(ma), Y - 10); c.line_to(mx(ma), Y + 10); c.stroke(); text(c, 'today' if ma == 0 else f'{ma} million yrs ago', mx(ma), Y + 55, 26, DIM, a, bold=False)
        b = a * ss(T0['s16'] + 0.5, T0['s16'] + 1.5, t)
        c.set_source_rgba(*CYAN, b); c.arc(mx(0.12), Y, 14, 0, 6.283); c.fill(); text(c, 'youngest dated: ~120,000 years', mx(0.12) - 20, Y - 60, 32, CYAN, b, center=False) if False else text(c, 'youngest dated: ~120,000 yrs', mx(0.12) - 330, Y - 50, 32, CYAN, b, center=False)
        b = a * ss(T0['s16'] + 5.0, T0['s16'] + 6.0, t)
        c.set_source_rgba(*GOLD, b); c.arc(mx(5.26), Y, 18, 0, 6.283); c.fill(); text(c, 'oldest: ~5.3 million years', mx(5.26) - 30, Y - 50, 40, GOLD, b, center=False)
        text(c, 'extinct beaked whale Pterocetus', mx(5.26) - 30, Y - 110, 30, WHITE, b, center=False)
        src(c, 'Strontium-isotope ages · Peng et al., Nature (2026)', a)
    if sid == 's17':
        text(c, 'Why here?', W / 2, 300, 96, WHITE, A, box=True)
    if sid == 's18':
        a = A; pts = []
        for k in range(101):
            x = 160 + 16 * k; d_ = abs(k - 50) / 50; y = 470 + 520 * (1 - d_ ** 1.3) + 10 * math.sin(k * 0.7)
            pts.append((x, y))
        c.move_to(160, 1080)
        for p_ in pts: c.line_to(*p_)
        c.line_to(1760, 1080); c.close_path(); c.set_source_rgba(0.13, 0.12, 0.1, a); c.fill_preserve(); c.set_source_rgba(*CYAN, 0.6 * a); c.set_line_width(3); c.stroke()
        text(c, 'deep, V-shaped seafloor', W / 2, 180, 48, WHITE, a * ss(T0['s18'] + 0.5, T0['s18'] + 1.5, t), box=True)
        b = a * ss(T0['s18'] + 2.5, T0['s18'] + 3.5, t)
        rng_ = np.random.default_rng(5)
        for k in range(26):
            x = 620 + rng_.uniform(0, 680); y = 520 + rng_.uniform(0, 300) + 8 * math.sin(t * 1.3 + k)
            c.set_source_rgba(*CYAN, 0.8 * b); c.arc(x, y, 5, 0, 6.283); c.fill()
        text(c, 'squid + fish: beaked-whale hunting ground', W / 2, 260, 36, CYAN, b, box=True)
        b = a * ss(T0['s18'] + 6.0, T0['s18'] + 7.0, t)
        for k in range(9):
            x = 880 + (k - 4) * 22; y = pts[50][1] - 18 - 8 * (k % 2)
            c.set_source_rgba(0.85, 0.82, 0.72, b); c.rectangle(x, y, 18, 6); c.fill()
        text(c, 'remains may gather in the deepest parts', W / 2, 340, 36, GOLD, b, box=True)
        tag(c, 'Schematic, not to scale', t, a)
    if sid == 's19':
        a = A; X0, Y0, Wd = 560, 360, 800
        panel(c, X0 - 40, Y0 - 120, Wd + 80, 600, a)
        text(c, 'sediment: less than 1 cm per 1,000 years', W / 2, Y0 - 50, 40, WHITE, a)
        u = ss(T0['s19'] + 1.0, T0['s19'] + 9.0, t)
        c.set_source_rgba(0.85, 0.82, 0.72, a); c.rectangle(X0 + 280, Y0 + 300, 260, 30); c.fill()
        for k in range(int(10 * u) + 1):
            c.set_source_rgba(0.25 - 0.012 * k, 0.22 - 0.01 * k, 0.18 - 0.01 * k, a); c.rectangle(X0, Y0 + 400 - 6 * k, Wd, 6); c.fill()
        yrs = int(5_300_000 * u)
        text(c, f'{yrs:,} years', W / 2, Y0 + 180, 64, GOLD, a)
        text(c, 'the bones stay uncovered', W / 2, Y0 + 260, 34, CYAN, a * ss(T0['s19'] + 5.0, T0['s19'] + 6.0, t))
        tag(c, 'Schematic, not to scale', t, a); src(c, 'Peng et al., Nature (2026)', a)
    if sid == 's20':
        a = A
        text(c, 'Diamantina Zone: ~1,200 km', W / 2, 330, 44, GOLD, a)
        c.set_source_rgba(*GOLD, 0.55 * a); c.rectangle(120, 400, W - 240, 30); c.fill()
        b = a * ss(T0['s20'] + 3.0, T0['s20'] + 4.0, t)
        c.set_source_rgba(*CYAN, b); c.rectangle(300, 412, 1.5, 6); c.fill()
        c.set_line_width(2); c.move_to(301, 420); c.line_to(420, 600); c.stroke()
        panel(c, 420, 560, 760, 170, b)
        text(c, 'seen on 32 dives: ~0.64 km²', 450, 630, 44, CYAN, b, center=False)
        text(c, 'too small to draw at this scale', 450, 690, 30, DIM, b, center=False, bold=False)
        src(c, 'Peng et al., Nature (2026)', a)
    if t > T1['s21'] - 0.3:
        e = ss(T1['s21'] - 0.3, T1['s21'] + 1.2, t)
        c.set_source_rgba(0, 0.005, 0.012, 0.78 * e); c.paint()
        text(c, 'Still lying where they fell.', W / 2, 400, 64, WHITE, e)
        text(c, 'Seafloor scenes and the submersible are 3D reconstructions. Map coastlines are real.', W / 2, 520, 30, DIM, e, bold=False)
        text(c, 'Sources in the description', W / 2, 575, 30, DIM, e, bold=False)
        text(c, 'Watch next: A Mystery Sound Led Scientists to a Whale Never Confirmed Alive at Sea', W / 2, 700, 34, CYAN, ss(T1['s21'] + 1.5, T1['s21'] + 2.5, t))
    if sid in RECON and t < T1['s21'] - 0.3: tag(c, '3D reconstruction', t, 1.0)
    if sid == 's02': tag(c, 'Submersible: generic 3D illustration', t, 1.0)
    if t < T1['s21'] - 0.3: captions(c, t)
    surf.flush(); out = buf[..., :3].copy()
    k = min(1.0, t / 0.5, max(0.0, (END - t) / 1.2)); out = (out * k).astype(np.uint8) if k < 1 else out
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
    json.dump({'T0': T0, 'T1': T1, 'END': END}, open(f'{B}/timeline.json', 'w'))
    open(f'{B}/captions.srt', 'w').write('\n'.join(f"{i+1}\n{'%02d:%02d:%02d,%03d' % (a_//3600, a_%3600//60, a_%60, (a_%1)*1000)} --> {'%02d:%02d:%02d,%03d' % (b_//3600, b_%3600//60, b_%60, (b_%1)*1000)}\n{s}\n" for i, (a_, b_, s) in enumerate(CAPS)))
