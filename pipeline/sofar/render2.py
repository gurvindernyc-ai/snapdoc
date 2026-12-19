import sys, os, math, subprocess, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, '/home/claude')
import render as R
from render import (W, H, FPS, TAU, sstep, lerp, lerpc, hexc, glow, ellipse, new_buf, text_img, blend, Label, Stat, Snow, vignette_mask)
import numpy as np, cv2, cairocffi as cairo, soundfile as sf
import importlib.util as _iu
_sp = _iu.spec_from_file_location('sofar_script', os.path.join(HERE, 'script.py')); _m = _iu.module_from_spec(_sp); _sp.loader.exec_module(_m)
SCENES = _m.SCENES

LEAD, TAIL, FADE, OUTRO = 0.8, 1.0, 0.5, 8.0

def vo_dur(sid):
    i = sf.info(f"{HERE}/vo/{sid}.wav"); return i.frames / i.samplerate

def scene_plan():
    plan, t0 = [], 0.0
    for sid, text in SCENES:
        d = vo_dur(sid); lead = 1.8 if sid == 's02_title' else LEAD
        T = lead + d + TAIL
        if sid == 's02_title': T = max(T, 6.0)
        if sid == 's10_close': T += OUTRO
        T = round(T * FPS) / FPS
        plan.append(dict(sid=sid, text=text, start=t0, T=T, lead=lead, vo=d)); t0 += T
    return plan

# ------------------------------------------------------------ cross-section
SURF, BED = 210, 1010
def zy(d): return SURF + (BED - SURF) * d / 5000.0     # depth (m) -> y
AXIS_D = 1000; AXY = zy(AXIS_D)

def section_static(seabed=None, temp=False):
    a, s, c = new_buf()
    g = cairo.LinearGradient(0, 0, 0, SURF); g.add_color_stop_rgb(0, *hexc('#050b16')); g.add_color_stop_rgb(1, *hexc('#13263d'))
    c.set_source(g); c.rectangle(0, 0, W, SURF); c.fill()
    g = cairo.LinearGradient(0, SURF, 0, BED)
    if temp:
        g.add_color_stop_rgb(0, *hexc('#1d5f78')); g.add_color_stop_rgb(0.12, *hexc('#0f3d5e')); g.add_color_stop_rgb(0.3, *hexc('#07233f')); g.add_color_stop_rgb(1, *hexc('#020a16'))
    else:
        g.add_color_stop_rgb(0, *hexc('#11425f')); g.add_color_stop_rgb(0.25, *hexc('#082a47')); g.add_color_stop_rgb(1, *hexc('#020a16'))
    c.set_source(g); c.rectangle(0, SURF, W, H - SURF); c.fill()
    c.set_source_rgba(0.6, 0.85, 1, 0.5); c.set_line_width(2); c.move_to(0, SURF); c.line_to(W, SURF); c.stroke()
    # seabed
    if seabed is None: seabed = [(0, BED), (W, BED)]
    c.move_to(*seabed[0])
    for p in seabed[1:]: c.line_to(*p)
    c.line_to(W, H); c.line_to(0, H); c.close_path()
    g = cairo.LinearGradient(0, BED - 100, 0, H); g.add_color_stop_rgb(0, 0.10, 0.11, 0.13); g.add_color_stop_rgb(1, 0.03, 0.03, 0.04)
    c.set_source(g); c.fill()
    # depth scale
    c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(17)
    for d in range(0, 5001, 1000):
        y = zy(d); c.set_source_rgba(1, 1, 1, 0.4); c.set_line_width(1); c.move_to(18, y); c.line_to(34, y); c.stroke()
        c.set_source_rgba(0.8, 0.9, 1, 0.6); c.move_to(42, y + 6); c.show_text(f"{d:,} m")
    return a, c

def channel_band(ctx, a, x0=0, x1=W):
    if a <= 0: return
    ctx.set_operator(cairo.OPERATOR_ADD)
    g = cairo.LinearGradient(0, AXY - 70, 0, AXY + 70)
    g.add_color_stop_rgba(0, 0.2, 0.75, 1, 0); g.add_color_stop_rgba(0.5, 0.2, 0.75, 1, 0.16 * a); g.add_color_stop_rgba(1, 0.2, 0.75, 1, 0)
    ctx.set_source(g); ctx.rectangle(x0, AXY - 70, x1 - x0, 140); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_OVER)
    ctx.set_source_rgba(0.45, 0.9, 1, 0.55 * a); ctx.set_line_width(1.5); ctx.set_dash([10, 8])
    ctx.move_to(x0, AXY); ctx.line_to(x1, AXY); ctx.stroke(); ctx.set_dash([])

def ship(ctx, x, s=1.0, col=(0.08, 0.1, 0.13)):
    y = SURF
    ctx.set_source_rgb(*col)
    ctx.move_to(x - 90 * s, y - 22 * s); ctx.line_to(x + 95 * s, y - 22 * s); ctx.line_to(x + 75 * s, y + 10 * s); ctx.line_to(x - 80 * s, y + 10 * s); ctx.close_path(); ctx.fill()
    ctx.rectangle(x - 40 * s, y - 50 * s, 60 * s, 28 * s); ctx.fill(); ctx.rectangle(x - 10 * s, y - 80 * s, 8 * s, 30 * s); ctx.fill()
    ctx.rectangle(x + 30 * s, y - 70 * s, 4 * s, 48 * s); ctx.fill()

def wavefront(ctx, x, y, r, a, col=(0.55, 0.92, 1.0), w=2.5, a0=0, a1=TAU):
    if r <= 0 or a <= 0: return
    ctx.set_source_rgba(*col, a); ctx.set_line_width(w); ctx.new_path(); ctx.arc(x, y, r, a0, a1); ctx.stroke()

def whale(ctx, x, y, s, col, a=1.0, flip=False, t=0.0):
    ctx.save(); ctx.translate(x, y); ctx.scale(-s if flip else s, s)
    ctx.set_source_rgba(*col, a)
    tail = 8 * math.sin(t * 1.5)
    ctx.move_to(-150, 0); ctx.curve_to(-120, -38, 40, -42, 120, -12); ctx.curve_to(160, -2, 200, 0, 235, -4 + tail)
    ctx.line_to(270, -28 + tail); ctx.line_to(258, 2 + tail); ctx.line_to(272, 26 + tail); ctx.line_to(232, 8 + tail)
    ctx.curve_to(190, 14, 140, 26, 60, 30); ctx.curve_to(-40, 36, -130, 30, -150, 0); ctx.close_path(); ctx.fill()
    ctx.move_to(-20, 26); ctx.line_to(30, 60); ctx.line_to(40, 28); ctx.close_path(); ctx.fill()
    ctx.restore()

