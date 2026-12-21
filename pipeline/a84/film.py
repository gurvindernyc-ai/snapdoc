# A-84 documentary: composites 3D clips + motion graphics + overlays at 1920x1080, then audio mix
import sys, os, math, pickle, subprocess, json
import numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude')
import render as R
from render import sstep
W, H, FPS = 1920, 1080, 30
R.W, R.H = W, H
T = 176.7
ONLY = float(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] != 'full' else None
OUT = '/home/claude/a84/A84_documentary.mp4'
ICE = (0.86, 0.93, 0.98); ICEB = (0.55, 0.75, 0.85); CYAN = (0.45, 0.88, 1.0); GOLD = (1.0, 0.78, 0.30)
WHITE = (0.95, 0.96, 0.98); DIM = (0.55, 0.62, 0.72); SEA = (0.02, 0.07, 0.11); WARM = (1.0, 0.55, 0.35)

def ss(a, b, t): return sstep(a, b, t)
def eo(a, b, t):
    x = min(max((t - a) / (b - a), 0), 1); return 1 - (1 - x) ** 3
def fade(t, a, b, d=0.5): return ss(a, a + d, t) * (1 - ss(b - d, b, t))
def text(c, s, x, y, size, col=WHITE, a=1.0, bold=True, center=True, spacing=0, box=False):
    if box and a > 0:
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
        w0 = (sum(c.text_extents(ch)[4] + spacing for ch in s) - spacing) if spacing else c.text_extents(s)[4]
        bx = x - w0 / 2 if center else x
        c.set_source_rgba(0.01, 0.03, 0.06, 0.72 * a); c.rectangle(bx - 16, y - size * 0.95, w0 + 32, size * 1.35); c.fill()
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    w = (sum(c.text_extents(ch)[4] + spacing for ch in s) - spacing) if spacing else c.text_extents(s)[4]
    xx = x - w / 2 if center else x
    c.set_source_rgba(*col, a)
    if spacing:
        for ch in s: c.move_to(xx, y); c.show_text(ch); xx += c.text_extents(ch)[4] + spacing
    else: c.move_to(xx, y); c.show_text(s)

def bgrad(c, top=(0.02, 0.05, 0.09), bot=(0.005, 0.012, 0.02)):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, *bot); c.set_source(g); c.paint()

rng = np.random.default_rng(4)
SN = dict(x=rng.uniform(0, W, 140), y=rng.uniform(0, H, 140), z=rng.uniform(0.2, 1, 140))
def dust(c, t, a=1.0, down=1.0):
    for k in range(140):
        z = SN['z'][k]; x = (SN['x'][k] + t * 8 * z) % W; y = (SN['y'][k] + down * t * 18 * z) % H
        c.set_source_rgba(0.75, 0.85, 0.95, a * (0.08 + 0.22 * z)); c.arc(x, y, 1 + 2 * z, 0, 6.283); c.fill()

