import os, sys, math, subprocess, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude/bs'); import water as WT
from script import SCENES
W, H, FPS = 1920, 1080, 30
GAP = 0.55
dur = {sid: sf.info(f'/home/claude/bs/vo/{sid}.wav').duration for sid, _ in SCENES}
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
# ---------- clips ----------
def load_clip(name):
    fr = sorted(os.listdir(f'/home/claude/bs/anim/{name}')); return [f'/home/claude/bs/anim/{name}/{f}' for f in fr]
CL = {}
def clip_frame(name, u, slow=1.0):
    """u: seconds since clip start; clip rendered at 8 fps; linear crossfade between frames"""
    if name not in CL: CL[name] = load_clip(name)
    fr = CL[name]; p = min(u * 8 * slow, len(fr) - 1.001); i = int(p); a = p - i
    A = cv2.imread(fr[i]).astype(np.float32) / 255; B = cv2.imread(fr[min(i + 1, len(fr) - 1)]).astype(np.float32) / 255
    im = A * (1 - a) + B * a
    return cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
def terrain(shot, level, zoom=1.0, pan=(0, 0)):
    im = WT.frame(shot, level)
    if im.shape[1] != W: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
    if zoom != 1.0 or pan != (0, 0):
        M = np.float32([[zoom, 0, (1 - zoom) * W / 2 + pan[0]], [0, zoom, (1 - zoom) * H / 2 + pan[1]]])
        im = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return im
# ---------- per-time plan ----------
def lvl(tt, segs):
    """segs: list of (t_start, t_end, l_start, l_end)"""
    L = segs[0][2]
    for a, b, l0, l1 in segs:
        if tt >= a: L = l0 + (l1 - l0) * ss(a, b, tt)
    return L
def base(tt):
    """returns (image BGR float, water level or None, label for 3D tag, shot)"""
    s = lambda k: T0[k]
    if tt < s('s01') + 5.2:
        L = lvl(tt, [(0.4, s('s01') + 5.0, 0, -2212)]); z = 1.0 + 0.04 * tt / 6
        return terrain('wide', L, z), L, 'SCHEMATIC'
    if tt < T1['s01'] + 3.2:
        if tt < T1['s01']: return clip_frame('greekB', tt - (s('s01') + 5.2), 0.8), None, '3D'
        return terrain('wide', 0, 1.02), 0, 'SCHEMATIC'
    if tt < s('s03'): return terrain('top', 0, 1.0 + 0.05 * ss(s('s02'), s('s03'), tt)), 0, 'MAP'
    if tt < s('s04'): L = lvl(tt, [(s('s03') + 2.5, T1['s03'], 0, -50)]); return terrain('nw', L, 1 + 0.03 * ss(s('s03'), T1['s03'], tt)), L, 'SCHEMATIC'
    if tt < s('s05'): L = lvl(tt, [(s('s04') + 0.3, s('s04') + 4.5, -50, -100)]); return terrain('nw', L, 1.03 + 0.05 * ss(s('s04'), T1['s04'], tt)), L, 'SCHEMATIC'
    if tt < s('s07'):
        L = lvl(tt, [(s('s05') + 5, s('s05') + 10, -100, -155)])
        im = terrain('sinop', L, 1 + 0.05 * ss(s('s05'), T1['s06'], tt))
        if tt >= s('s06'): im = cv2.GaussianBlur(im, (0, 0), 6) * 0.45
        return im, L, 'SCHEMATIC'
    if tt < s('s10'): return None, None, 'MG'
    if tt < s('s10') + 4.0: L = lvl(tt, [(s('s10'), s('s10') + 3.8, -155, -324)]); return terrain('sinop', L, 1.05), L, 'SCHEMATIC'
    if tt < s('s12'): return clip_frame('sinop', tt - (s('s10') + 4.0), 0.55), -324, '3D'
    if tt < s('s13'): L = lvl(tt, [(s('s12') + 0.5, T1['s12'] - 1, -324, -2000)]); return terrain('burgas', L, 1 + 0.05 * ss(s('s12'), T1['s12'], tt)), L, 'SCHEMATIC'
    if tt < s('s14'): return clip_frame('greekA', tt - s('s13'), 0.65), -2000, '3D'
    if tt < s('s15'): return clip_frame('greekB', tt - s('s14') + 1.5, 0.6), -2000, '3D'
    if tt < s('s16'): return clip_frame('reef', tt - s('s15'), 0.55), None, '3D'
    if tt < s('s17'): L = lvl(tt, [(s('s16') + 0.3, s('s16') + 6.5, -2000, -2212)]); return terrain('wide', L, 1.04), L, 'SCHEMATIC'
    if tt < s('s18'): return None, None, 'MG'
    L = lvl(tt, [(s('s18') + 0.5, s('s18') + 12.0, -2212, 0)]); return terrain('wide', L, 1.04 - 0.04 * ss(s('s18'), END, tt)), L, 'SCHEMATIC'
