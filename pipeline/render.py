import sys, os, math, subprocess, json
import numpy as np, cv2, cairocffi as cairo, soundfile as sf
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from script import SCENES

W, H, FPS = 1920, 1080, 30
LEAD, TAIL, FADE = 0.8, 1.0, 0.5
OUTRO = 8.0
FD = "/usr/share/fonts/opentype/inter/"
TAU = math.pi * 2

# ---------------------------------------------------------------- timing
def vo_dur(sid):
    i = sf.info(f"vo/{sid}.wav"); return i.frames / i.samplerate

def scene_plan():
    plan, t0 = [], 0.0
    for sid, text in SCENES:
        d = vo_dur(sid)
        lead = 1.4 if sid == "s02_title" else LEAD
        T = lead + d + TAIL
        if sid == "s02_title": T = max(T, 5.0)
        if sid == "s10_close": T += OUTRO
        T = round(T * FPS) / FPS
        plan.append(dict(sid=sid, text=text, start=t0, T=T, lead=lead, vo=d))
        t0 += T
    return plan

def sentence_spans(text, dur):
    import re
    parts = [p.strip() for p in re.split(r'(?<=[.!?])\s+', text) if p.strip()]
    w = [len(p) + 12 for p in parts]; tot = sum(w); out, a = [], 0.0
    for p, wi in zip(parts, w):
        b = a + dur * wi / tot; out.append((p, a, b)); a = b
    return out

# ---------------------------------------------------------------- helpers
def rng(seed): return np.random.default_rng(seed)
def sstep(a, b, x):
    u = min(1, max(0, (x - a) / (b - a))) if b != a else float(x >= a); return u * u * (3 - 2 * u)
def lerp(a, b, u): return a + (b - a) * u
def lerpc(c1, c2, u): return tuple(lerp(x, y, u) for x, y in zip(c1, c2))
def hexc(h): h = h.lstrip('#'); return tuple(int(h[i:i+2], 16) / 255 for i in (0, 2, 4))

DEPTH_KEYS = [  # depth, top, bottom
    (0,     hexc('#2bb3d6'), hexc('#0a5b86')),
    (200,   hexc('#0c4f7c'), hexc('#05294d')),
    (1000,  hexc('#051a35'), hexc('#020b1c')),
    (4000,  hexc('#020a17'), hexc('#01040b')),
    (11000, hexc('#010409'), hexc('#000103')),
]
def dkey(d): return math.log10(max(d, 0) + 20)
def depth_colors(d):
    k = dkey(d)
    for (d0, t0, b0), (d1, t1, b1) in zip(DEPTH_KEYS, DEPTH_KEYS[1:]):
        if d <= d1:
            u = (k - dkey(d0)) / (dkey(d1) - dkey(d0)); u = min(1, max(0, u))
            return lerpc(t0, t1, u), lerpc(b0, b1, u)
    return DEPTH_KEYS[-1][1], DEPTH_KEYS[-1][2]

def water_bg(ctx, d):
    top, bot = depth_colors(d)
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, *bot)
    ctx.set_source(g); ctx.paint()

def glow(ctx, x, y, r, col, a, core=0.0):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *col, a); g.add_color_stop_rgba(max(core, 0.001), *col, a * 0.85 if core else a)
    g.add_color_stop_rgba(1, *col, 0)
    ctx.set_source(g); ctx.arc(x, y, r, 0, TAU); ctx.fill()

def ellipse(ctx, x, y, rx, ry):
    ctx.save(); ctx.translate(x, y); ctx.scale(rx, ry); ctx.arc(0, 0, 1, 0, TAU); ctx.restore()

def new_buf():
    a = np.zeros((H, W, 4), np.uint8)
    s = cairo.ImageSurface.create_for_data(memoryview(a.reshape(-1)), cairo.FORMAT_ARGB32, W, H, W * 4)
    return a, s, cairo.Context(s)

VIGN = None
def vignette_mask():
    global VIGN
    if VIGN is None:
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
        m = 1 - 0.42 * np.clip((r - 0.55) / 0.9, 0, 1) ** 1.6
        VIGN = (np.dstack([m, m, m, np.ones_like(m)]) * 255).astype(np.uint8)
    return VIGN

# ---------------------------------------------------------------- text (PIL)
_fcache = {}
def font(weight, size, display=False):
    k = (weight, size, display)
    if k not in _fcache:
        _fcache[k] = ImageFont.truetype(f"{FD}{'InterDisplay' if display else 'Inter'}-{weight}.otf", size)
    return _fcache[k]

def text_img(txt, weight, size, color=(255, 255, 255), spacing=0, display=False, shadow=True):
    f = font(weight, size, display)
    widths = [f.getlength(ch) for ch in txt]
    tw = int(sum(widths) + spacing * max(0, len(txt) - 1)) + 40
    asc, desc = f.getmetrics(); th = asc + desc + 40
    im = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    x = 20
    for ch, w in zip(txt, widths):
        dr.text((x, 20), ch, font=f, fill=color + (255,)); x += w + spacing
    a = np.array(im)
    if shadow:
        al = a[..., 3].astype(np.float32)
        sh = cv2.GaussianBlur(al, (0, 0), max(2, size / 14)) * 0.55
        out = np.zeros_like(a, dtype=np.float32)
        A = al / 255; S = sh / 255
        oa = A + S * (1 - A)
        out[..., :3] = a[..., :3] * (A / np.maximum(oa, 1e-6))[..., None]
        out[..., 3] = oa * 255; a = out.astype(np.uint8)
    a = cv2.cvtColor(a, cv2.COLOR_RGBA2BGRA)
    ys, xs = np.where(a[..., 3] > 0)
    if len(xs) == 0: return a
    return a[max(0, ys.min() - 4):ys.max() + 5, max(0, xs.min() - 4):xs.max() + 5]

def blend(frame, img, x, y, alpha=1.0):
    if alpha <= 0.003: return
    h, w = img.shape[:2]; x, y = int(x), int(y)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return
    src = img[y0 - y:y1 - y, x0 - x:x1 - x]
    a = src[..., 3:4].astype(np.float32) * (alpha / 255)
    roi = frame[y0:y1, x0:x1, :3].astype(np.float32)
    frame[y0:y1, x0:x1, :3] = (roi * (1 - a) + src[..., :3] * a).astype(np.uint8)

class Label:
    """lower-third style title + subtitle"""
    def __init__(self, title, sub, t_in, t_out, x=110, y=120):
        self.a = text_img(title, "SemiBold", 40, spacing=7)
        self.b = text_img(sub, "Light", 28, color=(205, 225, 240), spacing=2) if sub else None
        self.t_in, self.t_out, self.x, self.y = t_in, t_out, x, y
    def draw(self, frame, ctx, t):
        a = sstep(self.t_in, self.t_in + 0.8, t) * (1 - sstep(self.t_out - 0.7, self.t_out, t))
        if a <= 0: return
        slide = (1 - sstep(self.t_in, self.t_in + 1.0, t)) * 30
        ctx.set_source_rgba(0.55, 0.85, 1.0, 0.9 * a); ctx.rectangle(self.x, self.y + 4, 4, 92 if self.b is not None else 46); ctx.fill()
        blend(frame, self.a, self.x + 26 - slide, self.y, a)
        if self.b is not None: blend(frame, self.b, self.x + 28 - slide, self.y + 62, a * 0.95)

class Stat:
    """big number + caption, right-of-centre callout"""
    def __init__(self, big, cap, t_in, t_out, x=None, y=None, size=150, cap2=None):
        self.a = text_img(big, "ExtraLight", size, display=True)
        self.b = text_img(cap, "Regular", 34, color=(215, 232, 245), spacing=1)
        self.c = text_img(cap2, "Light", 26, color=(170, 195, 215), spacing=1) if cap2 else None
        self.t_in, self.t_out = t_in, t_out
        self.x = x if x is not None else 120; self.y = y if y is not None else H - 420
    def draw(self, frame, ctx, t):
        a = sstep(self.t_in, self.t_in + 0.9, t) * (1 - sstep(self.t_out - 0.7, self.t_out, t))
        if a <= 0: return
        rise = (1 - sstep(self.t_in, self.t_in + 1.2, t)) * 24
        blend(frame, self.a, self.x, self.y + rise, a)
        yb = self.y + self.a.shape[0] + 6
        ctx.set_source_rgba(0.55, 0.85, 1.0, 0.8 * a); ctx.rectangle(self.x + 8, yb + 4, 60 * sstep(self.t_in + 0.3, self.t_in + 1.2, t), 3); ctx.fill()
        blend(frame, self.b, self.x + 4, yb + 22 + rise, a)
        if self.c is not None: blend(frame, self.c, self.x + 4, yb + 22 + self.b.shape[0] + 10 + rise, a * 0.9)


