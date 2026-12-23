import os, sys, math, json, subprocess, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/congo'); import water as WT
from script import SCENES
CG = '/home/claude/cg'
W, H, FPS = 1920, 1080, 30
GAP = 0.55
dur = {sid: sf.info(f'{CG}/vo/{sid}.wav').duration for sid, _ in SCENES}
T0 = {}; t = 0.6
for sid, _ in SCENES:
    T0[sid] = t; t += dur[sid] + GAP
    if sid == 's01': t += 3.2
END = t + 6.0
T1 = {sid: T0[sid] + dur[sid] + GAP for sid, _ in SCENES}
def ss(a, b, x):
    if b == a: return float(x >= b)
    x = min(max((x - a) / (b - a), 0), 1); return x * x * (3 - 2 * x)
def fade(x, a, b, d=0.5): return ss(a, a + d, x) * (1 - ss(b - d, b, x))
WHITE = (0.95, 0.96, 0.98); GOLD = (1.0, 0.78, 0.3); CYAN = (0.45, 0.88, 1.0); RED = (1.0, 0.42, 0.35); DIM = (0.6, 0.66, 0.74); GREEN = (0.45, 0.95, 0.6); MUD = (0.85, 0.68, 0.45)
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
    if name not in CL: CL[name] = [f'{CG}/anim/{name}/{f}' for f in sorted(os.listdir(f'{CG}/anim/{name}'))]
    fr = CL[name]; n = len(fr) - 1
    p = u * 8 * slow; p = p % (2 * n); p = p if p <= n else 2 * n - p; p = min(p, n - 0.001)
    i = int(p); a = p - i
    A = cv2.imread(fr[i]).astype(np.float32) / 255; B = cv2.imread(fr[min(i + 1, n)]).astype(np.float32) / 255
    return cv2.resize(A * (1 - a) + B * a, (W, H), interpolation=cv2.INTER_CUBIC)
_TC = {}
def terrain(shot, level, zoom=1.0, tt=0.0, ww=0.0):
    key = (shot, round(level, 1), round(ww, 2) if ww > 0 else 0, round(tt * 4) if ww > 0 else 0)
    if key in _TC: im = _TC[key]
    else:
        im = WT.frame(shot, level, tt, ww)
        if im.shape[1] != W: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
        if len(_TC) > 40: _TC.clear()
        _TC[key] = im
    if zoom != 1.0:
        M = np.float32([[zoom, 0, (1 - zoom) * W / 2], [0, zoom, (1 - zoom) * H / 2]])
        im = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return im
def lvl(tt, segs):
    L = segs[0][2]
    for a, b, l0, l1 in segs:
        if tt >= a: L = l0 + (l1 - l0) * ss(a, b, tt)
    return L
def zoom_at(tt):
    s = lambda k: T0[k]
    if tt < T1['s01']: return 1.0 + 0.05 * tt / T1['s01']
    if s('s02') <= tt < s('s03'): return 1.0 + 0.05 * ss(s('s02'), T1['s02'], tt)
    if s('s03') <= tt < s('s04'): return 1.0 + 0.04 * ss(s('s03'), T1['s03'], tt)
    if s('s04') <= tt < s('s05'): return 1.0 + 0.04 * ss(s('s04'), T1['s04'], tt)
    if s('s05') <= tt < s('s06'): return 1.0 + 0.06 * ss(s('s05'), T1['s05'], tt)
    if s('s09') <= tt < s('s10'): return 1.0 + 0.04 * ss(s('s09'), T1['s09'], tt)
    if s('s10') <= tt < s('s10') + 11: return 1.0 + 0.04 * ss(s('s10'), s('s10') + 11, tt)
    if s('s10') + 11 <= tt < s('s11'): return 1.0 + 0.04 * ss(s('s10') + 11, T1['s10'], tt)
    return 1.0