def submarine(ctx, x, y, s, col=(0.06, 0.07, 0.09)):
    ctx.set_source_rgb(*col); ellipse(ctx, x, y, 170 * s, 24 * s); ctx.fill()
    ctx.rectangle(x - 30 * s, y - 52 * s, 55 * s, 34 * s); ctx.fill()
    ctx.move_to(x + 165 * s, y); ctx.line_to(x + 200 * s, y - 22 * s); ctx.line_to(x + 200 * s, y + 22 * s); ctx.close_path(); ctx.fill()

def headline(txt, sub=None):
    return Label(txt, sub, 0.9, 1e9)

# ------------------------------------------------------------ world map
_land = None
def land_polys():
    global _land
    if _land is None:
        import geopandas as gpd, warnings
        warnings.filterwarnings('ignore')
        w = gpd.read_file(gpd.datasets.get_path('naturalearth_lowres'))
        polys = []
        for geom in w.geometry:
            gs = [geom] if geom.geom_type == 'Polygon' else list(geom.geoms)
            for g in gs: polys.append(np.array(g.exterior.coords))
        _land = polys
    return _land

class MapProj:
    def __init__(self, lon0, lon1, lat0, lat1, x0, x1, y0, y1):
        self.lon0, self.lon1, self.lat0, self.lat1 = lon0, lon1, lat0, lat1; self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
    def __call__(self, lon, lat):
        return (self.x0 + (lon - self.lon0) / (self.lon1 - self.lon0) * (self.x1 - self.x0),
                self.y0 + (self.lat1 - lat) / (self.lat1 - self.lat0) * (self.y1 - self.y0))

def draw_land(c, P, fill=(0.10, 0.13, 0.17), edge=(0.35, 0.55, 0.7, 0.5)):
    for poly in land_polys():
        xs, ys = P(poly[:, 0], poly[:, 1])
        c.move_to(xs[0], ys[0])
        for x, y in zip(xs[1:], ys[1:]): c.line_to(x, y)
        c.close_path()
    c.set_source_rgb(*fill); c.fill_preserve(); c.set_source_rgba(*edge); c.set_line_width(1.0); c.stroke()

def map_static(P, grid=30):
    a, s, c = new_buf()
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#06182b')); g.add_color_stop_rgb(1, *hexc('#020a15')); c.set_source(g); c.paint()
    c.set_source_rgba(0.5, 0.75, 1, 0.08); c.set_line_width(1)
    for lon in range(-180, 181, grid):
        x, _ = P(lon, 0); c.move_to(x, 0); c.line_to(x, H); c.stroke()
    for lat in range(-90, 91, grid):
        _, y = P(0, lat); c.move_to(0, y); c.line_to(W, y); c.stroke()
    return a, c

def small_circle(lat0, lon0, theta, n=360):
    p1, l1 = math.radians(lat0), math.radians(lon0)
    b = np.linspace(0, TAU, n)
    lat2 = np.arcsin(math.sin(p1) * math.cos(theta) + math.cos(p1) * math.sin(theta) * np.cos(b))
    lon2 = l1 + np.arctan2(np.sin(b) * math.sin(theta) * math.cos(p1), math.cos(theta) - math.sin(p1) * np.sin(lat2))
    return (np.degrees(lon2) + 540) % 360 - 180, np.degrees(lat2)

def gc_dist(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2); dl = math.radians(lon2 - lon1)
    return math.acos(min(1, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)))

def dot(ctx, x, y, r, col, a=1.0, halo=True):
    if halo:
        ctx.set_operator(cairo.OPERATOR_ADD); glow(ctx, x, y, r * 5, col, 0.35 * a); ctx.set_operator(cairo.OPERATOR_OVER)
    ctx.set_source_rgba(*col, a); ctx.arc(x, y, r, 0, TAU); ctx.fill()

def cairo_text(ctx, s, x, y, size=20, col=(1, 1, 1), a=1.0, bold=False, anchor='l'):
    if a <= 0: return
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size); e = ctx.text_extents(s)
    if anchor == 'r': x -= e[4]
    elif anchor == 'c': x -= e[4] / 2
    ctx.set_source_rgba(*col, a); ctx.move_to(x, y); ctx.show_text(s)

# ------------------------------------------------------------ scenes
class Scene(R.Scene):
    hud = False
    def __init__(self, p):
        p = dict(p); R.Scene.__init__(self, p)

