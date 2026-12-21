# Fjord documentary compositor: grade, god rays, boat (+reflection), labels, depth diagram, captions, end card, sound.
import sys, os, math, subprocess, importlib.util, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude')
import render as R
from render import text_img, sentence_spans, sstep
import cams as C
W, H, FPS = 1920, 1080, C.FPS
R.W, R.H = W, H
N = int(C.T_END * FPS)
ASPECT = W / H
ONLY = [int(x) for x in sys.argv[1].split(',')] if len(sys.argv) > 1 else None
SUN = np.array([-0.30, 0.11, 1.0]); SUN /= np.linalg.norm(SUN)

def basis(t):
    p, g, fov = C.cam(t)
    o = np.array(p); fw = np.array(g) - o; fw /= np.linalg.norm(fw)
    rt = np.cross([0, 1, 0], fw); rt /= np.linalg.norm(rt); up = np.cross(fw, rt)
    return o, fw, rt, up, 1 / math.tan(math.radians(fov) / 2)
def project(P, t, direction=False):
    o, fw, rt, up, fl = basis(t)
    v = np.array(P) if direction else np.array(P) - o
    z = v @ fw
    if z <= 0.1: return None
    sx, sy = (v @ rt) / z * fl, (v @ up) / z * fl
    return (sx / ASPECT + 1) / 2 * W, (1 - sy) / 2 * H, z, fl * H / 2 / z

# ---------- narration timeline ----------
sp = importlib.util.spec_from_file_location('sc', '/home/claude/fjord/script.py'); sc = importlib.util.module_from_spec(sp); sp.loader.exec_module(sc)
starts, tcur, spans = {}, 1.0, []
for sid, txt in sc.SCENES:
    d = sf.info(f'/home/claude/fjord/vo/{sid}.wav').duration; starts[sid] = tcur
    for s_, a, b in sentence_spans(txt, d): spans.append((s_, tcur + a, tcur + b))
    tcur += d + 0.9
def capfix(s):
    for a, b in [("Twenty thousand", "20,000"), ("two hundred and five kilometres", "205 kilometres"), ("thirteen hundred metres", "1,300 metres"), ("a hundred metres", "100 metres")]:
        s = s.replace(a, b)
    return s
def wrap(s, n=58):
    words, lines, cur = s.split(), [], ''
    for w_ in words:
        if len(cur) + len(w_) + 1 > n: lines.append(cur); cur = w_
        else: cur = (cur + ' ' + w_).strip()
    lines.append(cur); return lines
caps = [([text_img(l, "SemiBold", 40, color=(245, 245, 245)) for l in wrap(capfix(s_))], a, b) for s_, a, b in spans]

# ---------- static overlays ----------
def lab(big, small, bigc=(255, 255, 255)):
    return text_img(big, "Black", 64, color=bigc, display=True, spacing=3), text_img(small, "SemiBold", 28, color=(225, 232, 240), spacing=3)
LABELS = [(1.6, 7.6, lab("20,000 YEARS AGO", "ICE SHEET  ·  MORE THAN 1 KM THICK")),
          (19.6, 22.6, lab("A FJORD", "A GLACIAL VALLEY FLOODED BY THE SEA")),
          (23.6, 31.8, lab("SOGNEFJORD, NORWAY", "205 km LONG  ·  1,308 m DEEP", (255, 222, 170)))]
tag = text_img("ILLUSTRATIVE RECONSTRUCTION  ·  RENDERED IN CODE", "SemiBold", 20, color=(220, 228, 236), spacing=3)
lock = R.brand_lockup(); endsub = text_img("True stories from the deep", "Regular", 36, color=(220, 230, 240))