def mg_bg(c):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.02, 0.05, 0.09); g.add_color_stop_rgb(1, 0.004, 0.01, 0.016); c.set_source(g); c.paint()
def column(c, tt, mode):
    """water column: oxic top layer, sulfidic below. mode s07/s08/s09"""
    mg_bg(c)
    x0, x1, top, bot = 260, 1660, 170, 990
    ox = top + (bot - top) * 100 / 2212 * 2.4    # oxic layer drawn exaggerated x2.4 for readability
    g = cairo.LinearGradient(0, top, 0, ox); g.add_color_stop_rgb(0, 0.10, 0.45, 0.62); g.add_color_stop_rgb(1, 0.06, 0.30, 0.42)
    c.set_source(g); c.rectangle(x0, top, x1 - x0, ox - top); c.fill()
    g = cairo.LinearGradient(0, ox, 0, bot); g.add_color_stop_rgb(0, 0.10, 0.11, 0.06); g.add_color_stop_rgb(1, 0.03, 0.03, 0.02)
    c.set_source(g); c.rectangle(x0, ox, x1 - x0, bot - ox); c.fill()
    c.set_source_rgba(0.85, 0.85, 0.3, 0.9); c.set_line_width(3); c.move_to(x0, ox); c.line_to(x1, ox); c.stroke()
    a = fade(tt, T0[mode], T1[mode], 0.4)
    text(c, 'OXYGEN', x0 + 30, top + 60, 40, WHITE, a if mode != 's09' else a * (1 - ss(T0['s09'] + 1.5, T0['s09'] + 2.0, tt)), center=False)
    text(c, '~100 m', x1 + 20, ox + 12, 34, GOLD, a, center=False)
    text(c, '2,212 m', x1 + 20, bot, 34, DIM, a, center=False)
    text(c, 'Layer thickness not to scale', W / 2, H - 22, 22, DIM, a * 0.8, bold=False)
    if mode == 's07':
        b = ss(T0['s07'] + 4, T0['s07'] + 5, tt) * a
        text(c, 'NO OXYGEN', W / 2, ox + 210, 76, RED, b)
        text(c, 'HYDROGEN SULFIDE (H\u2082S)', W / 2, ox + 300, 48, (0.85, 0.85, 0.4), ss(T0['s07'] + 6.5, T0['s07'] + 7.5, tt) * a)
        rng = np.random.default_rng(2)
        for k in range(90):
            x = rng.uniform(x0 + 20, x1 - 20); y = rng.uniform(ox + 30, bot - 20); yy = ox + 30 + (y - ox - 30 - tt * 10 * rng.uniform(0.5, 1.5)) % (bot - ox - 50)
            c.set_source_rgba(0.8, 0.8, 0.35, 0.25 * b); c.arc(x, yy, rng.uniform(2, 5), 0, 6.283); c.fill()
    elif mode == 's08':
        text(c, '87%', W / 2, ox + 330, 230, RED, ss(T0['s08'] + 0.3, T0['s08'] + 1.3, tt) * a)
        text(c, 'OF THE BLACK SEA\u2019S VOLUME HAS NO OXYGEN', W / 2, ox + 420, 40, WHITE, ss(T0['s08'] + 1.0, T0['s08'] + 2.0, tt) * a, spacing=2)
        text(c, 'THE LARGEST OXYGEN-FREE MARINE BASIN ON EARTH', W / 2, ox + 490, 32, GOLD, ss(T0['s08'] + 4.0, T0['s08'] + 5.0, tt) * a, spacing=2)
    else:
        b1 = ss(T0['s09'] + 2.0, T0['s09'] + 3.0, tt) * a; b2 = ss(T0['s09'] + 5.5, T0['s09'] + 6.5, tt) * a; b3 = ss(T0['s09'] + 10, T0['s09'] + 11, tt) * a
        c.set_source_rgba(*CYAN, b1); c.set_line_width(8)
        for k in range(3):
            y = top + 25 + k * 22; off = (tt * 120) % 200
            c.move_to(x0 + 40 + off, y); c.line_to(x0 + 260 + off, y); c.stroke()
        text(c, 'FRESHER RIVER WATER (DANUBE...) FLOATS ON TOP', W / 2, top - 40, 34, WHITE, b1, box=True)
        c.set_source_rgba(*GOLD, b2); c.set_line_width(10)
        for k in range(4):
            p = ((tt * 0.25 + k * 0.25) % 1.0)
            x = x0 + 40 + p * 200; y = ox + 40 + p * (bot - ox - 120)
            c.arc(x, y, 12, 0, 6.283); c.fill()
        text(c, 'SALTIER, HEAVIER MEDITERRANEAN WATER SINKS', W / 2 + 120, ox + 260, 34, GOLD, b2, box=True)
        text(c, 'THE LAYERS BARELY MIX', W / 2, ox + 470, 58, WHITE, b3)
