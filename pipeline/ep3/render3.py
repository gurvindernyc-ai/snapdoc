import sys, os, math, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, '/home/claude'); sys.path.insert(0, '/home/claude/sofar')
import render as R
import render2 as R2
from render import (W, H, FPS, TAU, sstep, lerp, hexc, glow, ellipse, new_buf, text_img, blend, Label, Stat, Snow, water_bg, seafloor_static)
from render2 import MapProj, land_polys, dot, cairo_text
import numpy as np, cv2, cairocffi as cairo, soundfile as sf
import importlib.util as _iu
_sp = _iu.spec_from_file_location('ep3_script', os.path.join(HERE, 'script.py')); _m = _iu.module_from_spec(_sp); _sp.loader.exec_module(_m)
SCENES = _m.SCENES
LEAD, TAIL, OUTRO = 0.8, 1.0, 8.0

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

class Scene(R.Scene):
    hud = False
    def __init__(self, p): R.Scene.__init__(self, dict(p))

def fendouzhe(ctx, x, y, s, t):
    ctx.set_operator(cairo.OPERATOR_ADD)
    for bx in (-70, 70):
        g = cairo.LinearGradient(x, y + 40 * s, x, y + 800 * s); g.add_color_stop_rgba(0, 0.75, 0.88, 0.95, 0.22); g.add_color_stop_rgba(1, 0.75, 0.88, 0.95, 0)
        ctx.set_source(g); ctx.move_to(x + bx * s - 8, y + 40 * s); ctx.line_to(x + bx * s + 8, y + 40 * s)
        ctx.line_to(x + bx * s * 3 + 240 * s, y + 800 * s); ctx.line_to(x + bx * s * 3 - 240 * s, y + 800 * s); ctx.close_path(); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_OVER)
    # hull: rounded body, light grey-green, with darker lower half
    r = 60 * s; x0, x1, y0, y1 = x - 200 * s, x + 200 * s, y - 70 * s, y + 50 * s
    ctx.new_path(); ctx.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi); ctx.arc(x1 - r, y0 + r, r, 1.5 * math.pi, 2 * math.pi)
    ctx.arc(x1 - r * 0.6, y1 - r * 0.6, r * 0.6, 0, 0.5 * math.pi); ctx.arc(x0 + r * 0.6, y1 - r * 0.6, r * 0.6, 0.5 * math.pi, math.pi); ctx.close_path()
    g = cairo.LinearGradient(0, y0, 0, y1); g.add_color_stop_rgb(0, 0.72, 0.78, 0.76); g.add_color_stop_rgb(0.55, 0.45, 0.52, 0.52); g.add_color_stop_rgb(1, 0.12, 0.15, 0.17)
    ctx.set_source(g); ctx.fill()
    ctx.set_source_rgb(0.85, 0.35, 0.15); ctx.rectangle(x - 200 * s, y - 8 * s, 400 * s, 7 * s); ctx.fill()  # stripe
    ctx.set_source_rgb(0.2, 0.24, 0.27); ctx.rectangle(x + 200 * s, y - 30 * s, 22 * s, 50 * s); ctx.fill()  # thruster
    for k in range(3):
        a = t * 8 + k * TAU / 3; ctx.set_source_rgba(0.5, 0.55, 0.6, 0.8)
        ctx.move_to(x + 222 * s, y - 5 * s); ctx.line_to(x + 222 * s + 30 * s * math.cos(a) * 0.3, y - 5 * s + 30 * s * math.sin(a)); ctx.set_line_width(4 * s); ctx.stroke()
    ctx.set_operator(cairo.OPERATOR_ADD)
    glow(ctx, x - 150 * s, y + 10 * s, 18 * s, (1, 0.85, 0.6), 0.9, core=0.3)  # viewport
    for bx in (-70, 70): glow(ctx, x + bx * s, y + 48 * s, 28 * s, (0.9, 0.95, 1), 0.85, core=0.2)
    ctx.set_operator(cairo.OPERATOR_OVER)

