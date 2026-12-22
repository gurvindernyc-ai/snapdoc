import os, sys, math, subprocess, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/baikal'); import water as WT
from script import SCENES
BK = '/home/claude/bk'
W, H, FPS = 1920, 1080, 30
GAP = 0.55
dur = {sid: sf.info(f'{BK}/vo/{sid}.wav').duration for sid, _ in SCENES}
T0 = {}; t = 0.6
for sid, _ in SCENES:
    T0[sid] = t; t += dur[sid] + GAP
    if sid == 's01': t += 3.2          # title card after the hook
END = t + 6.0
T1 = {sid: T0[sid] + dur[sid] + GAP for sid, _ in SCENES}
def ss(a, b, x):
    if b == a: return float(x >= b)
    x = min(max((x - a) / (b - a), 0), 1); return x * x * (3 - 2 * x)
def fade(x, a, b, d=0.5): return ss(a, a + d, x) * (1 - ss(b - d, b, x))
WHITE = (0.95, 0.96, 0.98); GOLD = (1.0, 0.78, 0.3); CYAN = (0.45, 0.88, 1.0); RED = (1.0, 0.42, 0.35); DIM = (0.6, 0.66, 0.74); GREEN = (0.45, 0.95, 0.6)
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
CL = {}
def clip_frame(name, u, slow=1.0):
    """u: seconds since clip start; clip rendered at 8 fps; linear crossfade between frames; ping-pong past the end"""
    if name not in CL: CL[name] = [f'{BK}/anim/{name}/{f}' for f in sorted(os.listdir(f'{BK}/anim/{name}'))]
    fr = CL[name]; n = len(fr) - 1
    p = u * 8 * slow; p = p % (2 * n); p = p if p <= n else 2 * n - p; p = min(p, n - 0.001)
    i = int(p); a = p - i
    A = cv2.imread(fr[i]).astype(np.float32) / 255; B = cv2.imread(fr[min(i + 1, n)]).astype(np.float32) / 255
    return cv2.resize(A * (1 - a) + B * a, (W, H), interpolation=cv2.INTER_CUBIC)
def terrain(shot, level, zoom=1.0, pan=(0, 0)):
    im = WT.frame(shot, level)
    if im.shape[1] != W: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
    if zoom != 1.0 or pan != (0, 0):
        M = np.float32([[zoom, 0, (1 - zoom) * W / 2 + pan[0]], [0, zoom, (1 - zoom) * H / 2 + pan[1]]])
        im = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return im
def lvl(tt, segs):
    L = segs[0][2]
    for a, b, l0, l1 in segs:
        if tt >= a: L = l0 + (l1 - l0) * ss(a, b, tt)
    return L
def base(tt):
    """returns (image BGR float or None for motion graphics, water level or None, kind)"""
    s = lambda k: T0[k]
    if tt < T1['s01']:
        L = lvl(tt, [(0.8, T1['s01'] - 0.6, 0, -1642)]); return terrain('wide', L, 1.0 + 0.05 * tt / T1['s01']), L, 'SCHEMATIC'
    if tt < s('s02'): return terrain('wide', 0, 1.0), 0, 'SCHEMATIC'
    if tt < s('s03'): return terrain('top', 0, 1.0 + 0.06 * ss(s('s02'), s('s03'), tt)), 0, 'MAP'
    if tt < s('s04'): L = lvl(tt, [(s('s03') + 5.5, T1['s03'], 0, -2)]); return terrain('south', L, 1 + 0.03 * ss(s('s03'), T1['s03'], tt)), L, 'SCHEMATIC'
    if tt < s('s05'): L = lvl(tt, [(s('s04') + 0.3, s('s04') + 4.5, -2, -10)]); return terrain('proval', L, 1.0 + 0.06 * ss(s('s04'), T1['s04'], tt)), L, 'SCHEMATIC'
    if tt < s('s06'): L = lvl(tt, [(s('s05') + 0.3, s('s05') + 9.0, -10, -500)]); return terrain('wide', L, 1.0 + 0.03 * ss(s('s05'), T1['s05'], tt)), L, 'SCHEMATIC'
    if tt < s('s07'): return clip_frame('fish', tt - s('s06'), 0.42), -500, '3D'
    if tt < s('s08'): return clip_frame('seal', tt - s('s07'), 0.47), None, '3D'
    if tt < s('s09'): return clip_frame('hydrate', tt - s('s08'), 0.4), -500, '3D'
    if tt < s('s11'): return None, None, 'MG'
    if tt < s('s12'): return clip_frame('telescope', tt - s('s11'), 0.34), None, '3D'
    if tt < s('s13'): L = lvl(tt, [(s('s12') + 0.3, s('s12') + 7.5, -500, -1642)]); return terrain('central', L, 1 + 0.05 * ss(s('s12'), T1['s12'], tt)), L, 'SCHEMATIC'
    if tt < s('s14'): return None, None, 'MG'
    if tt < s('s15'):
        im = terrain('north', -1642, 1.0 + 0.04 * ss(s('s14'), T1['s14'], tt)); return im, -1642, 'SCHEMATIC'
    L = lvl(tt, [(s('s15') + 0.5, T1['s15'] - 0.5, -1642, 0)]); return terrain('wide', L, 1.03 - 0.03 * ss(s('s15'), END, tt)), L, 'SCHEMATIC'