_LOCK = None
def brand_lockup():
    global _LOCK
    if _LOCK is None:
        a = cv2.imread('/home/claude/brand/Hadal_Stories_profile_picture.png')
        a = cv2.resize(a, (96, 96), interpolation=cv2.INTER_AREA)
        m = np.zeros((96, 96), np.uint8); cv2.circle(m, (48, 48), 47, 255, -1, cv2.LINE_AA)
        av = np.dstack([a, m])
        t = text_img("HADAL STORIES", "Medium", 34, spacing=10)
        h = max(96, t.shape[0]); w = 96 + 26 + t.shape[1]
        out = np.zeros((h, w, 4), np.uint8)
        out[(h - 96) // 2:(h - 96) // 2 + 96, :96] = av
        y = (h - t.shape[0]) // 2; out[y:y + t.shape[0], 122:122 + t.shape[1]] = t
        _LOCK = out
    return _LOCK

def draw_brand(frame, t, t_in, y):
    L = brand_lockup(); blend(frame, L, (W - L.shape[1]) // 2, y, sstep(t_in, t_in + 1.0, t))

# ---------------------------------------------------------------- HUD (cairo, per frame)
HUD_TICKS = [(0, "0 m"), (200, "200"), (1000, "1,000"), (4000, "4,000"), (6000, "6,000"), (11000, "11,000")]
ZONES = [(0, 200, "SUNLIGHT"), (200, 1000, "TWILIGHT"), (1000, 4000, "MIDNIGHT"), (4000, 6000, "ABYSS"), (6000, 11000, "HADAL")]
HY0, HY1, HX = 150, 930, 1790
def hud_y(d): return HY0 + (HY1 - HY0) * (dkey(d) - dkey(0)) / (dkey(11000) - dkey(0))
def draw_hud(ctx, d, a):
    if a <= 0: return
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_line_width(1.5); ctx.set_source_rgba(1, 1, 1, 0.35 * a)
    ctx.move_to(HX, HY0); ctx.line_to(HX, HY1); ctx.stroke()
    ctx.set_font_size(17)
    for dv, lab in HUD_TICKS:
        y = hud_y(dv); ctx.set_source_rgba(1, 1, 1, 0.5 * a)
        ctx.move_to(HX - 8, y); ctx.line_to(HX + 8, y); ctx.stroke()
        ctx.move_to(HX + 18, y + 6); ctx.show_text(lab)
    # zone band
    for z0, z1, name in ZONES:
        if z0 <= d < z1 or (d >= 11000 and name == "HADAL"):
            ctx.set_source_rgba(0.55, 0.85, 1, 0.55 * a); ctx.set_line_width(4)
            ctx.move_to(HX, hud_y(z0)); ctx.line_to(HX, hud_y(z1)); ctx.stroke()
            zn = name
    y = hud_y(d)
    ctx.set_source_rgba(1, 1, 1, 0.95 * a)
    ctx.move_to(HX - 14, y); ctx.line_to(HX - 30, y - 9); ctx.line_to(HX - 30, y + 9); ctx.close_path(); ctx.fill()
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(30); s = f"{int(round(d)):,} m"; ext = ctx.text_extents(s)
    ctx.move_to(HX - 44 - ext[4], y + 10); ctx.show_text(s)
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(15); ctx.set_source_rgba(0.7, 0.88, 1, 0.85 * a)
    s2 = "DEPTH  ·  " + zn + " ZONE" if zn != "ABYSS" else "DEPTH  ·  THE ABYSS"
    ext = ctx.text_extents(s2); ctx.move_to(HX - 44 - ext[4], y + 34); ctx.show_text(s2)

# ---------------------------------------------------------------- particles / creatures
class Snow:
    def __init__(self, n, seed, size=(1.0, 3.2)):
        r = rng(seed); self.x = r.uniform(0, W, n); self.y = r.uniform(0, H, n)
        self.z = r.uniform(0, 1, n); self.s = lerp(size[0], size[1], self.z); self.ph = r.uniform(0, TAU, n)
    def draw(self, ctx, t, vy, alpha, col=(0.85, 0.92, 1.0)):
        # vy: px/s upward motion of particles (positive = moving up = camera descending)
        ys = (self.y - vy * (0.35 + self.z) * t) % (H + 40) - 20
        xs = (self.x + 14 * np.sin(t * 0.3 + self.ph) + 8 * t * (self.z - 0.5)) % W
        for x, y, s, z in zip(xs, ys, self.s, self.z):
            ctx.set_source_rgba(*col, alpha * (0.25 + 0.75 * z)); ctx.arc(x, y, s, 0, TAU); ctx.fill()

def god_rays(ctx, t, a, n=7, seed=3):
    if a <= 0: return
    r = rng(seed); xs = r.uniform(-200, W + 200, n); ws = r.uniform(60, 200, n); ph = r.uniform(0, TAU, n)
    for x, w, p in zip(xs, ws, ph):
        sway = 120 * math.sin(t * 0.25 + p); al = a * (0.10 + 0.07 * math.sin(t * 0.6 + p * 2))
        g = cairo.LinearGradient(0, 0, 0, H * 0.95)
        g.add_color_stop_rgba(0, 0.85, 0.97, 1, al); g.add_color_stop_rgba(1, 0.85, 0.97, 1, 0)
        ctx.set_source(g)
        ctx.move_to(x - w / 2, -10); ctx.line_to(x + w / 2, -10)
        ctx.line_to(x + sway + w * 1.8, H); ctx.line_to(x + sway - w * 0.6, H); ctx.close_path(); ctx.fill()

def fish(ctx, x, y, ang, L, col, a, tailph=0.0):
    ctx.save(); ctx.translate(x, y); ctx.rotate(ang)
    ctx.set_source_rgba(*col, a)
    ellipse(ctx, 0, 0, L * 0.5, L * 0.17); ctx.fill()
    w = math.sin(tailph) * L * 0.08
    ctx.move_to(-L * 0.42, 0); ctx.line_to(-L * 0.75, -L * 0.18 + w); ctx.line_to(-L * 0.68, w * 0.5); ctx.line_to(-L * 0.75, L * 0.18 + w); ctx.close_path(); ctx.fill()
    ctx.restore()

def jelly(ctx, x, y, r, t, col, ph=0.0, a=1.0):
    p = 0.5 + 0.5 * math.sin(t * TAU / 2.2 + ph); sx = r * (1 + 0.08 * p); sy = r * 0.72 * (1 - 0.1 * p)
    ctx.set_operator(cairo.OPERATOR_ADD)
    glow(ctx, x, y, r * 3.2, col, 0.16 * a)
    # tentacles
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(9):
        u = i / 8 - 0.5; bx = x + u * sx * 1.7; ctx.move_to(bx, y + 2)
        L = r * (2.6 + 0.8 * math.sin(i * 1.7))
        for k in range(1, 13):
            v = k / 12
            ctx.line_to(bx + u * 14 * v + r * 0.22 * math.sin(t * 1.3 + i * 0.9 + v * 5 + ph) * v, y + L * v)
        ctx.set_source_rgba(*col, 0.35 * a); ctx.set_line_width(1.6); ctx.stroke()
    for i in range(2):
        bx = x + (i - 0.5) * sx * 0.35; ctx.move_to(bx, y)
        for k in range(1, 10):
            v = k / 9; ctx.line_to(bx + r * 0.3 * math.sin(t * 0.9 + i * 2 + v * 4 + ph) * v, y + r * 1.6 * v)
        ctx.set_source_rgba(*col, 0.5 * a); ctx.set_line_width(5); ctx.stroke()
    # bell
    ctx.save(); ctx.translate(x, y); ctx.scale(sx, sy)
    ctx.arc(0, 0, 1, math.pi, TAU); ctx.curve_to(0.6, 0.18, -0.6, 0.18, -1, 0); ctx.close_path(); ctx.restore()
    g = cairo.RadialGradient(x, y - sy * 0.5, 0, x, y - sy * 0.3, sx * 1.1)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.75 * a); g.add_color_stop_rgba(0.35, *col, 0.55 * a); g.add_color_stop_rgba(1, *col, 0.18 * a)
    ctx.set_source(g); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_OVER)