def tube_worm_field(c, r, x0, x1, ybase, n, hmin, hmax, wscale=1.0):
    tubes = []
    for _ in range(n):
        tx = r.uniform(x0, x1); th = r.uniform(hmin, hmax); ty = ybase + r.uniform(-6, 30); bend = r.uniform(-20, 20)
        c.move_to(tx, ty); c.curve_to(tx + bend * 0.2, ty - th * 0.4, tx + bend * 0.7, ty - th * 0.8, tx + bend, ty - th)
        c.set_source_rgba(0.82, 0.80, 0.72, 0.95); c.set_line_width(r.uniform(3, 6) * wscale); c.stroke()
        tubes.append((tx + bend, ty - th, r.uniform(5, 8) * wscale, r.uniform(0, TAU)))
    return tubes

def draw_plumes(ctx, tubes, t):
    for (x, y, rr, ph) in tubes:
        sx = x + 3 * math.sin(t * 1.6 + ph)
        ctx.set_source_rgba(0.85, 0.08, 0.10, 0.95); ellipse(ctx, sx, y - rr * 0.6, rr * 0.8, rr * 1.2); ctx.fill()
        ctx.set_source_rgba(1, 0.4, 0.35, 0.55); ellipse(ctx, sx - rr * 0.2, y - rr, rr * 0.3, rr * 0.5); ctx.fill()

class S01(Scene):
    hud = True; zoom = (1.0, 1.05)
    def setup(self): self.snow = Snow(220, 301)
    def depth(self, t): return lerp(5000, 6400, t / self.T)
    def draw(self, ctx, t):
        water_bg(ctx, self.depth(t)); self.snow.draw(ctx, t, 30, 0.3)
        fendouzhe(ctx, 900, 330 + 14 * t, 1.0, t)