def mg_bg(c):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.02, 0.05, 0.09); g.add_color_stop_rgb(1, 0.004, 0.01, 0.016); c.set_source(g); c.paint()
def oxygen_compare(c, tt):
    """s09: Black Sea vs Baikal oxygen columns, same vertical scale (metres)"""
    mg_bg(c); a = fade(tt, T0['s09'], T1['s09'], 0.4)
    top, pxm = 230, 760 / 2212.0
    def col(x, depth, oxy, name, colr, ab):
        if ab <= 0: return
        bot = top + depth * pxm; ox = top + oxy * pxm
        g = cairo.LinearGradient(0, top, 0, ox); g.add_color_stop_rgb(0, 0.12, 0.5, 0.7); g.add_color_stop_rgb(1, 0.07, 0.34, 0.5)
        c.set_source_rgba(0.12, 0.5, 0.7, ab); c.rectangle(x, top, 360, ox - top); c.fill()
        if bot > ox:
            c.set_source_rgba(0.12, 0.12, 0.06, ab); c.rectangle(x, ox, 360, bot - ox); c.fill()
        text(c, name, x + 180, top - 40, 46, colr, ab)
        text(c, f'{depth:,} m', x + 180, bot + 50, 34, DIM, ab)
    a1 = ss(T0['s09'] + 0.5, T0['s09'] + 1.5, tt) * a; a2 = ss(T0['s09'] + 7.5, T0['s09'] + 8.5, tt) * a
    col(330, 2212, 100, 'BLACK SEA', WHITE, a1)
    text(c, 'NO OXYGEN', 330 + 180, top + 900 * pxm, 52, RED, ss(T0['s09'] + 3.0, T0['s09'] + 4.0, tt) * a)
    text(c, 'below ~100 m', 330 + 180, top + 900 * pxm + 50, 32, RED, ss(T0['s09'] + 3.0, T0['s09'] + 4.0, tt) * a, bold=False)
    p = ss(T0['s09'] + 9.5, T0['s09'] + 12.5, tt)
    col(1230, 1642, 1642 * p, 'LAKE BAIKAL', WHITE, a2)
    text(c, 'OXYGEN ALL THE WAY DOWN', 1230 + 180, top + 1642 * pxm + 110, 40, GREEN, ss(T0['s09'] + 12.0, T0['s09'] + 13.0, tt) * a)
    text(c, 'Same vertical scale', W / 2, H - 22, 22, DIM, a * 0.8, bold=False)
