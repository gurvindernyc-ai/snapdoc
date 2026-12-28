# Hadal Stories Ep13 compositor: Blender 3D clips + motion graphics (cairo) + burned captions -> film_video.mp4
# Usage: python3 film.py [part a b out]  |  python3 film.py still <t> <out.jpg>
import os, sys, math, json, subprocess, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/deepest')
from script import SCENES, caption_text
B = '/home/claude/wg'
W, H, FPS = 1920, 1080, 30
GAP = 0.7
dur = {sid: sf.info(f'{B}/vo/{sid}.wav').duration for sid, _ in SCENES}
EXTRA = {'s01': 0.5, 's02': 3.6, 's05': 0.6, 's06': 0.8, 's10': 1.0, 's12': 0.6, 's13': 1.2, 's15': 1.0, 's17': 1.2, 's18': 0.6}
T0 = {}; t = 0.3
for sid, _ in SCENES:
    T0[sid] = t; t += dur[sid] + GAP + EXTRA.get(sid, 0)
END = t + 8.0
T1 = {sid: T0[sid] + dur[sid] + GAP + EXTRA.get(sid, 0) for sid, _ in SCENES}
TITLE = (T0['s02'] + dur['s02'] + 0.3, T1['s02'])

def ss(a, b, x):
    if b == a: return float(x >= b)
    x = min(max((x - a) / (b - a), 0), 1); return x * x * (3 - 2 * x)
def fade(x, a, b, d=0.6): return ss(a, a + d, x) * (1 - ss(b - d, b, x))
WHITE = (0.95, 0.96, 0.98); GOLD = (1.0, 0.78, 0.3); CYAN = (0.45, 0.88, 1.0); RED = (1.0, 0.45, 0.38); DIM = (0.62, 0.68, 0.76); GREEN = (0.45, 1.0, 0.65)

def text(c, s, x, y, size, col=WHITE, a=1.0, bold=True, center=True, box=False):
    if a <= 0.003: return 0
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    wdt = c.text_extents(s)[4]; xx = x - wdt / 2 if center else x
    if box:
        c.set_source_rgba(0.0, 0.02, 0.05, 0.62 * a); c.rectangle(xx - 20, y - size * 1.0, wdt + 40, size * 1.42); c.fill()
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(xx, y); c.text_path(s); c.set_source_rgba(0, 0, 0, 0.55 * a); c.set_line_width(max(2, size / 9)); c.stroke_preserve()
    c.set_source_rgba(*col, a); c.fill()
    return wdt
def rtext(c, s, x, y, size, col=WHITE, a=1.0, bold=False):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size); e_ = c.text_extents(s)
    c.set_source_rgba(*col, a); c.move_to(x - e_[4], y); c.show_text(s)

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
    if name not in CL: CL[name] = Clip(name)
    im = CL[name].frame(int(u * FPS)).astype(np.float32) / 255
    h, w = im.shape[:2]
    if zoom > 1.0:
        zw, zh = w / zoom, h / zoom; x0 = (w - zw) * cx; y0 = (h - zh) * cy
        M = np.float32([[W / zw, 0, -x0 * W / zw], [0, H / zh, -y0 * H / zh]])
        im = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC)
    else: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
    return np.clip((im - 0.01) * 1.25 * bright, 0, 1) ** 0.92
def clip_len(name):
    if name not in CL: CL[name] = Clip(name)
    return CL[name].n / FPS

# ---------------- captions (written forms) ----------------
CAPS = []
for sid, txt in SCENES:
    words = caption_text(txt).split(); chunks = []; cur = []
    for w_ in words:
        cur.append(w_)
        if len(' '.join(cur)) > 44 or w_.endswith(('.', '?', ':')): chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    m_ = []
    for c_ in chunks:
        if m_ and len(' '.join(c_)) < 14 and len(' '.join(m_[-1] + c_)) < 58: m_[-1] = m_[-1] + c_
        else: m_.append(c_)
    tot = sum(len(' '.join(c_)) + 4 for c_ in m_); tt = T0[sid]
    for c_ in m_:
        dd = dur[sid] * (len(' '.join(c_)) + 4) / tot; CAPS.append((tt, tt + dd - 0.04, ' '.join(c_))); tt += dd
