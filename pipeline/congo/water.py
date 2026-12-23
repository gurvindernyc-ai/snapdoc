# 2D water compositing over terrain stills (beauty + height pass). Level is relative to the local water surface.
import os; import cv2, numpy as np
CG = '/home/claude/cg'
_cache = {}
RIVERISH = {'overview', 'malebo', 'rapids', 'gorge', 'estuary'}
HAZE = {'overview': 0.55, 'malebo': 0.5, 'rapids': 0.35, 'gorge': 0.25, 'estuary': 0.45, 'shelf': 0.3, 'canyon': 0.25, 'wide': 0.35}
def load(shot):
    if shot not in _cache:
        b = cv2.imread(f'{CG}/still_{shot}.png').astype(np.float32) / 255
        h = cv2.imread(f'{CG}/height_{shot}.png', cv2.IMREAD_UNCHANGED)[..., 2].astype(np.float32) / 65535
        if shot in RIVERISH: elev = h * 2000 - 600
        else: elev = h * 8000 - 6000
        sky = h < 0.002
        Hh = h.shape[0]; d = np.repeat(np.linspace(1, 0, Hh)[:, None], h.shape[1], 1).astype(np.float32)
        elev[sky] = 99999
        rng = np.random.default_rng(1)
        foam = cv2.GaussianBlur(rng.random(h.shape).astype(np.float32), (0, 0), 2.0)
        foam = np.clip((foam - foam.mean()) / (foam.std() + 1e-6), -3, 3)
        _cache[shot] = (b, elev, d, sky, foam)
    return _cache[shot]
SKY = np.array([0.78, 0.70, 0.62])
def frame(shot, level, t=0.0, whitewater=0.0):
    """level: metres relative to today's water surface (0 = full). Returns BGR float image."""
    b, elev, d, sky, foam = load(shot)
    img = b.copy()
    wd = level - elev
    river = shot in RIVERISH
    wet = (wd > 0)
    if wet.any():
        k = 30.0 if river else 400.0
        a = 1 - np.exp(-np.clip(wd, 0, None) / k)
        a = np.clip(0.3 + 0.7 * a, 0, 0.97) * wet
        deep = np.clip(wd / (150 if river else 3000), 0, 1)[..., None]
        if river: shallow_c = np.array([0.20, 0.33, 0.40]); deep_c = np.array([0.10, 0.20, 0.27])   # BGR: brown-olive Congo water
        else: shallow_c = np.array([0.55, 0.45, 0.15]); deep_c = np.array([0.38, 0.17, 0.03])
        wc = shallow_c * (1 - deep) + deep_c * deep
        H = img.shape[0]; g = np.linspace(1.2, 0.85, H)[:, None, None]; wc = wc * g
        img = img * (1 - a[..., None]) + wc * a[..., None]
        if river and whitewater > 0:
            sh = np.clip((30 - wd) / 30, 0, 1) * wet      # white water over the shallow rapids
            fm = np.clip(foam * 0.5 + 0.6 * np.sin(t * 2.0 + foam * 3), 0, 1) * sh * whitewater
            img = img * (1 - 0.75 * fm[..., None]) + np.array([0.92, 0.94, 0.95]) * 0.75 * fm[..., None]
        sl = np.exp(-((wd - (1.0 if river else 20)) / (3.0 if river else 60)) ** 2) * wet
        sl = cv2.GaussianBlur(sl.astype(np.float32), (0, 0), 0.8)
        img = img * (1 - 0.5 * sl[..., None]) + np.array([0.9, 0.93, 0.95]) * 0.5 * sl[..., None]
    hz = (np.clip((d - 0.35) / 0.65, 0, 1) ** 1.8)[..., None] * HAZE.get(shot, 0.5)
    hz[sky] = 1
    img = img * (1 - hz) + SKY * hz
    return np.clip(img, 0, 1)
if __name__ == '__main__':
    import sys
    rows = []
    for shot in sys.argv[1:]:
        r = shot in RIVERISH
        levels = (0, -60, -150, -230) if r else (0, -1000, -3000, -5200)
        rows.append(np.hstack([cv2.resize(frame(shot, L, whitewater=1.0 if L == 0 else 0), (480, 270)) for L in levels]))
    cv2.imwrite(f'{CG}/water_test.jpg', (np.vstack(rows) * 255).astype(np.uint8))