# ---------------- motion graphics scenes ----------------
def mg_section(c, t, t0, t1, mode='open'):
    """Cross-section: surface, ice shelf 150 m thick over dark water and seafloor. mode open: crack + berg slides away + light enters.
       mode food: sinking scraps blocked by ice, sideways currents/meltwater feeding the community."""
    bgrad(c, (0.03, 0.08, 0.12), (0.003, 0.008, 0.014))
    sy = 300                       # sea surface
    c.set_source_rgba(0.10, 0.20, 0.30, 1); c.rectangle(0, 0, W, sy); c.fill()      # sky band
    g = cairo.LinearGradient(0, 0, 0, sy); g.add_color_stop_rgb(0, 0.55, 0.65, 0.75); g.add_color_stop_rgb(1, 0.82, 0.86, 0.9)
    c.set_source(g); c.rectangle(0, 0, W, sy); c.fill()
    gw = cairo.LinearGradient(0, sy, 0, 930); gw.add_color_stop_rgb(0, 0.04, 0.13, 0.20); gw.add_color_stop_rgb(1, 0.006, 0.015, 0.025)
    c.set_source(gw); c.rectangle(0, sy, W, 930 - sy); c.fill()
    # seafloor
    c.set_source_rgba(0.13, 0.12, 0.11, 1); c.move_to(0, H)
    for x in range(0, W + 40, 40): c.line_to(x, 930 + 18 * math.sin(x * 0.011) + 10 * math.sin(x * 0.037))
    c.line_to(W, H); c.close_path(); c.fill()
    split = 980
    slide = eo(8.6, 12.6, t) * 760 if mode == 'open' else 760
    thick = 150 * 1.1                # 150 m drawn as 165 px
    top, bot = sy - 30, sy + thick - 30
    # light from above (only where no ice)
    if mode == 'open':
        la = ss(9.5, 12.5, t)
        if la > 0:
            gx0 = split + 10; gx1 = split + slide
            g = cairo.LinearGradient(0, sy, 0, 930); g.add_color_stop_rgba(0, 0.65, 0.9, 1.0, 0.8 * la); g.add_color_stop_rgba(1, 0.6, 0.85, 1.0, 0.0)
            c.set_source(g); c.move_to(gx0, sy); c.line_to(gx1 + 200, sy); c.line_to(gx1 + 320, 930); c.line_to(gx0 + 60, 930); c.close_path(); c.fill()
    # shelf (left of split) and berg (right, slides)
    def ice_block(x0, x1, dy=0.0):
        c.set_source_rgba(*ICE, 1); c.move_to(x0, top + dy)
        for x in range(int(x0), int(x1) + 1, 30): c.line_to(x, top + dy + 6 * math.sin(x * 0.05))
        c.line_to(x1, bot + dy)
        for x in range(int(x1), int(x0) - 1, -30): c.line_to(x, bot + dy + 8 * math.sin(x * 0.07 + 1))
        c.close_path(); c.fill()
        c.set_source_rgba(*ICEB, 0.8); c.rectangle(x0, bot + dy - 20, x1 - x0, 20); c.fill()
    ice_block(-20, split)
    if mode == 'open':
        ice_block(split + 10 + slide, split + 10 + slide + 900, dy=-4)
        # crack line before break
        ca = ss(7.6, 8.3, t) * (1 - ss(8.6, 9.0, t))
        if ca > 0:
            c.set_source_rgba(0.2, 0.3, 0.4, ca); c.set_line_width(4); c.move_to(split + 5, top)
            for k in range(8): c.line_to(split + 5 + (12 if k % 2 else -10), top + (k + 1) * thick / 8)
            c.stroke()
    # dimension marker 150 m
    da = fade(t, t0 + 0.6, t1 - 0.2) if mode == 'open' else fade(t, t0 + 7.6, t0 + 12.0)
    if da > 0:
        x = 300; c.set_source_rgba(*GOLD, da); c.set_line_width(3)
        c.move_to(x, top + 4); c.line_to(x, bot - 4); c.stroke()
        for yy in (top + 4, bot - 4): c.move_to(x - 14, yy); c.line_to(x + 14, yy); c.stroke()
        text(c, "~150 m OF ICE", x + 40, (top + bot) / 2 + 12, 34, GOLD, da, center=False)
    # community on the floor
    rng2 = np.random.default_rng(9)
    glow = ss(11.0, 12.6, t) if mode == 'open' else 0.45 + 0.55 * ss(t0 + 17, t0 + 21, t)
    for k in range(70):
        x = rng2.uniform(60, W - 60); y = 930 + 18 * math.sin(x * 0.011) + 10 * math.sin(x * 0.037)
        hgt = rng2.uniform(10, 34); col = [(0.86, 0.78, 0.6), (0.9, 0.45, 0.3), (0.85, 0.5, 0.6)][k % 3]
        c.set_source_rgba(*col, 0.25 + 0.75 * glow); c.rectangle(x, y - hgt, rng2.uniform(6, 14), hgt); c.fill()
    if mode == 'open':
        dust(c, t, 0.7, down=0.6)
        a1 = fade(t, 5.2, 7.9); text(c, "NO SUNLIGHT", W / 2 + 420, 640, 54, WHITE, a1, spacing=6)
        a2 = fade(t, 6.6, 8.2); text(c, "NO HUMAN EYES", W / 2 + 420, 710, 40, DIM, a2, spacing=6)
        a3 = fade(t, 9.6, t1); text(c, "13 JANUARY 2025", W / 2 + 470, 230, 46, (0.08, 0.12, 0.18), a3, spacing=4)
    else:   # food puzzle
        # sinking scraps blocked by ice
        a = fade(t, t0 + 1.5, t1)
        for k in range(40):
            x = 1100 + (k * 47) % 760; y0 = 20 + (k * 83) % 200
            y = y0 + ((t * 40 + k * 17) % 160)
            c.set_source_rgba(0.9, 0.95, 1.0, 0.6 * a); c.arc(x, min(y, top - 6), 3, 0, 6.283); c.fill()
        c.set_source_rgba(1.0, 0.35, 0.3, fade(t, t0 + 6.5, t0 + 14)); c.set_line_width(6)
        bx, by = 1450, top - 70
        c.move_to(bx - 40, by - 40); c.line_to(bx + 40, by + 40); c.move_to(bx + 40, by - 40); c.line_to(bx - 40, by + 40); c.stroke()
        text(c, "FOOD FROM SUNLIT WATER: BLOCKED", 1450, 120, 36, WHITE, fade(t, t0 + 7.0, t0 + 14.5), spacing=2)
        # sideways currents + meltwater
        b = ss(t0 + 15.0, t0 + 16.0, t)
        if b > 0:
            for k in range(3):
                yy = 640 + k * 90; off = (t * 160 + k * 120) % 320
                c.set_source_rgba(*CYAN, 0.8 * b); c.set_line_width(6)
                for x in range(-320 + int(off), W, 320):
                    c.move_to(x, yy); c.curve_to(x + 80, yy - 20, x + 160, yy + 20, x + 240, yy); c.stroke()
                    c.move_to(x + 240, yy); c.line_to(x + 220, yy - 12); c.move_to(x + 240, yy); c.line_to(x + 220, yy + 12); c.stroke()
            text(c, "CURRENTS UNDER THE SHELF", 560, 600, 34, CYAN, b, spacing=3)
            m = ss(t0 + 18.0, t0 + 19.0, t)
            c.set_source_rgba(0.8, 0.95, 1.0, 0.9 * m); c.set_line_width(5)
            for k in range(4):
                xx = 200 + k * 180; c.move_to(xx, bot); c.curve_to(xx + 40, bot + 60, xx + 120, bot + 80, xx + 220, bot + 110); c.stroke()
            text(c, "GLACIAL MELTWATER", 1330, bot + 90, 34, (0.8, 0.95, 1.0), m, spacing=3)
        text(c, "THE TEAM'S LEADING IDEA", W / 2, H - 60, 30, GOLD, ss(t0 + 15.5, t0 + 16.5, t) * fade(t, t0, t1), spacing=4)
        text(c, "?", 1500, 860, 120, GOLD, fade(t, t0 + 11.5, t0 + 15.2))