def captions(c, t):
    for a_, b_, s in CAPS:
        if a_ <= t < b_:
            text(c, s, W / 2, H - 58, 40, WHITE, 1.0, box=True); return

def tag(c, s, a):
    text(c, s, 48, 64, 24, (0.82, 0.88, 0.95), a * 0.9, bold=False, center=False)
def src(c, s, a):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(22); e = c.text_extents(s)
    c.set_source_rgba(*DIM, 0.85 * a); c.move_to(W - 48 - e[4], 64); c.show_text(s)
def active(t):
    cur = SCENES[0][0]
    for sid, _ in SCENES:
        if t >= T0[sid] - 0.001: cur = sid
    return cur
def panel(c, x, y, w, h, a, col=(0.0, 0.03, 0.06), al=0.72):
    c.set_source_rgba(*col, al * a); c.rectangle(x, y, w, h); c.fill()
def dark_bg(c, a=1.0):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.012, 0.04, 0.07); g.add_color_stop_rgb(1, 0.002, 0.01, 0.02)
    c.set_source(g); c.paint_with_alpha(a)
def counter(v, u): return int(round(v * ss(0, 1, u)))

# ---------------- persistent depth bar (to scale, 0-11,000 m) ----------------
DEPTH = {'s01': 4900, 's03': 2560, 's04': 2560, 's05': 3048, 's06': 3800, 's07': 3900, 's08': 4300, 's09': 4900, 's10': 4900, 's11': 6000, 's12': 6000,
         's13': 6865, 's14': 9990, 's15': 10898, 's16': 10500, 's17': 10500, 's18': 10500}
DLAB = {'s01': '~4,900 m', 's03': '~2,560 m', 's04': '~2,560 m', 's05': '>3,000 m', 's06': '~3,800 m', 's07': '~3,900 m', 's08': '~4,300 m', 's09': '~4,900 m', 's10': '~4,900 m',
        's11': '~6,000 m', 's12': '~6,000 m', 's13': '6,456 / 6,865 m', 's14': '9,990 m', 's15': '10,898 m', 's16': '7,000-10,500 m', 's17': '7,000-10,500 m', 's18': '7,000-10,890 m'}
BX, BY0, BY1 = 70, 140, 900
def by(d): return BY0 + (BY1 - BY0) * d / 11000
ORDER = [s for s, _ in SCENES]
NOBAR = {'s02', 's06', 's07', 's19'}
def depth_bar(c, t, sid):
    if sid not in DEPTH or sid in NOBAR: return
    i = ORDER.index(sid)
    prev = DEPTH[sid] if sid == 's01' else next((DEPTH[ORDER[k]] for k in range(i - 1, 0, -1) if ORDER[k] in DEPTH), 0)
    d = prev + (DEPTH[sid] - prev) * ss(T0[sid], T0[sid] + 1.6, t)
    a = fade(t, T0[sid], T1[sid], 0.4) if sid in ('s01', 's03', 's08') else 1.0
    panel(c, BX - 40, BY0 - 50, 92, BY1 - BY0 + 100, a, al=0.45)
    c.set_source_rgba(*DIM, 0.8 * a); c.set_line_width(2); c.move_to(BX, BY0); c.line_to(BX, BY1); c.stroke()
    for k in range(0, 11001, 1000):
        c.move_to(BX - 8, by(k)); c.line_to(BX + 8, by(k)); c.stroke()
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(16); c.set_source_rgba(*DIM, 0.85 * a); c.move_to(BX + 12, by(k) + 6); c.show_text(f'{k // 1000} km')
    if sid in ('s16', 's17', 's18'):
        c.set_source_rgba(*GREEN, 0.5 * a); c.rectangle(BX - 6, by(7000), 12, by(10500) - by(7000)); c.fill()
    c.set_source_rgba(*GOLD, a); c.arc(BX, by(d), 10, 0, 6.283); c.fill()
    text(c, DLAB[sid], BX + 26, by(d) + 46 if d < 9500 else by(d) - 24, 24, GOLD, a, center=False, box=True)