def plunge(c, tt):
    """s10: cold surface water plunging to the bottom of Baikal"""
    mg_bg(c); a = fade(tt, T0['s10'], T1['s10'], 0.4)
    x0, x1, top, bot = 260, 1660, 190, 900
    g = cairo.LinearGradient(0, top, 0, bot); g.add_color_stop_rgb(0, 0.10, 0.42, 0.62); g.add_color_stop_rgb(1, 0.04, 0.18, 0.30)
    c.set_source(g); c.rectangle(x0, top, x1 - x0, bot - top); c.fill()
    c.set_source_rgba(0.12, 0.1, 0.07, 1); c.rectangle(x0, bot, x1 - x0, 40); c.fill()
    text(c, 'WINTER / SPRING: SURFACE WATER COOLS', W / 2, top - 50, 40, WHITE, ss(T0['s10'] + 0.5, T0['s10'] + 1.5, tt) * a, spacing=2)
    # ice band
    c.set_source_rgba(0.85, 0.92, 1.0, 0.6 * ss(T0['s10'] + 1.0, T0['s10'] + 2.0, tt) * a); c.rectangle(x0, top, x1 - x0, 14); c.fill()
    # plunging tongues
    for k, (xc, t0) in enumerate(((620, 6.0), (1150, 9.5), (900, 13.0))):
        p = ss(T0['s10'] + t0, T0['s10'] + t0 + 5.0, tt); 
        if p <= 0: continue
        yb = top + 14 + (bot - top - 14) * p
        c.set_source_rgba(0.75, 0.9, 1.0, 0.55 * a)
        c.move_to(xc - 60, top + 14); c.curve_to(xc - 70, (top + yb) / 2, xc - 140 * p, yb - 30, xc - 180 * p, yb)
        c.line_to(xc + 180 * p, yb); c.curve_to(xc + 140 * p, yb - 30, xc + 70, (top + yb) / 2, xc + 60, top + 14); c.close_path(); c.fill()
        # oxygen dots carried down
        for j in range(14):
            q = ((tt * 0.35 + j / 14.0) % 1.0) * p
            yy = top + 20 + (bot - top - 30) * q; xx = xc + 40 * math.sin(j * 2.3 + tt)
            c.set_source_rgba(*GREEN, 0.8 * a); c.arc(xx, yy, 6, 0, 6.283); c.fill()
    text(c, '50\u2013100 km\u00b3 AT A TIME', W / 2, 520, 64, WHITE, ss(T0['s10'] + 9.0, T0['s10'] + 10.0, tt) * a, box=True)
    text(c, 'Schmid et al., Geophysical Research Letters (2008)', W / 2, 580, 26, DIM, ss(T0['s10'] + 9.0, T0['s10'] + 10.0, tt) * a, bold=False)
    text(c, 'BOTTOM WATER \u2248 3.3 \u00b0C', W / 2, bot + 110, 50, CYAN, ss(T0['s10'] + 17.0, T0['s10'] + 18.0, tt) * a)
    text(c, 'Schematic \u00b7 not to scale', W / 2, H - 22, 22, DIM, a * 0.8, bold=False)