def diagram(t, a0=33.2, a1=42.6):
    """Depth profile of the Sognefjord along its length: sill near the mouth, 1,308 m basin inland."""
    al = sstep(a0, a0 + 0.6, t) * (1 - sstep(a1 - 0.6, a1, t))
    if al <= 0: return None
    w, h = 1120, 420
    buf = np.zeros((h, w, 4), np.uint8)
    s = cairo.ImageSurface.create_for_data(memoryview(buf.reshape(-1)), cairo.FORMAT_ARGB32, w, h); c = cairo.Context(s)
    c.set_source_rgba(0.02, 0.05, 0.08, 0.72); c.rectangle(0, 0, w, h); c.fill()
    x0, x1, ys, yb = 70, w - 40, 90, 370       # sea level y=ys, 1,400 m at y=yb
    def Y(depth): return ys + depth / 1400 * (yb - ys)
    # profile points (distance fraction from mouth, depth m) — schematic of published figures
    pts = [(0.0, 60), (0.04, 100), (0.08, 200), (0.14, 600), (0.22, 1000), (0.35, 1250), (0.45, 1308), (0.55, 1200), (0.66, 1050), (0.78, 800), (0.88, 500), (0.95, 300), (1.0, 150)]
    prog = sstep(a0 + 0.3, a0 + 3.5, t)
    c.set_source_rgba(0.35, 0.65, 0.85, 0.35); c.rectangle(x0, ys, x1 - x0, yb - ys); c.fill()   # water
    c.move_to(x0, h);
    xs = [x0 + (x1 - x0) * f for f, _ in pts]
    for (f, dep), X in zip(pts, xs):
        if f <= prog: c.line_to(X, Y(dep))
    c.line_to(x0 + (x1 - x0) * prog, h); c.close_path()
    c.set_source_rgba(0.16, 0.14, 0.13, 1); c.fill()
    c.set_source_rgba(1, 1, 1, 0.9); c.set_line_width(2); c.move_to(x0, ys); c.line_to(x1, ys); c.stroke()
    def T(txt, x, y, size, col=(1, 1, 1), a=1.0, bold=True):
        c.select_font_face('Inter', 0, 1 if bold else 0); c.set_font_size(size); c.set_source_rgba(*col, a); c.move_to(x, y); c.show_text(txt)
    T("SOGNEFJORD  ·  DEPTH PROFILE (SIMPLIFIED)", 30, 44, 26, (0.85, 0.92, 1.0))
    T("SEA", x0 - 2, ys - 10, 18, (0.8, 0.9, 1.0)); T("MOUTH", x0, h - 14, 20, (0.8, 0.85, 0.9)); T("INLAND  →", x1 - 120, h - 14, 20, (0.8, 0.85, 0.9))
    a2 = sstep(a0 + 3.0, a0 + 3.8, t)
    if a2 > 0:   # sill callout
        X = x0 + (x1 - x0) * 0.04; c.set_source_rgba(1, 0.8, 0.35, a2); c.set_line_width(2.5)
        c.move_to(X + 4, Y(100) + 4); c.line_to(X + 40, Y(100) + 56); c.stroke()
        T("SILL  ~100 m", X + 44, Y(100) + 70, 24, (1, 0.8, 0.35), a2)
    a3 = sstep(a0 + 1.6, a0 + 2.4, t)
    if a3 > 0:
        X = x0 + (x1 - x0) * 0.45; c.set_source_rgba(0.6, 0.9, 1, a3); c.set_line_width(2)
        c.move_to(X, ys + 4); c.line_to(X, Y(1308) - 4); c.stroke()
        T("1,308 m", X + 10, (ys + Y(1308)) / 2, 28, (0.6, 0.9, 1), a3)
    s.flush()
    return buf, al