class S02(Scene):
    zoom = (1.0, 1.03)
    def setup(self):
        a, s, c = new_buf()
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#030b17')); g.add_color_stop_rgb(1, *hexc('#000204')); c.set_source(g); c.paint()
        r = np.random.default_rng(302)
        for side in (0, 1):  # trench walls
            pts = []
            for k in range(21):
                y = -20 + k * 57; xw = 120 + 380 * (k / 20) ** 0.8 + r.uniform(-30, 30)
                pts.append((xw if side == 0 else W - xw, y))
            c.move_to(0 if side == 0 else W, -20)
            for p in pts: c.line_to(*p)
            c.line_to(0 if side == 0 else W, H + 20); c.close_path()
            g = cairo.LinearGradient(0 if side == 0 else W, 0, 600 if side == 0 else W - 600, 0)
            g.add_color_stop_rgb(0, 0.02, 0.03, 0.04); g.add_color_stop_rgb(1, 0.08, 0.10, 0.12)
            c.set_source(g); c.fill()
        self.static = a; self.snow = Snow(200, 303)
        self.title = text_img("LIFE AT THE BOTTOM", "ExtraLight", 112, spacing=22, display=True)
        self.t2 = text_img("OF THE WORLD", "ExtraLight", 112, spacing=22, display=True)
        self.sub = text_img("NEW DISCOVERIES FROM THE HADAL ZONE", "Regular", 26, color=(200, 230, 245), spacing=8)
    def draw(self, ctx, t): self.snow.draw(ctx, t, 20, 0.25)
    def overlay(self, frame, ctx, t):
        a = sstep(1.6, 2.8, t) * (1 - sstep(self.T - 0.9, self.T - 0.2, t))
        blend(frame, self.title, (W - self.title.shape[1]) // 2 + 11, 380, a)
        blend(frame, self.t2, (W - self.t2.shape[1]) // 2 + 11, 380 + self.title.shape[0] + 10, a)
        a2 = sstep(2.4, 3.4, t) * (1 - sstep(self.T - 0.9, self.T - 0.2, t))
        y = 380 + 2 * self.title.shape[0] + 70
        blend(frame, self.sub, (W - self.sub.shape[1]) // 2, y, a2)

class S03(Scene):  # subduction cross-section
    zoom = (1.0, 1.0)
    SY = 230
    def y(self, d): return self.SY + d / 11000 * 700
    def setup(self):
        a, s, c = new_buf()
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#04172b')); g.add_color_stop_rgb(1, *hexc('#01060d')); c.set_source(g); c.paint()
        c.set_source_rgba(1, 1, 1, 0.045)
        for x in range(0, W, 60): c.move_to(x, 0); c.line_to(x, H); c.stroke()
        for yy in range(0, H, 60): c.move_to(0, yy); c.line_to(W, yy); c.stroke()
        # water
        c.set_source_rgba(0.1, 0.4, 0.65, 0.35); c.rectangle(0, self.SY, W, self.y(11000) - self.SY + 40); c.fill()
        c.set_source_rgba(0.6, 0.9, 1, 0.8); c.set_line_width(2); c.move_to(0, self.SY); c.line_to(W, self.SY); c.stroke()
        # hadal band
        c.set_source_rgba(0.9, 0.5, 0.3, 0.10); c.rectangle(0, self.y(6000), W, self.y(11000) - self.y(6000)); c.fill()
        c.set_source_rgba(1, 0.6, 0.4, 0.6); c.set_dash([10, 8]); c.move_to(0, self.y(6000)); c.line_to(W, self.y(6000)); c.stroke(); c.set_dash([])
        c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(18)
        for d in range(0, 11001, 2000):
            c.set_source_rgba(0.8, 0.9, 1, 0.7); c.move_to(30, self.y(d) + 6); c.show_text(f"{d:,} m")
        self.static = a
        self.items = [Stat("<0.001%", "of the deep seafloor has ever been seen directly", self.sent(2)[1], self.T - 0.4, x=940, y=40, size=84, cap2="Source: Scientific American, 2026")]
        self.hz = text_img("HADAL ZONE  ·  6,000 – 11,000 m", "SemiBold", 26, color=(255, 190, 150), spacing=4)
    def draw(self, ctx, t):
        sh = (t * 14) % 60   # plate motion
        # overriding plate (right) and subducting plate (left, dipping under)
        ctx.move_to(0, self.y(4200)); ctx.line_to(820, self.y(5200)); ctx.line_to(930, self.y(10500)); ctx.line_to(980, self.y(10900))
        ctx.line_to(1700, H + 200); ctx.line_to(0, H + 200); ctx.close_path()
        g = cairo.LinearGradient(0, self.y(4000), 0, H); g.add_color_stop_rgb(0, 0.22, 0.24, 0.27); g.add_color_stop_rgb(1, 0.08, 0.09, 0.1)
        ctx.set_source(g); ctx.fill()
        ctx.move_to(1000, self.y(10800)); ctx.line_to(1120, self.y(7000)); ctx.line_to(1300, self.y(3500)); ctx.line_to(1600, self.y(1500)); ctx.line_to(W, self.y(800)); ctx.line_to(W, H); ctx.line_to(1700, H); ctx.close_path()
        g = cairo.LinearGradient(1000, 0, W, 0); g.add_color_stop_rgb(0, 0.30, 0.24, 0.20); g.add_color_stop_rgb(1, 0.14, 0.11, 0.09)
        ctx.set_source(g); ctx.fill()
        # motion arrows on subducting plate
        ctx.set_source_rgba(1, 1, 1, 0.55); ctx.set_line_width(3)
        for k in range(5):
            x = 120 + k * 150 + sh; y = self.y(4200) + (x / 820) * (self.y(5200) - self.y(4200)) + 50
            ctx.move_to(x - 30, y - 3); ctx.line_to(x + 30, y + 3); ctx.stroke()
            ctx.move_to(x + 30, y + 3); ctx.line_to(x + 16, y - 8); ctx.stroke(); ctx.move_to(x + 30, y + 3); ctx.line_to(x + 18, y + 14); ctx.stroke()
        a = sstep(self.sent(0)[1], self.sent(0)[1] + 1, t)
        cairo_text(ctx, "OCEAN PLATE", 260, self.y(4200) + 330, 22, (0.85, 0.9, 1), a, bold=True)
        cairo_text(ctx, "SLIDES BENEATH", 260, self.y(4200) + 360, 18, (0.75, 0.85, 0.95), a)
        cairo_text(ctx, "TRENCH", 960, self.y(10900) - 20, 22, (1, 0.75, 0.55), sstep(self.sent(1)[1], self.sent(1)[1] + 1, t), bold=True, anchor='c')
    def overlay(self, frame, ctx, t):
        blend(frame, self.hz, 110, int(self.y(6000)) + 16, sstep(self.sent(0)[1], self.sent(0)[1] + 1.0, t))

class S04(Scene):  # map of the expedition
    zoom = (1.0, 1.03)
    KK = [(41.5, 144.5), (44.0, 149.5), (47.0, 154.0), (50.0, 158.5), (53.0, 161.5), (55.5, 164.5)]
    AL = [(55.6, 165.8), (54.2, 170.0), (52.7, 175.0), (51.4, 180.0), (51.0, 185.0), (51.3, 190.0)]
    def setup(self):
        self.P = MapProj(120, 215, 30, 66, 40, W - 40, 150, 150 + (W - 80) * 36 / 95)
        a, s, c = new_buf()
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#06182b')); g.add_color_stop_rgb(1, *hexc('#020a15')); c.set_source(g); c.paint()
        c.set_source_rgba(0.5, 0.75, 1, 0.08)
        for lon in range(120, 216, 10):
            x, _ = self.P(lon, 0); c.move_to(x, 0); c.line_to(x, H); c.stroke()
        for lat in range(30, 70, 10):
            _, y = self.P(0, lat); c.move_to(0, y); c.line_to(W, y); c.stroke()
        for poly in land_polys():
            lon = poly[:, 0].copy()
            if lon.max() < 0: lon = lon + 360
            if lon.max() < 100: continue
            xs, ys = self.P(lon, poly[:, 1]); c.move_to(xs[0], ys[0])
            for x, y in zip(xs[1:], ys[1:]): c.line_to(x, y)
            c.close_path()
        c.set_source_rgb(0.10, 0.13, 0.17); c.fill_preserve(); c.set_source_rgba(0.35, 0.55, 0.7, 0.5); c.set_line_width(1); c.stroke()
        for name, lon, lat in (("JAPAN", 139, 37), ("KAMCHATKA", 159, 57.5), ("RUSSIA", 145, 62), ("ALASKA", 205, 62), ("PACIFIC OCEAN", 170, 40)):
            x, y = self.P(lon, lat); cairo_text(c, name, x, y, 20, (0.6, 0.72, 0.85), 0.8, bold=True, anchor='c')
        self.static = a
        self.items = [Label("THE EXPEDITION", "Crewed submersible Fendouzhe  ·  northwest Pacific", 0.8, self.T - 0.6, y=60),
                      Stat("23 dives", "with scientists on board  ·  life found on 19", self.sent(1)[1], self.T - 0.4, x=1040, y=650, size=90)]
    def draw(self, ctx, t):
        u = sstep(0.8, 5.0, t)
        for pts, name, lab in ((self.KK, "KURIL–KAMCHATKA TRENCH", (151, 44.5)), (self.AL, "ALEUTIAN TRENCH", (176, 49.5))):
            xy = [self.P(lo, la) for la, lo in pts]; n = max(2, int(len(xy) * u + 0.999))
            for wdt, al in ((14, 0.12), (6, 0.35), (2.5, 0.95)):
                ctx.set_source_rgba(1, 0.6, 0.35, al); ctx.set_line_width(wdt); ctx.move_to(*xy[0])
                for p in xy[1:n]: ctx.line_to(*p)
                ctx.stroke()
            x, y = self.P(*lab); cairo_text(ctx, name, x, y, 18, (1, 0.8, 0.6), sstep(2, 3, t), bold=True, anchor='c')
        # dive markers along the trenches
        r = np.random.default_rng(304); allp = self.KK + self.AL
        for i in range(23):
            k = r.uniform(0, len(allp) - 1.001); j = int(k); f = k - j
            la = lerp(allp[j][0], allp[j + 1][0], f); lo = lerp(allp[j][1], allp[j + 1][1], f)
            ts = self.sent(1)[1] + i * 0.18
            if t > ts:
                x, y = self.P(lo, la); found = i < 19
                dot(ctx, x, y, 5, (0.5, 1, 0.8) if found and t > self.sent(2)[1] else (1, 1, 1), 0.9, halo=found and t > self.sent(2)[1])

class S05(Scene):  # the colonies
    zoom = (1.0, 1.07)
    def setup(self):
        a, c = seafloor_static(305, light_x=960, horizon=560, lit=1.0, warm=(0.6, 0.58, 0.55))
        r = np.random.default_rng(306)
        for _ in range(420):  # clam beds
            x = r.uniform(250, 1700); y = r.uniform(760, 1040); l = math.exp(-(((x - 960) / 700) ** 2))
            c.set_source_rgba(0.85, 0.85, 0.8, 0.35 + 0.55 * l); ellipse(c, x, y, r.uniform(7, 13), r.uniform(3, 6)); c.fill()
        self.tubes = tube_worm_field(c, r, 300, 1650, 820, 260, 40, 170)
        self.static = a; self.snow = Snow(150, 307)
        self.items = [Stat("5,000", "animals in a single square metre", self.sent(1)[1], self.sent(2)[1] + 0.3, x=110, y=150, size=100),
                      Stat("2,500 km", "of trench  ·  5,800 – 9,533 m deep", self.sent(2)[1] + 0.3, self.T - 0.4, x=110, y=150, size=100)]
    def draw(self, ctx, t):
        draw_plumes(ctx, self.tubes, t); self.snow.draw(ctx, t, 12, 0.3, col=(0.85, 0.85, 0.82))

class S06(Scene):  # chemosynthesis diagram
    zoom = (1.0, 1.0)
    def setup(self):
        a, s, c = new_buf()
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#030c18')); g.add_color_stop_rgb(1, *hexc('#01040a')); c.set_source(g); c.paint()
        c.move_to(0, 640); c.line_to(W, 620); c.line_to(W, H); c.line_to(0, H); c.close_path()
        g = cairo.LinearGradient(0, 620, 0, H); g.add_color_stop_rgb(0, 0.16, 0.15, 0.14); g.add_color_stop_rgb(1, 0.05, 0.05, 0.05); c.set_source(g); c.fill()
        # fault crack
        c.set_source_rgb(0.02, 0.02, 0.02); c.set_line_width(10)
        c.move_to(980, H); c.line_to(960, 950); c.line_to(1000, 830); c.line_to(965, 720); c.line_to(985, 632); c.stroke()
        r = np.random.default_rng(308)
        for _ in range(500):  # microbial mat
            x = r.normal(980, 160); y = r.uniform(622, 650); c.set_source_rgba(0.95, 0.95, 0.9, r.uniform(0.2, 0.7)); c.arc(x, y, r.uniform(1, 3), 0, TAU); c.fill()
        self.tubes = tube_worm_field(c, r, 760, 1200, 632, 70, 50, 150)
        # sun crossed out
        cx, cy = 1700, 170
        c.set_source_rgba(1, 0.85, 0.4, 0.8); c.arc(cx, cy, 34, 0, TAU); c.fill()
        c.set_line_width(4)
        for k in range(8):
            ang = k * TAU / 8; c.move_to(cx + 46 * math.cos(ang), cy + 46 * math.sin(ang)); c.line_to(cx + 62 * math.cos(ang), cy + 62 * math.sin(ang)); c.stroke()
        c.set_source_rgba(1, 0.3, 0.3, 0.95); c.set_line_width(8); c.move_to(cx - 70, cy + 70); c.line_to(cx + 70, cy - 70); c.stroke()
        cairo_text(c, "NO SUNLIGHT", cx, cy + 110, 20, (1, 0.8, 0.8), 0.9, bold=True, anchor='c')
        self.static = a
        self.l1 = text_img("METHANE  +  HYDROGEN SULFIDE", "SemiBold", 30, color=(255, 205, 140), spacing=3)
        self.l2 = text_img("MICROBES", "SemiBold", 30, color=(230, 235, 230), spacing=4)
        self.l3 = text_img("TUBE WORMS  ·  CLAMS", "SemiBold", 30, color=(255, 150, 150), spacing=4)
        self.l4 = text_img("CHEMOSYNTHESIS", "ExtraLight", 96, display=True)
    def draw(self, ctx, t):
        draw_plumes(ctx, self.tubes, t)
        a = sstep(self.sent(1)[1], self.sent(1)[1] + 1, t)
        if a > 0:   # bubbles of seeping fluid rising from the fault
            for k in range(40):
                age = (t * 0.25 + k / 40) % 1.0; x = 980 + 30 * math.sin(k * 2.1 + age * 6); y = 640 - age * 420
                ctx.set_source_rgba(1, 0.8, 0.5, a * 0.7 * (1 - age)); ctx.set_line_width(1.5); ctx.arc(x, y, 3 + 6 * age, 0, TAU); ctx.stroke()
    def overlay(self, frame, ctx, t):
        s1, s2, s3 = self.sent(1)[1], self.sent(2)[1], self.sent(3)[1]
        blend(frame, self.l1, 1300, 300, sstep(s1, s1 + 1, t))
        a2 = sstep(s2, s2 + 1, t); blend(frame, self.l2, 1300, 400, a2)
        a3 = sstep(s2 + 2.0, s2 + 3.0, t); blend(frame, self.l3, 1300, 500, a3)
        ctx.set_source_rgba(1, 1, 1, 0.6); ctx.set_line_width(2)
        for (y0, y1, a) in ((345, 395, a2), (445, 495, a3)):
            if a > 0:
                ctx.set_source_rgba(1, 1, 1, 0.6 * a); ctx.move_to(1320, y0); ctx.line_to(1320, y1); ctx.stroke()
                ctx.move_to(1312, y1 - 10); ctx.line_to(1320, y1); ctx.line_to(1328, y1 - 10); ctx.stroke()
        blend(frame, self.l4, 110, 120, sstep(s3, s3 + 1.2, t))

class S07(Scene):  # depth record chart
    zoom = (1.0, 1.0); SY, BY = 200, 960
    def y(self, d): return self.SY + (self.BY - self.SY) * d / 11000
    def setup(self):
        a, s, c = new_buf()
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#04172b')); g.add_color_stop_rgb(1, *hexc('#01060d')); c.set_source(g); c.paint()
        c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(18)
        for d in range(0, 11001, 1000):
            y = self.y(d); c.set_source_rgba(1, 1, 1, 0.08); c.set_line_width(1); c.move_to(200, y); c.line_to(1500, y); c.stroke()
            if d % 2000 == 0: c.set_source_rgba(0.8, 0.9, 1, 0.7); e = c.text_extents(f"{d:,} m"); c.move_to(185 - e[4], y + 6); c.show_text(f"{d:,} m")
        c.set_source_rgba(0.6, 0.9, 1, 0.8); c.set_line_width(2); c.move_to(200, self.SY); c.line_to(1500, self.SY); c.stroke()
        cairo_text(c, "SEA LEVEL", 1500, self.SY - 14, 18, (0.6, 0.9, 1), 0.9, bold=True, anchor='r')
        self.static = a
        self.items = [Label("A NEW DEPTH RECORD", "Deepest chemosynthetic communities known", 0.8, self.T - 0.6, y=60),
                      Stat("+2,099 m", "deeper than the previous record", self.sent(1)[1] + 0.5, self.T - 0.4, x=1180, y=420, size=92, cap2="Nature, July 2025")]
        self.b1 = text_img("PREVIOUS RECORD", "SemiBold", 24, color=(200, 215, 230), spacing=2)
        self.b1b = text_img("7,434 m  ·  Japan Trench", "Light", 22, color=(170, 190, 210))
        self.b2 = text_img("NEW  ·  9,533 m", "SemiBold", 24, color=(255, 200, 160), spacing=2)
        self.b2b = text_img("Kuril–Kamchatka Trench", "Light", 22, color=(230, 200, 180))
    def draw(self, ctx, t):
        u1 = sstep(0.8, 3.0, t); u2 = sstep(self.sent(1)[1] - 0.5, self.sent(1)[1] + 1.8, t)
        for x, d, u, col in ((380, 7434, u1, (0.5, 0.7, 0.85)), (720, 9533, u2, (1.0, 0.55, 0.3))):
            if u <= 0: continue
            y1 = lerp(self.SY, self.y(d), u)
            g = cairo.LinearGradient(0, self.SY, 0, y1); g.add_color_stop_rgba(0, *col, 0.25); g.add_color_stop_rgba(1, *col, 0.9)
            ctx.set_source(g); ctx.rectangle(x, self.SY, 180, y1 - self.SY); ctx.fill()
            ctx.set_source_rgba(*col, 1); ctx.rectangle(x, y1 - 4, 180, 4); ctx.fill()
    def overlay(self, frame, ctx, t):
        a1 = sstep(2.6, 3.4, t); blend(frame, self.b1, 360, int(self.y(7434)) + 16, a1); blend(frame, self.b1b, 362, int(self.y(7434)) + 52, a1)
        a2 = sstep(self.sent(1)[1] + 1.4, self.sent(1)[1] + 2.2, t); blend(frame, self.b2, 920, int(self.y(9533)) - 40, a2); blend(frame, self.b2b, 922, int(self.y(9533)) - 4, a2)

class S08(Scene):  # rock feathers on a vertical wall
    zoom = (1.0, 1.10)
    def setup(self):
        a, s, c = new_buf()
        g = cairo.LinearGradient(0, 0, W, 0); g.add_color_stop_rgb(0, *hexc('#01050b')); g.add_color_stop_rgb(1, *hexc('#030c18')); c.set_source(g); c.paint()
        r = np.random.default_rng(309)
        # vertical rock face on the left 60% of the frame, lit by a lamp
        c.move_to(0, 0); c.line_to(1150, 0)
        for k in range(20): c.line_to(1150 + r.uniform(-60, 40), k * 57)
        c.line_to(1100, H); c.line_to(0, H); c.close_path()
        g = cairo.RadialGradient(620, 480, 50, 620, 480, 900); g.add_color_stop_rgb(0, 0.34, 0.31, 0.28); g.add_color_stop_rgb(1, 0.05, 0.05, 0.05)
        c.set_source(g); c.fill()
        for _ in range(900):
            x, y = r.uniform(0, 1150), r.uniform(0, H); c.set_source_rgba(0, 0, 0, r.uniform(0.05, 0.25)); ellipse(c, x, y, r.uniform(4, 30), r.uniform(2, 10)); c.fill()
        self.static = a
        self.f = [(r.uniform(40, 1080), r.uniform(30, 1000), r.uniform(25, 70), r.uniform(0, TAU)) for _ in range(330)]
        self.items = [Label("MAY 2026  ·  SCIENCE", "\u201cRock feathers\u201d on hadal rock walls", self.sent(0)[1], self.T - 0.6, x=1220, y=90),
                      Stat("98 dives", "across 7 trenches", self.sent(1)[1], self.sent(2)[1] + 0.2, x=1240, y=430, size=92),
                      Stat("4,300", "in a patch 10 cm across", self.sent(2)[1] + 0.5, self.T - 0.4, x=1240, y=430, size=92, cap2="Densest at 9,000–10,898 m")]
    def draw(self, ctx, t):
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for (x, y, L, ph) in self.f:
            l = math.exp(-(((x - 620) / 560) ** 2 + ((y - 480) / 480) ** 2)); al = 0.25 + 0.7 * l
            sw = 6 * math.sin(t * 0.9 + ph)
            ctx.set_source_rgba(0.93, 0.88, 0.80, al); ctx.set_line_width(1.6)
            ctx.move_to(x, y); ctx.curve_to(x + sw * 0.3, y + L * 0.4, x + sw * 0.8, y + L * 0.7, x + sw, y + L); ctx.stroke()
            for k in range(1, 6):   # feather barbs
                v = k / 6; bx = x + sw * v * v; by = y + L * v
                ctx.move_to(bx, by); ctx.line_to(bx - 6, by + 5); ctx.move_to(bx, by); ctx.line_to(bx + 6, by + 5)
            ctx.set_line_width(0.9); ctx.stroke()
        R.Snow.draw(getattr(self, 'snow', None) or self.__dict__.setdefault('snow', Snow(120, 310)), ctx, t, 8, 0.25)

class S09(Scene):  # ancient lineage + new species
    zoom = (1.0, 1.0)
    def setup(self):
        a, s, c = new_buf()
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#04172b')); g.add_color_stop_rgb(1, *hexc('#01060d')); c.set_source(g); c.paint()
        self.static = a
        self.items = [Stat("32 species", "most of them new to science", 0.9, self.sent(1)[1] + 0.2, x=110, y=160, size=96, cap2="Including new families of foraminifera and bryozoans"),
                      Stat("9,981 m", "deepest bryozoan ever found", self.sent(1)[1] + 0.4, self.T - 0.4, x=110, y=160, size=96, cap2="Pierrella fendouzhei, a tiny colonial animal")]
        self.tl = text_img("TIMELINE OF ITS LINEAGE", "SemiBold", 24, color=(200, 225, 245), spacing=5)
    def draw(self, ctx, t):
        # bryozoan colony icon (branching)
        cx, cy = 1400, 560
        prog = sstep(0.5, 3.0, t)
        def branch(x, y, ang, L, depth):
            if depth == 0 or L < 8: return
            x2 = x + L * math.cos(ang) * prog; y2 = y + L * math.sin(ang) * prog
            ctx.move_to(x, y); ctx.line_to(x2, y2); ctx.stroke()
            ctx.arc(x2, y2, 4, 0, TAU); ctx.fill()
            branch(x2, y2, ang - 0.45, L * 0.72, depth - 1); branch(x2, y2, ang + 0.45, L * 0.72, depth - 1)
        ctx.set_source_rgba(0.95, 0.9, 0.8, 0.9); ctx.set_line_width(3)
        branch(cx, cy + 200, -math.pi / 2, 120, 6)
        cairo_text(ctx, "illustration", cx, cy + 250, 16, (0.6, 0.7, 0.8), 0.7, anchor='c')
        # timeline
        a = sstep(self.sent(1)[1] + 1.0, self.sent(1)[1] + 2.0, t)
        if a > 0:
            x0, x1, y = 160, 1760, 900
            ctx.set_source_rgba(1, 1, 1, 0.5 * a); ctx.set_line_width(2); ctx.move_to(x0, y); ctx.line_to(x1, y); ctx.stroke()
            for xx, lab, sub in ((x0, "CRETACEOUS", "145–66 million years ago"), (x1, "TODAY", "living at 9,981 m")):
                dot(ctx, xx, y, 8, (1, 0.75, 0.45), a)
                cairo_text(ctx, lab, xx, y - 30, 22, (1, 0.85, 0.65), a, bold=True, anchor='c' if xx == x1 else 'l')
                cairo_text(ctx, sub, xx, y + 40, 18, (0.8, 0.88, 0.95), a, anchor='c' if xx == x1 else 'l')
            u = sstep(self.sent(1)[1] + 1.5, self.sent(2)[1], t)
            ctx.set_source_rgba(1, 0.75, 0.45, 0.9 * a); ctx.set_line_width(4); ctx.move_to(x0, y); ctx.line_to(lerp(x0, x1, u), y); ctx.stroke()
            cairo_text(ctx, "a refuge for ancient life?", 960, y - 60, 26, (0.85, 0.95, 1), sstep(self.sent(2)[1], self.sent(2)[1] + 1, t), anchor='c')
    def overlay(self, frame, ctx, t):
        blend(frame, self.tl, 160, 800, sstep(self.sent(1)[1] + 1.0, self.sent(1)[1] + 2.0, t))

class S10(R.S10):  # reuse "The Deep" ascent outro with new text
    def setup(self):
        super().setup()
        self.t1 = text_img("THE DEEP IS ALIVE", "ExtraLight", 120, spacing=24, display=True)
        self.t2 = text_img("AND WE HAVE ONLY JUST STARTED TO LOOK", "Light", 32, color=(200, 230, 245), spacing=8)
        self.ts = self.sent(1)[1]; self.tsub = self.sent(2)[1]
    def depth(self, t):
        u = sstep(0.0, self.vo_end + 1.0, t); return max(0.0, 9500 * (1 - u) ** 2.2)

CLASSES = dict(s01_open=S01, s02_title=S02, s03_hadal=S03, s04_expedition=S04, s05_colonies=S05, s06_chemo=S06,
               s07_record=S07, s08_feathers=S08, s09_ancient=S09, s10_close=S10)
R.CLASSES.update(CLASSES)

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
            print(sid, 'rc', R2.render_scene(p, f"scenes/{sid}.mp4"), round(time.time() - t0, 1), 's', flush=True)