def base(tt):
    """returns (image BGR float or None for motion graphics, water level or None, kind)"""
    s = lambda k: T0[k]; z = zoom_at(tt)
    if tt < T1['s01']:
        L = lvl(tt, [(0.8, T1['s01'] - 0.4, 0, -228)]); return terrain('gorge', L, z), L, 'RIVER'
    if tt < s('s02'): return terrain('gorge', -228, 1.05), -228, 'RIVER'
    if tt < s('s03'): return terrain('overview', 0, z, tt, 1.0), 0, 'MAP'
    if tt < s('s04'):
        L = lvl(tt, [(T1['s03'] - 3.0, T1['s03'], 0, -6)]); return terrain('malebo', L, z, tt, 1.0 - ss(T1['s03'] - 3, T1['s03'], tt)), L, 'RIVER'
    if tt < s('s05'):
        L = lvl(tt, [(s('s04') + 1.5, s('s04') + 9.5, -6, -100)]); return terrain('rapids', L, z, tt, max(0, 0.8 - ss(s('s04'), s('s04') + 3, tt))), L, 'RIVER'
    if tt < s('s06'):
        L = lvl(tt, [(s('s05') + 2.0, s('s05') + 14.0, -100, -228)]); return terrain('gorge', L, z), L, 'RIVER'
    if tt < s('s07'): return None, None, 'MG'
    if tt < s('s08'): return clip_frame('blindfish', tt - s('s07'), 0.42), None, '3D'
    if tt < s('s09'): return None, None, 'MG'
    if tt < s('s10'):
        L = lvl(tt, [(s('s09') + 6.0, s('s09') + 13.0, 0, -150)]); return terrain('estuary', L, z), L, 'RIVER'
    if tt < s('s10') + 11:
        L = lvl(tt, [(s('s10') + 0.5, s('s10') + 9.5, 0, -2700)]); return terrain('shelf', L, z), L, 'SEA'
    if tt < s('s11'): return terrain('canyon', -5300, z), -5300, 'SEA'
    if tt < s('s13'): return terrain('wide', -5300, 1.0), -5300, 'SEA'
    if tt < s('s14'): return None, None, 'MG'
    if tt < s('s15'): return clip_frame('clams', tt - s('s14'), 0.36), None, '3D'
    if tt < s('s16'): return None, None, 'MG'
    L = lvl(tt, [(s('s16') + 0.5, T1['s16'] - 1.0, -5300, 0)]); return terrain('wide', L, 1.0), L, 'SEA'
def mg_bg(c):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.02, 0.05, 0.09); g.add_color_stop_rgb(1, 0.004, 0.01, 0.016); c.set_source(g); c.paint()
def diversity(c, tt):
    """s06: Lower Congo = ~2% of basin area, ~30% of Congo cichlid species, ~25% endemic"""
    mg_bg(c); a = fade(tt, T0['s06'], T1['s06'], 0.4); s0 = T0['s06']
    x0, x1 = 360, 1560; bw = x1 - x0
    def bar(y, frac, label, col, t_on, val):
        p = ss(s0 + t_on, s0 + t_on + 1.6, tt) * a
        if p <= 0: return
        c.set_source_rgba(0.12, 0.16, 0.22, p); c.rectangle(x0, y, bw, 70); c.fill()
        c.set_source_rgba(*col, p); c.rectangle(x0, y, bw * frac * ss(s0 + t_on, s0 + t_on + 1.6, tt), 70); c.fill()
        text(c, label, x0, y - 20, 34, WHITE, p, center=False)
        text(c, val, x1, y - 20, 40, col, p, center=False)
    text(c, 'THE LOWER CONGO RAPIDS', W / 2, 170, 54, WHITE, ss(s0 + 0.3, s0 + 1.2, tt) * a, spacing=3)
    bar(330, 0.02, 'Share of the Congo basin\u2019s area', DIM, 1.5, '\u2248 2%')
    bar(530, 0.30, 'Share of all Congo River cichlid species', CYAN, 5.5, '\u2248 30%')
    bar(730, 0.25, 'Share of species found nowhere else', GOLD, 9.0, '\u2248 25%')
    text(c, 'Rapids also split populations of the same species', W / 2, 920, 38, WHITE, ss(s0 + 14.5, s0 + 15.5, tt) * a, box=True)
    text(c, 'Sources: Systematic Biology (2025); BMC Evolutionary Biology (2010)', W / 2, H - 22, 22, DIM, a * 0.8, bold=False)