# ---------------- the ladder (to scale) ----------------
LADDER = [(2560, '~2,560 m', 'USS Thresher'), (3048, '>3,000 m', 'USS Scorpion'), (3800, '~3,800 m', 'Titanic'), (3900, '~3,900 m', 'Air France 447'),
          (4300, '~4,300 m', 'Apollo F-1 engine parts'), (4900, '~4,900 m', 'B43 hydrogen bomb'), (6000, '~6,000 m', 'Apollo 13 plutonium cask'),
          (6456, '6,456 m', 'USS Johnston'), (6865, '6,865 m', 'USS Samuel B. Roberts'), (9990, '9,990 m', 'robot Nereus'), (10898, '10,898 m', 'plastic bag')]
def ladder(c, a, upto=11000, hi=None, X0=760, Y0=110, Y1=960, full=11000):
    def yy(d): return Y0 + (Y1 - Y0) * d / full
    c.set_source_rgba(*DIM, 0.8 * a); c.set_line_width(3); c.move_to(X0, Y0); c.line_to(X0, Y1); c.stroke()
    for d in range(0, full + 1, 1000):
        c.move_to(X0 - 12, yy(d)); c.line_to(X0, yy(d)); c.stroke(); rtext(c, f'{d // 1000} km', X0 - 22, yy(d) + 8, 22, DIM, a)
    last = -99
    for d, lab, nm in LADDER:
        if d > upto: break
        col = GOLD if (hi and nm.startswith(hi)) else WHITE
        y = yy(d); ly = max(y, last + 34); last = ly
        c.set_source_rgba(*col, a); c.arc(X0, y, 7, 0, 6.283); c.fill(); c.set_line_width(1.5); c.move_to(X0, y); c.line_to(X0 + 60, ly); c.stroke()
        text(c, f'{lab}  {nm}', X0 + 70, ly + 9, 26, col, a, center=False, bold=(col == GOLD))
    return yy

PLAN = {   # scene -> list of (clip, start frac, end frac, kwargs, scene-time frac a, b)
 's01': [('bomb', 0.0, 0.45, {}, 0, 1)], 's02': [('descent', 0.0, 1.0, {}, 0, 1)],
 's03': [('sub', 0.0, 0.5, {}, 0, 1)], 's04': [('sub', 0.5, 1.0, {}, 0, 1)], 's05': [('sub', 0.8, 1.0, {'bright': 0.35, 'zoom': 1.2}, 0, 1)],
 's08': [('engine', 0.0, 1.0, {}, 0, 1)], 's09': [('bomb', 0.45, 1.0, {}, 0, 1)], 's10': [('bomb', 0.9, 1.0, {'bright': 0.3, 'zoom': 1.15}, 0, 1)],
 's11': [('descent', 0.0, 0.6, {'bright': 0.5}, 0, 1)], 's12': [('descent', 0.6, 1.0, {'bright': 0.5}, 0, 1)],
 's13': [('wreveal', 0.0, 1.0, {}, 0, 0.5), ('wsplit', 0.0, 1.0, {}, 0.5, 1)], 's14': [('nereus', 0.0, 1.0, {}, 0, 1)],
 's15': [('bag', 0.0, 1.0, {}, 0, 1)], 's16': [('amph', 0.0, 0.6, {}, 0, 1)], 's18': [('amph', 0.6, 1.0, {}, 0, 1)],
}
RECON = {'s03': '3D reconstruction · simplified, not the real wreck', 's04': '3D reconstruction · simplified, not the real wreck',
         's05': '3D reconstruction · simplified', 's08': '3D reconstruction · simplified engine shape', 's01': 'Illustration · the real bomb has never been located',
         's09': 'Illustration · the real bomb has never been located', 's10': 'Illustration', 's13': '3D reconstruction · simplified ship model',
         's14': '3D reconstruction · simplified', 's15': '3D reconstruction · simplified', 's16': '3D reconstruction', 's18': '3D reconstruction',
         's02': '3D reconstruction', 's11': '3D reconstruction', 's12': '3D reconstruction'}
TX = 310

