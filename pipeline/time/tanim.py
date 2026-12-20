# Motion-graphics animation for "2019 was 8 years ago" (1080x1920, no captions)
import math, subprocess, sys
import numpy as np, cairocffi as cairo
W, H, FPS = 1080, 1920, 30
T = 0.6 + 53.75 + 2.4
OUT = '/home/claude/time/anim.mp4'
GOLD = (1.0, 0.78, 0.30); CYAN = (0.45, 0.88, 1.0); WHITE = (0.95, 0.96, 0.98); DIM = (0.55, 0.62, 0.72)

def ss(a, b, t):
    x = min(max((t - a) / (b - a), 0), 1); return x * x * (3 - 2 * x)
def ease_out(a, b, t):
    x = min(max((t - a) / (b - a), 0), 1); return 1 - (1 - x) ** 3

def text(c, s, x, y, size, col=WHITE, a=1.0, weight=cairo.FONT_WEIGHT_BOLD, center=True, spacing=0):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, weight); c.set_font_size(size)
    if spacing:
        w = sum(c.text_extents(ch)[4] + spacing for ch in s) - spacing
    else:
        w = c.text_extents(s)[4]
    xx = x - w / 2 if center else x
    c.set_source_rgba(*col, a)
    if spacing:
        for ch in s:
            c.move_to(xx, y); c.show_text(ch); xx += c.text_extents(ch)[4] + spacing
    else:
        c.move_to(xx, y); c.show_text(s)

def bg(c, t):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.03, 0.05, 0.10); g.add_color_stop_rgb(1, 0.01, 0.015, 0.03)
    c.set_source(g); c.paint()
    # slow drifting dust
    rng = np.random.default_rng(1)
    for k in range(70):
        x = (rng.uniform(0, W) + t * rng.uniform(4, 14)) % W
        y = (rng.uniform(0, H) - t * rng.uniform(6, 20)) % H
        c.set_source_rgba(0.6, 0.75, 0.95, rng.uniform(0.05, 0.18)); c.arc(x, y, rng.uniform(1, 3), 0, 6.283); c.fill()

def fade(t, a, b, d=0.4):
    return ss(a, a + d, t) * (1 - ss(b - d, b, t))

def sc_years(c, t):
    al = fade(t, 0.0, 6.11)
    if al <= 0: return
    if t < 3.1:
        # slot-machine roll 2019 -> 2027
        p = ease_out(0.2, 2.6, t) * 8
        base = 2019 + p
        for k in range(-2, 3):
            yr = math.floor(base) + k
            if yr < 2019 or yr > 2027: continue
            off = (yr - base) * 260
            a = max(0, 1 - abs(off) / 420) * al
            text(c, str(yr), W / 2, 820 + off, 230, GOLD if yr == 2027 and abs(off) < 30 else WHITE, a)
        text(c, "ALMOST HERE", W / 2, 1080, 40, DIM, al * ss(2.4, 2.9, t), spacing=8)
    else:
        a2 = al * ss(3.0, 3.5, t)
        x0, x1, y = 140, 940, 860
        c.set_line_width(4); c.set_source_rgba(*DIM, a2); c.move_to(x0, y); c.line_to(x1, y); c.stroke()
        for i in range(9):
            x = x0 + (x1 - x0) * i / 8
            ap = a2 * ss(3.1 + i * 0.08, 3.4 + i * 0.08, t)
            c.set_source_rgba(*WHITE, ap); c.arc(x, y, 7, 0, 6.283); c.fill()
            if i in (0, 8):
                text(c, str(2019 + i), x, y + 80, 52, GOLD if i == 8 else WHITE, ap)
        p = ease_out(3.6, 5.4, t)
        xd = x0 + (x1 - x0) * p
        g = cairo.RadialGradient(xd, y, 0, xd, y, 60); g.add_color_stop_rgba(0, *CYAN, 0.9 * a2); g.add_color_stop_rgba(1, *CYAN, 0)
        c.set_source(g); c.arc(xd, y, 60, 0, 6.283); c.fill()
        c.set_source_rgba(*CYAN, a2); c.set_line_width(5); c.move_to(x0, y); c.line_to(xd, y); c.stroke()
        text(c, "8 YEARS", W / 2, y - 120, 110, CYAN, a2 * ss(4.6, 5.2, t))