def debate(c, tt):
    a = fade(tt, T0['s06'], T1['s06'], 0.5)
    text(c, 'HOW DID THE SEA COME BACK?', W / 2, 170, 56, WHITE, a, spacing=3)
    b = ss(T0['s06'] + 2, T0['s06'] + 3, tt) * a; d = ss(T0['s06'] + 15, T0['s06'] + 16, tt) * a
    c.set_source_rgba(0.6, 0.12, 0.08, 0.55 * b); c.rectangle(170, 260, 740, 520); c.fill()
    text(c, 'A SUDDEN FLOOD', 540, 350, 50, WHITE, b)
    text(c, 'Ryan & Pitman et al., 1997', 540, 420, 32, DIM, b, bold=False)
    text(c, '> 100,000 km\u00b2 drowned', 540, 520, 44, GOLD, b)
    text(c, 'Linked by them to', 540, 610, 32, WHITE, b, bold=False); text(c, 'ancient flood stories', 540, 655, 32, WHITE, b, bold=False)
    c.set_source_rgba(0.08, 0.3, 0.45, 0.55 * d); c.rectangle(1010, 260, 740, 520); c.fill()
    text(c, 'A SLOWER RISE', 1380, 350, 50, WHITE, d)
    text(c, 'e.g. Aksu et al.; Giosan et al., 2009', 1380, 420, 32, DIM, d, bold=False)
    text(c, 'Smaller flood, or none', 1380, 520, 44, CYAN, d)
    text(c, 'STILL DEBATED', W / 2, 900, 64, GOLD, ss(T0['s06'] + 21, T0['s06'] + 22, tt) * a, spacing=6)
def oxychart(c, tt):
    mg_bg(c); a = fade(tt, T0['s17'], T1['s17'], 0.5)
    text(c, 'THE OXYGEN LAYER IS THINNING', W / 2, 150, 54, WHITE, a, spacing=3)
    x0, x1, y0, y1 = 420, 1500, 260, 860   # y: depth 0..160 m
    c.set_source_rgba(*DIM, a); c.set_line_width(2); c.move_to(x0, y0); c.line_to(x0, y1); c.line_to(x1, y1); c.stroke()
    for dm in (0, 40, 80, 120, 160):
        y = y0 + (y1 - y0) * dm / 160; text(c, f'{dm} m', x0 - 20 - 50, y + 10, 26, DIM, a, bold=False)
    for yr, x in ((1955, x0 + 120), (2015, x1 - 120)): text(c, str(yr), x, y1 + 50, 34, WHITE, a)
    p = ss(T0['s17'] + 6, T0['s17'] + 11, tt)
    def yd(d): return y0 + (y1 - y0) * d / 160
    xa, xb = x0 + 120, x1 - 120; xe = xa + (xb - xa) * p; de = 140 + (90 - 140) * p
    c.set_source_rgba(0.12, 0.5, 0.7, 0.55 * a); c.move_to(xa, y0); c.line_to(xa, yd(140)); c.line_to(xe, yd(de)); c.line_to(xe, y0); c.close_path(); c.fill()
    c.set_source_rgba(*CYAN, a); c.set_line_width(6); c.move_to(xa, yd(140)); c.line_to(xe, yd(de)); c.stroke()
    text(c, '~140 m', xa, yd(140) + 50, 36, CYAN, a); text(c, '~90 m', xb, yd(90) + 50, 36, CYAN, a * ss(T0['s17'] + 10.5, T0['s17'] + 11.5, tt))
    text(c, 'OXYGEN INVENTORY: ABOUT \u221244%', W / 2, 960, 46, RED, ss(T0['s17'] + 3, T0['s17'] + 4, tt) * a)
    text(c, 'Capet et al., Biogeosciences (2016)', W / 2, 1015, 26, DIM, a, bold=False)