def angler(ctx, x, y, s, t):
    """deep-sea anglerfish facing left, body barely visible, lit by its lure"""
    lx, ly = x - 150 * s, y - 120 * s + 6 * s * math.sin(t * 1.4)
    pulse = 0.75 + 0.25 * math.sin(t * 2.3)
    ctx.set_operator(cairo.OPERATOR_ADD)
    glow(ctx, lx, ly, 260 * s, (0.2, 0.75, 1.0), 0.20 * pulse)
    ctx.set_operator(cairo.OPERATOR_OVER)
    # body
    ctx.move_to(x - 95 * s, y - 30 * s)
    ctx.curve_to(x - 60 * s, y - 95 * s, x + 60 * s, y - 85 * s, x + 110 * s, y - 20 * s)
    ctx.curve_to(x + 140 * s, y - 50 * s, x + 175 * s, y - 60 * s, x + 185 * s, y - 40 * s)
    ctx.curve_to(x + 170 * s, y, x + 170 * s, y + 10 * s, x + 185 * s, y + 45 * s)
    ctx.curve_to(x + 160 * s, y + 45 * s, x + 130 * s, y + 30 * s, x + 110 * s, y + 15 * s)
    ctx.curve_to(x + 60 * s, y + 80 * s, x - 50 * s, y + 85 * s, x - 100 * s, y + 35 * s)
    ctx.line_to(x - 40 * s, y + 5 * s); ctx.close_path()
    g = cairo.RadialGradient(lx, ly, 10 * s, lx, ly, 380 * s)
    g.add_color_stop_rgb(0, 0.16, 0.30, 0.42); g.add_color_stop_rgb(1, 0.02, 0.04, 0.07)
    ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgba(0.35, 0.65, 0.85, 0.35); ctx.set_line_width(1.5); ctx.stroke()
    # teeth
    ctx.set_source_rgba(0.85, 0.92, 0.95, 0.75)
    for i in range(7):
        u = i / 6; tx = lerp(x - 92 * s, x - 45 * s, u); ty = lerp(y - 28 * s, y + 2 * s, u)
        ctx.move_to(tx, ty); ctx.line_to(tx + 6 * s, ty + 3 * s); ctx.line_to(tx + 2 * s, ty + 16 * s); ctx.close_path(); ctx.fill()
        bx = lerp(x - 96 * s, x - 45 * s, u); by = lerp(y + 33 * s, y + 8 * s, u)
        ctx.move_to(bx, by); ctx.line_to(bx + 6 * s, by - 2 * s); ctx.line_to(bx + 2 * s, by - 15 * s); ctx.close_path(); ctx.fill()
    # eye
    ctx.set_source_rgba(0.7, 0.85, 0.9, 0.6); ctx.arc(x - 30 * s, y - 45 * s, 6 * s, 0, TAU); ctx.fill()
    # illicium
    ctx.move_to(x - 40 * s, y - 75 * s); ctx.curve_to(x - 60 * s, y - 170 * s, x - 130 * s, y - 170 * s, lx, ly)
    ctx.set_source_rgba(0.3, 0.5, 0.65, 0.7); ctx.set_line_width(2.5 * s); ctx.stroke()
    ctx.set_operator(cairo.OPERATOR_ADD)
    glow(ctx, lx, ly, 34 * s, (0.6, 0.95, 1.0), 0.9 * pulse, core=0.15)
    ctx.set_operator(cairo.OPERATOR_OVER)

def bubbles(ctx, t, t0, dur, seed=9, n=90):
    r = rng(seed); xs = r.uniform(100, W - 100, n); sp = r.uniform(250, 700, n); rs = r.uniform(3, 18, n); st = r.uniform(0, 0.6, n)
    for x, v, rr, s in zip(xs, sp, rs, st):
        age = t - t0 - s
        if age < 0 or age > dur: continue
        y = H + 30 - v * age; a = 0.6 * (1 - age / dur)
        if y < -30: continue
        x2 = x + 14 * math.sin(age * 6 + x)
        ctx.set_source_rgba(0.9, 0.97, 1, a); ctx.set_line_width(1.5); ctx.arc(x2, y, rr, 0, TAU); ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, a * 0.8); ctx.arc(x2 - rr * 0.35, y - rr * 0.35, rr * 0.25, 0, TAU); ctx.fill()

# ---------------------------------------------------------------- scenes
class Scene:
    hud = True; zoom = (1.0, 1.04); vign = True
    def __init__(self, p):
        self.p = p; self.T = p['T']; self.lead = p['lead']
        self.spans = [(s, a + p['lead'], b + p['lead']) for s, a, b in sentence_spans(p['text'], p['vo'])]
        self.items = []; self.static = None; self.setup()
    def sent(self, i): return self.spans[min(i, len(self.spans) - 1)]
    def setup(self): pass
    def depth(self, t): return 0
    def draw(self, ctx, t): pass
    fade_in_col = (0, 0, 0); fade_out_col = (0, 0, 0)

class S01(Scene):  # above the surface
    hud = False; zoom = (1.0, 1.07); vign = True
    fade_out_col = depth_colors(5)[0]
    def setup(self):
        a, s, c = new_buf(); hz = 560
        g = cairo.LinearGradient(0, 0, 0, hz)
        g.add_color_stop_rgb(0, *hexc('#0b1d3a')); g.add_color_stop_rgb(0.55, *hexc('#3a4f7a')); g.add_color_stop_rgb(0.85, *hexc('#d98c6a')); g.add_color_stop_rgb(1, *hexc('#f6c58f'))
        c.set_source(g); c.rectangle(0, 0, W, hz); c.fill()
        glow(c, 1210, hz - 10, 520, hexc('#ffd7a0'), 0.45)
        glow(c, 1210, hz - 10, 70, hexc('#fff2d6'), 1.0, core=0.55)
        r = rng(4)
        for i in range(9):  # thin clouds
            cy = r.uniform(120, 470); cx = r.uniform(-100, W); w = r.uniform(300, 800)
            c.set_source_rgba(*lerpc(hexc('#2b3557'), hexc('#e3a07c'), cy / 500), 0.35); ellipse(c, cx, cy, w, r.uniform(6, 18)); c.fill()
        g = cairo.LinearGradient(0, hz, 0, H)
        g.add_color_stop_rgb(0, *hexc('#3b5270')); g.add_color_stop_rgb(0.25, *hexc('#16314d')); g.add_color_stop_rgb(1, *hexc('#04121f'))
        c.set_source(g); c.rectangle(0, hz, W, H - hz); c.fill()
        self.static = a; self.hz = hz; self.r = rng(11)
        self.wl = [(self.r.uniform(0, 1), self.r.uniform(0, W), self.r.uniform(30, 260)) for _ in range(420)]
        s1 = self.sent(0)
        self.items = [Stat("71%", "of Earth's surface is covered by ocean", s1[1] + 0.3, self.sent(1)[2] + 0.4, x=120, y=150)]
    def draw(self, ctx, t):
        hz = self.hz
        for (u, x0, L) in self.wl:  # wave highlights, perspective
            y = hz + 4 + (H - hz) * u ** 2.2; sc = 0.15 + u * 1.6
            x = (x0 + t * 25 * sc) % (W + 400) - 200
            near_sun = math.exp(-((x - 1210) / (260 + 600 * u)) ** 2)
            fl = 0.5 + 0.5 * math.sin(t * 3 + x0)
            a = (0.06 + 0.55 * near_sun * fl) * (0.4 + 0.6 * u)
            col = lerpc((0.55, 0.68, 0.8), (1, 0.85, 0.65), near_sun)
            ctx.set_source_rgba(*col, a); ctx.set_line_width(1 + 2.5 * u)
            ctx.move_to(x, y); ctx.line_to(x + L * sc, y); ctx.stroke()

