# Ep13 vertical Shorts cut from the film: film frames (no burned captions) + big captions + hook text + pointer to the full film.
# Usage: python3 shorts.py bomb|trench
import sys, subprocess, numpy as np, cv2, cairocffi as cairo, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/deepest')
import film as F
F.captions = lambda c, t: None
B = '/home/claude/wg'; SW, SH, FPS = 1080, 1920, 30
CUTS = {
 'bomb':   dict(segs=[('s01', 's01'), ('s09', 's10')], hook=('THE NAVY LOST AN H-BOMB', "IT'S STILL DOWN THERE"), out='s30_lost_h_bomb.mp4'),
 'trench': dict(segs=[('s15', 's17')], hook=('WE POLLUTED THE', 'DEEPEST PLACE ON EARTH'), out='s31_deepest_pollution.mp4'),
}
k = sys.argv[1]; P = CUTS[k]
segs = [(F.T0[a] - 0.15, F.T1[b] - 0.2) for a, b in P['segs']]
TAIL = 2.5; total = sum(b - a for a, b in segs) + TAIL
def film_t(u):
    for a, b in segs:
        if u < b - a: return a + u
        u -= b - a
    return None
caps = [(a_, b_, s) for a_, b_, s in F.CAPS]
def txt(c, s, x, y, size, col=(1, 1, 1), a=1.0, wmax=1000):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    while c.text_extents(s)[4] > wmax: size -= 2; c.set_font_size(size)
    wd = c.text_extents(s)[4]; c.move_to(x - wd / 2, y); c.text_path(s)
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_source_rgba(0, 0, 0, 0.8 * a); c.set_line_width(size / 7); c.stroke_preserve(); c.set_source_rgba(*col, a); c.fill()
def wrap(s, n=24):
    out, cur = [], ''
    for w in s.split():
        if len(cur) + len(w) + 1 > n and cur: out.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
    if cur: out.append(cur)
    return out
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', f'{B}/{k}_v.mp4'], stdin=subprocess.PIPE)
last = None
for i in range(int(total * FPS)):
    u = i / FPS; ft = film_t(u)
    fr = F.render(ft) if ft is not None else last
    if ft is not None: last = fr
    big = cv2.resize(fr, (int(SH * 16 / 9), SH))[:, (int(SH * 16 / 9) - SW) // 2:][:, :SW]
    bg = cv2.GaussianBlur(big, (0, 0), 25) * 0.35
    canvas = bg.astype(np.uint8); fh = int(SW * 9 / 16); y0 = 560
    canvas[y0:y0 + fh] = cv2.resize(fr, (SW, fh), interpolation=cv2.INTER_AREA)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, SW, SH); buf = np.ndarray((SH, SW, 4), np.uint8, surf.get_data())
    buf[..., :3] = canvas; buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
    txt(c, P['hook'][0], SW / 2, 300, 92); txt(c, P['hook'][1], SW / 2, 410, 92, (1.0, 0.78, 0.3))
    txt(c, '3D scenes: illustrations / reconstructions, not footage', SW / 2, y0 + fh + 45, 28, (0.7, 0.75, 0.82))
    if ft is not None:
        for a_, b_, s in caps:
            if a_ <= ft < b_:
                for j, line in enumerate(wrap(s)): txt(c, line, SW / 2, y0 + fh + 150 + 82 * j, 64)
                break
    e = min(1, max(0, (u - (total - TAIL)) / 0.5))
    if e > 0:
        c.set_source_rgba(0, 0.01, 0.02, 0.8 * e); c.rectangle(0, y0, SW, fh); c.fill()
        txt(c, 'Full film on the channel:', SW / 2, y0 + 240, 50, (0.45, 0.88, 1.0), e)
        txt(c, "The Deepest Things We've Left", SW / 2, y0 + 320, 56, (1, 1, 1), e); txt(c, 'in the Ocean', SW / 2, y0 + 390, 56, (1, 1, 1), e)
    txt(c, 'Hadal Stories', SW / 2, SH - 140, 40, (0.75, 0.82, 0.9))
    surf.flush(); enc.stdin.write(buf[..., :3].copy().tobytes())
enc.stdin.close(); enc.wait()
a, sr = sf.read(f'{B}/film_audio.wav'); parts = []
for s0, s1 in segs:
    seg = a[int(s0 * sr):int(s1 * sr)].copy(); n = int(0.08 * sr); seg[:n] *= np.linspace(0, 1, n); seg[-n:] *= np.linspace(1, 0, n); parts.append(seg)
tail = np.zeros(int(TAIL * sr)); aud = np.concatenate(parts + [tail]); sf.write(f'{B}/{k}_a.wav', aud, sr)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{B}/{k}_v.mp4', '-i', f'{B}/{k}_a.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', f'{B}/{P["out"]}'], check=True)
print('SHORT OK', P['out'], round(total, 1))
