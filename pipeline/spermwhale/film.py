# Ep7 compositor: 3D clips (interpolated) + 2D sound-pulse arcs + motion graphics -> film_video.mp4 (+ click events for the sound mix)
import os, sys, math, json, subprocess, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude/sw')
from script import SCENES
B = '/home/claude/sw'
W, H, FPS = 1920, 1080, 30
GAP = 0.6
dur = {sid: sf.info(f'{B}/vo/{sid}.wav').duration for sid, _ in SCENES}
T0 = {}; t = 0.6
for sid, _ in SCENES:
    T0[sid] = t; t += dur[sid] + GAP
    if sid == 's01': t += 3.4          # title card after the hook
    if sid == 's15': t += 0.8
    if sid == 's16': t += 1.2
END = t + 6.0
T1 = {sid: T0[sid] + dur[sid] + GAP for sid, _ in SCENES}
T1['s01'] += 3.4
def ss(a, b, x):
    if b == a: return float(x >= b)
    x = min(max((x - a) / (b - a), 0), 1); return x * x * (3 - 2 * x)
def fade(x, a, b, d=0.5): return ss(a, a + d, x) * (1 - ss(b - d, b, x))
WHITE = (0.95, 0.96, 0.98); GOLD = (1.0, 0.78, 0.3); CYAN = (0.45, 0.88, 1.0); RED = (1.0, 0.42, 0.35); DIM = (0.6, 0.66, 0.74)
def text(c, s, x, y, size, col=WHITE, a=1.0, bold=True, center=True, box=False, spacing=0):
    if a <= 0: return
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    wdt = sum(c.text_extents(ch)[4] + spacing for ch in s) - spacing if spacing else c.text_extents(s)[4]
    xx = x - wdt / 2 if center else x
    if box:
        c.set_source_rgba(0.01, 0.03, 0.06, 0.66 * a); c.rectangle(xx - 18, y - size * 0.98, wdt + 36, size * 1.38); c.fill()
    c.set_source_rgba(*col, a)
    if spacing:
        for ch in s: c.move_to(xx, y); c.show_text(ch); xx += c.text_extents(ch)[4] + spacing
    else: c.move_to(xx, y); c.show_text(s)

# ---------- 3D clips: interpolated mp4 (2x stretched, 30 fps) + per-frame pulse metadata ----------
STRETCH = 2.0
class Clip:
    def __init__(self, name):
        self.name = name; self.path = f'{B}/anim/{name}.mp4'; self.cap = None; self.idx = -1; self.cur = None
        self.n = int(cv2.VideoCapture(self.path).get(cv2.CAP_PROP_FRAME_COUNT))
        fr = sorted(f for f in os.listdir(f'{B}/anim/{name}') if f.endswith('.json'))
        self.meta = [json.load(open(f'{B}/anim/{name}/{f}')) for f in fr]
    def frame(self, i):
        i = max(0, min(self.n - 1, i))
        if self.cap is None or i < self.idx:
            self.cap = cv2.VideoCapture(self.path); self.idx = -1
        while self.idx < i:
            ok, im = self.cap.read()
            if not ok: break
            self.cur = im; self.idx += 1
        return self.cur