class S02(Scene):  # title, just under the surface
    zoom = (1.0, 1.03)
    fade_in_col = depth_colors(5)[0]
    def setup(self):
        self.snow = Snow(160, 21)
        self.title = text_img("THE DEEP", "ExtraLight", 190, spacing=48, display=True)
        self.sub = text_img("EARTH'S LAST UNEXPLORED FRONTIER", "Regular", 30, color=(200, 230, 245), spacing=10)
    def depth(self, t): return lerp(5, 25, t / self.T)
    def draw(self, ctx, t):
        water_bg(ctx, self.depth(t)); god_rays(ctx, t, 1.0)
        # surface shimmer at top
        for i in range(40):
            x = (i * 53 + t * 40) % W; ctx.set_source_rgba(1, 1, 1, 0.08 + 0.06 * math.sin(t * 2 + i))
            ellipse(ctx, x, 12 + 6 * math.sin(t + i), 70, 6); ctx.fill()
        self.snow.draw(ctx, t, 40, 0.35)
        bubbles(ctx, t, 0.0, 2.2)
    def overlay(self, frame, ctx, t):
        a = sstep(1.3, 2.6, t) * (1 - sstep(self.T - 0.9, self.T - 0.2, t))
        blend(frame, self.title, (W - self.title.shape[1]) // 2 + 24, 400 - (1 - sstep(1.3, 3, t)) * 20, a)
        a2 = sstep(2.2, 3.2, t) * (1 - sstep(self.T - 0.9, self.T - 0.2, t))
        blend(frame, self.sub, (W - self.sub.shape[1]) // 2, 650, a2)
        ctx.set_source_rgba(0.6, 0.88, 1, 0.7 * a2); w = 140 * sstep(2.2, 3.4, t); ctx.rectangle(W / 2 - w, 626, 2 * w, 2); ctx.fill()

class S03(Scene):  # sunlight zone
    def setup(self):
        self.snow = Snow(220, 31); r = rng(32); n = 150
        self.f_r = r.uniform(40, 230, n); self.f_a = r.uniform(0, TAU, n); self.f_y = r.normal(0, 55, n)
        self.f_L = r.uniform(18, 30, n); self.f_w = r.uniform(0.45, 0.6, n)
        self.pl = Snow(260, 33, size=(0.6, 1.6))
        self.items = [Label("THE SUNLIGHT ZONE", "0 – 200 m  ·  Epipelagic", 1.0, self.T - 0.6),
                      Stat("~50%", "of Earth's oxygen production comes from the ocean", self.sent(2)[1], self.T - 0.4, y=H - 440, cap2="mostly from plankton  ·  Source: NOAA")]
    def depth(self, t): return lerp(25, 200, sstep(0, self.T, t) * 0.6 + 0.4 * t / self.T)
    def draw(self, ctx, t):
        d = self.depth(t); water_bg(ctx, d); god_rays(ctx, t, 1 - d / 260)
        self.pl.draw(ctx, t, 50, 0.5, col=(0.75, 1.0, 0.8))
        cx = 1150 + 260 * math.sin(t * 0.18); cy = 560 + 90 * math.sin(t * 0.27)
        tc = lerpc((0.07, 0.25, 0.38), (0.03, 0.13, 0.25), d / 200)
        for i in range(len(self.f_r)):
            om = self.f_w[i] * (1.0 if i % 5 else -1.0) * 0.0 + self.f_w[i]
            ang = self.f_a[i] + om * t
            x = cx + self.f_r[i] * math.cos(ang) * 1.6; y = cy + self.f_y[i] + self.f_r[i] * 0.35 * math.sin(ang)
            hd = math.atan2(0.35 * math.cos(ang), -1.6 * math.sin(ang))
            fish(ctx, x, y, hd, self.f_L[i], tc, 0.88, tailph=t * 12 + i)
        self.snow.draw(ctx, t, 60, 0.4)

class S04(Scene):  # twilight zone, vertical migration
    def setup(self):
        self.snow = Snow(220, 41); r = rng(42); n = 130
        self.mx = r.uniform(0, W, n); self.my = r.uniform(0, H, n); self.mv = r.uniform(40, 110, n); self.mL = r.uniform(20, 46, n)
        self.mp = r.uniform(0, TAU, n); self.lit = r.uniform(0, 1, n) < 0.35
        self.items = [Label("THE TWILIGHT ZONE", "200 – 1,000 m  ·  Mesopelagic", 1.0, self.T - 0.6),
                      Stat("Every night", "the largest migration on Earth", self.sent(3)[1] - 0.4, self.T - 0.4, size=96, y=H - 380)]
    def depth(self, t): return lerp(200, 1000, t / self.T)
    def draw(self, ctx, t):
        d = self.depth(t); water_bg(ctx, d); god_rays(ctx, t, 0.35 * (1 - (d - 200) / 500))
        for i in range(len(self.mx)):
            y = (self.my[i] - (self.mv[i] + 70) * t) % (H + 80) - 40
            x = self.mx[i] + 25 * math.sin(t * 0.8 + self.mp[i])
            ang = -math.pi / 2 + 0.25 * math.sin(t * 0.8 + self.mp[i])
            fish(ctx, x, y, ang, self.mL[i], (0.10, 0.24, 0.36), 0.9, tailph=t * 10 + i)
            if self.lit[i]:
                ctx.set_operator(cairo.OPERATOR_ADD)
                for k in range(3):
                    glow(ctx, x + 0.12 * self.mL[i] * (k - 1) * 0.6, y + 0.15 * self.mL[i] * (k - 1), 5, (0.3, 0.8, 1.0), 0.8)
                ctx.set_operator(cairo.OPERATOR_OVER)
        self.snow.draw(ctx, t, 70, 0.35)

class S05(Scene):  # midnight zone
    def setup(self):
        self.snow = Snow(200, 51); r = rng(52); n = 70
        self.fx = r.uniform(0, W, n); self.fy = r.uniform(0, H, n); self.ft = r.uniform(0, 6, n); self.fc = r.integers(0, 3, n)
        self.items = [Label("THE MIDNIGHT ZONE", "1,000 – 4,000 m  ·  Bathypelagic", 1.0, self.T - 0.6),
                      Stat("3 in 4", "animals observed in open water can make light", self.sent(2)[1], self.T - 0.4, y=H - 420, size=120, cap2="Source: MBARI study, surface to 4,000 m")]
    def depth(self, t): return lerp(1000, 4000, t / self.T)
    def draw(self, ctx, t):
        water_bg(ctx, self.depth(t)); self.snow.draw(ctx, t, 45, 0.22)
        cols = [(0.25, 0.85, 1.0), (0.45, 1.0, 0.7), (0.8, 0.45, 1.0)]
        ctx.set_operator(cairo.OPERATOR_ADD)
        for x, y, ft, c in zip(self.fx, self.fy, self.ft, self.fc):
            ph = (t + ft) % 4.0
            if ph < 1.2:
                a = math.sin(ph / 1.2 * math.pi); yy = (y - 30 * t) % H
                glow(ctx, x, yy, 18 + 22 * a, cols[c], 0.55 * a, core=0.1)
        ctx.set_operator(cairo.OPERATOR_OVER)
        jelly(ctx, 560 + 30 * math.sin(t * 0.3), 420 - 10 * t, 80, t, (0.3, 0.8, 1.0), 0)
        jelly(ctx, 1460, 300 - 6 * t + 20 * math.sin(t * 0.4), 48, t, (0.85, 0.45, 1.0), 1.7, a=0.85)
        jelly(ctx, 1080, 780 - 8 * t, 34, t, (0.4, 1.0, 0.75), 3.1, a=0.7)
        angler(ctx, 1500 - 22 * t, 720, 1.25, t)

def seafloor_static(seed, light_x=900, horizon=600, lit=0.9, warm=(0.62, 0.58, 0.52)):
    a, s, c = new_buf()
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#020913')); g.add_color_stop_rgb(1, *hexc('#01050b'))
    c.set_source(g); c.paint()
    # floor
    g = cairo.LinearGradient(0, horizon, 0, H); g.add_color_stop_rgb(0, 0.03, 0.05, 0.07); g.add_color_stop_rgb(1, 0.10, 0.10, 0.11)
    c.set_source(g); c.move_to(0, horizon + 30); c.curve_to(W * 0.3, horizon - 10, W * 0.7, horizon + 20, W, horizon); c.line_to(W, H); c.line_to(0, H); c.close_path(); c.fill()
    # light pool from a submersible lamp
    c.save(); c.translate(light_x, 860); c.scale(1.0, 0.36)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, 900); g.add_color_stop_rgba(0, *warm, 0.55 * lit); g.add_color_stop_rgba(0.5, *warm, 0.18 * lit); g.add_color_stop_rgba(1, *warm, 0)
    c.set_source(g); c.arc(0, 0, 900, 0, TAU); c.fill(); c.restore()
    r = rng(seed)
    for _ in range(5000):  # sediment speckle in perspective
        u = r.uniform(0, 1) ** 1.6; y = horizon + 20 + (H - horizon) * u; x = r.uniform(0, W)
        l = math.exp(-(((x - light_x) / 900) ** 2 + ((y - 860) / 330) ** 2))
        c.set_source_rgba(*lerpc((0.2, 0.22, 0.25), (0.85, 0.8, 0.72), l), 0.15 + 0.5 * l)
        c.arc(x, y, 0.6 + 2.2 * u, 0, TAU); c.fill()
    for _ in range(14):  # stones
        u = r.uniform(0.15, 1); y = horizon + 30 + (H - horizon) * u; x = r.uniform(0, W); rr = 6 + 30 * u
        l = math.exp(-(((x - light_x) / 800) ** 2 + ((y - 860) / 300) ** 2))
        c.set_source_rgba(*lerpc((0.03, 0.04, 0.05), (0.32, 0.30, 0.28), l), 1); ellipse(c, x, y, rr, rr * 0.45); c.fill()
    return a, c

class S06(Scene):  # abyssal plain
    zoom = (1.0, 1.06)
    def setup(self):
        a, c = seafloor_static(61)
        r = rng(62)
        for x, y, L in [(700, 900, 120), (1240, 820, 80), (430, 1000, 150)]:  # sea cucumbers
            c.save(); c.translate(x, y)
            g = cairo.LinearGradient(0, -L * 0.25, 0, L * 0.2); g.add_color_stop_rgba(0, 0.95, 0.6, 0.62, 0.85); g.add_color_stop_rgba(1, 0.55, 0.25, 0.3, 0.85)
            c.set_source(g); ellipse(c, 0, 0, L * 0.5, L * 0.18); c.fill()
            c.set_source_rgba(1, 0.75, 0.75, 0.6); c.set_line_width(2)
            for k in range(6):
                c.move_to(-L * 0.3 + k * L * 0.12, -L * 0.14); c.line_to(-L * 0.32 + k * L * 0.12, -L * 0.28); c.stroke()
            c.restore()
        # tripod fish
        x, y = 1080, 900
        c.set_source_rgba(0.75, 0.72, 0.65, 0.9); c.set_line_width(2.2)
        for dx in (-40, 10, 60):
            c.move_to(x + dx * 0.3, y - 62); c.line_to(x + dx, y + 4); c.stroke()
        c.save(); c.translate(x, y - 70); c.set_source_rgba(0.65, 0.62, 0.58, 1)
        ellipse(c, 0, 0, 70, 14); c.fill(); c.move_to(60, 0); c.line_to(95, -16); c.line_to(95, 16); c.close_path(); c.fill()
        c.set_source_rgba(0.05, 0.05, 0.05, 1); c.arc(-50, -3, 3, 0, TAU); c.fill(); c.restore()
        self.static = a; self.snow = Snow(240, 63)
        self.items = [Label("THE ABYSS", "4,000 – 6,000 m  ·  Abyssopelagic", 1.0, self.T - 0.6),
                      Stat("Flattest", "places on Earth: the abyssal plains", self.sent(1)[1], self.sent(2)[1] + 0.2, y=250, x=120, size=110),
                      Stat("400–600×", "the pressure at the surface", self.sent(2)[1] + 0.4, self.T - 0.4, y=250, x=120, size=110)]
    def depth(self, t): return lerp(4000, 6000, t / self.T)
    def draw(self, ctx, t):
        # lamp beam from above-left
        ctx.set_operator(cairo.OPERATOR_ADD)
        g = cairo.LinearGradient(600, 0, 900, 860); g.add_color_stop_rgba(0, 0.6, 0.65, 0.7, 0.10); g.add_color_stop_rgba(1, 0.6, 0.65, 0.7, 0.0)
        ctx.set_source(g); ctx.move_to(520, 0); ctx.line_to(760, 0); ctx.line_to(1500, 900); ctx.line_to(300, 900); ctx.close_path(); ctx.fill()
        ctx.set_operator(cairo.OPERATOR_OVER)
        self.snow.draw(ctx, t, 18, 0.45, col=(0.85, 0.85, 0.82))

class S07(Scene):  # hydrothermal vents
    zoom = (1.02, 1.08)
    def setup(self):
        a, c = seafloor_static(71, light_x=960, horizon=640, lit=1.0, warm=(0.6, 0.55, 0.5))
        r = rng(72); self.ch = []
        for cx, hgt, wid in [(640, 430, 70), (1010, 560, 95), (1390, 360, 60)]:
            base = 880 + r.uniform(-20, 20); top = base - hgt
            pts_l, pts_r = [], []
            for k in range(13):
                v = k / 12; y = lerp(base, top, v); wv = wid * (1 - 0.55 * v) * (1 + 0.15 * math.sin(k * 2.1 + cx))
                pts_l.append((cx - wv + r.uniform(-8, 8), y)); pts_r.append((cx + wv + r.uniform(-8, 8), y))
            c.move_to(*pts_l[0])
            for p in pts_l[1:]: c.line_to(*p)
            for p in reversed(pts_r): c.line_to(*p)
            c.close_path()
            g = cairo.LinearGradient(cx - wid, 0, cx + wid, 0)
            g.add_color_stop_rgb(0, 0.30, 0.25, 0.22); g.add_color_stop_rgb(0.4, 0.16, 0.13, 0.12); g.add_color_stop_rgb(1, 0.04, 0.035, 0.035)
            c.set_source(g); c.fill()
            c.set_source_rgba(0.55, 0.4, 0.28, 0.35)  # mineral streaks
            for _ in range(30):
                v = r.uniform(0, 1); y = lerp(base, top, v); wv = wid * (1 - 0.55 * v)
                c.rectangle(cx + r.uniform(-wv, wv * 0.4), y, r.uniform(4, 14), 2); c.fill()
            glow(c, cx, top + 6, 40, (1.0, 0.55, 0.2), 0.55)
            self.ch.append((cx, top, wid * 0.45))
            # tube worm tubes (static) at base
            tubes = []
            for _ in range(22):
                tx = cx + r.normal(0, wid * 1.5); th = r.uniform(35, 130); ty = base + r.uniform(-5, 25)
                bend = r.uniform(-25, 25)
                c.move_to(tx, ty); c.curve_to(tx + bend * 0.2, ty - th * 0.4, tx + bend * 0.7, ty - th * 0.8, tx + bend, ty - th)
                c.set_source_rgba(0.80, 0.78, 0.70, 0.92); c.set_line_width(r.uniform(3.5, 6)); c.stroke()
                tubes.append((tx + bend, ty - th, r.uniform(5, 8), r.uniform(0, TAU)))
            self.ch[-1] = self.ch[-1] + (tubes,)
        for _ in range(16):  # crabs
            x = r.uniform(450, 1500); y = r.uniform(890, 1000)
            c.set_source_rgba(0.9, 0.9, 0.85, 0.9); ellipse(c, x, y, 9, 5); c.fill()
            c.set_line_width(1.2)
            for k in (-1, 1):
                for j in range(3):
                    c.move_to(x + k * 6, y); c.line_to(x + k * (12 + j * 2), y + 4 + j * 2); c.stroke()
        self.static = a; self.snow = Snow(180, 73)
        self.items = [Label("HYDROTHERMAL VENTS", "Discovered 1977  ·  Galápagos Rift  ·  ~2,500 m", 1.0, self.T - 0.6),
                      Stat("350 °C+", "black smoker vents, first found in 1979", self.sent(2)[1], self.T - 0.4, y=250, x=120, size=100, cap2="East Pacific Rise  ·  Source: WHOI")]
    def depth(self, t): return 2500
    def draw(self, ctx, t):
        for (cx, top, mw, tubes) in self.ch:  # plumes
            n = 60
            for k in range(n):
                age = (t * 0.16 + k / n) % 1.0
                y = top - age * 640; rr = mw + age * 95
                x = cx + 40 * age * math.sin(age * 5 + k) + 70 * age * age
                a = 0.13 * (1 - age) * min(1, age * 8)
                g = cairo.RadialGradient(x, y, 0, x, y, rr)
                g.add_color_stop_rgba(0, 0.32, 0.30, 0.30, a); g.add_color_stop_rgba(1, 0.32, 0.30, 0.30, 0)
                ctx.set_source(g); ctx.arc(x, y, rr, 0, TAU); ctx.fill()
            ctx.set_operator(cairo.OPERATOR_ADD)
            glow(ctx, cx, top + 4, 26 + 6 * math.sin(t * 7 + cx), (1.0, 0.5, 0.15), 0.35)
            ctx.set_operator(cairo.OPERATOR_OVER)
            for (x, y, rr, ph) in tubes:  # swaying red plumes
                sx = x + 3 * math.sin(t * 1.6 + ph)
                ctx.set_source_rgba(0.82, 0.08, 0.10, 0.95); ellipse(ctx, sx, y - rr * 0.6, rr * 0.8, rr * 1.2); ctx.fill()
                ctx.set_source_rgba(1, 0.35, 0.3, 0.6); ellipse(ctx, sx - rr * 0.2, y - rr, rr * 0.3, rr * 0.5); ctx.fill()
        self.snow.draw(ctx, t, 16, 0.35, col=(0.8, 0.8, 0.78))

class S08(Scene):  # infographic: Challenger Deep vs Everest
    hud = False; zoom = (1.0, 1.0); vign = True
    SY, BY = 210, 950
    def y(self, d): return self.SY + (self.BY - self.SY) * d / 11000
    def setup(self):
        a, s, c = new_buf()
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#04172b')); g.add_color_stop_rgb(1, *hexc('#01060d')); c.set_source(g); c.paint()
        c.set_source_rgba(1, 1, 1, 0.045); c.set_line_width(1)
        for x in range(0, W, 60): c.move_to(x, 0); c.line_to(x, H); c.stroke()
        for y in range(0, H, 60): c.move_to(0, y); c.line_to(W, y); c.stroke()
        # depth axis
        c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(20)
        for d in range(0, 11001, 1000):
            y = self.y(d); c.set_source_rgba(1, 1, 1, 0.25 if d % 2000 else 0.5); c.set_line_width(1)
            c.move_to(150, y); c.line_to(170 if d % 2000 else 182, y); c.stroke()
            if d % 2000 == 0:
                c.set_source_rgba(0.8, 0.9, 1, 0.7); lab = f"{d:,} m"; e = c.text_extents(lab); c.move_to(138 - e[4], y + 7); c.show_text(lab)
        c.set_source_rgba(1, 1, 1, 0.4); c.move_to(160, self.SY); c.line_to(160, self.BY); c.stroke()
        self.static = a
        # trench profile points (x, depth)
        self.prof = [(200, 0), (420, 0), (640, 3000), (820, 6000), (930, 9000), (985, 10935), (1035, 10935), (1100, 8800), (1250, 6000), (1420, 4000), (1650, 1500), (1760, 0)]
        self.lab_sea = text_img("SEA LEVEL", "Medium", 24, color=(150, 220, 255), spacing=5)
        self.lab_cd = text_img("10,935 m", "ExtraLight", 92, display=True)
        self.lab_cd2 = text_img("CHALLENGER DEEP", "Medium", 24, color=(190, 215, 235), spacing=4)
        self.lab_cd3 = text_img("MARIANA TRENCH", "Light", 24, color=(160, 190, 215), spacing=4)
        self.lab_ev = text_img("8,849 m", "ExtraLight", 76, color=(255, 236, 214), display=True)
        self.lab_ev2 = text_img("MOUNT EVEREST", "Medium", 24, color=(240, 220, 200), spacing=5)
        self.lab_gap = text_img("2,086 m", "Light", 56, color=(150, 220, 255), display=True)
        self.lab_gap2 = text_img("of water still above the summit", "Regular", 26, color=(190, 215, 235))
        s0, s1, s2 = self.sent(0), self.sent(1), self.sent(2)
        self.tp = (s0[1] - 0.2, s1[2]); self.te = s2[1]; self.tg = s2[1] + 2.4
    def path_pts(self, u):
        # cumulative reveal of the profile polyline
        P = [(x, self.y(d)) for x, d in self.prof]; L = [math.dist(P[i], P[i + 1]) for i in range(len(P) - 1)]
        target = sum(L) * u; out = [P[0]]
        for i, l in enumerate(L):
            if target >= l: out.append(P[i + 1]); target -= l
            else:
                f = target / l; out.append((lerp(P[i][0], P[i + 1][0], f), lerp(P[i][1], P[i + 1][1], f))); break
        return out
    def draw(self, ctx, t):
        u = sstep(self.tp[0], self.tp[0] + 4.0, t)
        # water fill
        a = sstep(0.2, 1.2, t)
        ctx.set_source_rgba(0.6, 0.9, 1, 0.8 * a); ctx.set_line_width(2); ctx.move_to(170, self.SY); ctx.line_to(1830, self.SY); ctx.stroke()
        if u > 0:
            pts = self.path_pts(u)
            full = [(x, self.y(d)) for x, d in self.prof]
            if u >= 0.999:
                ctx.move_to(*full[0])
                for p in full[1:]: ctx.line_to(*p)
                ctx.close_path()
                g = cairo.LinearGradient(0, self.SY, 0, self.BY); g.add_color_stop_rgba(0, 0.1, 0.45, 0.7, 0.35); g.add_color_stop_rgba(1, 0.02, 0.08, 0.2, 0.55)
                ctx.set_source(g); ctx.fill()
            ctx.move_to(*pts[0])
            for p in pts[1:]: ctx.line_to(*p)
            ctx.set_source_rgba(0.55, 0.85, 1, 0.95); ctx.set_line_width(3); ctx.stroke()
            # rock below the profile
            if u >= 0.999:
                ctx.move_to(*full[0])
                for p in full[1:]: ctx.line_to(*p)
                ctx.line_to(1760, H); ctx.line_to(200, H); ctx.close_path()
                ctx.set_source_rgba(0.06, 0.08, 0.1, 0.9); ctx.fill()
        # Everest rising from the trench floor
        e = sstep(self.te, self.te + 2.2, t)
        if e > 0:
            base = self.y(10935); top = self.y(10935 - 8849 * e); cx = 1010
            hw = 300
            pts = [(cx - hw, base), (cx - 210, lerp(base, top, 0.35)), (cx - 160, lerp(base, top, 0.42)), (cx - 90, lerp(base, top, 0.72)),
                   (cx - 40, lerp(base, top, 0.8)), (cx, top), (cx + 50, lerp(base, top, 0.86)), (cx + 120, lerp(base, top, 0.6)),
                   (cx + 170, lerp(base, top, 0.55)), (cx + hw, base)]
            ctx.move_to(*pts[0])
            for p in pts[1:]: ctx.line_to(*p)
            ctx.close_path()
            g = cairo.LinearGradient(cx - hw, 0, cx + hw, 0); g.add_color_stop_rgba(0, 0.75, 0.62, 0.5, 0.9); g.add_color_stop_rgba(1, 0.38, 0.3, 0.26, 0.9)
            ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgba(1, 0.9, 0.8, 0.8); ctx.set_line_width(2); ctx.stroke()
            # snow cap
            sc = [(cx - 40, lerp(base, top, 0.8)), (cx, top), (cx + 50, lerp(base, top, 0.86)), (cx + 20, lerp(base, top, 0.84)), (cx - 5, lerp(base, top, 0.9))]
            ctx.move_to(*sc[0])
            for p in sc[1:]: ctx.line_to(*p)
            ctx.close_path(); ctx.set_source_rgba(1, 1, 1, 0.9 * e); ctx.fill()
        g2 = sstep(self.tg, self.tg + 1.0, t)
        if g2 > 0:
            y0, y1 = self.SY, self.y(2086); x = 1130
            ctx.set_source_rgba(0.6, 0.9, 1, 0.9 * g2); ctx.set_line_width(2)
            ctx.move_to(x, y0); ctx.line_to(x, lerp(y0, y1, g2)); ctx.stroke()
            for yy in (y0, y1): ctx.move_to(x - 12, yy); ctx.line_to(x + 12, yy); ctx.stroke()
            ctx.set_dash([6, 6]); ctx.move_to(1010, y1); ctx.line_to(x, y1); ctx.stroke(); ctx.set_dash([])
    def overlay(self, frame, ctx, t):
        blend(frame, self.lab_sea, 1840 - self.lab_sea.shape[1], self.SY - 44, sstep(0.3, 1.2, t))
        a = sstep(self.tp[0] + 3.0, self.tp[0] + 4.2, t)
        blend(frame, self.lab_cd, 230, 600, a); y2 = 600 + self.lab_cd.shape[0] + 8; blend(frame, self.lab_cd2, 236, y2, a); blend(frame, self.lab_cd3, 236, y2 + 36, a)
        if a > 0:
            ctx.set_source_rgba(0.6, 0.9, 1, 0.7 * a); ctx.set_line_width(1.5); ctx.move_to(240, y2 + 80); ctx.line_to(560, y2 + 80); ctx.line_to(1010, self.y(10935)); ctx.stroke(); ctx.arc(1010, self.y(10935), 6, 0, TAU); ctx.fill()
        e = sstep(self.te + 1.4, self.te + 2.4, t)
        blend(frame, self.lab_ev, 1500, 600, e); blend(frame, self.lab_ev2, 1506, 600 + self.lab_ev.shape[0] + 8, e)
        if e > 0:
            ctx.set_source_rgba(1, 0.9, 0.8, 0.7 * e); ctx.set_line_width(1.5); ctx.move_to(1490, 640); ctx.line_to(1150, 700); ctx.stroke()
        g = sstep(self.tg + 0.5, self.tg + 1.4, t)
        blend(frame, self.lab_gap, 1160, 220, g); blend(frame, self.lab_gap2, 1164, 220 + self.lab_gap.shape[0] + 4, g)
        h = sstep(0.4, 1.4, t) * (1 - sstep(self.T - 1.0, self.T - 0.3, t))
        blend(frame, self.head, 110, 70, h)
    def __init__(self, p):
        super().__init__(p); self.head = text_img("HOW DEEP IS THE DEEPEST POINT?", "SemiBold", 34, spacing=6)

def trieste(ctx, x, y, s, t):
    # light beams first (additive)
    ctx.set_operator(cairo.OPERATOR_ADD)
    for bx in (-60, 60):
        g = cairo.LinearGradient(x, y + 80 * s, x, y + 900 * s); g.add_color_stop_rgba(0, 0.75, 0.85, 0.9, 0.22); g.add_color_stop_rgba(1, 0.75, 0.85, 0.9, 0)
        ctx.set_source(g); ctx.move_to(x + bx * s - 10, y + 80 * s); ctx.line_to(x + bx * s + 10, y + 80 * s)
        ctx.line_to(x + bx * s * 4 + 260 * s, y + 900 * s); ctx.line_to(x + bx * s * 4 - 260 * s, y + 900 * s); ctx.close_path(); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_OVER)
    # float hull
    g = cairo.LinearGradient(0, y - 120 * s, 0, y + 20 * s); g.add_color_stop_rgb(0, 0.22, 0.26, 0.30); g.add_color_stop_rgb(1, 0.06, 0.07, 0.09)
    ctx.set_source(g); ellipse(ctx, x, y - 50 * s, 330 * s, 62 * s); ctx.fill()
    ctx.set_source_rgba(0.5, 0.6, 0.7, 0.4); ctx.set_line_width(1.5); ellipse(ctx, x, y - 50 * s, 330 * s, 62 * s); ctx.stroke()
    ctx.set_source_rgb(0.12, 0.14, 0.17); ctx.rectangle(x - 40 * s, y - 145 * s, 70 * s, 45 * s); ctx.fill()  # tower
    ctx.rectangle(x - 6 * s, y + 5 * s, 12 * s, 30 * s); ctx.fill()
    # gondola sphere
    g = cairo.RadialGradient(x - 15 * s, y + 55 * s, 5, x, y + 70 * s, 55 * s); g.add_color_stop_rgb(0, 0.45, 0.5, 0.55); g.add_color_stop_rgb(1, 0.08, 0.09, 0.1)
    ctx.set_source(g); ctx.arc(x, y + 70 * s, 50 * s, 0, TAU); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_ADD)
    glow(ctx, x + 18 * s, y + 78 * s, 14 * s, (1, 0.85, 0.6), 0.9, core=0.3)
    for bx in (-60, 60): glow(ctx, x + bx * s, y + 82 * s, 30 * s, (0.9, 0.95, 1), 0.8, core=0.2)
    ctx.set_operator(cairo.OPERATOR_OVER)

