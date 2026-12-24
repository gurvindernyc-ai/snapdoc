# Vertical Short from a long-form film: segments of the film (video + audio), blurred fill, hook text, burned captions from the SRT.
# Usage: python3 vshort.py <spec.json>   spec: {src, srt, segs:[[a,b],...], hook:[l1,l2], sub, out}
import sys, json, subprocess, re, textwrap, numpy as np, cv2
sys.path.insert(0, '/home/claude/snapdoc/pipeline')
import render as R
from render import text_img
SW, SH, FPS = 1080, 1920, 30
spec = json.load(open(sys.argv[1]))
def ts(s):
    h, m, r = s.split(':'); sec, ms = r.split(','); return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
caps = []
for blk in open(spec['srt']).read().strip().split('\n\n'):
    L = blk.strip().split('\n')
    if len(L) >= 3: a, b = L[1].split(' --> '); caps.append((ts(a), ts(b), ' '.join(L[2:])))
# map output time -> source time
segs = spec['segs']; offs = []; acc = 0.0
for a, b in segs: offs.append((acc, a, b)); acc += b - a
T = acc
R.W, R.H = SW, SH
def fit(im, maxw=1000):
    if im.shape[1] <= maxw: return im
    k = maxw / im.shape[1]; return cv2.resize(im, (maxw, int(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
h1 = fit(text_img(spec['hook'][0], "Black", 80, color=(255, 255, 255), display=True))
h2 = fit(text_img(spec['hook'][1], "Black", 80, color=(120, 225, 255), display=True))
lock = R.brand_lockup(); sub = text_img(spec.get('sub', 'Full film on the channel'), "Regular", 34, color=(200, 225, 240))
capimg = {}
def cap_at(st):
    for a, b, s in caps:
        if a <= st < b:
            if s not in capimg:
                lines = textwrap.wrap(s, 30)[:2]
                capimg[s] = [fit(text_img(l, "Bold", 52, color=(255, 255, 255))) for l in lines]
            return capimg[s]
    return []
vy, vh = 660, 608
tmpv = spec['out'].replace('.mp4', '.v.mp4')
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', tmpv], stdin=subprocess.PIPE)
fi = 0
for o, a, b in offs:
    dec = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-ss', f'{a:.3f}', '-i', spec['src'], '-t', f'{b - a:.3f}', '-r', str(FPS), '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    sw, sh = 1920, 1080
    n = int(round((b - a) * FPS))
    for k in range(n):
        raw = dec.stdout.read(sw * sh * 3)
        if len(raw) < sw * sh * 3: break
        fr = np.frombuffer(raw, np.uint8).reshape(sh, sw, 3)
        bg = cv2.resize(fr[:, 420:1500], (SW, SH), interpolation=cv2.INTER_AREA)
        bg = (cv2.GaussianBlur(bg, (0, 0), 28).astype(np.float32) * 0.35).astype(np.uint8)
        bg[vy:vy + vh] = cv2.resize(fr, (SW, vh), interpolation=cv2.INTER_AREA)
        t_out = o + k / FPS; st = a + k / FPS
        ha = min(1.0, t_out / 0.4)
        R.blend(bg, h1, (SW - h1.shape[1]) // 2, 250, ha); R.blend(bg, h2, (SW - h2.shape[1]) // 2, 250 + h1.shape[0] + 6, ha)
        y = vy + vh + 50
        for im in cap_at(st):
            R.blend(bg, im, (SW - im.shape[1]) // 2, y); y += im.shape[0] + 4
        R.blend(bg, lock, (SW - lock.shape[1]) // 2, 1660); R.blend(bg, sub, (SW - sub.shape[1]) // 2, 1780)
        enc.stdin.write(bg.tobytes()); fi += 1
    dec.stdout.close(); dec.wait()
enc.stdin.close(); enc.wait()
# audio: concat segments with 40 ms fades at joins
fl = ';'.join(f'[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.04,afade=t=out:st={b - a - 0.06:.3f}:d=0.06[a{i}]' for i, (a, b) in enumerate(segs))
fl += ';' + ''.join(f'[a{i}]' for i in range(len(segs))) + f'concat=n={len(segs)}:v=0:a=1[aout]'
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', spec['src'], '-i', tmpv, '-filter_complex', fl, '-map', '1:v', '-map', '[aout]',
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', spec['out']], check=True)
print('SHORT OK', spec['out'], round(T, 2), fi)