CL = {}
def clip(name, u):
    """u: seconds into the (stretched, 30 fps) clip. returns (BGR float image, pulses list in sim time)"""
    if name not in CL: CL[name] = Clip(name)
    C = CL[name]; i = int(u * FPS)
    im = cv2.resize(C.frame(i), (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
    simt = min(u / STRETCH, (len(C.meta) - 1) / 8); f = simt * 8; f0 = int(f); fr = f - f0; f1 = min(f0 + 1, len(C.meta) - 1)
    m0, m1 = C.meta[f0], C.meta[f1]
    P = []
    for k, p in enumerate(m0['pulses']):
        q = m1['pulses'][k] if k < len(m1['pulses']) else p
        lerp = lambda a, b: a + (b - a) * fr
        P.append(dict(te=round(simt - (p[0] + fr / 8), 2), age=p[0] + fr / 8, x=lerp(p[1], q[1]), y=lerp(p[2], q[2]), z=lerp(p[3], q[3]), dx=lerp(p[4], q[4]), dy=lerp(p[5], q[5])))
    return im, P, m0
CLICKS = []   # (film time, kind)
SEEN = set()
def draw_pulses(c, P, m, tt, name, gain=1.0):
    focal = m['lens'] / 36.0 * W
    for p in P:
        if p['z'] <= 0.5: continue
        key = (name, round(p['x'], 3), round(tt - p['age'] * STRETCH, 1)) if False else None
        age = p['age']; life = m['life']; r_m = 0.3 + m['speed'] * age; r = r_m * focal / p['z']
        a = max(0.0, 1 - age / life) ** 1.6 * gain
        if a <= 0.01 or r < 4: continue
        cx, cy = p['x'] * W, p['y'] * H; vx, vy = p['dx'] * W, p['dy'] * H
        L = math.hypot(vx, vy); exp_ = 3.0 * focal / p['z']; ratio = min(1.0, L / max(exp_, 1e-6))
        ang = math.atan2(vy, vx); half = math.radians(28 + (1 - ratio) * 150)
        if age < 0.12:
            g = cairo.RadialGradient(cx, cy, 0, cx, cy, 60); g.add_color_stop_rgba(0, 0.7, 0.95, 1, 0.6 * (1 - age / 0.12) * gain); g.add_color_stop_rgba(1, 0.7, 0.95, 1, 0)
            c.set_source(g); c.arc(cx, cy, 60, 0, 6.283); c.fill()
        for wdt, al in ((24, 0.09), (11, 0.24), (4, 0.95)):
            c.set_source_rgba(0.55, 0.92, 1.0, al * a); c.set_line_width(wdt)
            c.new_path(); c.arc(cx, cy, r, ang - half, ang + half); c.stroke()

# ---------- shot plan ----------
# (scene, clip, clip start (s, stretched), speed factor)
PLAN = {'s01': ('hook', 0.0, 1.05), 's02': ('descend', 0.0, 1.0), 's04': ('dark', 0.0, 1.0), 's05': ('dark', 7.4, 0.8),
        's08': ('hook', 0.0, 0.95), 's10': ('pod', 0.0, 0.0), 's11': ('hunt', 3.4, 0.93), 's12': ('hunt', 14.6, 0.08),
        's13': ('pod', 0.0, 1.0), 's16': ('pod', 9.0, 0.6), 's17': ('away', 0.0, 0.75)}
PLAN['s10'] = ('hunt', 0.0, 0.0)
MGS = {'s03', 's06', 's07', 's09', 's14', 's15'}
def scene_at(tt):
    cur = SCENES[0][0]
    for sid, _ in SCENES:
        if tt >= T0[sid] - 0.3: cur = sid
    return cur
def base(tt):
    sid = scene_at(tt)
    if sid in MGS: return None, [], None, 'MG', sid
    if sid == 's10':   # hunt clip held near its start, slowly
        im, P, m = clip('hunt', (tt - T0['s10']) * 0.3); return im, P, m, '3D', sid
    name, st, sp = PLAN[sid]
    u = st + (tt - T0[sid] + 0.3) * sp
    if sid == 's01': u = (tt - T0[sid] + 0.3) * 1.05
    im, P, m = clip(name, u)
    return im, P, m, '3D', sid

def mg_bg(c):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.02, 0.05, 0.09); g.add_color_stop_rgb(1, 0.004, 0.01, 0.016); c.set_source(g); c.paint()

def dive_chart(c, tt):
    mg_bg(c); s0 = T0['s03']; a = fade(tt, s0 - 0.3, T1['s03'], 0.5)
    text(c, 'ONE HUNTING DIVE', W / 2, 120, 54, WHITE, a, spacing=4)
    x0, x1, y0, y1 = 260, 1660, 220, 880          # time 0..55 min, depth 0..1200 m
    X = lambda m: x0 + (x1 - x0) * m / 55; Y = lambda d: y0 + (y1 - y0) * d / 1200
    c.set_source_rgba(*DIM, 0.8 * a); c.set_line_width(2); c.move_to(x0, y0); c.line_to(x1, y0); c.stroke(); c.move_to(x0, y0); c.line_to(x0, y1); c.stroke()
    for d in (0, 300, 600, 900, 1200): text(c, f'{d:,} m', x0 - 20, Y(d) + 10, 24, DIM, a, bold=False, center=False) if False else text(c, f'{d:,} m', x0 - 70, Y(d) + 9, 24, DIM, a, bold=False)
    for mm in (0, 15, 30, 45): text(c, f'{mm} min', X(mm), y1 + 48, 24, DIM, a, bold=False)
    # band: average max depths 644-985 m
    b = ss(s0 + 7.5, s0 + 9.0, tt) * a
    c.set_source_rgba(0.45, 0.88, 1.0, 0.13 * b); c.rectangle(x0, Y(644), x1 - x0, Y(985) - Y(644)); c.fill()
    text(c, 'Average maximum depth by region: 644 m to 985 m', X(27.5), Y(644) - 22, 30, CYAN, b)
    # profile (schematic): descent 0-10, bottom wiggle 10-38, ascent 38-45, surface 45-54
    def prof(mn):
        if mn < 10: return 840 * ss(0, 10, mn) ** 0.9
        if mn < 38: return 840 + 55 * math.sin(mn * 1.7) - 45 * math.sin(mn * 0.6)
        if mn < 45: return (840 + 55 * math.sin(38 * 1.7) - 45 * math.sin(38 * 0.6)) * (1 - ss(38, 45, mn))
        return 0
    p = ss(s0 + 0.5, s0 + 7.0, tt) * 55
    c.set_source_rgba(*WHITE, a); c.set_line_width(5); c.move_to(X(0), Y(0))
    for k in range(1, 300):
        mn = k / 299 * p; c.line_to(X(mn), Y(prof(mn)))
    c.stroke()
    if p > 0.2:
        c.set_source_rgba(*GOLD, a); c.arc(X(p), Y(prof(p)), 10, 0, 6.283); c.fill()
    text(c, 'UNDERWATER ~45 MIN', X(22), Y(120), 34, WHITE, ss(s0 + 4.0, s0 + 5.0, tt) * a)
    text(c, '~9 MIN', X(50), Y(120), 30, DIM, ss(s0 + 6.0, s0 + 7.0, tt) * a)
    text(c, 'AT SURFACE', X(50), Y(120) + 38, 22, DIM, ss(s0 + 6.0, s0 + 7.0, tt) * a)
    text(c, 'RECORDS: OVER AN HOUR, AND FAR DEEPER', W / 2, H - 110, 30, GOLD, ss(s0 + 14.0, s0 + 15.0, tt) * a, box=True)
    text(c, 'Schematic profile \u00b7 Watwood et al., J. Anim. Ecol. (2006); NOAA Fisheries', W / 2, H - 38, 24, DIM, a, bold=False)

def head_diagram(c, tt):
    mg_bg(c); s6, s7 = T0['s06'], T0['s07']; a = fade(tt, s6 - 0.3, T1['s07'], 0.6)
    # head outline (snout to the right)
    def rr(x0, y0, x1, y1, r):
        c.new_path(); c.arc(x1 - r, y0 + r, r, -math.pi / 2, 0); c.arc(x1 - r, y1 - r, r, 0, math.pi / 2); c.line_to(x0, y1); c.line_to(x0, y0); c.close_path()
    rr(160, 240, 1640, 820, 150)
    c.set_source_rgba(0.16, 0.2, 0.26, 0.9 * a); c.fill_preserve(); c.set_source_rgba(*DIM, a); c.set_line_width(3); c.stroke()
    # skull
    c.set_source_rgba(0.55, 0.55, 0.52, 0.75 * a); c.new_path(); c.move_to(160, 380); c.curve_to(330, 360, 420, 520, 430, 700); c.line_to(420, 820); c.line_to(160, 820); c.close_path(); c.fill()
    text(c, 'SKULL', 270, 760, 28, (0.1, 0.1, 0.1), a)
    # spermaceti organ (upper), junk (lower)
    la = ss(s6 + 9.5, s6 + 10.5, tt) * a
    c.save(); c.translate(980, 400); c.scale(560, 115); c.arc(0, 0, 1, 0, 6.283); c.restore()
    c.set_source_rgba(0.95, 0.78, 0.35, 0.22 + 0.25 * la); c.fill()
    text(c, 'SPERMACETI ORGAN (OIL)', 980, 412, 34, GOLD, la)
    jb = ss(s7 + 4.5, s7 + 5.5, tt) * a
    for k in range(6):
        x = 560 + k * 165
        c.save(); c.translate(x + 80, 660); c.scale(78, 85); c.arc(0, 0, 1, 0, 6.283); c.restore()
        c.set_source_rgba(0.95, 0.85, 0.55, 0.12 + 0.22 * jb); c.fill()
    text(c, 'THE JUNK', 1050, 672, 34, (1.0, 0.9, 0.6), jb)
    # air sac against skull
    sb = ss(s7 + 0.3, s7 + 1.3, tt) * a
    c.set_source_rgba(0.6, 0.85, 1.0, 0.35 + 0.5 * sb); c.set_line_width(14); c.new_path(); c.move_to(430, 300); c.curve_to(470, 420, 470, 560, 440, 640); c.stroke()
    text(c, 'AIR SAC', 455, 285, 30, CYAN, sb)
    # phonic lips
    lb = ss(s6 + 4.0, s6 + 5.0, tt) * a; flash = math.exp(-max(0, tt - (s6 + 7.6)) * 3) if tt > s6 + 7.6 else 0
    c.set_source_rgba(1.0, 0.45, 0.35, lb); c.arc(1560, 360, 18 + 30 * flash, 0, 6.283); c.fill()
    text(c, 'PHONIC LIPS', 1560, 300, 32, RED, lb)
    # pulse path: lips -> back through spermaceti -> air sac -> forward through junk -> out
    path = [(1560, 360), (1000, 380), (470, 420), (470, 520), (900, 650), (1500, 650), (1660, 640)]
    seg_t = [s6 + 8.2, s6 + 12.5, s7 + 0.4, s7 + 1.0, s7 + 4.5, s7 + 8.0, s7 + 9.0]
    def pos(T):
        if T < seg_t[0]: return None
        for k in range(len(path) - 1):
            if T < seg_t[k + 1]:
                f = (T - seg_t[k]) / (seg_t[k + 1] - seg_t[k]); return (path[k][0] + (path[k + 1][0] - path[k][0]) * f, path[k][1] + (path[k + 1][1] - path[k][1]) * f), k
        return None
    pp = pos(tt)
    if pp:
        (px, py), k = pp
        c.set_source_rgba(1, 1, 1, 0.25 * a); c.set_line_width(4); c.new_path(); c.move_to(*path[0])
        for q in range(1, k + 1): c.line_to(*path[q])
        c.line_to(px, py); c.stroke()
        for rad, al in ((26, 0.15), (14, 0.4), (7, 1.0)): c.set_source_rgba(1, 1, 1, al * a); c.arc(px, py, rad, 0, 6.283); c.fill()
    # beam out of the head
    ob = ss(s7 + 8.8, s7 + 9.5, tt) * a
    if ob > 0:
        for k in range(7):
            age = ((tt - (s7 + 8.8)) * 0.9 + k * 0.33) % 2.3; r = 40 + age * 120
            c.set_source_rgba(0.55, 0.92, 1.0, ob * (1 - age / 2.3)); c.set_line_width(5); c.new_path(); c.arc(1640, 640, r, -0.35, 0.35); c.stroke()
        text(c, 'NARROW FORWARD BEAM', 1600, 900, 34, CYAN, ob)
    text(c, 'A GIANT, FOLDED HORN', W / 2, 160, 54, WHITE, ss(s7 + 11.5, s7 + 12.5, tt) * a, spacing=4)
    text(c, 'Simplified diagram \u00b7 "bent-horn" model: M\u00f8hl et al. (2003); Zimmer et al., JASA (2005)', W / 2, H - 38, 24, DIM, a, bold=False)
    text(c, 'INSIDE THE HEAD', W / 2, 160, 54, WHITE, a * (1 - ss(s7 + 11.0, s7 + 11.5, tt)), spacing=4)

def db_card(c, tt):
    mg_bg(c); s0 = T0['s09']; a = fade(tt, s0 - 0.3, T1['s09'], 0.5)
    b1 = ss(s0 + 2.5, s0 + 3.5, tt) * a; b2 = ss(s0 + 5.0, s0 + 6.0, tt) * a; b3 = ss(s0 + 8.0, s0 + 9.0, tt) * a
    c.set_source_rgba(0.08, 0.3, 0.45, 0.5 * b1); c.rectangle(200, 200, 700, 330); c.fill()
    text(c, 'IN WATER', 550, 290, 48, CYAN, b1); text(c, 'decibels re 1 \u00b5Pa', 550, 360, 34, WHITE, b1, bold=False)
    text(c, 'different reference, different medium', 550, 440, 26, DIM, b1, bold=False)
    c.set_source_rgba(0.3, 0.3, 0.3, 0.5 * b1); c.rectangle(1020, 200, 700, 330); c.fill()
    text(c, 'IN AIR', 1370, 290, 48, WHITE, b1); text(c, 'decibels re 20 \u00b5Pa', 1370, 360, 34, WHITE, b1, bold=False)
    text(c, '\u2260', W / 2, 400, 110, GOLD, b2)
    text(c, 'NOT DIRECTLY COMPARABLE', W / 2, 610, 46, GOLD, b2, spacing=3)
    # range rings
    if b3 > 0:
        cx, cy = W / 2, 860
        for k, (r, lab) in enumerate(((90, '10 km'), (180, '20 km'))):
            c.set_source_rgba(0.55, 0.92, 1.0, b3 * 0.8); c.set_line_width(3); c.new_path(); c.arc(cx, cy, r, math.pi, 2 * math.pi); c.stroke()
            text(c, lab, cx, cy - r - 14, 26, CYAN, b3)
        c.set_source_rgba(*GOLD, b3); c.arc(cx, cy, 8, 0, 6.283); c.fill()
        text(c, 'CLICKS DETECTABLE ~10\u201320 km AWAY', W / 2, 960, 40, WHITE, b3)
    text(c, 'NOAA Institutional Repository (noaa:59240); Guinness World Records', W / 2, H - 38, 24, DIM, a, bold=False)

CLAN_COL = [(0.95, 0.45, 0.35), (1.0, 0.78, 0.3), (0.45, 0.88, 1.0), (0.6, 0.95, 0.55), (0.85, 0.6, 1.0), (1.0, 0.6, 0.8), (0.95, 0.95, 0.95)]
RNG = np.random.default_rng(4); DOTS = RNG.normal(size=(7, 40, 2))
def clans(c, tt):
    mg_bg(c); s0 = T0['s14']; a = fade(tt, s0 - 0.3, T1['s14'], 0.5)
    n = int(23429 * ss(s0 + 0.5, s0 + 4.0, tt))
    text(c, f'{n:,} CODAS', W / 2, 200, 84, WHITE, a)
    text(c, 'recorded at 23 locations across the Pacific', W / 2, 260, 32, DIM, a, bold=False)
    b = ss(s0 + 5.0, s0 + 6.5, tt) * a
    for k in range(7):
        cx = 260 + k * 233; cy = 560
        for d in DOTS[k]:
            c.set_source_rgba(*CLAN_COL[k], 0.85 * b); c.arc(cx + d[0] * 38 * b, cy + d[1] * 38 * b, 6, 0, 6.283); c.fill()
    text(c, '7 VOCAL CLANS', W / 2, 760, 64, WHITE, b, spacing=4)
    text(c, '"IDENTITY CODAS" MARK WHICH CLAN A WHALE BELONGS TO', W / 2, 860, 36, GOLD, ss(s0 + 8.5, s0 + 9.5, tt) * a)
    text(c, 'Hersh et al., PNAS (2022)', W / 2, H - 38, 24, DIM, a, bold=False)

CODA = [[0, .2, .4, .6, .8], [0, .15, .3, .7, .85], [0, .35, .45, .55, .65], [0, .1, .2, .3, .4, .5], [0, .3, .6], [0, .2, .4, .6, .8, .88]]
def alphabet(c, tt):
    mg_bg(c); s0 = T0['s15']; a = fade(tt, s0 - 0.3, T1['s15'], 0.5)
    text(c, 'OFF DOMINICA, CARIBBEAN', W / 2, 140, 48, WHITE, a, spacing=3)
    text(c, '8,719 codas \u00b7 recorded 2005\u20132018', W / 2, 200, 32, DIM, a, bold=False)
    labels = [('RHYTHM', s0 + 7.0), ('TEMPO', s0 + 6.2), ('RUBATO', s0 + 7.8), ('ORNAMENTATION', s0 + 8.6)]
    for k, cd in enumerate(CODA):
        y = 300 + k * 70; b = ss(s0 + 1.0 + 0.4 * k, s0 + 1.6 + 0.4 * k, tt) * a
        sc = 1.0 + 0.25 * (k % 3) - 0.2 * (k == 4)
        for q, x in enumerate(cd):
            orn = (k == 5 and q == len(cd) - 1)
            c.set_source_rgba(*(GOLD if orn else CYAN), b); c.arc(620 + x * 560 * sc, y, 13 if not orn else 9, 0, 6.283); c.fill()
    for k, (lab, st) in enumerate(labels):
        text(c, lab, [450, 800, 1120, 1480][k], 790, 36, GOLD if lab == 'ORNAMENTATION' else WHITE, ss(st, st + 0.8, tt) * a)
    text(c, '"SPERM WHALE PHONETIC ALPHABET"', W / 2, 880, 50, GOLD, ss(s0 + 11.0, s0 + 12.0, tt) * a, spacing=2)
    text(c, 'at least 143 rhythm\u2013tempo combinations in frequent use', W / 2, 945, 30, WHITE, ss(s0 + 12.0, s0 + 13.0, tt) * a, bold=False)
    text(c, 'Sharma et al., Nature Communications (2024) \u00b7 Project CETI', W / 2, H - 38, 24, DIM, a, bold=False)

NOTES = [
 ('s02', 1.0, 6.0, [('SPERM WHALE', 52, WHITE), ('Physeter macrocephalus \u00b7 largest toothed whale', 30, DIM)]),
 ('s02', 6.3, None, [('ADULT MALE: ~16 m \u00b7 40+ TONNES', 46, GOLD), ('head \u2248 one third of body length \u00b7 NOAA Fisheries', 28, WHITE)]),
 ('s04', 0.5, None, [('NO SUNLIGHT AT THESE DEPTHS', 44, WHITE)]),
 ('s05', 0.3, None, [('CLICKING FOR ~80% OF EACH DIVE', 44, GOLD), ('about two clicks a second \u00b7 Watwood et al. (2006)', 28, WHITE)]),
 ('s08', 0.5, None, [('230+ dB', 140, CYAN)]),
 ('s08', 3.5, None, [('re 1 \u00b5Pa, underwater \u00b7 M\u00f8hl et al., JASA (2003)', 30, WHITE)]),
 ('s08', 6.0, None, [('THE LOUDEST KNOWN ANIMAL SOUND', 46, GOLD)]),
 ('s10', 0.5, 5.2, [('~18 CATCH ATTEMPTS PER DIVE', 44, GOLD), ('Watwood et al. (2006)', 28, WHITE)]),
 ('s10', 5.5, None, [('MOSTLY SQUID: ~0.5 m, 1\u20133 kg', 44, WHITE), ('Fais et al., Scientific Reports (2016)', 28, DIM)]),
 ('s11', 0.5, None, [('BUZZ STARTS ~9 m FROM PREY', 44, GOLD), ('about one body length', 28, WHITE)]),
 ('s13', 2.5, None, [('CODAS', 64, WHITE), ('patterned bursts of clicks', 30, DIM)]),
 ('s16', 0.3, None, [('WHAT DO THEY MEAN?', 56, WHITE), ('UNKNOWN', 64, GOLD)]),
]
NOTE_Y = {'s08': 330, 's16': 470}
PR = np.random.default_rng(11); PX = PR.uniform(0, W, 220); PY = PR.uniform(0, H, 220); PZ = PR.uniform(0.2, 1, 220)
def particles(c, tt):
    for k in range(220):
        z = PZ[k]; x = (PX[k] + tt * 5 * z) % W; y = (PY[k] + tt * 9 * z) % H
        c.set_source_rgba(0.8, 0.85, 0.85, 0.04 + 0.12 * z); c.arc(x, y, 0.8 + 1.8 * z, 0, 6.283); c.fill()
def click_strip(c, tt):
    """bottom strip: click train; s05 regular, s11 regular->buzz"""
    if T0['s05'] + 3 <= tt < T1['s05']: sid, a = 's05', fade(tt, T0['s05'] + 3, T1['s05'], 0.5)
    elif T0['s11'] + 3.5 <= tt < T1['s11']: sid, a = 's11', fade(tt, T0['s11'] + 3.5, T1['s11'], 0.5)
    else: return
    x0, x1, y = 360, 1560, 900
    c.set_source_rgba(0.01, 0.03, 0.06, 0.6 * a); c.rectangle(x0 - 30, y - 70, x1 - x0 + 60, 130); c.fill()
    # timeline of last 3 s of "click time" (schematic)
    win = 3.0; now = tt
    def interval(T):
        if sid == 's05': return 0.5
        return 0.5 if T < T0['s11'] + 7.0 else 0.03
    T = now - win; ticks = []
    k = math.floor(T / 0.5) * 0.5
    while k < now:
        ticks.append(k); k += interval(k)
    for tk in ticks:
        x = x0 + (tk - (now - win)) / win * (x1 - x0)
        c.set_source_rgba(*CYAN, a); c.set_line_width(3); c.move_to(x, y - 40); c.line_to(x, y + 30); c.stroke()
    lab = 'CLICK INTERVAL ~0.5 s' if (sid == 's05' or tt < T0['s11'] + 7.0) else 'BUZZ: ~10\u201320 ms BETWEEN CLICKS'
    text(c, lab, W / 2, y - 85, 30, GOLD if 'BUZZ' in lab else WHITE, a, box=True)
    text(c, 'schematic, slowed', x1, y + 58, 20, DIM, a, bold=False, center=False)
def myth(c, tt):
    s0 = T0['s12']; a = fade(tt, s0 + 0.3, T1['s12'], 0.5)
    if a <= 0: return
    b = ss(s0 + 8.0, s0 + 9.0, tt)
    c.set_source_rgba(0, 0, 0, 0.45 * a); c.paint()
    text(c, 'OLD IDEA: STUN PREY WITH SOUND', W / 2, 300, 52, WHITE, a * (1 - 0.5 * b))
    if b > 0:
        c.set_source_rgba(*RED, a * b); c.set_line_width(8); c.move_to(W / 2 - 460, 285); c.line_to(W / 2 - 460 + 920 * b, 285); c.stroke()
    text(c, 'TAGGED WHALES: BUZZ CLICKS 20\u201340 dB QUIETER', W / 2, 470, 46, GOLD, a * ss(s0 + 9.5, s0 + 10.5, tt))
    text(c, 'FAR TOO QUIET TO STUN \u00b7 THEY CHASE', W / 2, 560, 46, WHITE, a * ss(s0 + 12.5, s0 + 13.5, tt))
    text(c, 'Fais et al., Scientific Reports (2016)', W / 2, 640, 28, DIM, a * ss(s0 + 9.5, s0 + 10.5, tt), bold=False)

def overlay(c, tt, P, m, kind, sid, clipname):
    if kind == '3D':
        particles(c, tt)
        if P: draw_pulses(c, P, m, tt, clipname, gain=1.0 if sid != 's12' else 0.5)
    if kind == 'MG':
        {'s03': dive_chart, 's06': head_diagram, 's07': head_diagram, 's09': db_card, 's14': clans, 's15': alphabet}[sid](c, tt)
    click_strip(c, tt); myth(c, tt)
    ta = fade(tt, T0['s01'] + dur['s01'] + 0.3, T1['s01'], 0.5)
    if ta > 0:
        c.set_source_rgba(0, 0, 0, 0.45 * ta); c.paint()
        text(c, 'THE LOUDEST ANIMAL', W / 2, 480, 100, WHITE, ta, spacing=8); text(c, 'ON EARTH', W / 2, 600, 100, WHITE, ta, spacing=8)
        text(c, 'HADAL STORIES', W / 2, 690, 30, DIM, ta, spacing=8)
    for nsid, a0, a1, lines in NOTES:
        st = T0[nsid] + a0; en = (T0[nsid] + a1) if a1 else T1[nsid] - 0.2
        a = fade(tt, st, en, 0.45)
        if a > 0:
            y = NOTE_Y.get(nsid, 150)
            if nsid == 's08': y = {3.5: 420, 6.0: 520}.get(a0, y)
            for s_, sz, col in lines: text(c, s_, W / 2, y, sz, col, a, box=True); y += sz + 30
    tag = {'3D': '3D RECONSTRUCTION \u00b7 NOT FOOTAGE \u00b7 SOUND PULSES VISUALISED AND SLOWED'}.get(kind)
    if tag: text(c, tag, 40, H - 30, 22, (0.85, 0.88, 0.92), 0.85, bold=False, center=False)
    ea = ss(END - 5.5, END - 4.8, tt)
    if ea > 0:
        c.set_source_rgba(0, 0, 0, 0.7 * ea); c.paint()
        text(c, 'HADAL STORIES', W / 2, 500, 80, WHITE, ea, spacing=10)
        text(c, 'Sources in the description', W / 2, 580, 34, DIM, ea, bold=False)
    fa = 1 - ss(0, 0.5, tt) + ss(END - 0.8, END, tt)
    for sid_ in ('s03', 's06', 's09', 's14', 's16', 's17'):   # dip transitions
        fa = max(fa, 1 - ss(0, 0.35, abs(tt - (T0[sid_] - 0.3))))
    if fa > 0: c.set_source_rgba(0, 0, 0, min(fa, 1)); c.paint()

def grade(im, kind, sid):
    if sid == 's16': im = im * 0.55
    if sid == 's12' and False: pass
    return im
def render(t_from=0.0, t_to=None, out=f'{B}/film_video.mp4', step=1):
    t_to = t_to or END
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS // step), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    lastP = {}
    for n in range(int(t_from * FPS), int(t_to * FPS), step):
        tt = n / FPS
        im, P, m, kind, sid = base(tt)
        clipname = PLAN.get(sid, ('',))[0] if sid != 's10' else 'hunt'
        buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
        if im is None: buf[:] = 0; buf[..., 3] = 255
        else:
            im = grade(im, kind, sid); buf[..., :3] = (np.clip(im, 0, 1) * 255).astype(np.uint8); buf[..., 3] = 255
        surf.mark_dirty(); c = cairo.Context(surf); overlay(c, tt, P, m, kind, sid, clipname); surf.flush()
        # click events for the sound mix: a pulse whose age is newly small
        for q in P:
            key = (sid, clipname, q['te'])
            if q['age'] < 0.25 and key not in SEEN and kind == '3D' and sid not in ('s12',):
                SEEN.add(key); CLICKS.append((round(tt, 3), 'coda' if sid in ('s13', 's16') else ('buzz' if sid == 's11' else 'click')))
        p.stdin.write(buf.tobytes())
        if n % 300 == 0: print('t', round(tt, 1), flush=True)
    p.stdin.close(); p.wait()
    json.dump(sorted(CLICKS), open(out + '.clicks.json', 'w'))
if __name__ == '__main__':
    print('END', round(END, 1), {k: round(v, 1) for k, v in T0.items()})
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        render(float(sys.argv[2]), float(sys.argv[3]), f'{B}/test.mp4', step=int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    elif len(sys.argv) > 1 and sys.argv[1] == 'still':
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        for tt in map(float, sys.argv[2:]):
            im, P, m, kind, sid = base(tt); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
            if im is None: buf[:] = 0; buf[..., 3] = 255
            else: buf[..., :3] = (np.clip(grade(im, kind, sid), 0, 1) * 255).astype(np.uint8); buf[..., 3] = 255
            surf.mark_dirty(); c = cairo.Context(surf); overlay(c, tt, P, m, kind, sid, ''); surf.flush()
            cv2.imwrite(f'{B}/still_{tt:.1f}.jpg', buf[..., :3])
    elif len(sys.argv) > 1 and sys.argv[1] == 'part':
        render(float(sys.argv[2]), float(sys.argv[3]) if sys.argv[3] != 'end' else None, f'{B}/{sys.argv[4]}.mp4')
    else:
        render()