class S09(Scene):  # Trieste 1960, then seafloor mapping
    hud = False; zoom = (1.0, 1.03)
    def setup(self):
        self.snow = Snow(220, 91); r = rng(92)
        nx, nz = 70, 40; self.X = np.linspace(-34, 34, nx); self.Z = np.linspace(7, 70, nz)
        XX, ZZ = np.meshgrid(self.X, self.Z)
        self.Hh = (1.4 * np.sin(XX * 0.22 + 1) * np.cos(ZZ * 0.11) + 0.8 * np.sin(XX * 0.5 + ZZ * 0.3) + 0.4 * np.sin(XX * 1.1 - ZZ * 0.7)
                   - 4.5 * np.exp(-((XX - 6 - ZZ * 0.15) / 4.0) ** 2))
        f, hz, camh = 760, 330, 7.0
        self.SX = 960 + XX * f / ZZ; self.SYp = hz + (camh - self.Hh) * f / ZZ
        self.items = [Label("1960  ·  BATHYSCAPHE TRIESTE", "Jacques Piccard & Don Walsh reach the Challenger Deep", 1.0, self.sent(0)[2] + 0.6)]
        self.tx = self.sent(1)[1] - 0.6  # crossfade to mapping
        self.big = text_img("28.7%", "ExtraLight", 160, display=True)
        self.cap = text_img("of the seafloor mapped to modern standards", "Regular", 32, color=(215, 232, 245))
        self.cap2 = text_img("Source: Nippon Foundation–GEBCO Seabed 2030 Project", "Light", 22, color=(150, 180, 205))
        self.lab = text_img("MAPPING THE SEAFLOOR", "SemiBold", 40, spacing=7)
    def draw(self, ctx, t):
        m = sstep(self.tx, self.tx + 1.2, t)
        if m < 1:
            water_bg(ctx, 10900); self.snow.draw(ctx, t, 25, 0.3)
            trieste(ctx, 960 + 20 * math.sin(t * 0.4), 380 + 10 * t, 1.0, t)
        if m > 0:
            if m < 1:
                ctx.set_source_rgba(0.004, 0.015, 0.03, m); ctx.paint()
            else:
                g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *hexc('#021226')); g.add_color_stop_rgb(1, *hexc('#00050b')); ctx.set_source(g); ctx.paint()
            tt = t - self.tx; zr = 7 + 70 * sstep(0, 7.0, tt); sweep = sstep(0, 7.0, tt)
            ctx.set_line_width(1.1)
            nz, nx = self.SX.shape
            for j in range(nz):
                z = self.Z[j]
                if z > zr: break
                a = m * 0.75 * (1 - (z - 7) / 70) ** 0.6
                ctx.set_source_rgba(0.25, 0.8, 1.0, a)
                ctx.move_to(self.SX[j, 0], self.SYp[j, 0])
                for i in range(1, nx): ctx.line_to(self.SX[j, i], self.SYp[j, i])
                ctx.stroke()
            jmax = int(np.searchsorted(self.Z, zr))
            if jmax > 1:
                ctx.set_source_rgba(0.25, 0.8, 1.0, 0.35 * m)
                for i in range(0, nx, 2):
                    ctx.move_to(self.SX[0, i], self.SYp[0, i])
                    for j in range(1, jmax): ctx.line_to(self.SX[j, i], self.SYp[j, i])
                    ctx.stroke()
            if 0 < sweep < 1 and jmax < nz:  # sonar front
                ctx.set_source_rgba(0.7, 1, 1, 0.8 * m); ctx.set_line_width(3)
                j = min(jmax, nz - 1); ctx.move_to(self.SX[j, 0], self.SYp[j, 0])
                for i in range(1, nx): ctx.line_to(self.SX[j, i], self.SYp[j, i])
                ctx.stroke()
    def overlay(self, frame, ctx, t):
        tt = t - self.tx; a = sstep(0.8, 2.0, tt) * (1 - sstep(self.T - 0.8, self.T - 0.2, t))
        if a <= 0: return
        g = cairo.LinearGradient(0, 0, 1000, 0); g.add_color_stop_rgba(0, 0, 0.02, 0.05, 0.85 * a); g.add_color_stop_rgba(1, 0, 0.02, 0.05, 0)
        ctx.set_source(g); ctx.rectangle(0, 0, 1000, H); ctx.fill()
        blend(frame, self.lab, 136, 120, a); ctx.set_source_rgba(0.55, 0.85, 1, 0.9 * a); ctx.rectangle(110, 124, 4, 46); ctx.fill()
        b = sstep(1.6, 2.8, tt) * (1 - sstep(self.T - 0.8, self.T - 0.2, t))
        blend(frame, self.big, 110, 720 - self.big.shape[0], b)
        # progress bar
        x0, y0, wbar = 120, 742, 760; fill = 0.287 * sstep(1.8, 4.0, tt)
        ctx.set_source_rgba(1, 1, 1, 0.18 * b); ctx.rectangle(x0, y0, wbar, 10); ctx.fill()
        ctx.set_source_rgba(0.35, 0.85, 1, 0.95 * b); ctx.rectangle(x0, y0, wbar * fill, 10); ctx.fill()
        blend(frame, self.cap, 116, 776, b); blend(frame, self.cap2, 118, 830, b * 0.9)