def upwelling(c, tt):
    """s08: hypothesis: fish near the bottom of the deep canyon, upwelling jets carry it to the surface"""
    mg_bg(c); a = fade(tt, T0['s08'], T1['s08'], 0.4); s0 = T0['s08']
    top, bot, xl, xr = 230, 900, 420, 1500
    g = cairo.LinearGradient(0, top, 0, bot); g.add_color_stop_rgb(0, 0.16, 0.24, 0.20); g.add_color_stop_rgb(1, 0.04, 0.06, 0.06)
    c.set_source(g); c.move_to(xl - 150, top); c.line_to(xr + 150, top); c.line_to(xr - 60, bot); c.line_to(xl + 60, bot); c.close_path(); c.fill()
    c.set_source_rgba(0.18, 0.15, 0.13, a); c.move_to(0, top); c.line_to(xl - 150, top); c.line_to(xl + 60, bot); c.line_to(xl + 60, H); c.line_to(0, H); c.close_path(); c.fill()
    c.move_to(W, top); c.line_to(xr + 150, top); c.line_to(xr - 60, bot); c.line_to(xr - 60, H); c.line_to(W, H); c.close_path(); c.fill()
    c.rectangle(0, bot, W, H - bot); c.fill()
    text(c, 'SURFACE', xl - 60, top - 18, 26, DIM, a, center=False)
    text(c, '> 200 m', xr + 40, (top + bot) / 2, 40, WHITE, a, center=False)
    # resting fish near the bottom
    def fishshape(x, y, s, al):
        c.set_source_rgba(0.95, 0.85, 0.82, al); c.save(); c.translate(x, y); c.scale(s, s * 0.42); c.arc(0, 0, 1, 0, 6.283); c.restore(); c.fill()
        c.move_to(x - s * 0.9, y); c.line_to(x - s * 1.5, y - s * 0.45); c.line_to(x - s * 1.5, y + s * 0.45); c.close_path(); c.fill()
    p = ss(s0 + 5.0, s0 + 10.0, tt)
    # upwelling jet
    jx = 980
    if p > 0:
        for k in range(18):
            q = ((tt * 0.5 + k / 18) % 1.0)
            yy = bot - 20 - (bot - top - 40) * q * p
            c.set_source_rgba(*CYAN, 0.5 * a * (1 - q)); c.arc(jx + 60 * math.sin(k * 1.7 + tt), yy, 8, 0, 6.283); c.fill()
        c.set_source_rgba(*CYAN, 0.8 * a); c.set_line_width(6); c.move_to(jx, bot - 30); c.line_to(jx, bot - 30 - (bot - top - 80) * p); c.stroke()
        c.move_to(jx - 22, bot - 30 - (bot - top - 80) * p + 10); c.line_to(jx, bot - 50 - (bot - top - 80) * p); c.line_to(jx + 22, bot - 30 - (bot - top - 80) * p + 10); c.close_path(); c.fill()
    fy = bot - 70 - (bot - top - 110) * ss(s0 + 7.0, s0 + 11.0, tt)
    fishshape(jx - 140 + 140 * ss(s0 + 5.5, s0 + 7.0, tt), fy, 40, a)
    fishshape(700, bot - 60, 34, a * 0.8)
    text(c, 'UPWELLING JETS', jx + 90, 520, 36, CYAN, ss(s0 + 5.5, s0 + 6.5, tt) * a, center=False)
    text(c, 'HYPOTHESIS \u00b7 HABITAT NOT YET CONFIRMED', W / 2, 150, 44, GOLD, ss(s0 + 1.0, s0 + 2.0, tt) * a, box=True)
    text(c, 'Schematic \u00b7 AMNH (Stiassny); Aardema et al., Genome Biology & Evolution (2020)', W / 2, H - 22, 22, DIM, a * 0.8, bold=False)