class S01(Scene):  # 1944 experiment
    zoom = (1.0, 1.04)
    SHOTS = (4.0, 9.5)          # explosion times (scene clock)
    HX, SX = 330, 1640
    SPEED = 420                  # px/s of the drawn wavefront (time-compressed)
    def setup(self):
        a, c = section_static(); self.static = a
        self.items = [Label("SPRING 1944", "Maurice Ewing & J. Lamar Worzel  ·  R/V Saluda", 1.0, self.T - 0.6, x=600, y=24)]
        self.snow = Snow(120, 111, size=(0.6, 1.8))
    def arrivals(self):
        return [ts + 0.6 + (self.SX - self.HX) / self.SPEED for ts in self.SHOTS]
    def draw(self, ctx, t):
        self.snow.draw(ctx, t, 6, 0.25)
        ship(ctx, self.HX, 1.0); ship(ctx, self.SX, 0.85)
        # hydrophone line
        ctx.set_source_rgba(0.8, 0.85, 0.9, 0.7); ctx.set_line_width(1.5); ctx.move_to(self.HX, SURF + 5); ctx.line_to(self.HX, AXY); ctx.stroke()
        dot(ctx, self.HX, AXY, 7, (0.9, 0.95, 1.0))
        channel_band(ctx, sstep(self.arrivals()[0] - 0.5, self.arrivals()[0] + 2, t) * 0.8)
        for ts in self.SHOTS:
            sink = sstep(ts - 2.4, ts, t); y = lerp(SURF + 10, AXY, sink)
            if t < ts: dot(ctx, self.SX, y, 5, (1, 0.8, 0.5), halo=False)
            dt = t - ts
            if 0 <= dt < 0.9:
                ctx.set_operator(cairo.OPERATOR_ADD); glow(ctx, self.SX, AXY, 120 * (1 - dt), (1, 0.75, 0.4), 0.9 * (1 - dt)); ctx.set_operator(cairo.OPERATOR_OVER)
            if dt > 0:
                for k in range(4):
                    r = (dt - k * 0.12) * self.SPEED
                    if r <= 0: continue
                    a = 0.75 * (1 - k * 0.2) * max(0, 1 - r / 1600)
                    # wavefront confined: strong near the channel, faint elsewhere
                    wavefront(ctx, self.SX, AXY, r, a * 0.25, w=1.5)
                    wavefront(ctx, self.SX, AXY, r, a, w=3, a0=math.pi - 0.18, a1=math.pi + 0.18)
        # received-signal trace (SOFAR signature)
        x0, y0, w0, h0 = 120, 840, 760, 120
        ctx.set_source_rgba(0, 0.02, 0.05, 0.6); ctx.rectangle(x0 - 20, y0 - 70, w0 + 40, h0 + 100); ctx.fill()
        cairo_text(ctx, "HYDROPHONE SIGNAL", x0, y0 - 40, 18, (0.7, 0.9, 1), 0.9, bold=True)
        ctx.set_line_width(1.6); ctx.set_source_rgba(0.5, 0.95, 1, 0.95)
        N = 380; win = 3.0
        ctx.move_to(x0, y0 + h0 / 2)
        for i in range(N):
            tt = t - win + win * i / N; v = 0.03 * math.sin(i * 1.7) * math.sin(i * 0.37)
            for ta in self.arrivals():
                d = tt - (ta - 0.9)
                if 0 < d < 0.9:   # pulses building to a sharp climax
                    for k in range(6):
                        pk = 0.9 * (k / 5) ** 1.5
                        v += (0.15 + 0.85 * (k / 5) ** 2) * math.exp(-((d - pk) / 0.018) ** 2) * math.sin(d * 140)
            ctx.line_to(x0 + w0 * i / N, y0 + h0 / 2 - v * h0 * 0.45)
        ctx.stroke()
        cairo_text(ctx, "pulses build to a sharp climax", x0, y0 + h0 + 22, 17, (0.7, 0.8, 0.9), 0.8)

