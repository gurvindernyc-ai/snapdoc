import sys, os, subprocess, json, textwrap
import numpy as np, cv2
sys.path.insert(0, '/home/claude')
import render as R
from render import text_img, sentence_spans, sstep
SW, SH, FPS = 1080, 1920, 30

def plan_for(which):
    if which == 'deep':
        return R.scene_plan(), '/home/claude/The_Deep_Documentary.mp4'
    if which == 'ep3':
        sys.path.insert(0, '/home/claude/ep3'); sys.path.insert(0, '/home/claude/sofar'); import render3
        old = os.getcwd(); os.chdir('/home/claude/ep3'); p = render3.scene_plan(); os.chdir(old)
        return p, '/home/claude/ep3/Life_at_the_Bottom_of_the_World.mp4'
    sys.path.insert(0, '/home/claude/sofar'); import render2
    old = os.getcwd(); os.chdir('/home/claude/sofar'); p = render2.scene_plan(); os.chdir(old)
    return p, '/home/claude/sofar/The_Sound_Highway_Documentary.mp4'

def caption_imgs(spans):
    from numfix import fix
    out = []
    for txt, a, b in spans:
        lines = textwrap.wrap(fix(txt), 32)
        chunks = [lines[i:i + 3] for i in range(0, len(lines), 3)]
        tot = sum(len(' '.join(c)) for c in chunks); t = a
        for c in chunks:
            d = (b - a) * len(' '.join(c)) / tot
            out.append(([text_img(l, "Bold", 50, color=(255, 255, 255)) for l in c], t, t + d)); t += d
    return out

def fit(im, maxw=1000):
    if im.shape[1] <= maxw: return im
    k = maxw / im.shape[1]
    return cv2.resize(im, (maxw, int(im.shape[0] * k)), interpolation=cv2.INTER_AREA)

def make(which, sid, hook1, hook2, out, extra_pre=0.0):
    plan, src = plan_for(which)
    p = next(q for q in plan if q['sid'] == sid)
    t0 = p['start'] + max(0, p['lead'] - 0.4) - extra_pre; T = p['T'] - (t0 - p['start']) - 0.3
    spans = [(s, p['start'] + p['lead'] + a - t0, p['start'] + p['lead'] + b - t0) for s, a, b in sentence_spans(p['text'], p['vo'])]
    caps = caption_imgs(spans)
    R.W, R.H = SW, SH
    # static background
    bg = np.zeros((SH, SW, 3), np.float32)
    for y in range(SH):
        u = y / SH; bg[y] = (np.array([0.13, 0.06, 0.02]) * (1 - u) + np.array([0.04, 0.01, 0.0]) * u) * 255
    bg = bg.astype(np.uint8)
    h1 = fit(text_img(hook1, "Black", 84, color=(255, 255, 255), display=True))
    h2 = fit(text_img(hook2, "Black", 84, color=(120, 225, 255), display=True))
    for im, y in ((h1, 250), (h2, 250 + h1.shape[0] + 6)):
        R.blend(bg, im, (SW - im.shape[1]) // 2, y)
    lock = R.brand_lockup(); R.blend(bg, lock, (SW - lock.shape[1]) // 2, 1640)
    sub = text_img("Full documentary on the channel", "Regular", 34, color=(200, 225, 240))
    R.blend(bg, sub, (SW - sub.shape[1]) // 2, 1760)
    vy = 640; vh = 608
    n = int(T * FPS)
    dec = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-ss', f'{t0:.3f}', '-i', src, '-t', f'{T:.3f}', '-vf', f'scale={SW}:{vh}',
                            '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    tmpv = out.replace('.mp4', '.v.mp4')
    enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', tmpv], stdin=subprocess.PIPE)
    fsz = SW * vh * 3
    for i in range(n):
        buf = dec.stdout.read(fsz)
        if len(buf) < fsz: break
        fr = bg.copy(); fr[vy:vy + vh] = np.frombuffer(buf, np.uint8).reshape(vh, SW, 3)
        t = i / FPS
        for imgs, a, b in caps:
            if a - 0.05 <= t < b:
                al = sstep(a - 0.05, a + 0.15, t) * (1 - sstep(b - 0.15, b, t))
                y = vy + vh + 60
                for im in imgs:
                    R.blend(fr, im, (SW - im.shape[1]) // 2, y, al); y += im.shape[0] + 8
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait(); dec.stdout.close(); dec.kill(); dec.wait()
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmpv, '-ss', f'{t0:.3f}', '-t', f'{T:.3f}', '-i', src, '-map', '0:v', '-map', '1:a',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-af', 'afade=t=out:st=%.2f:d=0.6' % (T - 0.6), '-shortest', '-movflags', '+faststart', out], check=True)
    os.remove(tmpv); print(out, round(T, 1), 's')

if __name__ == '__main__':
    os.makedirs('/home/claude/shorts', exist_ok=True)
    make('deep', 's08_trench', 'MOUNT EVEREST FITS', 'IN THIS TRENCH', '/home/claude/shorts/short_everest_trench.mp4')
    make('sofar', 's08_heard', 'A SOUND HEARD', '12,000 KM AWAY', '/home/claude/shorts/short_heard_island.mp4')
    make('sofar', 's07_bloop', 'THE "BLOOP"', 'MYSTERY, SOLVED', '/home/claude/shorts/short_bloop.mp4')