def sc_clock(c, t):
    al = fade(t, 6.0, 8.8)
    if al <= 0: return
    cx, cy, r = W / 2, 820, 300
    c.set_line_width(10); c.set_source_rgba(*WHITE, al); c.arc(cx, cy, r, 0, 6.283); c.stroke()
    for i in range(12):
        a = i / 12 * 6.283; c.set_line_width(6 if i % 3 == 0 else 3)
        c.move_to(cx + math.cos(a) * (r - 30), cy + math.sin(a) * (r - 30)); c.line_to(cx + math.cos(a) * (r - 8), cy + math.sin(a) * (r - 8)); c.stroke()
    spin = (t - 6.0) ** 2 * 6.0
    for k in range(10):    # motion blur trail
        ang = spin - k * 0.06 - 1.57
        c.set_source_rgba(*GOLD, al * (1 - k / 10) * 0.8); c.set_line_width(10)
        c.move_to(cx, cy); c.line_to(cx + math.cos(ang) * (r - 60), cy + math.sin(ang) * (r - 60)); c.stroke()
        ang2 = spin / 12 - k * 0.01 - 1.57
        c.set_source_rgba(*WHITE, al * (1 - k / 10) * 0.8); c.set_line_width(16)
        c.move_to(cx, cy); c.line_to(cx + math.cos(ang2) * (r - 140), cy + math.sin(ang2) * (r - 140)); c.stroke()
    c.set_source_rgba(*WHITE, al); c.arc(cx, cy, 16, 0, 6.283); c.fill()

def sc_chart(c, t):
    al = fade(t, 8.6, 16.6)
    if al <= 0: return
    x0, x1, y0, y1 = 170, 930, 1180, 560
    c.set_line_width(4); c.set_source_rgba(*DIM, al)
    c.move_to(x0, y1 - 20); c.line_to(x0, y0); c.line_to(x1, y0); c.stroke()
    text(c, "AGE", (x0 + x1) / 2, y0 + 95, 38, DIM, al, spacing=6)
    for a in (14, 30, 50, 70, 94):
        x = x0 + (x1 - x0) * (a - 14) / 80; text(c, str(a), x, y0 + 50, 34, WHITE, al)
    text(c, "HOW FAST THE LAST", (x0 + x1) / 2, 420, 40, WHITE, al, spacing=4)
    text(c, "10 YEARS FELT", (x0 + x1) / 2, 475, 40, WHITE, al, spacing=4)
    text(c, "faster", x0 - 20, y1 + 10, 30, CYAN, al, cairo.FONT_WEIGHT_NORMAL, center=False) if False else None
    p = ease_out(9.4, 14.5, t)
    c.set_source_rgba(*CYAN, al); c.set_line_width(9)
    n = 120
    pts = []
    for i in range(int(n * p) + 1):
        a = 14 + 80 * i / n
        v = 1 - math.exp(-(a - 10) / 18)           # rises, then levels off around 50
        pts.append((x0 + (x1 - x0) * (a - 14) / 80, y0 - 40 - (y0 - y1 - 60) * v))
    if len(pts) > 1:
        c.move_to(*pts[0])
        for q in pts[1:]: c.line_to(*q)
        c.stroke()
        g = cairo.RadialGradient(*pts[-1], 0, *pts[-1], 40); g.add_color_stop_rgba(0, *CYAN, al); g.add_color_stop_rgba(1, *CYAN, 0)
        c.set_source(g); c.arc(*pts[-1], 40, 0, 6.283); c.fill()
    text(c, "Wittmann & Lehnhoff, Psychological Reports, 2005", W / 2, 1340, 26, DIM, al * ss(10, 11, t), cairo.FONT_WEIGHT_NORMAL)

def pie(c, cx, cy, r, frac, al, label, pct):
    c.set_source_rgba(*DIM, al * 0.35); c.arc(cx, cy, r, 0, 6.283); c.fill()
    if frac > 0:
        c.set_source_rgba(*GOLD, al); c.move_to(cx, cy); c.arc(cx, cy, r, -1.5708, -1.5708 + 6.283 * frac); c.close_path(); c.fill()
    c.set_line_width(4); c.set_source_rgba(*WHITE, al); c.arc(cx, cy, r, 0, 6.283); c.stroke()
    text(c, label, cx, cy + r + 80, 52, WHITE, al)
    text(c, pct, cx, cy + r + 145, 44, GOLD, al)

def sc_pies(c, t):
    al = fade(t, 16.4, 24.3)
    if al <= 0: return
    text(c, "1 YEAR OF YOUR LIFE", W / 2, 430, 56, WHITE, al * ss(16.5, 17.0, t), spacing=3)
    a1 = al * ss(18.4, 18.9, t)
    pie(c, W / 2 - 230, 760, 190, 0.2 * ease_out(18.8, 20.0, t), a1, "AGE 5", "1/5 = 20%")
    a2 = al * ss(21.7, 22.2, t)
    pie(c, W / 2 + 230, 760, 190, 0.025 * ease_out(22.1, 23.0, t), a2, "AGE 40", "1/40 = 2.5%")