HUD = {'s03': None}
NOTES = [  # (scene, start offset, end offset or None=scene end, lines)
 ('s02', 1.0, None, [('547,000 km\u00b3 OF WATER', 50, WHITE)]),
 ('s02', 7.5, None, [('ONE DOOR: THE BOSPHORUS', 44, GOLD), ('shallowest point < 40 m deep', 32, WHITE)]),
 ('s04', 3.5, None, [('~25% OF THE SEAFLOOR', 48, WHITE), ('is shallower than 100 m', 32, WHITE)]),
 ('s05', 0.5, 6.0, [('ICE AGE: THE BLACK SEA WAS A LAKE', 44, WHITE)]),
 ('s05', 8.5, None, [('ANCIENT BEACH  \u2212155 m', 46, GOLD), ('off Sinop, Turkey \u00b7 Ballard et al. (2000)', 30, WHITE)]),
 ('s10', 4.5, None, [('TRADING SHIP, ~450 AD', 46, GOLD), ('324 m deep, off Sinop \u00b7 found in 2000', 30, WHITE)]),
 ('s11', 0.5, None, [('NO OXYGEN = NO SHIPWORMS', 48, WHITE)]),
 ('s12', 0.8, None, [('BLACK SEA MAP, 2015\u20132017', 44, GOLD), ('2,000 km\u00b2 surveyed \u00b7 60+ wrecks', 32, WHITE)]),
 ('s13', 1.0, None, [('GREEK MERCHANT SHIP, ~400 BC', 46, GOLD), ('23 m long \u00b7 > 2,000 m deep \u00b7 ~80 km off Burgas', 30, WHITE)]),
 ('s14', 0.5, None, [('OLDEST INTACT SHIPWRECK KNOWN', 48, GOLD), ('Black Sea MAP / University of Southampton (2018)', 28, WHITE)]),
 ('s15', 1.0, None, [('MICROBIAL REEFS, UP TO 4 m TALL', 44, GOLD), ('fuelled by methane, no oxygen \u00b7 Michaelis et al., Science (2002)', 28, WHITE)]),
 ('s16', 3.5, None, [('\u22122,212 m', 80, WHITE), ('the deepest point of the Black Sea', 32, WHITE)]),
 ('s18', 9.0, None, [('SURVEYED: < 1% OF THE SEAFLOOR', 44, WHITE)]),
]
PR = np.random.default_rng(11); PX = PR.uniform(0, W, 260); PY = PR.uniform(0, H, 260); PZ = PR.uniform(0.2, 1, 260)
BX = PR.uniform(500, 1500, 70); BS = PR.uniform(0.6, 1.4, 70); BP = PR.uniform(0, 1, 70)
def particles(c, tt, reef=False):
    for k in range(260):
        z = PZ[k]; x = (PX[k] + tt * 6 * z) % W; y = (PY[k] + tt * 14 * z) % H
        c.set_source_rgba(0.8, 0.82, 0.78, 0.05 + 0.18 * z); c.arc(x, y, 0.8 + 2.2 * z, 0, 6.283); c.fill()
    if reef:
        for k in range(70):
            ph = (BP[k] + tt * 0.12 * BS[k]) % 1.0; x = BX[k] + 14 * math.sin(tt * 2 + k); y = 900 - ph * 950
            c.set_source_rgba(0.85, 0.93, 1.0, 0.55 * (1 - ph)); c.set_line_width(2); c.arc(x, y, 3 + 4 * BS[k], 0, 6.283); c.stroke()