def volume(c, tt):
    """s13: ~2.65 km3 eroded 2019-2020 = 19-33% of the annual sediment flux from all rivers to the oceans"""
    mg_bg(c); a = fade(tt, T0['s13'], T1['s13'], 0.4); s0 = T0['s13']
    text(c, 'SEDIMENT FLUSHED OUT OF THE CANYON, 2019\u20132020', W / 2, 190, 46, WHITE, ss(s0 + 0.3, s0 + 1.2, tt) * a, spacing=1)
    text(c, '\u2248 2.65 km\u00b3', W / 2, 360, 120, MUD, ss(s0 + 1.5, s0 + 2.5, tt) * a)
    x0, x1, y = 360, 1560, 560; bw = x1 - x0
    p = ss(s0 + 7.0, s0 + 9.0, tt) * a
    if p > 0:
        text(c, 'All the sediment every river on Earth delivers to the sea in one year', W / 2, y - 30, 34, WHITE, p)
        c.set_source_rgba(0.12, 0.16, 0.22, p); c.rectangle(x0, y, bw, 90); c.fill()
        q = ss(s0 + 9.0, s0 + 11.5, tt)
        c.set_source_rgba(*MUD, p); c.rectangle(x0, y, bw * 0.19 * q, 90); c.fill()
        c.set_source_rgba(*MUD, 0.45 * p); c.rectangle(x0 + bw * 0.19 * q, y, bw * 0.14 * q, 90); c.fill()
        text(c, '19\u201333%', x0 + bw * 0.33 * q + 30, y + 64, 52, MUD, ss(s0 + 10.5, s0 + 11.5, tt) * a, center=False)
    text(c, 'Ruffell et al., Geomorphology (2024); Talling et al., Nature Communications (2022)', W / 2, H - 22, 22, DIM, a * 0.8, bold=False)
def profile(c, tt):
    """s15: full depth of the Congo, true vertical proportions between the three numbers"""
    mg_bg(c); a = fade(tt, T0['s15'], T1['s15'], 0.4); s0 = T0['s15']
    top = 200; pxm = 700 / 5000.0
    items = [(380, 220, 'RIVER CHANNEL', '> 200 m', 1.0), (960, 1100, 'CANYON WALLS', '1,100 m', 4.0), (1540, 5000, 'END OF THE LINE', '\u2248 5,000 m', 8.0)]
    c.set_source_rgba(*DIM, 0.6 * a); c.set_line_width(2); c.move_to(160, top); c.line_to(W - 160, top); c.stroke()
    text(c, 'SEA LEVEL / RIVER SURFACE', 160, top - 16, 24, DIM, a, center=False)
    for x, d, lab, val, t_on in items:
        p = ss(s0 + t_on, s0 + t_on + 1.8, tt) * a
        if p <= 0: continue
        h = d * pxm * ss(s0 + t_on, s0 + t_on + 1.8, tt)
        g = cairo.LinearGradient(0, top, 0, top + h); g.add_color_stop_rgb(0, 0.12, 0.45, 0.62); g.add_color_stop_rgb(1, 0.03, 0.12, 0.2)
        c.set_source(g); c.rectangle(x - 130, top, 260, h); c.fill()
        text(c, lab, x, top + h + 50, 32, WHITE, p); text(c, val, x, top + h + 100, 46, CYAN, p)
    text(c, 'Same vertical scale', W / 2, H - 22, 22, DIM, a * 0.8, bold=False)