def bgframe(sid, t):
    if sid not in PLAN: return None
    D = T1[sid] - T0[sid]; r = (t - T0[sid]) / D
    for name, a_, b_, kw, fa, fb in PLAN[sid]:
        if fa <= r < fb or (fb == 1 and r >= 1):
            u = min(1, max(0, (r - fa) / (fb - fa))); L = clip_len(name)
            return clip(name, (a_ + (b_ - a_) * u) * max(0.01, L - 0.05), **kw)
    return None

def render(t):
    sid = active(t)
    bg = bgframe(sid, t)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
    buf[..., :3] = np.clip((bg if bg is not None else np.zeros((H, W, 3))) * 255, 0, 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
    if bg is None: dark_bg(c)
    A = fade(t, T0[sid], T1[sid], 0.5); s0 = T0[sid]

    if sid == 's01':
        a = ss(s0 - 0.2, s0 + 0.3, t) * (1 - ss(T1['s01'] - 0.5, T1['s01'], t))
        text(c, '1965: THE US NAVY', TX, 190, 76, WHITE, a, center=False, box=True)
        text(c, 'LOST AN H-BOMB', TX, 290, 76, GOLD, a, center=False, box=True)
        text(c, f"~{counter(4900, ss(s0 + 2.0, s0 + 4.5, t)):,} m deep", TX, 380, 52, WHITE, a * ss(s0 + 2.0, s0 + 2.6, t), center=False, box=True)
        text(c, 'never found', TX, 460, 48, RED, a * ss(s0 + 6.5, s0 + 7.2, t), center=False, box=True)
    if sid == 's02':
        e0 = fade(t, s0 + 0.2, TITLE[0] - 0.1, 0.5)
        items = [('submarines', 2.6), ('rockets', 3.6), ('warships', 4.5), ('rubbish', 5.5)]
        for k, (nm, tt_) in enumerate(items):
            text(c, nm, W / 2, 330 + 90 * k, 56, WHITE if k < 3 else GOLD, e0 * ss(s0 + tt_, s0 + tt_ + 0.4, t), box=True)
        e = fade(t, TITLE[0], TITLE[1], 0.6)
        if e > 0:
            c.set_source_rgba(0, 0.005, 0.012, 0.65 * e); c.paint()
            text(c, 'THE DEEPEST THINGS', W / 2, 450, 108, WHITE, e)
            text(c, "WE'VE LEFT IN THE OCEAN", W / 2, 570, 92, GOLD, e)
            text(c, 'a to-scale descent, down to 11 km', W / 2, 650, 40, CYAN, e, bold=False)
    if sid == 's03':
        text(c, 'USS THRESHER (SSN-593)', TX, 170, 56, WHITE, fade(t, s0 + 3.0, T1[sid], 0.5), center=False, box=True)
        text(c, '10 April 1963 · deep-diving tests · ~220 miles east of Cape Cod', TX, 235, 32, CYAN, fade(t, s0 + 5.0, T1[sid], 0.5), center=False, box=True)
        text(c, '129 lost', TX, 310, 56, GOLD, fade(t, s0 + 12.5, T1[sid], 0.5), center=False, box=True)
        src(c, 'NHHC', A)
    if sid == 's04':
        text(c, 'its reactor is still on the seafloor', TX, 170, 44, WHITE, fade(t, s0 + 3.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'Navy sampling 1963-1998: no evidence of release from the fuel', TX, 235, 32, GREEN, fade(t, s0 + 7.5, T1[sid], 0.5), center=False, box=True)
        src(c, 'NHHC · Naval Nuclear Propulsion Program, report NT-26-1', A)
    if sid == 's05':
        text(c, 'USS SCORPION (SSN-589)', TX, 300, 60, WHITE, fade(t, s0 + 1.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'May 1968 · 99 lost', TX, 375, 40, CYAN, fade(t, s0 + 2.5, T1[sid], 0.5), center=False, box=True)
        text(c, '>10,000 ft (>3,000 m) · ~400 miles SW of the Azores', TX, 440, 36, WHITE, fade(t, s0 + 5.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'reportedly 2 nuclear torpedoes · details still classified', TX, 505, 36, GOLD, fade(t, s0 + 9.0, T1[sid], 0.5), center=False, box=True)
        src(c, 'NHHC · NNPP NT-26-1 · Federation of American Scientists', A)
    if sid in ('s06', 's07'):
        a = A if sid == 's06' else fade(t, s0 - 1, T1[sid], 0.5)
        if sid == 's06': a = ss(s0, s0 + 0.6, t)
        upto = 3800 if sid == 's06' else 3900
        yy = ladder(c, a, upto, hi='Titanic' if sid == 's06' else 'Air France')
        if sid == 's06':
            b = a * ss(s0 + 6.0, s0 + 7.0, t)
            c.set_source_rgba(*CYAN, b); c.set_dash([10, 8]); c.set_line_width(2); c.move_to(760, yy(5468)); c.line_to(1700, yy(5468)); c.stroke(); c.set_dash([])
            text(c, 'halfway to the deepest point (~5,470 m)', 1000, yy(5468) - 14, 28, CYAN, b, center=False)
            src(c, 'NOAA', a)
        else:
            c.set_source_rgba(*CYAN, a); c.set_dash([10, 8]); c.set_line_width(2); c.move_to(760, yy(5468)); c.line_to(1700, yy(5468)); c.stroke(); c.set_dash([])
            text(c, 'flight recorders recovered, May 2011', 1100, yy(3900) + 70, 30, GOLD, fade(t, s0 + 10.0, T1[sid], 0.5), center=False, box=True)
            src(c, 'BEA · WHOI', a)
    if sid == 's08':
        text(c, 'F-1 ROCKET ENGINE PARTS', TX, 170, 56, WHITE, fade(t, s0 + 2.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'raised in 2013 from ~4,300 m (14,000 ft), Atlantic', TX, 235, 34, CYAN, fade(t, s0 + 4.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'serial no. 2044 = Apollo 11, F-1 engine #5', TX, 300, 40, GOLD, fade(t, s0 + 11.0, T1[sid], 0.5), center=False, box=True)
        src(c, 'Bezos Expeditions / Kansas Cosmosphere, via Space.com (2013)', A)
    if sid == 's09':
        text(c, '5 DECEMBER 1965 · USS TICONDEROGA', TX, 170, 52, WHITE, fade(t, s0 + 3.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'A-4E Skyhawk rolled off an elevator', TX, 235, 36, CYAN, fade(t, s0 + 7.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'pilot: Lt (jg) Douglas Webster', TX, 295, 34, WHITE, fade(t, s0 + 14.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'B43 hydrogen bomb · up to 1 megaton · never recovered', TX, 360, 36, GOLD, fade(t, s0 + 17.0, T1[sid], 0.5), center=False, box=True)
        src(c, 'USNI Naval History (2019) · FAS', A)
    if sid == 's10':
        a = A
        text(c, 'water depth: ~16,000 ft (~4,900 m)', TX, 200, 44, WHITE, fade(t, s0 + 0.3, T1[sid], 0.5), center=False, box=True)
        text(c, 'made public: 1989', TX, 280, 50, GOLD, fade(t, s0 + 4.0, T1[sid], 0.5), center=False, box=True)
        b = fade(t, s0 + 9.0, T1[sid], 0.5)
        panel(c, TX - 20, 350, 1000, 130, b); text(c, 'official summary (DoD, 1981):', TX, 400, 32, DIM, b, center=False)
        w_ = text(c, '"more than 500 miles from land"', TX, 455, 44, WHITE, b, center=False)
        b2 = fade(t, s0 + 15.0, T1[sid], 0.5)
        panel(c, TX - 20, 500, 1000, 130, b2); text(c, 'Navy documents, released later:', TX, 550, 32, DIM, b2, center=False)
        text(c, '~80 miles from the Ryukyu Islands', TX, 605, 44, GOLD, b2, center=False)
        src(c, 'DoD Narrative Summaries (1981) · FAS · Deseret News / AP (1989)', a)
    if sid == 's11':
        text(c, 'APOLLO 13 · APRIL 1970', TX, 170, 56, WHITE, fade(t, s0 + 1.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'lunar module Aquarius re-entered over the South Pacific', TX, 235, 34, CYAN, fade(t, s0 + 4.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'SNAP-27 generator · plutonium-238 fuel', TX, 300, 40, GOLD, fade(t, s0 + 11.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'built to power experiments on the Moon', TX, 360, 32, WHITE, fade(t, s0 + 15.0, T1[sid], 0.5), center=False, box=True)
        src(c, 'NASA', A)
    if sid == 's12':
        text(c, 'fuel cask: Tonga Trench', TX, 200, 56, WHITE, fade(t, s0 + 0.5, T1[sid], 0.5), center=False, box=True)
        text(c, '"about 20,000 feet" (~6,000 m), per the US filing to the UN', TX, 265, 32, CYAN, fade(t, s0 + 2.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'no plutonium release detected', TX, 340, 44, GREEN, fade(t, s0 + 5.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'NASA: no plans to recover it', TX, 410, 40, GOLD, fade(t, s0 + 9.0, T1[sid], 0.5), center=False, box=True)
        src(c, 'NASA · AEC/INL history · UN A/AC.105/L.102', A)
    if sid == 's13':
        text(c, 'BATTLE OFF SAMAR · 25 OCTOBER 1944', TX, 170, 46, WHITE, fade(t, s0 + 2.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'USS Johnston · 6,456 m (found 2019, dived 2021)', TX, 235, 36, CYAN, fade(t, s0 + 7.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'USS Samuel B. Roberts · 6,865 m (2022)', TX, 295, 40, GOLD, fade(t, s0 + 11.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'the deepest shipwreck ever found', TX, 355, 36, WHITE, fade(t, s0 + 17.5, T1[sid], 0.5), center=False, box=True)
        text(c, '98% of the ocean floor is shallower', TX, 420, 40, GREEN, fade(t, s0 + 21.0, T1[sid], 0.5), center=False, box=True)
        src(c, 'NHHC · Guinness World Records · BBC (2022)', A)
    if sid == 's14':
        text(c, 'NEREUS · 10 MAY 2014', TX, 170, 56, WHITE, fade(t, s0 + 2.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'Kermadec Trench · 9,990 m', TX, 235, 38, CYAN, fade(t, s0 + 5.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'up to 16,000 psi', TX, 310, 56, GOLD, fade(t, s0 + 16.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'pieces found floating at the surface', TX, 375, 34, WHITE, fade(t, s0 + 21.0, T1[sid], 0.5), center=False, box=True)
        src(c, 'Woods Hole Oceanographic Institution (2014)', A)
    if sid == 's15':
        text(c, '10,898 m · MARIANA TRENCH', TX, 170, 56, WHITE, fade(t, s0 + 1.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'the deepest plastic debris ever recorded', TX, 235, 38, GOLD, fade(t, s0 + 6.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'deepest known point (Challenger Deep): ~10,935 m', TX, 300, 34, CYAN, fade(t, s0 + 10.5, T1[sid], 0.5), center=False, box=True)
        src(c, 'Chiba et al., Marine Policy (2018) · Guinness World Records', A)
    if sid == 's16':
        text(c, 'AMPHIPODS', TX, 170, 60, WHITE, fade(t, s0 + 6.0, T1[sid], 0.5), center=False, box=True)
        text(c, 'Mariana & Kermadec trenches · 7,000-10,500 m', TX, 235, 34, CYAN, fade(t, s0 + 8.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'PCBs: industrial chemicals, banned in many countries since the 1970s', TX, 300, 34, GOLD, fade(t, s0 + 14.0, T1[sid], 0.5), center=False, box=True)
        src(c, 'Jamieson et al., Nature Ecology & Evolution (2017)', A)
    if sid == 's17':
        a = A; Yb = 820; X0 = 600
        text(c, 'highest PCB levels, compared', W / 2 + 60, 200, 44, WHITE, a)
        b1 = a * ss(s0 + 1.0, s0 + 2.0, t); b2 = a * ss(s0 + 2.5, s0 + 5.0, t)
        c.set_source_rgba(*CYAN, 0.85 * b1); c.rectangle(X0, Yb - 10, 260, 10); c.fill()
        text(c, '1x', X0 + 130, Yb - 30, 40, CYAN, b1); text(c, 'paddy-field crabs,', X0 + 130, Yb + 45, 28, DIM, a, bold=False); text(c, 'Liao River, China', X0 + 130, Yb + 80, 28, DIM, a, bold=False)
        hgt = 520 * b2; c.set_source_rgba(*RED, 0.85 * a); c.rectangle(X0 + 520, Yb - hgt, 260, hgt); c.fill()
        text(c, f'{max(1, int(round(50 * b2)))}x', X0 + 650, Yb - hgt - 25, 56, RED, a); text(c, 'trench amphipods,', X0 + 650, Yb + 45, 28, DIM, a, bold=False); text(c, 'Mariana Trench', X0 + 650, Yb + 80, 28, DIM, a, bold=False)
        src(c, 'Jamieson et al. (2017), as quoted by UNEP and Newcastle University', a)
    if sid == 's18':
        text(c, 'PLASTIC FIBRES INSIDE AMPHIPODS', TX, 170, 52, WHITE, fade(t, s0 + 2.0, T1[sid], 0.5), center=False, box=True)
        text(c, '6 trenches · 7,000-10,890 m · 72% had eaten particles', TX, 235, 34, CYAN, fade(t, s0 + 4.5, T1[sid], 0.5), center=False, box=True)
        text(c, 'Mariana Trench: 100%', TX, 320, 70, GOLD, fade(t, s0 + 8.5, T1[sid], 0.5), center=False, box=True)
        src(c, 'Jamieson et al., Royal Society Open Science (2019)', A)
    if sid == 's19':
        a = ss(s0, s0 + 0.8, t) * (1 - ss(T1['s19'] - 0.4, T1['s19'] + 0.2, t))
        ladder(c, a, 11000, hi='plastic')
        text(c, '+ PCBs and plastic fibres inside trench animals', 830, 1030, 28, GREEN, a, center=False)
    if t > T1['s19'] - 0.3:
        e = ss(T1['s19'] - 0.3, T1['s19'] + 1.2, t)
        c.set_source_rgba(0, 0.005, 0.012, 0.85 * e); c.paint()
        text(c, 'Something of ours got there first.', W / 2, 400, 64, WHITE, e)
        text(c, '3D scenes are simplified reconstructions and illustrations, not footage.', W / 2, 520, 30, DIM, e, bold=False)
        text(c, 'Sources in the description', W / 2, 575, 30, DIM, e, bold=False)
        text(c, 'Watch next: The Deepest Shipwreck on Earth', W / 2, 700, 38, CYAN, ss(T1['s19'] + 1.5, T1['s19'] + 2.5, t))
    depth_bar(c, t, sid)
    if sid in RECON and bg is not None and t < T1['s19'] - 0.3: tag(c, RECON[sid], 1.0)
    if t < T1['s19'] - 0.3: captions(c, t)
    surf.flush(); out = buf[..., :3].copy()
    k = min(1.0, t / 0.3, max(0.0, (END - t) / 1.2)); out = (out * k).astype(np.uint8) if k < 1 else out
    return out

if __name__ == '__main__':
    if sys.argv[1:2] == ['still']:
        cv2.imwrite(sys.argv[3], render(float(sys.argv[2]))); sys.exit()
    json.dump({'T0': T0, 'T1': T1, 'END': END}, open(f'{B}/timeline.json', 'w'))
    def ts(x): return '%02d:%02d:%02d,%03d' % (x // 3600, x % 3600 // 60, x % 60, (x % 1) * 1000)
    open(f'{B}/captions.srt', 'w').write('\n'.join(f"{i+1}\n{ts(a_)} --> {ts(b_)}\n{s}\n" for i, (a_, b_, s) in enumerate(CAPS)))
    if sys.argv[1:2] == ['timeline']: print('END', round(END, 1)); sys.exit()
    a, b = (float(sys.argv[2]), float(sys.argv[3])) if sys.argv[1:2] == ['part'] else (0.0, END)
    out = sys.argv[4] if len(sys.argv) > 4 else f'{B}/film_video.mp4'
    enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    n0, n1 = int(a * FPS), int(b * FPS)
    for i in range(n0, n1):
        enc.stdin.write(render(i / FPS).tobytes())
        if i % 300 == 0: print('frame', i, n1, flush=True)
    enc.stdin.close(); enc.wait(); print('VIDEO OK', out, round((n1 - n0) / FPS, 2))
