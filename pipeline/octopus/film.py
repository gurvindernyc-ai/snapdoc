# Hadal Stories Ep12 compositor: Blender 3D clips + motion graphics (cairo) + burned captions -> film_video.mp4
# Usage: python3 film.py [part a b]   (renders seconds a..b; default whole film)  |  python3 film.py still <t> <out.jpg>
import os, sys, math, json, subprocess, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/octopus')
from script import SCENES
B = '/home/claude/wg'
W, H, FPS = 1920, 1080, 30
GAP = 0.7
dur = {sid: sf.info(f'{B}/vo/{sid}.wav').duration for sid, _ in SCENES}
EXTRA = {'s01': 0.6, 's02': 3.4, 's06': 1.0, 's09': 0.6, 's10': 0.8, 's13': 0.8, 's16': 1.0, 's17': 0.8}
T0 = {}; t = 0.8
for sid, _ in SCENES:
    T0[sid] = t; t += dur[sid] + GAP + EXTRA.get(sid, 0)
END = t + 7.0
T1 = {sid: T0[sid] + dur[sid] + GAP + EXTRA.get(sid, 0) for sid, _ in SCENES}
TITLE = (T0['s02'] + dur['s02'] + 0.3, T1['s02'])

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
    if right: text(c, s, x1 + 12, y1 + 10, size, col, a, center=False, box=True)
    else:
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size); wd = c.text_extents(s)[4]
        text(c, s, x1 - 12 - wd, y1 + 10, size, col, a, center=False, box=True)
def dark_bg(c, a=1.0):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.012, 0.04, 0.07); g.add_color_stop_rgb(1, 0.002, 0.01, 0.02)
    c.set_source(g); c.paint_with_alpha(a)
def counter(v, u): return int(round(v * ss(0, 1, u)))
def rtext(c, s, x, y, size, col=WHITE, a=1.0):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size); e_ = c.text_extents(s)
    c.set_source_rgba(*col, a); c.move_to(x - e_[4], y); c.show_text(s)

# ---------------- persistent depth bar (to scale, 0-7,000 m) ----------------
DEPTH = {'s01': 6957, 's03': 0, 's04': 1397, 's05': 1397, 's06': 1397, 's07': 2000, 's08': 3200, 's09': 3200, 's10': 3200,
         's11': 4290, 's12': 4290, 's13': 4150, 's15': 6957}
DLAB = {'s01': '6,957 m', 's03': 'surface', 's04': '1,397 m', 's05': '1,397 m', 's06': '1,397 m', 's07': '~1,500-2,500 m', 's08': '~3,200 m', 's09': '~3,200 m',
        's10': '~3,200 m', 's11': '4,290 m', 's12': '4,290 m', 's13': '~4,150 m (Peru Basin)', 's15': '6,957 m'}
BX, BY0, BY1 = 70, 140, 900
def by(d): return BY0 + (BY1 - BY0) * d / 7000
ORDER = [s for s, _ in SCENES]
def depth_bar(c, t, sid):
    if sid not in DEPTH: return
    i = ORDER.index(sid); prev = next((DEPTH[ORDER[k]] for k in range(i - 1, -1, -1) if ORDER[k] in DEPTH and ORDER[k] != 's01'), DEPTH[sid]) if sid != 's01' else DEPTH[sid]
    d = prev + (DEPTH[sid] - prev) * ss(T0[sid], T0[sid] + 1.6, t)
    a = fade(t, T0[sid], T1[sid], 0.4) if sid in ('s01', 's03', 's15') else 1.0
    panel(c, BX - 40, BY0 - 50, 92, BY1 - BY0 + 100, a, al=0.45)
    c.set_source_rgba(*DIM, 0.8 * a); c.set_line_width(2); c.move_to(BX, BY0); c.line_to(BX, BY1); c.stroke()
    for k in range(0, 7001, 1000):
        c.move_to(BX - 8, by(k)); c.line_to(BX + 8, by(k)); c.stroke()
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(17); c.set_source_rgba(*DIM, 0.85 * a); c.move_to(BX + 12, by(k) + 6); c.show_text(f'{k // 1000} km')
    if sid == 's07':
        c.set_source_rgba(*GREEN, 0.5 * a); c.rectangle(BX - 6, by(1500), 12, by(2500) - by(1500)); c.fill()
    c.set_source_rgba(*GOLD, a); c.arc(BX, by(d), 10, 0, 6.283); c.fill()
    text(c, DLAB[sid], BX + 26, by(d) + 46, 24, GOLD, a, center=False, box=True)