def boat_layer(px_per_m, t):
    """Gaff schooner seen from the side-rear, sails backlit by a low sun. Returns BGRA premult and anchor (waterline centre)."""
    k = px_per_m; S = 2
    w, h = int(60 * k * S) + 8, int(40 * k * S) + 8
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(surf)
    c.scale(S * k, S * k); c.translate(30, 34); c.rotate(0.02 * math.sin(t * 1.3))
    hull = (0.06, 0.05, 0.06)
    c.move_to(-13, -1.2); c.curve_to(-11, 0.9, 10, 1.0, 14, -1.6); c.line_to(13.5, -2.6); c.curve_to(5, -2.0, -6, -2.0, -13, -2.4); c.close_path()
    c.set_source_rgb(*hull); c.fill()
    c.set_source_rgba(1, 0.72, 0.42, 0.7); c.set_line_width(0.18); c.move_to(-13, -2.4); c.curve_to(-6, -2.0, 5, -2.0, 13.5, -2.6); c.stroke()
    c.rectangle(-8, -3.6, 5, 1.3); c.set_source_rgb(*hull); c.fill()
    for i in range(4): c.rectangle(-7.4 + i * 1.1, -3.2, 0.5, 0.45); c.set_source_rgba(1, 0.8, 0.45, 0.9); c.fill()
    for mx, mh in [(-2.0, 21.0), (5.0, 17.5)]:
        c.move_to(mx, -2.2); c.line_to(mx, -2.2 - mh); c.set_source_rgb(*hull); c.set_line_width(0.28); c.stroke()
    def sail(pts, glow):
        c.move_to(*pts[0])
        for p in pts[1:]: c.line_to(*p)
        c.close_path()
        g = cairo.LinearGradient(pts[0][0], 0, pts[1][0] + 4, 0)
        g.add_color_stop_rgba(0, 1.0, 0.86, 0.62, 0.97); g.add_color_stop_rgba(1, 0.95 * glow, 0.62 * glow, 0.40 * glow, 0.97)
        c.set_source(g); c.fill_preserve(); c.set_source_rgba(0.3, 0.2, 0.15, 0.6); c.set_line_width(0.12); c.stroke()
    b = 0.5 * math.sin(t * 0.8)
    sail([(-1.7, -3.2), (-1.7, -21.0), (-9.5 + b, -17.0), (-11.5 + b, -3.6)], 0.8)
    sail([(5.3, -3.2), (5.3, -18.0), (0.0 + b, -15.0), (-0.6 + b, -3.4)], 0.9)
    sail([(5.6, -3.0), (5.2, -17.0), (13.8, -2.8)], 1.0)
    c.move_to(-2.0, -23.2); c.line_to(0.2 + 0.4 * math.sin(t * 4), -22.6); c.line_to(-2.0, -22.0); c.set_source_rgba(0.85, 0.25, 0.15, 1); c.fill()
    surf.flush()
    a = np.frombuffer(surf.get_data(), np.uint8).reshape(h, w, 4)
    a = cv2.resize(a, (max(1, w // S), max(1, h // S)), interpolation=cv2.INTER_AREA)
    return a, (int(30 * k), int(34 * k))

def over(dst, src, x0, y0, op=1.0):
    h, w = src.shape[:2]; xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb: return
    s = src[ya - y0:yb - y0, xa - x0:xb - x0].astype(np.float32); al = s[:, :, 3:4] / 255.0 * op
    d = dst[ya:yb, xa:xb].astype(np.float32)
    dst[ya:yb, xa:xb] = np.clip(d * (1 - al) + s[:, :, :3] * op, 0, 255).astype(np.uint8)

# grading LUTs
x = np.arange(256) / 255.0
curve = np.clip(x + 0.075 * np.sin(2 * np.pi * (x - 0.5)), 0, 1)   # gentle S-curve
lut_r = (np.clip(curve * 1.03, 0, 1) * 255).astype(np.uint8); lut_g = (curve * 255).astype(np.uint8); lut_b = (np.clip(curve * 0.97 + 0.01, 0, 1) * 255).astype(np.uint8)
lut = np.dstack([lut_b, lut_g, lut_r]).astype(np.uint8).reshape(256, 1, 3)
sat_lut = np.clip(np.arange(256) * 1.22, 0, 255).astype(np.uint8)
rng = np.random.default_rng(7)
grain = [np.clip(rng.normal(0, 2.6, (H, W, 1)), -9, 9).astype(np.int16) for _ in range(4)]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
vig8 = cv2.merge([(np.clip(1 - 0.35 * (((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.68)) ** 2), 0.45, 1) * 255).astype(np.uint8)] * 3)

def frame(f, bg):
    t = f / FPS
    fr = cv2.cvtColor(bg, cv2.COLOR_RGB2BGR)
    # god rays from the sun
    sp_ = project(SUN, t, direction=True)
    if sp_ is not None:
        cys0 = sp_[1] / 4
        q = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        lum = cv2.cvtColor(q, cv2.COLOR_BGR2GRAY)
        m = cv2.threshold(lum, 238, 255, cv2.THRESH_TOZERO)[1]
        m[int(min(H // 4, max(0, cys0 + 40))):] = 0
        acc = np.zeros_like(m, np.float32); cxs, cys = sp_[0] / 4, sp_[1] / 4
        for k in range(12):
            sc_ = 1 - k * 0.03; M = np.float32([[sc_, 0, cxs * (1 - sc_)], [0, sc_, cys * (1 - sc_)]])
            acc += cv2.warpAffine(m, M, (W // 4, H // 4)).astype(np.float32) * (0.92 ** k)
        acc = cv2.GaussianBlur(acc / 16.0, (0, 0), 2)
        rays = cv2.resize(np.clip(acc, 0, 255).astype(np.uint8), (W, H))
        fr = cv2.add(fr, cv2.merge([cv2.multiply(rays, 0.45), cv2.multiply(rays, 0.62), cv2.multiply(rays, 0.75)]))
    # boat
    if t >= 22.0:
        P = C.boat(t); pr = project(P, t)
        if pr is not None and -400 < pr[0] < W + 400 and pr[3] > 0.6:
            lay, (ax, ay) = boat_layer(pr[3], t)
            fogk = 1 - math.exp(-pr[2] * 0.00045)
            fogc = np.array([200, 190, 185], np.float32)
            lay = lay.astype(np.float32); al = lay[:, :, 3:4] / 255.0
            lay[:, :, :3] = lay[:, :, :3] * (1 - fogk) + fogc * al * fogk; lay = lay.astype(np.uint8)
            x0, y0 = int(pr[0]) - ax, int(pr[1]) - ay
            top = lay[:ay + 1]; ref = cv2.flip(top, 0); rh, rw = ref.shape[:2]
            my, mx = np.mgrid[0:rh, 0:rw].astype(np.float32)
            mx += (0.6 + my * 0.04) * np.sin(my * 0.5 - t * 4.0); my *= 1.05
            ref = cv2.remap(ref, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            fade = np.clip(1 - np.arange(rh) / (rh * 0.9), 0, 1)[:, None, None]
            ref = (ref.astype(np.float32) * fade * np.array([0.7, 0.72, 0.8, 1.0])).astype(np.uint8)
            over(fr, ref, x0, int(pr[1]) + 1, 0.55)
            over(fr, lay, x0, y0, 1.0)
            # wake
    # grade
    fr = cv2.LUT(fr, lut)
    hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV); hsv[:, :, 1] = cv2.LUT(hsv[:, :, 1], sat_lut); fr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    small = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    br = cv2.GaussianBlur(cv2.subtract(small, (222, 222, 222, 0)), (0, 0), 8)
    fr = cv2.add(fr, cv2.multiply(cv2.resize(br, (W, H)), (0.6, 0.8, 1.0, 0)))
    fr = cv2.multiply(fr, vig8, scale=1 / 255)
    fr = np.clip(fr.astype(np.int16) + grain[f % 4], 0, 255).astype(np.uint8)
    # overlays
    if not os.environ.get('NOCAP'): R.blend(fr, tag, W - tag.shape[1] - 40, 34, 0.7 * sstep(0.5, 1.5, t) * (1 - sstep(C.T_END - 4.2, C.T_END - 3.6, t)))
    for a, b, (big, small_) in LABELS:
        al = sstep(a, a + 0.6, t) * (1 - sstep(b - 0.6, b, t))
        if al > 0:
            bw, bh = max(big.shape[1], small_.shape[1]) + 60, big.shape[0] + small_.shape[0] + 50
            fr[70:70 + bh, 50:50 + bw] = (fr[70:70 + bh, 50:50 + bw] * (1 - 0.5 * al)).astype(np.uint8)
            R.blend(fr, big, 80, 90, al); R.blend(fr, small_, 84, 90 + big.shape[0] + 10, al)
    dg = diagram(t)
    if dg is not None:
        buf, al = dg; buf = cv2.resize(buf, (int(buf.shape[1] * 0.8), int(buf.shape[0] * 0.8)), interpolation=cv2.INTER_AREA); over(fr, buf, W - buf.shape[1] - 50, 90, al)
    for imgs, a, b in ([] if os.environ.get('NOCAP') else caps):
        if a - 0.05 <= t < b:
            al = sstep(a - 0.05, a + 0.15, t) * (1 - sstep(b - 0.15, b, t)); y = H - 70 - sum(im.shape[0] + 6 for im in imgs)
            for im in imgs:
                x0 = (W - im.shape[1]) // 2
                fr[y - 4:y + im.shape[0] + 4, x0 - 14:x0 + im.shape[1] + 14] = (fr[y - 4:y + im.shape[0] + 4, x0 - 14:x0 + im.shape[1] + 14] * (1 - 0.45 * al)).astype(np.uint8)
                R.blend(fr, im, x0, y, al); y += im.shape[0] + 6
    ae = sstep(C.T_END - 3.6, C.T_END - 2.9, t)
    if ae > 0:
        fr = (fr * (1 - 0.45 * ae)).astype(np.uint8)
        R.blend(fr, lock, (W - lock.shape[1]) // 2, H // 2 - 70, ae); R.blend(fr, endsub, (W - endsub.shape[1]) // 2, H // 2 + 50, ae)
    if t < 0.8: fr = (fr * sstep(0, 0.8, t)).astype(np.uint8)
    if t > C.T_END - 0.8: fr = (fr * (1 - sstep(C.T_END - 0.8, C.T_END, t))).astype(np.uint8)
    return fr

if ONLY:
    for k in ONLY:
        bg = subprocess.run(['./fjord', str(W), str(H), 'cams.txt', str(k)], capture_output=True).stdout
        cv2.imwrite(f'c_{k}.jpg', frame(k, np.frombuffer(bg, np.uint8).reshape(H, W, 3)), [cv2.IMWRITE_JPEG_QUALITY, 90])
    sys.exit()

# full render: background frames are produced by bg.sh into raw/ ; composite + encode
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', 'fjord_v.mp4'], stdin=subprocess.PIPE)
src = subprocess.Popen(['./fjord', str(W), str(H), 'cams.txt'], stdout=subprocess.PIPE).stdout
for f in range(N):
    bg = np.frombuffer(src.read(W * H * 3), np.uint8).reshape(H, W, 3)
    enc.stdin.write(frame(f, bg).tobytes())
    if f % 60 == 0: print('frame', f, flush=True)
enc.stdin.close(); enc.wait()

# ---------- sound ----------
from scipy.signal import butter, sosfilt
AR = 48000; n = int(C.T_END * AR); tt = np.arange(n) / AR
voice = np.zeros(n)
for sid, _ in sc.SCENES:
    v, sr = sf.read(f'/home/claude/fjord/vo/{sid}.wav'); v = v if v.ndim == 1 else v.mean(1)
    v = np.interp(np.arange(int(len(v) * AR / sr)) / AR, np.arange(len(v)) / sr, v)
    s0 = int(starts[sid] * AR); voice[s0:s0 + len(v)] += v[:n - s0]
def hz(m): return 440 * 2 ** ((m - 69) / 12)
pad = np.zeros(n)
prog = [[38, 45, 50, 57, 62], [36, 43, 48, 55, 64], [41, 48, 53, 57, 60], [38, 45, 50, 54, 57]]
seg = C.T_END / 6
for ci in range(7):
    ch = prog[ci % 4]; a, b = ci * seg - 1, (ci + 1) * seg + 2
    env = np.clip((tt - a) / 2.5, 0, 1) * np.clip((b - tt) / 2.5, 0, 1)
    for k, m in enumerate(ch):
        pad += env * [0.26, 0.17, 0.13, 0.09, 0.06][k] * (np.sin(2 * np.pi * hz(m) * tt) + 0.2 * np.sin(2 * np.pi * hz(m) * 2.004 * tt)) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.08 * tt + k))
wind = sosfilt(butter(2, [250, 1800], 'bandpass', fs=AR, output='sos'), rng.normal(0, 1, n)) * (0.4 + 0.3 * np.sin(2 * np.pi * 0.06 * tt) ** 2)
lap = sosfilt(butter(2, [90, 700], 'bandpass', fs=AR, output='sos'), rng.normal(0, 1, n)) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.3 * tt) ** 4) * np.clip((tt - 21) / 3, 0, 1)
crack = np.zeros(n)
for c0, g in [(8.8, 1.0), (12.5, 0.6), (15.8, 0.8)]:
    s0 = int(c0 * AR); L = int(2.5 * AR); xx_ = np.arange(L) / AR
    crack[s0:s0 + L] += (rng.normal(0, 1, L) * np.exp(-xx_ * 6) * 0.5 + np.sin(2 * np.pi * 34 * xx_) * np.exp(-xx_ * 1.4)) * g
rush = sosfilt(butter(2, [60, 1200], 'bandpass', fs=AR, output='sos'), rng.normal(0, 1, n)) * np.clip((tt - 18.2) / 0.8, 0, 1) * np.clip((22.5 - tt) / 1.5, 0, 1)
env = np.convolve(np.abs(voice), np.ones(2400) / 2400, 'same'); duck = 1 - 0.55 * np.clip(env / (env.max() * 0.25 + 1e-9), 0, 1)
fade = np.clip(tt / 2, 0, 1) * np.clip((C.T_END - tt) / 2.5, 0, 1)
mix = voice + (pad * 0.13 + wind * 0.05 + lap * 0.06 + rush * 0.12) * duck * fade + crack * 0.22
mix /= np.abs(mix).max() * 1.05
sf.write('fjord.wav', np.stack([mix, mix], 1), AR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'fjord_v.mp4', '-i', 'fjord.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', 'How a Fjord Is Made 1080p.mp4'], check=True)
print('DONE')