def section(c, tt):
    """s13: cross-section: water 1.6 km, sediment > 7 km, rift floor 8-9 km"""
    mg_bg(c); a = fade(tt, T0['s13'], T1['s13'], 0.4)
    x0, x1, top = 360, 1560, 190; pxk = 85.0   # px per km
    yw = top + 1.642 * pxk; ys = top + 8.5 * pxk
    c.set_source_rgba(0.10, 0.42, 0.62, a); c.move_to(x0 + 150, top); c.line_to(x1 - 150, top); c.line_to(x1 - 260, yw); c.line_to(x0 + 260, yw); c.close_path(); c.fill()
    p = ss(T0['s13'] + 2.0, T0['s13'] + 5.0, tt)
    ysp = yw + (ys - yw) * p
    g = cairo.LinearGradient(0, yw, 0, ys); g.add_color_stop_rgb(0, 0.36, 0.31, 0.22); g.add_color_stop_rgb(1, 0.18, 0.14, 0.10)
    c.set_source(g); c.move_to(x0 + 260, yw); c.line_to(x1 - 260, yw); c.line_to(x1 - 260 - 120 * p, ysp); c.line_to(x0 + 260 + 120 * p, ysp); c.close_path(); c.fill()
    for k in range(1, 9):
        yy = yw + (ys - yw) * k / 9
        if yy < ysp: c.set_source_rgba(0.45, 0.4, 0.3, 0.5 * a); c.set_line_width(2); c.move_to(x0 + 270 + 120 * k / 9, yy); c.line_to(x1 - 270 - 120 * k / 9, yy); c.stroke()
    c.set_source_rgba(0.25, 0.22, 0.24, a); c.move_to(0, top); c.line_to(x0 + 150, top); c.line_to(x0 + 260, yw); c.line_to(x0 + 260 + 120 * p, ysp); c.line_to(x0 + 380, H); c.line_to(0, H); c.close_path(); c.fill()
    c.move_to(W, top); c.line_to(x1 - 150, top); c.line_to(x1 - 260, yw); c.line_to(x1 - 260 - 120 * p, ysp); c.line_to(x1 - 380, H); c.line_to(W, H); c.close_path(); c.fill()
    c.set_source_rgba(0.25, 0.22, 0.24, a); c.rectangle(0, ys, W, H - ys); c.fill()
    text(c, 'WATER  1.6 km', W / 2, (top + yw) / 2 + 14, 40, WHITE, a)
    text(c, 'SEDIMENT  > 7 km', W / 2, (yw + ys) / 2, 52, GOLD, ss(T0['s13'] + 4.0, T0['s13'] + 5.0, tt) * a)
    text(c, 'RIFT FLOOR: PERHAPS 8\u20139 km DOWN', W / 2, ys + 60, 40, WHITE, ss(T0['s13'] + 8.0, T0['s13'] + 9.0, tt) * a, box=True)
    q = ss(T0['s13'] + 12.5, T0['s13'] + 13.5, tt) * a
    if q > 0:
        sh = 18 * ss(T0['s13'] + 13.0, T1['s13'], tt)
        c.set_source_rgba(*CYAN, q); c.set_line_width(8)
        for sgn, xx in ((-1, x0 + 60), (1, x1 - 60)):
            c.move_to(xx, 130); c.line_to(xx + sgn * (90 + sh), 130); c.stroke()
            c.move_to(xx + sgn * (90 + sh), 130); c.line_to(xx + sgn * (70 + sh), 112); c.line_to(xx + sgn * (70 + sh), 148); c.close_path(); c.fill()
        text(c, 'STILL PULLING APART \u2248 4 mm / YEAR', W / 2, 142, 40, CYAN, q)
    text(c, 'USGS fact sheet (sediment, rift floor) \u00b7 schematic, not to scale horizontally', W / 2, H - 22, 22, DIM, a * 0.8, bold=False)
NOTES = [  # (scene, start offset, end offset or None=scene end, lines)
 ('s02', 1.0, 7.5, [('636 km LONG', 56, WHITE)]),
 ('s02', 4.0, 12.0, [('23,615 km\u00b3 OF FRESH WATER', 50, CYAN)]),
 ('s02', 8.0, None, [('= ALL FIVE GREAT LAKES COMBINED', 44, WHITE)]),
 ('s02', 13.5, None, [('\u2248 20% OF EARTH\u2019S UNFROZEN SURFACE FRESH WATER', 40, GOLD)]),
 ('s03', 0.5, None, [('330+ RIVERS IN \u00b7 ONE RIVER OUT', 46, WHITE), ('the Angara', 34, CYAN)]),
 ('s04', 4.5, None, [('PROVAL BAY \u00b7 JANUARY 1862', 46, GOLD), ('earthquake: ~200 km\u00b2 of steppe sank under the lake', 30, WHITE)]),
 ('s05', 2.5, None, [('THREE DEEP BASINS', 50, WHITE)]),
 ('s05', 5.5, None, [('SOUTH 1,461 m \u00b7 CENTRAL 1,642 m \u00b7 NORTH 904 m', 36, CYAN)]),
 ('s06', 1.0, None, [('GOLOMYANKA (Comephorus baicalensis)', 42, GOLD), ('up to ~40% fat \u00b7 no swim bladder \u00b7 gives birth to live young', 30, WHITE)]),
 ('s06', 15.0, None, [('\u2248 3/4 OF ALL FISH BIOMASS IN BAIKAL', 40, WHITE)]),
 ('s07', 2.5, None, [('BAIKAL SEAL (Pusa sibirica)', 44, GOLD), ('the only seal species living only in fresh water', 30, WHITE)]),
 ('s07', 9.5, None, [('> 3,000 km FROM THE ARCTIC OCEAN', 40, WHITE)]),
 ('s08', 1.0, 11.0, [('METHANE HYDRATE: \u201cICE\u201d THAT HOLDS GAS', 42, GOLD), ('stable in Baikal\u2019s mud below ~375 m of water', 30, WHITE)]),
 ('s08', 11.5, 19.0, [('1997: FIRST HYDRATE RECOVERED', 42, WHITE), ('borehole in ~1,433 m of water \u00b7 Kuzmin et al.', 30, WHITE)]),
 ('s08', 19.0, None, [('NATURAL OIL SEEPS ON THE LAKEBED', 40, WHITE)]),
 ('s11', 1.0, None, [('BAIKAL-GVD NEUTRINO TELESCOPE', 44, GOLD), ('lakebed 1,366 m deep \u00b7 ~0.8 km\u00b3 of water watched (2026)', 30, WHITE)]),
 ('s11', 13.0, None, [('LOWERED THROUGH THE WINTER ICE', 40, WHITE)]),
 ('s12', 7.0, None, [('\u22121,642 m', 90, WHITE), ('the deepest point of any lake \u00b7 1,186 m below sea level', 32, WHITE)]),
 ('s14', 0.8, None, [('2,600+ ANIMAL SPECIES', 54, WHITE), ('more than half found nowhere else', 34, GOLD)]),
 ('s15', 2.0, None, [('RIVERS: \u2248 58 km\u00b3 / YEAR', 46, WHITE), ('\u2192 roughly 400 years to refill', 34, CYAN)]),
 ('s15', 10.5, None, [('AVERAGE WATER STAY: 300+ YEARS', 40, WHITE)]),
]
PR = np.random.default_rng(11); PX = PR.uniform(0, W, 260); PY = PR.uniform(0, H, 260); PZ = PR.uniform(0.2, 1, 260)
def particles(c, tt):
    for k in range(260):
        z = PZ[k]; x = (PX[k] + tt * 6 * z) % W; y = (PY[k] + tt * 14 * z) % H
        c.set_source_rgba(0.8, 0.86, 0.9, 0.04 + 0.12 * z); c.arc(x, y, 0.8 + 2.0 * z, 0, 6.283); c.fill()