ANT = pickle.load(open('/home/claude/a84/antarctica.pkl', 'rb'))
def proj(lon, lat, cx, cy, scale):
    r = (90 + lat) * scale; a = math.radians(lon)
    return cx + r * math.sin(a), cy + r * math.cos(a)
def draw_ant(c, cx, cy, scale, a=1.0):
    bgrad(c, (0.02, 0.06, 0.10), (0.01, 0.025, 0.045))
    c.set_source_rgba(0.92, 0.95, 0.98, a)
    for poly in ANT.geoms:
        pts = list(poly.exterior.coords)
        c.move_to(*proj(pts[0][0], pts[0][1], cx, cy, scale))
        for lon, lat in pts[1:]: c.line_to(*proj(lon, lat, cx, cy, scale))
        c.close_path()
    c.fill()
    # graticule
    c.set_source_rgba(0.4, 0.6, 0.8, 0.12 * a); c.set_line_width(1.5)
    for lat in (-80, -70, -60):
        r = (90 + lat) * scale; c.arc(cx, cy, r, 0, 6.283); c.stroke()

def mg_map(c, t, t0, t1):
    # zoom from continent to the Antarctic Peninsula (George VI Ice Shelf ~ 71.5S, 68W)
    z = eo(t0 + 0.5, t0 + 6.5, t)
    tx, ty = proj(-68, -71.8, 0, 0, 1)
    scale = 26 + 70 * z
    cx = W / 2 - tx * scale * z; cy = H / 2 - ty * scale * z
    draw_ant(c, cx, cy, scale)
    px, py = proj(-68, -71.8, cx, cy, scale)
    a1 = ss(t0 + 5.5, t0 + 6.5, t) * fade(t, t0, t1)
    if a1 > 0:
        # iceberg calving: polygon slides off the shelf edge
        s = scale * 0.35; mv = eo(t0 + 9.0, t0 + 14.0, t) * s * 1.6
        c.set_source_rgba(0.55, 0.85, 1.0, 0.95 * a1)
        c.move_to(px + mv, py - s * 0.5); c.line_to(px + s * 0.9 + mv, py - s * 0.2); c.line_to(px + s * 0.7 + mv, py + s * 0.6); c.line_to(px - s * 0.1 + mv, py + s * 0.4); c.close_path(); c.fill()
        c.set_source_rgba(*GOLD, a1); c.set_line_width(3); c.arc(px, py, s * 1.4, 0, 6.283); c.stroke()
        text(c, "GEORGE VI ICE SHELF", px - s * 2.0, py - s * 1.8, 34, GOLD, a1, spacing=3, box=True)
        text(c, "ANTARCTIC PENINSULA", W / 2, 110, 46, WHITE, a1, spacing=6, box=True)
    a2 = fade(t, t0 + 7.4, t0 + 13.4)
    if a2 > 0:
        text(c, "ICEBERG A-84", W - 420, 380, 60, CYAN, a2, spacing=4, box=True)
        text(c, "~510 km²", W - 420, 470, 90, WHITE, a2, box=True)
        text(c, "ROUGHLY THE SIZE OF CHICAGO", W - 420, 540, 30, WHITE, a2, spacing=3, box=True)
    a3 = fade(t, t0 + 13.6, t1)
    if a3 > 0:
        text(c, "SEAFLOOR EXPOSED", W - 420, 420, 56, WHITE, a3, spacing=4, box=True)
        text(c, "for the first time in centuries", W - 420, 485, 34, WHITE, a3, bold=False, box=True)