def flowmap(c, tt):
    """s11-s12: the January 2020 turbidity current, drawn along the (approximate) channel route on the drained seafloor"""
    s1, s2 = T0['s11'], T0['s12']
    R = PJ['wide']['route']; n = len(R)
    pts = [(x * W, y * H) for x, y in R]
    a = fade(tt, s1 + 0.3, T1['s12'], 0.5)
    c.set_source_rgba(*DIM, 0.55 * a); c.set_line_width(3)
    c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; c.stroke()
    # front progress: starts in s11 (~9 s in), reaches the end late in s12
    prog = ss(s1 + 9.0, s2 + 17.0, tt)
    k = int(prog * (n - 1))
    if prog > 0:
        c.set_source_rgba(*MUD, 0.95 * a); c.set_line_width(9)
        c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:k + 1]]; c.stroke()
        fx, fy = pts[k]
        c.set_source_rgba(1.0, 0.85, 0.55, a); c.new_sub_path(); c.arc(fx, fy, 14 + 4 * math.sin(tt * 9), 0, 6.283); c.fill()
    for key, lab, t_on, dep in (('sat3', 'SAT-3 CABLE BROKEN', s2 + 0.5, '\u2248 550 km down the channel \u00b7 3,573 m deep'), ('wacs', 'WACS CABLE BROKEN', s2 + 7.0, '\u2248 770 km down the channel \u00b7 4,098 m deep')):
        q = ss(t_on, t_on + 0.6, tt) * a
        if q <= 0: continue
        x, y, _ = PJ['wide'][key]; x *= W; y *= H
        c.set_source_rgba(*RED, q); c.set_line_width(5)
        c.move_to(x - 18, y - 18); c.line_to(x + 18, y + 18); c.move_to(x + 18, y - 18); c.line_to(x - 18, y + 18); c.stroke()
        text(c, lab, x, y - 70, 30, RED, q, box=True); text(c, dep, x, y - 28, 22, WHITE, q, bold=False)
    # speed readout
    sp = 5.0 + 3.0 * ss(s2 + 2, s2 + 15, tt)
    if s2 + 1 <= tt:
        q = fade(tt, s2 + 1, T1['s12'], 0.5)
        x, y = 160, 150
        c.set_source_rgba(0.01, 0.03, 0.06, 0.66 * q); c.rectangle(x - 20, y - 60, 430, 170); c.fill()
        text(c, 'FRONT SPEED', x, y - 18, 22, DIM, q, center=False, spacing=3)
        text(c, f'{sp:.1f} m/s', x, y + 50, 64, MUD, q, center=False)
        text(c, 'measured 5.2 \u2192 8.0 m/s', x, y + 90, 22, WHITE, q, bold=False, center=False)
    q = ss(s2 + 15.5, s2 + 16.3, tt) * fade(tt, s2, T1['s12'], 0.5)
    text(c, '> 1,130 km \u00b7 LONGEST SEDIMENT FLOW EVER MEASURED', W / 2, 980, 40, WHITE, q, box=True)
    q2 = fade(tt, s1 + 0.5, s1 + 8.8, 0.5)
    text(c, 'JANUARY 14\u201316, 2020', W / 2, 170, 60, WHITE, q2, box=True)
    text(c, 'after a major flood on the Congo', W / 2, 240, 34, WHITE, q2, box=True, bold=False)