import json
PJ = json.load(open(f'{BK}/proj.json'))
def zoom_at(tt):
    s_ = lambda k: T0[k]
    if T0['s03'] <= tt < T0['s04']: return 1 + 0.03 * ss(s_('s03'), T1['s03'], tt)
    if T0['s04'] <= tt < T0['s05']: return 1.0 + 0.06 * ss(s_('s04'), T1['s04'], tt)
    if T0['s05'] <= tt < T0['s06']: return 1.0 + 0.03 * ss(s_('s05'), T1['s05'], tt)
    if T0['s12'] <= tt < T0['s13']: return 1 + 0.05 * ss(s_('s12'), T1['s12'], tt)
    return 1.0
MARKS = [  # (scene, t0, t1 or None, shot, point, label, colour)
 ('s03', 0.8, None, 'south', 'angara', 'ANGARA RIVER (OUTFLOW)', GOLD),
 ('s04', 4.0, None, 'proval', 'proval', 'PROVAL BAY', GOLD),
 ('s05', 5.5, None, 'wide', 'north', 'NORTH 904 m', CYAN),
 ('s05', 6.5, None, 'wide', 'central', 'CENTRAL 1,642 m', CYAN),
 ('s12', 7.0, None, 'central', 'deepest', 'DEEPEST POINT', GOLD),
]
def marks(c, tt):
    for sid, a0, a1, shot, pt, lab, col in MARKS:
        st = T0[sid] + a0; en = (T0[sid] + a1) if a1 else T1[sid] - 0.2
        a = fade(tt, st, en, 0.4)
        if a <= 0: continue
        x, y, _ = PJ[shot][pt]; z = zoom_at(tt); px = W / 2 + (x * W - W / 2) * z; py = H / 2 + (y * H - H / 2) * z
        c.set_source_rgba(*col, a); c.set_line_width(4); c.arc(px, py, 26 + 5 * math.sin(tt * 4), 0, 6.283); c.stroke()
        text(c, lab, px + 50, py + 12, 32, col, a, center=False, box=True)