def mg_race(c, t, t0, t1):
    bgrad(c)
    dust(c, t, 0.5)
    a = fade(t, t0, t1)
    x0, x1, y = 300, 1620, 600
    c.set_source_rgba(*DIM, a); c.set_line_width(4); c.move_to(x0, y); c.line_to(x1, y); c.stroke()
    p = eo(t0 + 9.5, t0 + 15.5, t)
    for i in range(13):
        x = x0 + (x1 - x0) * i / 12; c.set_source_rgba(*WHITE, a * 0.8); c.arc(x, y, 6, 0, 6.283); c.fill()
    c.set_source_rgba(*CYAN, a); c.set_line_width(7); c.move_to(x0, y); c.line_to(x0 + (x1 - x0) * p, y); c.stroke()
    text(c, "13 JAN", x0, y + 70, 40, WHITE, a); text(c, "ICEBERG BREAKS", x0, y - 40, 30, DIM, a, spacing=3)
    a2 = a * ss(t0 + 15.2, t0 + 16.0, t)
    text(c, "25 JAN", x1, y + 70, 40, GOLD, a2); text(c, "FIRST HUMANS ON SITE", x1, y - 40, 30, GOLD, a2, spacing=3)
    text(c, "12 DAYS", W / 2, y - 150, 120, CYAN, a * ss(t0 + 10, t0 + 11, t))
    text(c, "R/V FALKOR (TOO)  ·  SCHMIDT OCEAN INSTITUTE", W / 2, 260, 36, WHITE, a * ss(t0 + 3.2, t0 + 4.2, t), spacing=3)
    text(c, "already working in the Bellingshausen Sea", W / 2, 320, 32, DIM, a * ss(t0 + 3.6, t0 + 4.6, t), bold=False)
    # ship glyph sailing along
    sx = x0 + (x1 - x0) * p; sy = y - 6
    c.set_source_rgba(*WHITE, a); c.move_to(sx - 30, sy - 10); c.line_to(sx + 34, sy - 10); c.line_to(sx + 22, sy + 4); c.line_to(sx - 24, sy + 4); c.close_path(); c.fill()
    c.rectangle(sx - 8, sy - 26, 16, 16); c.fill()