NOTES = [  # (scene, start offset, end offset or None=scene end, y, lines)
 ('s02', 0.8, 6.0, 190, [('4,700 km LONG', 56, WHITE)]),
 ('s02', 3.5, 9.0, 300, [('CROSSES THE EQUATOR TWICE', 46, WHITE)]),
 ('s02', 7.0, None, 900, [('\u2248 41,000 m\u00b3 OF WATER EVERY SECOND', 46, CYAN), ('only the Amazon carries more', 32, WHITE)]),
 ('s03', 8.5, None, 190, [('KINSHASA \u2192 MATADI', 46, WHITE), ('32 rapids and cataracts \u00b7 drop \u2248 260 m', 32, GOLD)]),
 ('s04', 6.5, None, 930, [('POOLS \u2248 100 m DEEP', 48, WHITE)]),
 ('s05', 7.0, 15.5, 190, [('USGS \u00b7 JULY 2008', 44, GOLD), ('kayaks + acoustic Doppler sonar', 30, WHITE)]),
 ('s05', 14.0, 19.5, 930, [('WATER FASTER THAN 4 m/s', 46, WHITE)]),
 ('s05', 16.5, None, 190, [('MORE THAN 200 m DEEP', 56, CYAN), ('often given as \u2248 220 m', 32, WHITE)]),
 ('s05', 21.0, None, 930, [('likely the deepest river in the world', 38, WHITE)]),
 ('s07', 1.0, 11.0, 180, [('LAMPROLOGUS LETHOPS', 46, GOLD), ('the only blind cichlid known', 32, WHITE)]),
 ('s07', 11.5, None, 930, [('gas bubbles under the skin \u00b7 damaged swim bladders', 34, WHITE), ('= rapid ascent from deep water', 32, GOLD)]),
 ('s09', 1.0, 8.5, 190, [('MATADI \u2192 THE ATLANTIC', 46, WHITE), ('one channel \u00b7 no delta', 32, CYAN)]),
 ('s10', 12.0, 17.0, 190, [('CONGO CANYON \u00b7 280 km LONG', 50, WHITE)]),
 ('s10', 15.0, None, 930, [('WALLS UP TO 1,100 m HIGH', 50, GOLD), ('channel continues for hundreds of km', 32, WHITE)]),
 ('s14', 1.0, 11.0, 180, [('CONGO FAN LOBES \u00b7 \u2248 5,000 m DEEP', 44, GOLD), ('\u2248 750 km off the coast', 32, WHITE)]),
 ('s14', 15.0, None, 930, [('vesicomyid clams \u00b7 bacterial mats', 38, WHITE), ('like the life at cold seeps', 32, CYAN)]),
]
PR = np.random.default_rng(11); PX = PR.uniform(0, W, 260); PY = PR.uniform(0, H, 260); PZ = PR.uniform(0.2, 1, 260)
def particles(c, tt):
    for k in range(260):
        z = PZ[k]; x = (PX[k] + tt * 6 * z) % W; y = (PY[k] + tt * 14 * z) % H
        c.set_source_rgba(0.8, 0.82, 0.78, 0.04 + 0.1 * z); c.arc(x, y, 0.8 + 2.0 * z, 0, 6.283); c.fill()
PJ = json.load(open(f'{CG}/proj.json'))
MARKS = [  # (scene, t0, t1 or None, shot, point, label, colour)
 ('s02', 1.0, None, 'overview', 'malebo', 'MALEBO POOL', WHITE),
 ('s02', 1.5, None, 'overview', 'matadi', 'MATADI', WHITE),
 ('s03', 1.5, None, 'malebo', 'kinshasa', 'KINSHASA', GOLD),
 ('s03', 2.5, None, 'malebo', 'brazzaville', 'BRAZZAVILLE', GOLD),
 ('s05', 16.5, None, 'gorge', 'deep', 'DEEPEST MEASURED REACH', CYAN),
 ('s09', 9.5, None, 'estuary', 'head', 'CANYON HEAD \u00b7 21 m deep', GOLD),
]
def marks(c, tt):
    for sid, a0, a1, shot, pt, lab, col in MARKS:
        st = T0[sid] + a0; en = (T0[sid] + a1) if a1 else T1[sid] - 0.2
        a = fade(tt, st, en, 0.4)
        if a <= 0: continue
        x, y, _ = PJ[shot][pt]; z = zoom_at(tt); px = W / 2 + (x * W - W / 2) * z; py = H / 2 + (y * H - H / 2) * z
        c.set_source_rgba(*col, a); c.set_line_width(4); c.new_sub_path(); c.arc(px, py, 24 + 5 * math.sin(tt * 4), 0, 6.283); c.stroke()
        text(c, lab, px + 46, py + 12, 30, col, a, center=False, box=True)