def sc_frames(c, t):
    al = fade(t, 24.0, 33.3)
    if al <= 0: return
    text(c, "NEW IMAGES PER SECOND", W / 2, 430, 50, WHITE, al * ss(24.3, 24.8, t), spacing=3)
    for row, (y, gap, lab, col) in enumerate(((640, 70, "YOUNGER BRAIN", CYAN), (1000, 210, "OLDER BRAIN", GOLD))):
        ar = al * ss(25.0 + row * 1.5, 25.5 + row * 1.5, t)
        text(c, lab, W / 2, y - 40, 38, col, ar, spacing=5)
        c.set_source_rgba(*DIM, ar * 0.5); c.rectangle(0, y, W, 150); c.fill()
        off = (t * 140) % gap
        x = -gap + off
        while x < W + gap:
            c.set_source_rgba(*col, ar * 0.85); c.rectangle(x, y + 18, 56, 114); c.fill()
            x += gap
        for k in range(14):                     # sprocket holes
            c.set_source_rgba(0.02, 0.03, 0.05, ar); c.rectangle((k * 80 + off * 0.6) % W, y + 4, 30, 8); c.fill()
            c.rectangle((k * 80 + off * 0.6) % W, y + 138, 30, 8); c.fill()
    text(c, "Adrian Bejan, European Review, 2019", W / 2, 1300, 26, DIM, al * ss(26, 27, t), cairo.FONT_WEIGHT_NORMAL)

def sc_calendar(c, t):
    al = fade(t, 33.0, 41.2)
    if al <= 0: return
    text(c, "2020", W / 2, 470, 120, WHITE, al * ss(33.2, 33.8, t))
    gx, gy, cw = 150, 560, 112
    for i in range(35):
        r, q = divmod(i, 7)
        x, y = gx + q * cw, gy + r * cw
        wob = math.sin(t * 3 + i) * 6 * ss(35, 37, t)
        a = al * ss(33.4 + i * 0.02, 33.8 + i * 0.02, t)
        blur = ss(35.5, 38.5, t)
        for k in range(1 + int(blur * 4)):
            c.set_source_rgba(*WHITE, a * (0.5 if k == 0 else 0.12)); c.rectangle(x + wob + k * 10 * blur, y, cw - 14, cw - 14); c.fill()

def sc_same(c, t):
    al = fade(t, 41.0, 45.9)
    if al <= 0: return
    squeeze = ease_out(42.5, 45.2, t)
    n = 12; total = 900 * (1 - 0.7 * squeeze); w = 90
    for i in range(n):
        x = W / 2 - total / 2 + total * i / (n - 1) - w / 2
        c.set_source_rgba(*DIM, al * 0.75); c.rectangle(x, 700, w, 300); c.fill()
        c.set_source_rgba(*WHITE, al * 0.25); c.rectangle(x + 15, 730, w - 30, 14); c.fill()
    text(c, "SAME DAY, AGAIN", W / 2, 600, 46, DIM, al * ss(41.3, 41.8, t), spacing=5)

def sc_new(c, t):
    al = ss(45.7, 46.3, t)
    if al <= 0: return
    cols = [(1.0, 0.45, 0.35), (0.45, 0.88, 1.0), (1.0, 0.78, 0.30), (0.55, 0.95, 0.55), (0.80, 0.55, 1.0), (1.0, 0.6, 0.8)]
    spread = ease_out(46.0, 50.5, t)
    n = 12; total = 260 + 760 * spread; w = 70 + 20 * spread
    for i in range(n):
        x = W / 2 - total / 2 + total * i / (n - 1) - w / 2
        hgt = 300 + 60 * math.sin(i * 1.7 + t)
        c.set_source_rgba(*cols[i % 6], al * 0.85); c.rectangle(x, 850 - hgt / 2, w, hgt); c.fill()
    a2 = ss(51.8, 52.4, t)
    if a2 > 0:
        g = cairo.RadialGradient(W / 2, 520, 0, W / 2, 520, 420); g.add_color_stop_rgba(0, *GOLD, 0.35 * a2); g.add_color_stop_rgba(1, *GOLD, 0)
        c.set_source(g); c.arc(W / 2, 520, 420, 0, 6.283); c.fill()
        text(c, "2027", W / 2, 600, 220, GOLD, a2)

enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', OUT], stdin=subprocess.PIPE)
buf = np.zeros((H, W, 4), np.uint8)
surf = cairo.ImageSurface.create_for_data(memoryview(buf.reshape(-1)), cairo.FORMAT_ARGB32, W, H)
only = float(sys.argv[1]) if len(sys.argv) > 1 else None
frames = [int(only * FPS)] if only is not None else range(int(T * FPS))
for f in frames:
    t = f / FPS
    c = cairo.Context(surf)
    bg(c, t)
    for fn in (sc_years, sc_clock, sc_chart, sc_pies, sc_frames, sc_calendar, sc_same, sc_new):
        fn(c, t)
    surf.flush()
    if only is not None:
        import cv2; cv2.imwrite(f'/home/claude/time/still_{only}.png', buf[:, :, :3]); break
    enc.stdin.write(buf.tobytes())
enc.stdin.close(); enc.wait()