PLAN = {   # scene -> (clip, start fraction, end fraction, kwargs); None = motion graphics only
 's01': ('trench', 0.0, 0.55, {}), 's02': ('dumbo', 0.0, 0.5, {'bright': 0.55}), 's03': ('shallow', 0.0, 1.0, {}),
 's04': ('mother', 0.0, 0.35, {}), 's05': ('mother', 0.35, 0.7, {}), 's06': ('mother', 0.7, 1.0, {'zoom': 1.25, 'cx': 0.5, 'cy': 0.55}),
 's07': ('glow', 0.0, 1.0, {}), 's08': ('garden', 0.0, 0.4, {}), 's09': ('garden', 0.4, 1.0, {}), 's10': ('garden', 0.7, 1.0, {'bright': 0.45}),
 's11': ('casper', 0.0, 0.5, {}), 's12': ('casper', 0.5, 1.0, {'zoom': 1.2, 'cx': 0.55, 'cy': 0.45}), 's14': ('dumbo', 0.0, 0.7, {}),
 's15': ('trench', 0.45, 1.0, {}), 's18': ('dumbo', 0.6, 1.0, {'bright': 0.8}),
}
RECON = {'s01', 's02', 's03', 's04', 's05', 's06', 's07', 's08', 's09', 's11', 's12', 's14', 's15', 's18'}
TX = 310   # left margin for scene text (right of the depth bar)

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
        a = ss(T0['s01'] - 0.2, T0['s01'] + 0.4, t) * (1 - ss(T1['s01'] - 0.5, T1['s01'], t))
        text(c, 'DEPTH', TX, 150, 30, DIM, a, center=False)
        text(c, f"{counter(6957, ss(T0['s01'] - 0.4, T0['s01'] + 1.2, t)):,} m", TX, 240, 92, GOLD, a, center=False)
        text(c, 'Java Trench · Indian Ocean', TX, 300, 34, WHITE, a * ss(T0['s01'] + 1.4, T0['s01'] + 2.2, t), center=False)
        text(c, 'the deepest octopus ever seen', TX, 355, 34, CYAN, a * ss(T0['s01'] + 5.5, T0['s01'] + 6.3, t), center=False)
    if sid == 's02':
        e0 = fade(t, T0['s02'] + 0.3, TITLE[0] - 0.1, 0.5)
        X0 = W / 2; Y0, Y1 = 170, 900
        c.set_source_rgba(*DIM, 0.8 * e0); c.set_line_width(3); c.move_to(X0, Y0); c.line_to(X0, Y1); c.stroke()
        u = ss(T0['s02'] + 0.6, T0['s02'] + 6.0, t)
        c.set_source_rgba(*GOLD, e0); c.set_line_width(6); c.move_to(X0, Y0); c.line_to(X0, Y0 + (Y1 - Y0) * u); c.stroke()
        text(c, 'rock pools', X0 + 40, Y0 + 12, 34, WHITE, e0, center=False); text(c, 'the abyss', X0 + 40, Y1 + 12, 34, WHITE, e0 * ss(0.9, 1.0, u), center=False)
        text(c, 'deeper = stranger', X0 - 40 - 330, (Y0 + Y1) / 2, 40, GOLD, e0 * ss(T0['s02'] + 4.0, T0['s02'] + 5.0, t), center=False)
        e = fade(t, TITLE[0], TITLE[1], 0.6)
        if e > 0:
            c.set_source_rgba(0, 0.005, 0.012, 0.6 * e); c.paint()
            text(c, 'THE DEEPER, THE STRANGER', W / 2, 500, 104, WHITE, e)
            text(c, 'octopuses, from the shore to 7 km down', W / 2, 585, 44, CYAN, e, bold=False)
    if sid == 's03':
        label_line(c, 1005, 330, 1250, 240, 'changes colour in a blink', fade(t, T0['s03'] + 3.0, T1['s03'], 0.5))
        label_line(c, 1260, 470, 1450, 560, 'grips with suckers', fade(t, T0['s03'] + 5.0, T1['s03'], 0.5))
        text(c, '+ a cloud of ink to escape', TX + 980, 900, 34, WHITE, fade(t, T0['s03'] + 6.8, T1['s03'], 0.5), center=False, box=True)
    if sid == 's04':
        text(c, 'MONTEREY CANYON · 2007', TX, 170, 56, WHITE, fade(t, T0['s04'] + 1.5, T1['s04'], 0.5), center=False, box=True)
        text(c, 'Graneledone boreopacifica', TX, 240, 36, CYAN, fade(t, T0['s04'] + 4.5, T1['s04'], 0.5), center=False, box=True)
        src(c, 'Robison et al., PLOS ONE (2014)', A)
    if sid == 's05':
        items = [('~160 eggs', 0.5), ('18 visits by robot', 4.6), ('never seen eating', 8.0)]
        for k, (s_, tt_) in enumerate(items):
            text(c, s_, TX, 180 + 70 * k, 48, GOLD if k == 2 else WHITE, fade(t, T0['s05'] + tt_, T1['s05'], 0.5), center=False, box=True)
        src(c, 'Robison et al., PLOS ONE (2014)', A)
    if sid == 's06':
        u = ss(T0['s06'] + 0.3, T0['s06'] + 2.3, t)
        text(c, f'{counter(53, u)} MONTHS', W / 2 + 60, 300, 150, GOLD, A, box=True)
        text(c, 'May 2007 → September 2011', W / 2 + 60, 390, 40, WHITE, fade(t, T0['s06'] + 2.5, T1['s06'], 0.5), box=True)
        text(c, 'the longest egg-brooding ever recorded for any animal', W / 2 + 60, 460, 36, CYAN, fade(t, T0['s06'] + 5.0, T1['s06'], 0.5), box=True)
        src(c, 'Robison et al., PLOS ONE (2014)', A)
    if sid == 's07':
        text(c, 'Stauroteuthis syrtensis', TX, 170, 52, WHITE, fade(t, T0['s07'] + 2.0, T1['s07'], 0.5), center=False, box=True)
        text(c, 'suckers turned into light organs', TX, 235, 38, GREEN, fade(t, T0['s07'] + 5.5, T1['s07'], 0.5), center=False, box=True)
        text(c, 'may lure prey (hypothesis)', TX, 295, 32, DIM, fade(t, T0['s07'] + 11.0, T1['s07'], 0.5), center=False, box=True)
        src(c, 'Johnsen et al., Nature (1999)', A)
    if sid == 's08':
        text(c, 'THE OCTOPUS GARDEN', TX, 170, 60, WHITE, fade(t, T0['s08'] + 1.0, T1['s08'], 0.5), center=False, box=True)
        text(c, 'Davidson Seamount, California · found 2018', TX, 240, 36, CYAN, fade(t, T0['s08'] + 3.5, T1['s08'], 0.5), center=False, box=True)
        src(c, 'Barry et al., Science Advances (2023)', A)
    if sid == 's09':
        u = ss(T0['s09'] + 0.4, T0['s09'] + 4.0, t)
        text(c, f'{counter(5718, u):,}', TX, 270, 130, WHITE, A, center=False, box=True)
        text(c, 'octopuses counted in 2.5 hectares', TX, 340, 38, WHITE, A, center=False, box=True)
        text(c, 'whole hill: maybe 20,000+', TX, 420, 44, GOLD, fade(t, T0['s09'] + 6.0, T1['s09'], 0.5), center=False, box=True)
        text(c, '82% brooding mothers', TX, 490, 40, CYAN, fade(t, T0['s09'] + 9.5, T1['s09'], 0.5), center=False, box=True)
        text(c, 'largest known gathering of octopuses on Earth', TX, 560, 36, WHITE, fade(t, T0['s09'] + 12.5, T1['s09'], 0.5), center=False, box=True)
        src(c, 'Barry et al., Science Advances (2023)', A)
    if sid == 's10':
        a = A; X0 = 520; Yb = 760
        bars = [('surrounding sea', 1.6, CYAN, 3.0), ('spring water', 10.8, RED, 4.5)]
        text(c, 'water temperature', X0 + 180, 230, 38, WHITE, a)
        for k, (nm_, v, col_, tt_) in enumerate(bars):
            b = a * ss(T0['s10'] + tt_, T0['s10'] + tt_ + 1.2, t); hgt = 40 * v * b; x = X0 + k * 260
            c.set_source_rgba(*col_, 0.85 * a); c.rectangle(x, Yb - hgt, 160, hgt); c.fill()
            text(c, f'{v:.1f}°C' if k == 0 else f'up to ~{v:.0f}°C', x + 80, Yb - hgt - 20, 38, col_, b); text(c, nm_, x + 80, Yb + 50, 30, DIM, a, bold=False)
        X1 = 1180
        text(c, 'eggs hatch in', X1 + 260, 230, 38, WHITE, a)
        b = a * ss(T0['s10'] + 9.0, T0['s10'] + 10.0, t)
        panel(c, X1, 300, 520, 170, b); text(c, '< 2 years', X1 + 260, 395, 64, RED, b); text(c, 'in the warm springs (observed)', X1 + 260, 450, 26, DIM, b, bold=False)
        b = a * ss(T0['s10'] + 12.0, T0['s10'] + 13.0, t)
        panel(c, X1, 520, 520, 170, b); text(c, '5-8 years', X1 + 260, 615, 64, CYAN, b); text(c, 'in the cold (scientists\' estimate)', X1 + 260, 670, 26, DIM, b, bold=False)
        src(c, 'Barry et al., Science Advances (2023)', a)
    if sid == 's11':
        text(c, '"CASPER"', TX, 170, 70, WHITE, fade(t, T0['s11'] + 7.5, T1['s11'], 0.5), center=False, box=True)
        text(c, 'Necker Island, Hawaii · 2016 · ~10 cm', TX, 240, 36, CYAN, fade(t, T0['s11'] + 1.5, T1['s11'], 0.5), center=False, box=True)
        text(c, 'a species no one had recognised before', TX, 300, 34, WHITE, fade(t, T0['s11'] + 10.0, T1['s11'], 0.5), center=False, box=True)
        src(c, 'NOAA Okeanos Explorer · Purser et al., Current Biology (2016)', A)
    if sid == 's12':
        text(c, 'thought limit: ~2,600 m', TX, 170, 44, WHITE, fade(t, T0['s12'] + 0.5, T1['s12'], 0.5), center=False, box=True)
        label_line(c, 1150, 430, 1400, 300, 'eggs on a dead sponge stalk', fade(t, T0['s12'] + 7.0, T1['s12'], 0.5))
        label_line(c, 1110, 640, 1400, 760, 'manganese nodules', fade(t, T0['s12'] + 11.5, T1['s12'], 0.5), GOLD)
        src(c, 'Purser et al., Current Biology (2016)', A)
    if sid == 's13':
        a = A
        text(c, 'Peru Basin mining-disturbance experiment (DISCOL)', W / 2 + 60, 330, 44, WHITE, a)
        panel(c, W / 2 - 400, 400, 920, 260, a)
        text(c, '26 years later', W / 2 + 60, 510, 80, GOLD, a * ss(T0['s13'] + 2.5, T0['s13'] + 3.5, t))
        text(c, 'many animal populations had not recovered', W / 2 + 60, 590, 40, WHITE, a * ss(T0['s13'] + 4.0, T0['s13'] + 5.0, t))
        src(c, 'GEOMAR / AWI (2016)', a)
    if sid == 's14':
        label_line(c, 1060, 560, 1300, 430, 'fins, like ears', fade(t, T0['s14'] + 4.0, T1['s14'], 0.5))
        label_line(c, 1290, 930, 1480, 850, 'webbed arms', fade(t, T0['s14'] + 7.0, T1['s14'], 0.5))
        text(c, 'no ink sac', TX, 200, 64, GOLD, fade(t, T0['s14'] + 11.5, T1['s14'], 0.5), center=False, box=True)
        text(c, 'cirrate (finned) octopuses', TX, 270, 34, DIM, fade(t, T0['s14'] + 3.0, T1['s14'], 0.5), center=False, box=True)
    if sid == 's15':
        text(c, 'APRIL 2019 · JAVA TRENCH', TX, 170, 56, WHITE, fade(t, T0['s15'] + 0.4, T1['s15'], 0.5), center=False, box=True)
        text(c, 'camera lander · Five Deeps Expedition', TX, 235, 34, CYAN, fade(t, T0['s15'] + 2.5, T1['s15'], 0.5), center=False, box=True)
        text(c, 'dumbo octopus (Grimpoteuthis) at 6,957 m', TX, 295, 38, GOLD, fade(t, T0['s15'] + 7.0, T1['s15'], 0.5), center=False, box=True)
        text(c, 'previous record: 5,145 m (1971)', TX, 355, 34, WHITE, fade(t, T0['s15'] + 13.5, T1['s15'], 0.5), center=False, box=True)
        src(c, 'Jamieson & Vecchione, Marine Biology (2020)', A)
    if sid == 's16':
        a = A; X0, Y0, Y1 = 760, 140, 940
        def yy(d): return Y0 + (Y1 - Y0) * d / 7500
        c.set_source_rgba(*DIM, 0.8 * a); c.set_line_width(3); c.move_to(X0, Y0); c.line_to(X0, Y1); c.stroke()
        for d in range(0, 7501, 1000):
            c.move_to(X0 - 12, yy(d)); c.line_to(X0, yy(d)); c.stroke(); rtext(c, f'{d:,} m', X0 - 22, yy(d) + 9, 26, DIM, a)
        c.set_source_rgba(*WHITE, a); c.move_to(X0, yy(5145)); c.line_to(X0 + 640, yy(5145)); c.stroke(); text(c, 'before: 5,145 m (1971)', X0 + 30, yy(5145) - 16, 34, WHITE, a, center=False)
        u = ss(T0['s16'] + 1.0, T0['s16'] + 4.0, t); dd = 5145 + 1812 * u
        c.set_source_rgba(*GOLD, a); c.set_line_width(8); c.move_to(X0 + 320, yy(5145)); c.line_to(X0 + 320, yy(dd)); c.stroke()
        c.set_line_width(3); c.move_to(X0, yy(dd)); c.line_to(X0 + 640, yy(dd)); c.stroke()
        text(c, f'+{int(1812 * u):,} m', X0 + 350, (yy(5145) + yy(dd)) / 2 + 14, 48, GOLD, a, center=False)
        text(c, '2019: 6,957 m', X0 + 30, yy(6957) + 44, 38, GOLD, a * ss(0.95, 1.0, u), center=False)
        src(c, 'Jamieson & Vecchione, Marine Biology (2020)', a)
    if sid == 's17':
        a = A; X0, Y0, Y1 = 760, 110, 900
        def yy(d): return Y0 + (Y1 - Y0) * d / 11000
        c.set_source_rgba(*DIM, 0.8 * a); c.set_line_width(3); c.move_to(X0, Y0); c.line_to(X0, Y1); c.stroke()
        for d in range(0, 11001, 1000):
            c.move_to(X0 - 12, yy(d)); c.line_to(X0, yy(d)); c.stroke(); rtext(c, f'{d // 1000} km', X0 - 22, yy(d) + 9, 24, DIM, a)
        c.set_source_rgba(*GOLD, 0.35 * a); c.rectangle(X0 + 4, yy(0), 600, yy(6957) - yy(0)); c.fill()
        text(c, 'octopuses seen: down to 6,957 m', X0 + 30, yy(3400), 36, GOLD, a, center=False)
        b = a * ss(T0['s17'] + 2.5, T0['s17'] + 3.5, t)
        c.set_source_rgba(*WHITE, b); c.set_dash([10, 8]); c.move_to(X0, yy(8100)); c.line_to(X0 + 600, yy(8100)); c.stroke(); c.set_dash([])
        text(c, 'unconfirmed trawl reports: ~8,100 m', X0 + 30, yy(8100) - 14, 32, WHITE, b, center=False)
        b = a * ss(T0['s17'] + 7.5, T0['s17'] + 8.5, t)
        c.set_source_rgba(*CYAN, b); c.move_to(X0, yy(10935)); c.line_to(X0 + 600, yy(10935)); c.stroke()
        text(c, 'deepest trench floor: ~10,935 m', X0 + 30, yy(10935) - 14, 32, CYAN, b, center=False)
        text(c, '?', X0 + 300, yy(9300) + 30, 110, CYAN, b)
        src(c, 'Jamieson & Vecchione (2020) · Bongiovanni et al. (2022)', a)
    if t > T1['s18'] - 0.3:
        e = ss(T1['s18'] - 0.3, T1['s18'] + 1.2, t)
        c.set_source_rgba(0, 0.005, 0.012, 0.78 * e); c.paint()
        text(c, 'The deeper we look, the stranger they get.', W / 2, 400, 60, WHITE, e)
        text(c, 'All animals and scenes are 3D reconstructions, not footage.', W / 2, 520, 30, DIM, e, bold=False)
        text(c, 'Sources in the description', W / 2, 575, 30, DIM, e, bold=False)
        text(c, 'Watch next: What Lives 11 km Under the Ocean?', W / 2, 700, 36, CYAN, ss(T1['s18'] + 1.5, T1['s18'] + 2.5, t))
    depth_bar(c, t, sid)
    if sid in RECON and t < T1['s18'] - 0.3: tag(c, '3D reconstruction', t, 1.0)
    if t < T1['s18'] - 0.3: captions(c, t)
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