class S10(Scene):  # ascent + outro
    def setup(self):
        self.snow = Snow(220, 101)
        n = len(self.spans)
        self.vo_end = self.lead + self.p['vo']
        self.t1 = text_img("THE DEEP", "ExtraLight", 170, spacing=44, display=True)
        self.t2 = text_img("IS WAITING", "Light", 40, color=(200, 230, 245), spacing=18)
        self.sub = text_img("SUBSCRIBE FOR MORE", "SemiBold", 30, color=(255, 255, 255), spacing=8)
        self.thx = text_img("Thanks for watching", "Light", 30, color=(200, 225, 240), spacing=2)
        self.ts = self.sent(2)[1]; self.tsub = self.sent(3)[1]
    def depth(self, t):
        u = sstep(0.0, self.vo_end + 1.0, t); return max(0.0, 6000 * (1 - u) ** 2.2)
    def draw(self, ctx, t):
        d = self.depth(t); water_bg(ctx, d); god_rays(ctx, t, sstep(400, 0, d))
        self.snow.draw(ctx, t, -60 if t < self.vo_end else -12, 0.35)
    def overlay(self, frame, ctx, t):
        a = sstep(self.ts, self.ts + 1.2, t)
        blend(frame, self.t1, (W - self.t1.shape[1]) // 2 + 22, 360, a)
        blend(frame, self.t2, (W - self.t2.shape[1]) // 2 + 9, 360 + self.t1.shape[0] + 30, sstep(self.ts + 0.6, self.ts + 1.6, t))
        b = sstep(self.tsub, self.tsub + 0.8, t)
        if b > 0:
            pw, ph = self.sub.shape[1] + 70, 74; px, py = (W - pw) // 2, 700
            ctx.set_source_rgba(0.85, 0.12, 0.12, 0.92 * b)
            r = ph / 2; ctx.new_path(); ctx.arc(px + r, py + r, r, math.pi / 2, 3 * math.pi / 2); ctx.arc(px + pw - r, py + r, r, -math.pi / 2, math.pi / 2); ctx.close_path(); ctx.fill()
            blend(frame, self.sub, px + 35, py + (ph - self.sub.shape[0]) // 2, b)
        blend(frame, self.thx, (W - self.thx.shape[1]) // 2, 830, sstep(self.vo_end + 0.5, self.vo_end + 1.8, t))
        draw_brand(frame, t, self.vo_end + 1.0, 920)

CLASSES = dict(s01_open=S01, s02_title=S02, s03_sunlight=S03, s04_twilight=S04, s05_midnight=S05, s06_abyss=S06,
               s07_vents=S07, s08_trench=S08, s09_mapping=S09, s10_close=S10)

# ---------------------------------------------------------------- frame pipeline
class Renderer:
    def __init__(self, p):
        self.sc = CLASSES[p['sid']](p)
        self.a, self.s, self.c = new_buf()
        self.o, self.os, self.oc = new_buf()
    def frame(self, t):
        sc = self.sc
        if sc.static is not None: np.copyto(self.a, sc.static)
        else: self.c.set_source_rgb(0, 0, 0); self.c.paint()
        sc.draw(self.c, t); self.s.flush()
        z = lerp(sc.zoom[0], sc.zoom[1], t / sc.T)
        if abs(z - 1) > 1e-4:
            M = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]])
            cv2.warpAffine(self.a, M, (W, H), dst=self.o, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        else: np.copyto(self.o, self.a)
        if sc.vign: cv2.multiply(self.o, vignette_mask(), dst=self.o, scale=1 / 255)
        self.os.mark_dirty()
        ctx = self.oc
        if sc.hud:
            ha = sstep(0.6, 1.6, t) * (1 - sstep(sc.T - 0.8, sc.T - 0.2, t)) if sc.p['sid'] in ('s02_title', 's07_vents') else 1.0
            if sc.p['sid'] == 's02_title': ha *= sstep(3.2, 4.2, t)
            draw_hud(ctx, sc.depth(t), ha)
        for it in sc.items: it.draw(self.o, ctx, t)
        if hasattr(sc, 'overlay'): sc.overlay(self.o, ctx, t)
        self.os.flush()
        # fades
        fi = 1 - sstep(0, FADE, t); fo = sstep(sc.T - FADE, sc.T, t)
        if sc.p['sid'] == 's01_open': fi = 1 - sstep(0, 1.5, t); fo = sstep(sc.T - 1.0, sc.T, t)
        if sc.p['sid'] == 's02_title': fi = 1 - sstep(0, 0.9, t)
        if sc.p['sid'] == 's10_close': fo = sstep(sc.T - 1.5, sc.T, t)
        for amt, col in ((fi, sc.fade_in_col), (fo, sc.fade_out_col)):
            if amt > 0.002:
                cv2.addWeighted(self.o, 1 - amt, np.full_like(self.o, 0) if col == (0, 0, 0) else self._solid(col), amt, 0, dst=self.o)
        self.o[..., 3] = 255
        return self.o
    def _solid(self, col):
        k = '_sol' + str(col)
        if not hasattr(self, k):
            setattr(self, k, np.full((H, W, 4), [int(col[2] * 255), int(col[1] * 255), int(col[0] * 255), 255], np.uint8))
        return getattr(self, k)

def render_scene(p, out):
    r = Renderer(p); n = int(round(p['T'] * FPS)); tmp = out.replace('.mp4', '.tmp.mp4')
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), tmp]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        pr.stdin.write(r.frame(i / FPS).tobytes())
    pr.stdin.close(); rc = pr.wait()
    if rc == 0: os.replace(tmp, out)
    return rc

if __name__ == '__main__':
    plan = scene_plan()
    mode = sys.argv[1]
    if mode == 'plan':
        json.dump(plan, open('plan.json', 'w'), indent=1)
        for p in plan: print(p['sid'], round(p['start'], 2), p['T'])
        print('total', round(sum(p['T'] for p in plan), 2))
    elif mode == 'still':   # still <sid> <t> [<t> ...]
        p = next(q for q in plan if q['sid'] == sys.argv[2]); r = Renderer(p); os.makedirs('stills', exist_ok=True)
        for ts in sys.argv[3:]:
            f = r.frame(float(ts)); cv2.imwrite(f"stills/{p['sid']}_{ts}.jpg", f[..., :3], [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif mode == 'scene':
        os.makedirs('scenes', exist_ok=True)
        for sid in sys.argv[2:]:
            p = next(q for q in plan if q['sid'] == sid)
            import time; t0 = time.time(); rc = render_scene(p, f"scenes/{sid}.mp4"); print(sid, 'rc', rc, round(time.time() - t0, 1), 's', flush=True)