def overlay(c, tt, L, kind):
    marks(c, tt)
    if kind == '3D': particles(c, tt)
    if kind == 'MG':
        if T0['s09'] <= tt < T0['s10']: oxygen_compare(c, tt)
        elif T0['s10'] <= tt < T0['s11']: plunge(c, tt)
        elif T0['s13'] <= tt < T0['s14']: section(c, tt)
    # title card
    ta = fade(tt, T1['s01'], T0['s02'], 0.5)
    if ta > 0:
        c.set_source_rgba(0, 0, 0, 0.45 * ta); c.paint()
        text(c, 'WE DRAINED', W / 2, 470, 90, WHITE, ta, spacing=10); text(c, 'LAKE BAIKAL', W / 2, 590, 120, WHITE, ta, spacing=10)
        text(c, 'HADAL STORIES', W / 2, 680, 30, DIM, ta, spacing=8)
    for sid, a0, a1, lines in NOTES:
        st = T0[sid] + a0; en = (T0[sid] + a1) if a1 else T1[sid] - 0.2
        a = fade(tt, st, en, 0.45)
        if a > 0:
            y = 190
            if sid == 's12': y = 520
            if sid == 's02': y = {1.0: 190, 4.0: 290, 8.0: 390, 13.5: 920}[a0]
            if sid in ('s05',) and a0 == 5.5: y = 290
            if sid in ('s06', 's07') and a0 > 5: y = 930
            if sid == 's11' and a0 > 5: y = 930
            if sid == 's15' and a0 > 5: y = 930
            for s_, sz, col in lines: text(c, s_, W / 2, y, sz, col, a, box=True); y += sz + 34
    if L is not None and kind == 'SCHEMATIC' and tt > 0.5 and not (T1['s01'] <= tt < T0['s02']):
        x, y = W - 270, 120
        c.set_source_rgba(0.01, 0.03, 0.06, 0.6); c.rectangle(x - 30, y - 60, 280, 150); c.fill()
        text(c, 'WATER LEVEL', x + 110, y - 18, 22, DIM, 1, spacing=3)
        text(c, f'{int(round(L)):,} m'.replace('-', '\u2212') if L < -0.5 else '0 m', x + 110, y + 50, 58, CYAN)
    tag = {'SCHEMATIC': 'VISUALISATION \u00b7 REAL SHORELINE \u00b7 SCHEMATIC LAKEBED \u00b7 VERTICAL SCALE \u00d76',
           '3D': '3D RECONSTRUCTION \u00b7 NOT EXPEDITION FOOTAGE', 'MAP': 'VISUALISATION \u00b7 REAL SHORELINE'}.get(kind)
    if tag: text(c, tag, 40, H - 30, 22, (0.85, 0.88, 0.92), 0.85, bold=False, center=False)
    ea = ss(END - 5.5, END - 4.8, tt)
    if ea > 0:
        c.set_source_rgba(0, 0, 0, 0.7 * ea); c.paint()
        text(c, 'HADAL STORIES', W / 2, 500, 80, WHITE, ea, spacing=10)
        text(c, 'Sources in the description', W / 2, 580, 34, DIM, ea, bold=False)
    fa = 1 - ss(0, 0.5, tt) + ss(END - 0.8, END, tt)
    if fa > 0: c.set_source_rgba(0, 0, 0, min(fa, 1)); c.paint()
def render(t_from=0.0, t_to=None, out=f'{BK}/film_video.mp4', step=1):
    t_to = t_to or END
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS / step), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    n0, n1 = int(t_from * FPS), int(t_to * FPS)
    for n in range(n0, n1, step):
        tt = n / FPS
        im, L, kind = base(tt)
        buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
        if im is None: buf[:] = 0; buf[..., 3] = 255
        else: buf[..., :3] = (np.clip(im, 0, 1) * 255).astype(np.uint8); buf[..., 3] = 255
        surf.mark_dirty(); c = cairo.Context(surf); overlay(c, tt, L, kind); surf.flush()
        p.stdin.write(buf.tobytes())
        if n % 600 == 0: print('t', round(tt, 1), flush=True)
    p.stdin.close(); p.wait()
if __name__ == '__main__':
    print('END', round(END, 1), {k: round(v, 1) for k, v in T0.items()})
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        render(float(sys.argv[2]), float(sys.argv[3]), f'{BK}/test.mp4', step=int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    elif len(sys.argv) > 1 and sys.argv[1] == 'info': pass
    else: render()