def sea_spider_glyph(c, x, y, span, col, a, t=0.0):
    c.set_source_rgba(*col, a); c.set_line_width(max(1.2, span * 0.018))
    body = span * 0.12
    c.save(); c.translate(x, y)
    c.arc(0, 0, body * 0.45, 0, 6.283); c.fill()
    c.move_to(body * 0.4, 0); c.line_to(body * 1.1, 0); c.stroke()
    for k in range(8):
        side = 1 if k < 4 else -1; i = k % 4
        ang = math.radians(side * (40 + i * 32) - 90) + 0.04 * math.sin(t * 2 + k)
        kx, ky = math.cos(ang) * span * 0.22, math.sin(ang) * span * 0.22
        ex, ey = math.cos(ang + side * 0.5) * span * 0.5, math.sin(ang + side * 0.5) * span * 0.5
        c.move_to(0, 0); c.line_to(kx, ky); c.line_to(ex, ey); c.stroke()
    c.restore()

def mg_giants(c, t, t0, t1):
    bgrad(c); dust(c, t, 0.4)
    a = fade(t, t0, t1)
    text(c, "SEA SPIDERS", W / 2, 140, 40, DIM, a * ss(t0 + 0.2, t0 + 1.0, t), spacing=8)
    # elsewhere: few mm
    a1 = a * ss(t0 + 1.0, t0 + 1.8, t)
    sea_spider_glyph(c, 520, 560, 26, WHITE, a1, t)
    c.set_source_rgba(*WHITE, a1 * 0.6); c.set_line_width(3); c.arc(520, 560, 60, 0, 6.283); c.stroke()
    text(c, "ELSEWHERE", 520, 720, 40, WHITE, a1, spacing=4); text(c, "a few millimetres", 520, 770, 34, DIM, a1, bold=False)
    a2 = a * ss(t0 + 7.6, t0 + 8.6, t)
    gs = 140 + 360 * eo(t0 + 7.8, t0 + 10.0, t)
    sea_spider_glyph(c, 1320, 520, gs, WARM, a2, t)
    text(c, "ANTARCTICA", 1320, 860, 40, WARM, a2, spacing=4); text(c, "up to dinner-plate size", 1320, 910, 34, DIM, a2, bold=False)
    a3 = a * fade(t, t0 + 11.4, t0 + 17.2)
    if a3 > 0:
        c.set_source_rgba(0.01, 0.02, 0.035, 0.94 * a3); c.rectangle(0, 0, W, H); c.fill()
        text(c, "POLAR GIGANTISM", W / 2, 470, 110, GOLD, a3)
        text(c, "sponges  ·  worms  ·  sea spiders  ·  single-celled life", W / 2, 560, 38, WHITE, a3, bold=False)
    a4 = a * ss(t0 + 17.4, t0 + 18.2, t)
    if a4 > 0:
        c.set_source_rgba(0.01, 0.02, 0.035, 0.97 * a4); c.rectangle(0, 0, W, H); c.fill()
        text(c, "COLD WATER", 560, 380, 54, CYAN, a4, spacing=4); text(c, "holds more oxygen", 560, 440, 38, WHITE, a4, bold=False)
        for k in range(14):
            bx = 420 + (k * 53) % 280; by = 620 - ((t * 50 + k * 41) % 160)
            c.set_source_rgba(*CYAN, 0.7 * a4); c.arc(bx, by, 9, 0, 6.283); c.stroke()
        text(c, "COLD", 1360, 380, 54, CYAN, a4, spacing=4); text(c, "slows metabolism", 1360, 440, 38, WHITE, a4, bold=False)
        text(c, "LEADING IDEA, STILL BEING TESTED", W / 2, 820, 32, GOLD, a * ss(t0 + 22.0, t0 + 23.0, t), spacing=4)