def overlay(c, tt, L, kind):
    if kind == '3D': particles(c, tt, reef=(T0['s15'] <= tt < T0['s16']))
    if kind == 'MG':
        if tt < T0['s10']:
            if tt < T0['s07']: debate(c, tt)
            else: column(c, tt, 's07' if tt < T0['s08'] else ('s08' if tt < T0['s09'] else 's09'))
        else: oxychart(c, tt)
    if T0['s06'] <= tt < T0['s07']: debate(c, tt)
    # title card
    ta = fade(tt, T1['s01'], T1['s01'] + 3.2, 0.5)
    if ta > 0:
        c.set_source_rgba(0, 0, 0, 0.45 * ta); c.paint()
        text(c, 'WE DRAINED', W / 2, 470, 90, WHITE, ta, spacing=10); text(c, 'THE BLACK SEA', W / 2, 590, 120, WHITE, ta, spacing=10)
        text(c, 'HADAL STORIES', W / 2, 680, 30, DIM, ta, spacing=8)
    ba = fade(tt, T0['s02'] + 7.5, T1['s02'] - 0.2, 0.45)
    if ba > 0:
        z = 1.0 + 0.05 * ss(T0['s02'], T0['s03'], tt); bx = W / 2 + (314 - W / 2) * z; by = H / 2 + (991 - H / 2) * z
        c.set_source_rgba(*GOLD, ba); c.set_line_width(5); c.arc(bx, by, 34 + 6 * math.sin(tt * 4), 0, 6.283); c.stroke()
        text(c, 'BOSPHORUS', bx + 60, by + 12, 34, GOLD, ba, center=False, box=True)
    for sid, a0, a1, lines in NOTES:
        st = T0[sid] + a0; en = (T0[sid] + a1) if a1 else T1[sid] - 0.2
        a = fade(tt, st, en, 0.45)
        if a > 0:
            y = 190 if sid not in ('s16',) else 520
            for s_, sz, col in lines: text(c, s_, W / 2, y, sz, col, a, box=True); y += sz + 34
    if L is not None and kind == 'SCHEMATIC' and tt > 0.5 and not (T1['s01'] <= tt < T1['s01'] + 3.2):
        x, y = W - 270, 120
        c.set_source_rgba(0.01, 0.03, 0.06, 0.6); c.rectangle(x - 30, y - 60, 280, 150); c.fill()
        text(c, 'WATER LEVEL', x + 110, y - 18, 22, DIM, 1, spacing=3)
        text(c, f'{int(round(L)):,} m'.replace('-', '\u2212') if L < -0.5 else '0 m', x + 110, y + 50, 58, CYAN)
    tag = {'SCHEMATIC': 'VISUALISATION \u00b7 REAL COASTLINE \u00b7 SCHEMATIC SEAFLOOR \u00b7 VERTICAL SCALE \u00d725', '3D': '3D RECONSTRUCTION \u00b7 NOT EXPEDITION FOOTAGE', 'MAP': 'VISUALISATION \u00b7 REAL COASTLINE'}.get(kind)
    if tag: text(c, tag, 40, H - 30, 22, (0.85, 0.88, 0.92), 0.85, bold=False, center=False)
    ea = ss(END - 5.5, END - 4.8, tt)
    if ea > 0:
        c.set_source_rgba(0, 0, 0, 0.7 * ea); c.paint()
        text(c, 'HADAL STORIES', W / 2, 500, 80, WHITE, ea, spacing=10)
        text(c, 'Sources in the description', W / 2, 580, 34, DIM, ea, bold=False)
    fa = 1 - ss(0, 0.5, tt) + ss(END - 0.8, END, tt)
    if fa > 0: c.set_source_rgba(0, 0, 0, min(fa, 1)); c.paint()
def render(t_from=0.0, t_to=None, out='/home/claude/bs/film_video.mp4', step=1):
    t_to = t_to or END
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    n0, n1 = int(t_from * FPS), int(t_to * FPS)
    for n in range(n0, n1, step):
        tt = n / FPS
        im, L, kind = base(tt)
        buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
        if im is None: buf[:] = 0; buf[..., 3] = 255
        else:
            g = (np.clip(im, 0, 1) * 255).astype(np.uint8); buf[..., :3] = g; buf[..., 3] = 255
        surf.mark_dirty(); c = cairo.Context(surf); overlay(c, tt, L, kind); surf.flush()
        p.stdin.write(buf.tobytes())
        if n % 300 == 0: print('t', round(tt, 1), flush=True)
    p.stdin.close(); p.wait()
if __name__ == '__main__':
    print('END', round(END, 1), {k: round(v, 1) for k, v in T0.items()})
    if False: pass
    elif len(sys.argv) > 1 and sys.argv[1] == 'test':
        render(float(sys.argv[2]), float(sys.argv[3]), '/home/claude/bs/test.mp4', step=int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    else:
        render()