class S02(Scene):  # title
    zoom = (1.0, 1.03)
    def setup(self):
        a, c = section_static(); self.static = a
        self.title = text_img("THE SOUND HIGHWAY", "ExtraLight", 128, spacing=26, display=True)
        self.sub = text_img("THE HIDDEN LAYER THAT CARRIES SOUND ACROSS OCEANS", "Regular", 26, color=(200, 230, 245), spacing=8)
        r = np.random.default_rng(5); self.src = [(r.uniform(100, 1800), r.uniform(0, 4)) for _ in range(5)]
    def draw(self, ctx, t):
        channel_band(ctx, 1.0)
        for x, ph in self.src:
            dt = (t + ph) % 4.0
            wavefront(ctx, x, AXY, dt * 260, 0.5 * (1 - dt / 4), w=2, a0=-0.25, a1=0.25)
            wavefront(ctx, x, AXY, dt * 260, 0.5 * (1 - dt / 4), w=2, a0=math.pi - 0.25, a1=math.pi + 0.25)
    def overlay(self, frame, ctx, t):
        a = sstep(1.6, 2.8, t) * (1 - sstep(self.T - 0.9, self.T - 0.2, t))
        blend(frame, self.title, (W - self.title.shape[1]) // 2 + 12, 520, a)
        a2 = sstep(2.4, 3.4, t) * (1 - sstep(self.T - 0.9, self.T - 0.2, t))
        blend(frame, self.sub, (W - self.sub.shape[1]) // 2, 520 + self.title.shape[0] + 46, a2)
        ctx.set_source_rgba(0.6, 0.88, 1, 0.7 * a2); w = 160 * sstep(2.4, 3.6, t); ctx.rectangle(W / 2 - w, 520 + self.title.shape[0] + 24, 2 * w, 2); ctx.fill()

def munk(z, z1=1000.0, B=1000.0, eps=0.00737):
    eta = 2 * (z - z1) / B; return 1500 * (1 + eps * (eta + np.exp(-eta) - 1))

class S03(Scene):  # sound speed profile
    zoom = (1.0, 1.0)
    GX0, GX1 = 1080, 1760
    def cx(self, c): return self.GX0 + (c - 1495) / (1585 - 1495) * (self.GX1 - self.GX0)
    def setup(self):
        a, c = section_static(temp=True); self.static = a
        # graph panel
        c.set_source_rgba(0, 0.02, 0.05, 0.55); c.rectangle(self.GX0 - 60, SURF - 50, self.GX1 - self.GX0 + 120, BED - SURF + 80); c.fill()
        c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(16)
        for cv in range(1500, 1581, 20):
            x = self.cx(cv); c.set_source_rgba(1, 1, 1, 0.12); c.move_to(x, SURF); c.line_to(x, BED); c.stroke()
            c.set_source_rgba(0.8, 0.9, 1, 0.7); e = c.text_extents(str(cv)); c.move_to(x - e[4] / 2, BED + 26); c.show_text(str(cv))
        cairo_text(c, "SOUND SPEED (m/s)  →", self.GX0, SURF - 18, 18, (0.75, 0.9, 1), 0.9, bold=True)
        cairo_text(c, "Idealised profile (Munk, 1974)", self.GX1, BED + 54, 15, (0.6, 0.7, 0.8), 0.8, anchor='r')
        self.z = np.linspace(0, 5000, 300); self.c = munk(self.z)
        self.items = [Stat("≈1,500 m/s", "speed of sound in seawater", self.sent(0)[1], self.sent(1)[2] + 0.3, x=110, y=250, size=96, cap2="about 4× faster than in air (≈343 m/s)")]
    def draw(self, ctx, t):
        u = sstep(self.sent(1)[1], self.sent(4)[2], t)
        n = max(2, int(len(self.z) * u))
        ctx.set_source_rgba(0.5, 0.95, 1, 0.95); ctx.set_line_width(4)
        ctx.move_to(self.cx(self.c[0]), zy(self.z[0]))
        for i in range(1, n): ctx.line_to(self.cx(self.c[i]), zy(self.z[i]))
        ctx.stroke()
        if n > 2: dot(ctx, self.cx(self.c[n - 1]), zy(self.z[n - 1]), 6, (0.8, 1, 1))
        # annotations
        notes = [(self.sent(2)[1], 200, "WARM  →  FASTER", (1.0, 0.7, 0.45)),
                 (self.sent(3)[1], 520, "COLD  →  SLOWER", (0.55, 0.8, 1.0)),
                 (self.sent(4)[1], 3500, "PRESSURE  →  FASTER", (0.75, 0.75, 1.0))]
        for ts, d, s, col in notes:
            a = sstep(ts, ts + 0.8, t)
            if d == 200: cairo_text(ctx, s, self.cx(1548) - 60, SURF + 26, 20, col, a, bold=True, anchor='r')
            else: cairo_text(ctx, s, self.cx(munk(np.array([d]))[0]) + 30, zy(d) + 6, 20, col, a, bold=True)
        a = sstep(self.sent(5)[1], self.sent(5)[1] + 1.0, t)
        if a > 0:
            channel_band(ctx, a, 0, self.GX1 + 40)
            ctx.set_source_rgba(1, 1, 1, a); ctx.arc(self.cx(1500), AXY, 9, 0, TAU); ctx.fill()
            cairo_text(ctx, "SOFAR CHANNEL AXIS", self.cx(1500) + 24, AXY - 14, 22, (0.6, 1, 1), a, bold=True)
            cairo_text(ctx, "slowest sound · often ~1,000 m deep", self.cx(1500) + 24, AXY + 16, 17, (0.8, 0.9, 1), a)

class S04(Scene):  # waveguide rays
    zoom = (1.0, 1.03)
    def setup(self):
        a, c = section_static(); self.static = a
        r = np.random.default_rng(41)
        self.rays = [(A, L, ph) for A, L, ph in zip([40, 70, 100, 135, 165, 200], [520, 620, 720, 800, 880, 960], r.uniform(0, 1, 6))]
        self.items = [Stat("1,000s of km", "low-frequency sound can travel", self.sent(2)[1], self.T - 0.4, x=110, y=H - 300, size=84)]
        self.snow = Snow(140, 42, size=(0.6, 1.6))
    def draw(self, ctx, t):
        self.snow.draw(ctx, t, 5, 0.2)
        channel_band(ctx, 1.0)
        x0 = 170; front = x0 + max(0, t - 0.8) * 230
        dot(ctx, x0, AXY, 8, (1, 0.85, 0.5))
        for i, (A, L, ph) in enumerate(self.rays):
            for sgn in (1, -1):
                ctx.set_source_rgba(0.45, 0.9, 1, 0.75 - i * 0.07); ctx.set_line_width(2.2)
                ctx.move_to(x0, AXY); x = x0
                while x < min(front, W + 10):
                    x += 6; u = (x - x0) / L
                    # asymmetric turning: shallower excursions above the axis than below
                    s = sgn * math.sin(u * math.pi)
                    dy = A * s * (0.75 if s < 0 else 1.25)
                    ctx.line_to(x, AXY + dy)
                ctx.stroke()
        # escaping steep rays hit surface / bed
        for ang in (-0.55, 0.5):
            d = min(1, max(0, (t - 0.8) * 0.6))
            ex = x0 + 900 * d; ey = AXY + math.tan(ang) * 900 * d
            ey_c = min(max(ey, SURF), BED - 5); ex_c = x0 + (ey_c - AXY) / math.tan(ang)
            ctx.set_source_rgba(1, 0.6, 0.45, 0.6); ctx.set_line_width(2); ctx.set_dash([8, 6])
            ctx.move_to(x0, AXY); ctx.line_to(min(ex, ex_c), ey_c if ey != ey_c else ey); ctx.stroke(); ctx.set_dash([])
        a = sstep(self.sent(1)[1], self.sent(1)[1] + 1, t) * (1 - sstep(self.sent(2)[1] + 1.5, self.sent(2)[1] + 2.3, t))
        cairo_text(ctx, "trapped like light in a fibre-optic cable", 980, AXY + 260, 26, (0.75, 0.95, 1), a, anchor='c')
        a2 = sstep(1.5, 2.5, t)
        cairo_text(ctx, "steep rays escape and are absorbed", 760, SURF + 40, 17, (1, 0.7, 0.6), a2 * 0.85)

class S05(Scene):  # WWII position fixing (top-down)
    zoom = (1.0, 1.0)
    RAFT = (1120, 600)
    STATIONS = [(260, 260, "STATION A"), (300, 900, "STATION B"), (1700, 230, "STATION C")]
    SPEED = 340
    def setup(self):
        a, s, c = new_buf()
        g = cairo.RadialGradient(960, 540, 100, 960, 540, 1300); g.add_color_stop_rgb(0, *hexc('#0b2a45')); g.add_color_stop_rgb(1, *hexc('#030c18')); c.set_source(g); c.paint()
        c.set_source_rgba(0.5, 0.8, 1, 0.07); c.set_line_width(1)
        for x in range(0, W, 80): c.move_to(x, 0); c.line_to(x, H); c.stroke()
        for y in range(0, H, 80): c.move_to(0, y); c.line_to(W, y); c.stroke()
        self.static = a
        self.t0 = self.sent(1)[1] - 0.6
        self.items = [Label("WORLD WAR II  ·  U.S. NAVY", "Locating survivors by sound", 0.8, self.T - 0.6, y=80),
                      Stat("SOFAR", "SOund Fixing And Ranging", self.sent(2)[1], self.T - 0.4, x=1180, y=760, size=96)]
    def draw(self, ctx, t):
        rx, ry = self.RAFT
        a = sstep(0.8, 1.8, t)
        ctx.set_source_rgba(1, 0.75, 0.3, a); ctx.rectangle(rx - 14, ry - 8, 28, 16); ctx.fill()
        cairo_text(ctx, "LIFE RAFT", rx, ry + 40, 17, (1, 0.85, 0.6), a, bold=True, anchor='c')
        dt = t - self.t0
        if 0 < dt < 0.8:
            ctx.set_operator(cairo.OPERATOR_ADD); glow(ctx, rx, ry, 90 * (1 - dt), (1, 0.8, 0.4), 0.9 * (1 - dt)); ctx.set_operator(cairo.OPERATOR_OVER)
        if dt > 0:
            r = dt * self.SPEED
            for k in range(3): wavefront(ctx, rx, ry, r - k * 22, 0.6 * (1 - k * 0.3) * max(0, 1 - r / 2000), w=2.5)
        for i, (sx, sy, name) in enumerate(self.STATIONS):
            ctx.set_source_rgba(0.85, 0.95, 1, a); ctx.move_to(sx, sy - 14); ctx.line_to(sx - 12, sy + 9); ctx.line_to(sx + 12, sy + 9); ctx.close_path(); ctx.fill()
            cairo_text(ctx, name, sx, sy + 36, 16, (0.8, 0.9, 1), a, bold=True, anchor='c')
            d = math.dist((sx, sy), (rx, ry)); ta = self.t0 + d / self.SPEED
            hit = sstep(ta, ta + 0.4, t)
            if hit > 0:
                ctx.set_operator(cairo.OPERATOR_ADD); glow(ctx, sx, sy, 50, (0.4, 1, 0.8), 0.7 * (1 - sstep(ta + 0.4, ta + 1.6, t)) + 0.15); ctx.set_operator(cairo.OPERATOR_OVER)
                cairo_text(ctx, f"ARRIVAL {i + 1}", sx, sy - 30, 16, (0.5, 1, 0.85), hit, anchor='c')
        # fix: lines converge after all arrivals
        tl = self.t0 + max(math.dist((sx, sy), (rx, ry)) for sx, sy, _ in self.STATIONS) / self.SPEED + 0.6
        f = sstep(tl, tl + 1.4, t)
        if f > 0:
            ctx.set_source_rgba(0.5, 1, 0.85, 0.8); ctx.set_line_width(2); ctx.set_dash([10, 8])
            for sx, sy, _ in self.STATIONS:
                ctx.move_to(sx, sy); ctx.line_to(lerp(sx, rx, f), lerp(sy, ry, f)); ctx.stroke()
            ctx.set_dash([])
            g = sstep(tl + 1.2, tl + 1.8, t)
            ctx.set_source_rgba(0.5, 1, 0.85, g); ctx.set_line_width(2.5); ctx.arc(rx, ry, 36, 0, TAU); ctx.stroke()
            ctx.move_to(rx - 52, ry); ctx.line_to(rx - 26, ry); ctx.move_to(rx + 26, ry); ctx.line_to(rx + 52, ry)
            ctx.move_to(rx, ry - 52); ctx.line_to(rx, ry - 26); ctx.move_to(rx, ry + 26); ctx.line_to(rx, ry + 52); ctx.stroke()
            cairo_text(ctx, "POSITION FIXED", rx + 60, ry - 50, 20, (0.5, 1, 0.85), g, bold=True)

class S06(Scene):  # SOSUS
    zoom = (1.0, 1.03)
    def setup(self):
        bed = [(0, BED), (900, BED - 10), (1250, zy(2400)), (1500, zy(1100)), (1700, zy(250)), (1760, SURF + 6), (W, SURF + 6)]
        a, c = section_static(seabed=bed)
        # shore building
        c.set_source_rgb(0.12, 0.14, 0.17); c.rectangle(1790, SURF - 60, 90, 66); c.fill(); c.rectangle(1820, SURF - 95, 10, 35); c.fill()
        cairo_text(c, "SHORE STATION", 1835, SURF - 108, 15, (0.8, 0.9, 1), 0.85, bold=True, anchor='c')
        # array cable along slope at ~channel depth
        pts = [(1020, zy(1150)), (1250, zy(1150)), (1420, zy(1150))]
        c.set_source_rgba(0.75, 0.8, 0.85, 0.9); c.set_line_width(2.5)
        c.move_to(1000, zy(1150)); c.line_to(1470, zy(1150)); c.line_to(1500, zy(1100)); c.line_to(1700, zy(250)); c.line_to(1760, SURF + 6); c.line_to(1800, SURF + 4); c.stroke()
        for i in range(14):
            x = 1000 + i * 34; c.set_source_rgb(0.9, 0.95, 1); c.arc(x, zy(1150), 5, 0, TAU); c.fill()
        cairo_text(c, "HYDROPHONE ARRAY", 1230, zy(1150) + 36, 16, (0.8, 0.9, 1), 0.85, bold=True, anchor='c')
        self.static = a; self.snow = Snow(120, 61, size=(0.6, 1.6))
        self.items = [Label("THE COLD WAR  ·  SOSUS", "Secret seafloor listening network  ·  declassified 1991", 0.9, self.T - 0.6, y=80)]
        self.tw = self.sent(2)[1]
    def draw(self, ctx, t):
        self.snow.draw(ctx, t, 4, 0.2); channel_band(ctx, 0.7, 0, 1480)
        sx = -250 + t * 55; sy = AXY + 30
        submarine(ctx, sx, sy, 1.0)
        for k in range(4):
            r = ((t * 0.7 + k / 4) % 1.0) * 900
            wavefront(ctx, sx + 60, sy, r, 0.35 * (1 - r / 900), w=2)
        # whale appears for the "Jezebel Monster" sentence
        wa = sstep(self.tw, self.tw + 1.5, t)
        if wa > 0:
            wx = 420 + (t - self.tw) * 30; wy = zy(1550)
            whale(ctx, wx, wy, 1.1, (0.2, 0.3, 0.4), wa, t=t)
            for k in range(3):
                r = ((t * 0.5 + k / 3) % 1.0) * 700
                wavefront(ctx, wx + 180, wy, r, 0.35 * wa * (1 - r / 700), col=(0.6, 1, 0.75), w=2)
    def overlay(self, frame, ctx, t):
        # LOFARgram panel
        a = sstep(self.sent(1)[1], self.sent(1)[1] + 1, t)
        if a <= 0: return
        x0, y0, w0, h0 = 110, 650, 520, 270
        ctx.set_source_rgba(0, 0.02, 0.05, 0.85 * a); ctx.rectangle(x0 - 20, y0 - 50, w0 + 40, h0 + 110); ctx.fill()
        cairo_text(ctx, "LOFARGRAM  (frequency →, time ↓)", x0, y0 - 18, 17, (0.7, 0.9, 1), a, bold=True)
        r = np.random.default_rng(int(t * 10) // 3)
        ctx.set_source_rgba(0.3, 0.6, 0.7, 0.12 * a)
        for _ in range(500):
            ctx.rectangle(x0 + r.uniform(0, w0), y0 + r.uniform(0, h0), 2, 2)
        ctx.fill()
        for fx in (0.22, 0.47, 0.71):  # steady machinery tones
            ctx.set_source_rgba(0.5, 0.95, 1, 0.8 * a); ctx.set_line_width(2.5); ctx.move_to(x0 + w0 * fx, y0); ctx.line_to(x0 + w0 * fx, y0 + h0); ctx.stroke()
        wa = sstep(self.tw, self.tw + 1.5, t)
        if wa > 0:   # repeating whale pulses scrolling down
            for k in range(5):
                yy = y0 + ((k * 55 + t * 60) % h0)
                ctx.set_source_rgba(0.6, 1, 0.7, 0.85 * a * wa); ctx.set_line_width(4)
                ctx.move_to(x0 + w0 * 0.06, yy); ctx.line_to(x0 + w0 * 0.12, yy + 12); ctx.stroke()
            cairo_text(ctx, "\u201cJezebel Monster\u201d  =  fin & blue whales", x0, y0 + h0 + 34, 19, (0.6, 1, 0.75), a * wa, bold=True)

class S07(Scene):  # whales, Bloop, icequake
    zoom = (1.0, 1.02)
    def setup(self):
        a, c = section_static(); self.static = a
        self.tb = self.sent(1)[1] - 0.3; self.ti = self.sent(3)[1] - 0.3
        self.items = [Label("THE BLOOP  ·  1997", "Recorded by NOAA hydrophones in the Pacific", self.tb + 0.5, self.ti + 0.3, y=80),
                      Label("AN ICEQUAKE", "NOAA: consistent with Antarctic ice cracking", self.ti + 0.8, self.T - 0.6, y=80)]
        r = np.random.default_rng(71); self.noise = [(r.uniform(0, 1), r.uniform(0, 1), r.uniform(0.05, 0.25)) for _ in range(900)]
    def draw(self, ctx, t):
        wa = 1 - sstep(self.tb, self.tb + 1.0, t)
        if wa > 0:
            channel_band(ctx, 0.7 * wa)
            for i, (x0, fl) in enumerate(((380, False), (1500, True))):
                wy = AXY + 40 + 20 * math.sin(t * 0.4 + i)
                whale(ctx, x0 + (t * 25 if not fl else -t * 25), wy, 1.0, (0.22, 0.32, 0.42), wa, flip=fl, t=t)
            for k in range(4):
                r = ((t * 0.35 + k / 4) % 1.0) * 1100
                wavefront(ctx, 560 + t * 25, AXY + 40, r, 0.4 * wa * (1 - r / 1100), col=(0.6, 1, 0.75), w=2, a0=-0.3, a1=0.3)
        sa = sstep(self.tb, self.tb + 1.0, t) * (1 - sstep(self.ti, self.ti + 1.0, t))
        if sa > 0:
            x0, y0, w0, h0 = 260, 220, 1400, 700
            ctx.set_source_rgba(0.0, 0.015, 0.035, 0.92 * sa); ctx.rectangle(x0 - 40, y0 - 40, w0 + 80, h0 + 110); ctx.fill()
            for (u, v, a) in self.noise:
                ctx.set_source_rgba(0.25, 0.5, 0.75, a * sa); ctx.rectangle(x0 + u * w0, y0 + v * h0, 3, 3); ctx.fill()
            prog = sstep(self.tb + 0.6, self.tb + 6.0, t)
            ctx.set_operator(cairo.OPERATOR_ADD)
            for wdt, al in ((40, 0.10), (18, 0.25), (6, 0.8)):
                ctx.set_source_rgba(1.0, 0.65, 0.3, al * sa); ctx.set_line_width(wdt)
                ctx.move_to(x0 + 30, y0 + h0 * 0.86)
                n = int(80 * prog)
                for i in range(1, n + 1):
                    u = i / 80; ctx.line_to(x0 + 30 + u * (w0 - 60), y0 + h0 * (0.86 - 0.55 * u ** 1.6))
                if n: ctx.stroke()
                else: ctx.new_path()
            ctx.set_operator(cairo.OPERATOR_OVER)
            cairo_text(ctx, "TIME  (about one minute)  →", x0 + w0, y0 + h0 + 40, 18, (0.75, 0.9, 1), sa, bold=True, anchor='r')
            ctx.save(); ctx.translate(x0 - 14, y0 + h0); ctx.rotate(-math.pi / 2)
            cairo_text(ctx, "FREQUENCY  (very low)  →", 0, 0, 18, (0.75, 0.9, 1), sa, bold=True); ctx.restore()
            cairo_text(ctx, "Detected by sensors thousands of kilometres apart", x0 + 20, y0 + 40, 20, (0.85, 0.92, 1), sa * sstep(self.tb + 3, self.tb + 4, t))
        ia = sstep(self.ti, self.ti + 1.0, t)
        if ia > 0:
            # ice shelf cross-section (most of the ice sits below the waterline)
            tt = t - self.ti
            def ice_fill(alpha):
                g = cairo.LinearGradient(0, SURF - 80, 0, SURF + 480)
                g.add_color_stop_rgba(0, 0.95, 0.98, 1.0, alpha); g.add_color_stop_rgba(0.14, 0.88, 0.95, 1.0, alpha)
                g.add_color_stop_rgba(0.16, 0.55, 0.78, 0.92, alpha * 0.9); g.add_color_stop_rgba(1, 0.20, 0.42, 0.6, alpha * 0.85)
                ctx.set_source(g)
            ctx.move_to(W, SURF - 70); ctx.line_to(1110, SURF - 70)
            for i, yy in enumerate(range(SURF - 30, SURF + 440, 45)): ctx.line_to(1080 + (14 if i % 2 else -6), yy)
            ctx.line_to(1150, SURF + 470); ctx.line_to(W, SURF + 500); ctx.close_path(); ice_fill(ia); ctx.fill()
            br = sstep(2.0, 4.5, tt)
            ctx.save(); ctx.translate(1070, SURF + 250); ctx.rotate(-0.30 * br); ctx.translate(-200 * br, 25 * br)
            ctx.move_to(0, -320); ctx.line_to(-150, -320); ctx.line_to(-170, -150); ctx.line_to(-160, 40); ctx.line_to(-120, 180); ctx.line_to(-10, 200); ctx.close_path()
            ctx.translate(0, -250); ice_fill(ia); ctx.translate(0, 250); ctx.fill()
            ctx.restore()
            crack = sstep(0.5, 2.2, tt)
            ctx.set_source_rgba(0.2, 0.35, 0.5, ia); ctx.set_line_width(4); ctx.move_to(1075, SURF - 90)
            for i in range(1, 9):
                if i / 8 > crack: break
                ctx.line_to(1075 + (12 if i % 2 else -10), SURF - 90 + i * 60)
            ctx.stroke()
            if tt > 2.0:
                for k in range(4):
                    r = ((tt - 2.0) * 0.45 + k / 4) % 1.0 * 1100
                    wavefront(ctx, 1040, AXY, r, 0.55 * ia * (1 - r / 1100), col=(1, 0.75, 0.45), w=2.5, a0=math.pi - 0.5, a1=math.pi + 0.5)

class S08(Scene):  # Heard Island
    zoom = (1.0, 1.02)
    SRC = (-53.1, 73.5)
    RX = [("Christmas Island", -10.5, 105.7), ("Ascension Island", -7.9, -14.4), ("Krylov Seamount", 17.5, -30.0), ("Hawaii", 21.3, -157.9), ("California", 36.6, -122.4)]
    def setup(self):
        self.P = MapProj(-180, 180, -80, 85, 0, W, 60, 60 + W * 165 / 360)
        a, c = map_static(self.P); self.static = a; self.land_layer = None
        self.ring_t = (self.sent(1)[1], self.sent(2)[2])
        self.items = [Label("1991  ·  HEARD ISLAND FEASIBILITY TEST", "A 57 Hz signal transmitted from the southern Indian Ocean", 0.9, self.sent(3)[1] + 0.4, y=70),
                      Stat("+4.6 m/s", "faster sound for every 1 °C of warming", self.sent(3)[1] + 0.2, self.T - 0.4, x=110, y=640, size=96, cap2="Travel time becomes an ocean thermometer")]
    def draw(self, ctx, t):
        u = sstep(*self.ring_t, t); theta_max = math.radians(120) * u
        sx, sy = self.P(self.SRC[1], self.SRC[0])
        for k in range(5):
            th = theta_max - k * math.radians(9)
            if th <= 0.02: continue
            lon, lat = small_circle(self.SRC[0], self.SRC[1], th, 540)
            xs, ys = self.P(lon, lat)
            ctx.set_source_rgba(0.45, 0.9, 1, 0.55 * (1 - k * 0.18)); ctx.set_line_width(2.4)
            first = True
            for i in range(len(xs)):
                if not first and abs(xs[i] - xs[i - 1]) > W / 2: first = True
                if first: ctx.move_to(xs[i], ys[i]); first = False
                else: ctx.line_to(xs[i], ys[i])
            ctx.stroke()
        # land drawn on top so rings show only over water
        draw_land(ctx, self.P)
        dot(ctx, sx, sy, 8, (1, 0.8, 0.45)); cairo_text(ctx, "HEARD ISLAND", sx + 16, sy + 30, 17, (1, 0.85, 0.6), 1, bold=True)
        for name, la, lo in self.RX:
            d = gc_dist(self.SRC[0], self.SRC[1], la, lo); hit = sstep(d - 0.02, d + 0.06, theta_max)
            x, y = self.P(lo, la)
            dot(ctx, x, y, 6, (0.5, 1, 0.8) if hit > 0.5 else (0.6, 0.7, 0.8), 0.5 + 0.5 * hit, halo=hit > 0.5)
            lab = name + (f"  ·  {d * 6371:,.0f} km" if name == "Krylov Seamount" else "")
            cairo_text(ctx, lab, x + 12, y - 12, 16, (0.7, 1, 0.85), hit)

class S09(Scene):  # ARA San Juan
    zoom = (1.0, 1.02)
    EV = (-46.12, -59.69); ST = [("HA10  ASCENSION ISLAND", -7.9, -14.4), ("HA04  CROZET ISLANDS", -46.4, 51.8)]
    def setup(self):
        lon0, lon1, lat0, lat1 = -82, 66, -64, 10
        self.P = MapProj(lon0, lon1, lat0, lat1, 40, W - 40, 150, 150 + (W - 80) * (lat1 - lat0) / (lon1 - lon0))
        a, c = map_static(self.P, grid=10); draw_land(c, self.P); self.static = a
        self.tsig = self.sent(1)[1]; self.tfound = self.sent(2)[1]
        self.items = [Label("NOVEMBER 2017  ·  SOUTH ATLANTIC", "CTBTO hydroacoustic stations record an unusual signal", 0.9, self.T - 0.6, y=40),
                      Stat("11", "hydroacoustic stations in the global monitoring network", 1.2, self.tsig + 0.4, x=1180, y=200, size=96, cap2="Source: CTBTO")]
        self.mem = text_img("In memory of the 44 crew of the ARA San Juan", "Light", 26, color=(210, 225, 240), spacing=1)
    def draw(self, ctx, t):
        ex, ey = self.P(self.EV[1], self.EV[0])
        for i, (name, la, lo) in enumerate(self.ST):
            x, y = self.P(lo, la); dot(ctx, x, y, 7, (0.6, 0.9, 1))
            cairo_text(ctx, name, x + 14, y - 14, 16, (0.75, 0.92, 1), 1, bold=True)
            u = sstep(self.tsig + 0.5, self.tsig + 3.5, t)
            if u > 0:
                ctx.set_source_rgba(1, 0.75, 0.4, 0.7); ctx.set_line_width(2); ctx.set_dash([8, 6])
                ctx.move_to(ex, ey); ctx.line_to(lerp(ex, x, u), lerp(ey, y, u)); ctx.stroke(); ctx.set_dash([])
                if u < 1:
                    dot(ctx, lerp(ex, x, u), lerp(ey, y, u), 5, (1, 0.8, 0.5))
        sa = sstep(self.tsig, self.tsig + 0.8, t)
        if sa > 0:
            pul = (t * 0.8) % 1.0
            wavefront(ctx, ex, ey, 10 + 60 * pul, sa * (1 - pul), col=(1, 0.75, 0.4), w=2)
            dot(ctx, ex, ey, 7, (1, 0.75, 0.4), sa)
            cairo_text(ctx, "Signal  ·  15 Nov 2017", ex + 18, ey - 18, 17, (1, 0.85, 0.6), sa, bold=True)
        fa = sstep(self.tfound, self.tfound + 1.0, t)
        if fa > 0:
            ctx.set_source_rgba(0.5, 1, 0.8, fa); ctx.set_line_width(2); ctx.arc(ex, ey, 22, 0, TAU); ctx.stroke()
            cairo_text(ctx, "Found  ·  17 Nov 2018", ex + 18, ey + 34, 17, (0.6, 1, 0.85), fa, bold=True)
            cairo_text(ctx, "<20 km from the signal  ·  ~900 m deep", ex + 18, ey + 58, 16, (0.8, 0.95, 0.9), fa)
    def overlay(self, frame, ctx, t):
        ma = sstep(self.sent(3)[1], self.sent(3)[1] + 1.2, t) * (1 - sstep(self.T - 0.8, self.T - 0.2, t))
        blend(frame, self.mem, (W - self.mem.shape[1]) // 2, H - 90, ma)

class S10(Scene):  # close + outro
    zoom = (1.0, 1.05)
    def setup(self):
        a, c = section_static(); self.static = a
        r = np.random.default_rng(101); self.src = [(r.uniform(80, 1840), r.uniform(-120, 160), r.uniform(0, 5), r.integers(0, 3)) for _ in range(9)]
        self.vo_end = self.lead + self.p['vo']
        self.t1 = text_img("THE SOUND HIGHWAY", "ExtraLight", 110, spacing=22, display=True)
        self.t2 = text_img("WE ONLY HAD TO LEARN HOW TO LISTEN", "Light", 30, color=(200, 230, 245), spacing=8)
        self.sub = text_img("SUBSCRIBE FOR MORE", "SemiBold", 30, spacing=8)
        self.thx = text_img("Thanks for watching", "Light", 30, color=(200, 225, 240), spacing=2)
        self.ts = self.sent(2)[1]; self.tsub = self.sent(3)[1]
    def draw(self, ctx, t):
        channel_band(ctx, 1.0)
        cols = [(0.6, 1, 0.75), (0.45, 0.9, 1), (1, 0.75, 0.45)]
        for x, dy, ph, ci in self.src:
            dt = (t + ph) % 5.0; r = dt * 220
            wavefront(ctx, x, AXY + dy * 0.3, r, 0.45 * (1 - dt / 5), col=cols[ci], w=2, a0=-0.3, a1=0.3)
            wavefront(ctx, x, AXY + dy * 0.3, r, 0.45 * (1 - dt / 5), col=cols[ci], w=2, a0=math.pi - 0.3, a1=math.pi + 0.3)
            dot(ctx, x, AXY + dy * 0.3, 4, cols[ci], 0.7)
    def overlay(self, frame, ctx, t):
        ctx.set_source_rgba(0, 0.02, 0.05, 0.55 * sstep(self.ts, self.ts + 1.2, t)); ctx.rectangle(0, 470, W, 470); ctx.fill()
        a = sstep(self.ts, self.ts + 1.2, t)
        blend(frame, self.t1, (W - self.t1.shape[1]) // 2 + 10, 520, a)
        blend(frame, self.t2, (W - self.t2.shape[1]) // 2 + 4, 520 + self.t1.shape[0] + 30, sstep(self.ts + 0.5, self.ts + 1.5, t))
        b = sstep(self.tsub, self.tsub + 0.8, t)
        if b > 0:
            pw, ph = self.sub.shape[1] + 70, 74; px, py = (W - pw) // 2, 760
            ctx.set_source_rgba(0.85, 0.12, 0.12, 0.92 * b); r = ph / 2
            ctx.new_path(); ctx.arc(px + r, py + r, r, math.pi / 2, 3 * math.pi / 2); ctx.arc(px + pw - r, py + r, r, -math.pi / 2, math.pi / 2); ctx.close_path(); ctx.fill()
            blend(frame, self.sub, px + 35, py + (ph - self.sub.shape[0]) // 2, b)
        blend(frame, self.thx, (W - self.thx.shape[1]) // 2, 870, sstep(self.vo_end + 0.5, self.vo_end + 1.8, t))
        R.draw_brand(frame, t, self.vo_end + 1.0, 950)

CLASSES = dict(s01_open=S01, s02_title=S02, s03_physics=S03, s04_channel=S04, s05_ww2=S05, s06_sosus=S06,
               s07_bloop=S07, s08_heard=S08, s09_sanjuan=S09, s10_close=S10)
R.CLASSES.update(CLASSES)

def render_scene(p, out):
    r = R.Renderer(p); n = int(round(p['T'] * FPS)); tmp = out.replace('.mp4', '.tmp.mp4')
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), tmp]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n): pr.stdin.write(r.frame(i / FPS).tobytes())
    pr.stdin.close(); rc = pr.wait()
    if rc == 0: os.replace(tmp, out)
    return rc

if __name__ == '__main__':
    os.chdir(HERE); plan = scene_plan(); mode = sys.argv[1]
    if mode == 'plan':
        for p in plan: print(p['sid'], round(p['start'], 2), p['T'])
        print('total', round(sum(p['T'] for p in plan), 2))
    elif mode == 'still':
        p = next(q for q in plan if q['sid'] == sys.argv[2]); r = R.Renderer(p); os.makedirs('stills', exist_ok=True)
        for ts in sys.argv[3:]:
            f = r.frame(float(ts)); cv2.imwrite(f"stills/{p['sid']}_{ts}.jpg", f[..., :3], [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif mode == 'scene':
        os.makedirs('scenes', exist_ok=True)
        import time
        for sid in sys.argv[2:]:
            p = next(q for q in plan if q['sid'] == sid); t0 = time.time()
            print(sid, 'rc', render_scene(p, f"scenes/{sid}.mp4"), round(time.time() - t0, 1), 's', flush=True)