def mg_compare(c, t, t0, t1):
    a = fade(t, t0, t1)
    cx, cy, scale = W / 2, H / 2 + 60, 26
    draw_ant(c, cx, cy, scale, a)
    p1 = proj(-60, -78.5, cx, cy, scale); p2 = proj(-68, -71.8, cx, cy, scale)
    a1 = a * ss(t0 + 1.0, t0 + 2.0, t)
    c.set_source_rgba(*DIM, a1); c.arc(*p1, 16, 0, 6.283); c.fill()
    text(c, "2021", p1[0] + 260, p1[1] - 40, 46, WHITE, a1, box=True); text(c, "Filchner-Ronne Ice Shelf: life glimpsed", p1[0] + 260, p1[1] + 14, 28, WHITE, a1, bold=False, box=True)
    a2 = a * ss(t0 + 8.8, t0 + 9.8, t)
    c.set_source_rgba(*GOLD, a2); c.arc(*p2, 18, 0, 6.283); c.fill()
    text(c, "2025", p2[0] - 230, p2[1] - 40, 46, GOLD, a2, box=True); text(c, "first robot exploration", p2[0] - 230, p2[1] + 14, 28, GOLD, a2, bold=False, box=True)
    a3 = a * ss(t0 + 12.6, t0 + 13.6, t)
    text(c, "THE PENINSULA'S ICE IS LOSING MASS", W / 2, 120, 40, WHITE, a3, spacing=4, box=True)
    text(c, "more hidden seafloor may be exposed", W / 2, 180, 32, WHITE, a3, bold=False, box=True)

# ---------------- 3D clips ----------------
class Clip:
    def __init__(self, path): self.cap = cv2.VideoCapture(path); self.k = -1; self.fr = None
    def get(self, k):
        while self.k < k:
            ok, f = self.cap.read()
            if not ok: break
            self.fr = f; self.k += 1
        return self.fr
CLIPS = {}
def clip_frame(name, u, zoom=1.0, cx=0.5, cy=0.5):
    if name not in CLIPS: CLIPS[name] = Clip(f'/home/claude/a84/anim/{name}.mp4')
    f = CLIPS[name].get(max(0, int(u * FPS)))
    if f is None: return np.zeros((H, W, 3), np.uint8)
    if zoom != 1.0:
        h, w = f.shape[:2]; k = zoom
        M = np.float32([[k, 0, W / 2 - cx * w * k], [0, k, H / 2 - cy * h * k]])
        f = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return f.copy()