def overlay(c, tt, L, kind):
    marks(c, tt)
    if kind == '3D': particles(c, tt)
    if T0['s11'] <= tt < T0['s13']: flowmap(c, tt)
    if kind == 'MG':
        if T0['s06'] <= tt < T0['s07']: diversity(c, tt)
        elif T0['s08'] <= tt < T0['s09']: upwelling(c, tt)
        elif T0['s13'] <= tt < T0['s14']: volume(c, tt)
        elif T0['s15'] <= tt < T0['s16']: profile(c, tt)
    ta = fade(tt, T1['s01'], T0['s02'], 0.5)
    if ta > 0:
        c.set_source_rgba(0, 0, 0, 0.45 * ta); c.paint()
        text(c, 'WE DRAINED', W / 2, 450, 90, WHITE, ta, spacing=10); text(c, 'THE CONGO', W / 2, 575, 120, WHITE, ta, spacing=10)
        text(c, 'THE DEEPEST RIVER ON EARTH', W / 2, 650, 34, GOLD, ta, spacing=6)
        text(c, 'HADAL STORIES', W / 2, 720, 26, DIM, ta, spacing=8)
    for sid, a0, a1, y, lines in NOTES:
        st = T0[sid] + a0; en = (T0[sid] + a1) if a1 else T1[sid] - 0.2
        a = fade(tt, st, en, 0.45)
        if a > 0:
            for s_, sz, col in lines: text(c, s_, W / 2, y, sz, col, a, box=True); y += sz + 34
    show_lvl = kind in ('RIVER', 'SEA') and tt > 0.5 and not (T1['s01'] <= tt < T0['s02']) and not (T0['s11'] <= tt < T0['s13'])
    if L is not None and show_lvl:
        x, y = W - 290, 120
        c.set_source_rgba(0.01, 0.03, 0.06, 0.6); c.rectangle(x - 30, y - 60, 300, 150); c.fill()
        text(c, 'WATER LEVEL', x + 120, y - 18, 22, DIM, 1, spacing=3)
        LL = max(L, -5000) if kind == 'SEA' else max(L, -220)
        text(c, f'{int(round(LL)):,} m'.replace('-', '\u2212') if LL < -0.5 else '0 m', x + 120, y + 50, 58, CYAN)
    tag = {'RIVER': 'VISUALISATION \u00b7 REAL RIVER COURSE \u00b7 SCHEMATIC RIVERBED \u00b7 VERTICAL SCALE \u00d75',
           'SEA': 'VISUALISATION \u00b7 REAL COASTLINE \u00b7 SCHEMATIC SEAFLOOR & APPROXIMATE CHANNEL ROUTE \u00b7 VERTICAL \u00d720',
           '3D': '3D RECONSTRUCTION \u00b7 NOT EXPEDITION FOOTAGE', 'MAP': 'VISUALISATION \u00b7 REAL RIVER COURSE \u00b7 SCHEMATIC RELIEF'}.get(kind)
    if tag: text(c, tag, 40, H - 30, 22, (0.85, 0.88, 0.92), 0.85, bold=False, center=False)
    ea = ss(END - 5.5, END - 4.8, tt)
    if ea > 0:
        c.set_source_rgba(0, 0, 0, 0.7 * ea); c.paint()
        text(c, 'HADAL STORIES', W / 2, 500, 80, WHITE, ea, spacing=10)
        text(c, 'Sources in the description', W / 2, 580, 34, DIM, ea, bold=False)
    fa = 1 - ss(0, 0.5, tt) + ss(END - 0.8, END, tt)
    if fa > 0: c.set_source_rgba(0, 0, 0, min(fa, 1)); c.paint()
def render(t_from=0.0, t_to=None, out=f'{CG}/film_video.mp4', step=1):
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
        if n % 900 == 0: print('t', round(tt, 1), flush=True)
    p.stdin.close(); p.wait()
if __name__ == '__main__':
    print('END', round(END, 1), {k: round(v, 1) for k, v in T0.items()})
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        render(float(sys.argv[2]), float(sys.argv[3]), f'{CG}/test.mp4', step=int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    elif len(sys.argv) > 1 and sys.argv[1] == 'info': pass
    else: render()