# timeline: (start, end, kind, args)
TL = [
    (0.0, 13.3, 'sec_open', None),
    (13.3, 16.7, 'clip', ('reveal', 0.0, 1.0, 1.0)),
    (16.7, 37.9, 'map', None),
    (37.9, 55.8, 'race', None),
    (55.8, 66.4, 'clip', ('rov_descent', 0.0, 1.0, 1.0)),
    (66.4, 70.4, 'clip', ('reveal', 4.0, 1.0, 1.0)),
    (70.4, 76.6, 'clip', ('sponge', 0.0, 1.0, 1.0)),
    (76.6, 88.9, 'clip', ('reveal', 0.0, 1.0, 1.3)),
    (88.9, 117.4, 'giants', None),
    (117.4, 141.8, 'sec_food', None),
    (141.8, 165.0, 'compare', None),
    (165.0, T, 'clip', ('pullback', 0.0, 1.0, 1.0)),
]
XF = 0.5
def seg_frame(i, t):
    a, b, kind, args = TL[i]
    if kind == 'clip':
        name, off, z0, z1 = args
        u = t - a + off; p = (t - a) / (b - a)
        return clip_frame(name, u, z0 + (z1 - z0) * p)
    buf = np.zeros((H, W, 4), np.uint8)
    surf = cairo.ImageSurface.create_for_data(memoryview(buf.reshape(-1)), cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
    if kind == 'sec_open': mg_section(c, t, a, b, 'open')
    elif kind == 'sec_food': mg_section(c, t, a, b, 'food')
    elif kind == 'map': mg_map(c, t, a, b)
    elif kind == 'race': mg_race(c, t, a, b)
    elif kind == 'giants': mg_giants(c, t, a, b)
    elif kind == 'compare': mg_compare(c, t, a, b)
    surf.flush()
    return buf[:, :, :3].copy()

# overlays: lower-third chips / labels on 3D (time ranges from narration)
def chip(s, size=40, col=(255, 255, 255)): return R.text_img(s, "SemiBold", size, color=col, spacing=4)
OV = [(13.6, 16.4, 'title'), (56.3, 66.0, 'depth'), (70.8, 73.0, 'SPONGES & CORALS'), (72.9, 74.4, 'ICEFISH'), (74.0, 75.4, 'OCTOPUS'),
      (75.1, 77.4, 'GIANT SEA SPIDERS'), (77.1, 85.2, 'DECADES, MAYBE CENTURIES OLD'), (85.3, 88.6, 'SEVERAL MAY BE NEW SPECIES')]
title1 = R.text_img("WHAT WAS UNDERNEATH", "Black", 110, color=(245, 248, 252), display=True)
tag = R.text_img("3D RECONSTRUCTION", "SemiBold", 24, color=(200, 220, 235), spacing=3)
depth1 = R.text_img("ROV SuBastian  ·  8 DAYS  ·  DOWN TO 1,300 m", "SemiBold", 40, color=(150, 225, 255), spacing=3)
lock = R.brand_lockup(); sub = R.text_img("Subscribe for more of the last unexplored places on Earth", "Regular", 38, color=(210, 228, 240))
chips = {k: chip(k) for _, _, k in OV if k not in ('title', 'depth')}
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
vig = np.clip(1 - 0.45 * (((xx - W / 2) / (W * 0.7)) ** 2 + ((yy - H / 2) / (H * 0.7)) ** 2), 0.3, 1)
vig8 = cv2.merge([(vig * 255).astype(np.uint8)] * 3)
_g = [cv2.resize(rng.normal(0, 2.5, (H // 2, W // 2)).astype(np.float32), (W, H)) for _ in range(6)]
gpos = [cv2.merge([np.clip(g, 0, 255).astype(np.uint8)] * 3) for g in _g]; gneg = [cv2.merge([np.clip(-g, 0, 255).astype(np.uint8)] * 3) for g in _g]

def frame(f):
    t = f / FPS
    i = max(k for k, s in enumerate(TL) if s[0] <= t + 1e-6)
    fr = seg_frame(i, t)
    if i + 1 < len(TL) and t > TL[i][1] - XF:
        al = ss(TL[i][1] - XF, TL[i][1], t); fr = cv2.addWeighted(fr, 1 - al, seg_frame(i + 1, t), al, 0)
    kind = TL[i][2]
    fr = cv2.subtract(cv2.add(cv2.multiply(fr, vig8, scale=1 / 255), gpos[f % 6]), gneg[f % 6])
    if kind == 'clip' and TL[i][3][0] in ('reveal', 'rov_descent', 'sponge', 'pullback'):
        R.blend(fr, tag, W - tag.shape[1] - 40, 36, 0.8)
    for a, b, k in OV:
        al = fade(t, a, b, 0.35)
        if al <= 0: continue
        if k == 'title':
            R.blend(fr, title1, (W - title1.shape[1]) // 2, H // 2 - title1.shape[0] // 2, al)
        elif k == 'depth':
            R.blend(fr, depth1, 80, H - 140, al)
        else:
            im = chips[k]; x0, y0 = 80, H - 150
            fr[y0 - 18:y0 + im.shape[0] + 18, x0 - 24:x0 + im.shape[1] + 24] = (fr[y0 - 18:y0 + im.shape[0] + 18, x0 - 24:x0 + im.shape[1] + 24] * (1 - 0.55 * al)).astype(np.uint8)
            R.blend(fr, im, x0, y0, al)
    ab = ss(T - 7.5, T - 6.8, t)
    if ab > 0:
        R.blend(fr, lock, (W - lock.shape[1]) // 2, H // 2 - 80, ab); R.blend(fr, sub, (W - sub.shape[1]) // 2, H // 2 + 60, ab)
    if t < 0.6: fr = (fr * ss(0, 0.6, t)).astype(np.uint8)
    if t > T - 0.8: fr = (fr * (1 - ss(T - 0.8, T, t))).astype(np.uint8)
    return fr

if ONLY is not None:
    cv2.imwrite(f'/home/claude/a84/st_{ONLY}.jpg', frame(int(ONLY * FPS))); sys.exit()

tmpv = OUT.replace('.mp4', '.v.mp4')
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', tmpv], stdin=subprocess.PIPE)
for f in range(int(T * FPS)):
    enc.stdin.write(frame(f).tobytes())
enc.stdin.close(); enc.wait()

# ---------------- audio: narration + ambient score ----------------
sp = __import__('importlib.util').util.spec_from_file_location('sc', '/home/claude/a84/script.py'); sc = __import__('importlib.util').util.module_from_spec(sp); sp.loader.exec_module(sc)
AR = 48000; n = int(T * AR); tt = np.arange(n) / AR; voice = np.zeros(n); tcur = 0.6
for sid, _ in sc.SCENES:
    x, sr = sf.read(f'/home/claude/a84/vo/{sid}.wav'); x = x if x.ndim == 1 else x.mean(1)
    x = np.interp(np.arange(int(len(x) * AR / sr)) / AR, np.arange(len(x)) / sr, x)
    s0 = int(tcur * AR); voice[s0:s0 + len(x)] += x[:n - s0]; tcur += len(x) / AR + 0.7
def hz(m): return 440 * 2 ** ((m - 69) / 12)
bed = np.zeros(n)
chords = [[38, 45, 50, 53, 57], [36, 43, 48, 52, 55], [41, 48, 53, 57, 60], [38, 45, 50, 53, 58]]
for ci, ch in enumerate(chords * 3):
    a, b = ci * T / 12, (ci + 1) * T / 12 + 4
    env = np.clip((tt - a) / 3, 0, 1) * np.clip((b - tt) / 3, 0, 1)
    for k, m in enumerate(ch):
        bed += env * [0.28, 0.16, 0.13, 0.09, 0.06][k] * (np.sin(2 * np.pi * hz(m) * tt) + 0.25 * np.sin(2 * np.pi * hz(m) * 2.002 * tt)) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.07 * tt + k))
noise = rng.normal(0, 1, n); kern = np.exp(-np.arange(4800) / 900.0); kern /= kern.sum()
from scipy.signal import fftconvolve
bed += 0.07 * fftconvolve(noise, kern)[:n]
crack = np.zeros(n); c0 = int(8.6 * AR); cl = int(3.0 * AR)
crack[c0:c0 + cl] = (rng.normal(0, 1, cl) * np.exp(-np.arange(cl) / (0.35 * AR)) * 0.6 + np.sin(2 * np.pi * 38 * np.arange(cl) / AR) * np.exp(-np.arange(cl) / (1.2 * AR)))
crack = fftconvolve(crack, np.exp(-np.arange(2400) / 600.0) / 120)[:n]
env = np.convolve(np.abs(voice), np.ones(2400) / 2400, 'same'); duck = 1 - 0.6 * np.clip(env / (env.max() * 0.25 + 1e-9), 0, 1)
fadeio = np.clip(tt / 2, 0, 1) * np.clip((T - tt) / 2.5, 0, 1)
mix = voice + bed * 0.14 * duck * fadeio + crack * 0.5
mix /= np.abs(mix).max() * 1.05
sf.write(OUT + '.wav', np.stack([mix, mix], 1), AR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmpv, '-i', OUT + '.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest', '-movflags', '+faststart', OUT], check=True)
os.remove(tmpv); os.remove(OUT + '.wav'); print('DONE', OUT)
