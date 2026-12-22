import os; os.environ['OPENCV_IO_ENABLE_OPENEXR'] = '1'
import cv2, numpy as np
_cache = {}
HAZE = {'top': 0.0, 'wide': 0.92}
def load(shot):
    if shot not in _cache:
        b = cv2.imread(f'/home/claude/bk/still_{shot}.png').astype(np.float32) / 255
        h = cv2.imread(f'/home/claude/bk/height_{shot}.png', cv2.IMREAD_UNCHANGED)[..., 2].astype(np.float32) / 65535
        elev = h * 5000 - 1700
        sky = h < 0.004
        Hh = h.shape[0]; d = np.repeat(np.linspace(1, 0, Hh)[:, None], h.shape[1], 1).astype(np.float32)
        elev[sky] = 9999
        _cache[shot] = (b, elev, d, sky)
    return _cache[shot]
SKY = np.array([0.80, 0.70, 0.60])  # BGR haze (pale blue-grey)
def frame(shot, level, haze_k=None, gain=1.0):
    """level: water surface in metres relative to today's lake surface (0 = full, -1642 = empty). returns BGR float image"""
    b, elev, d, sky = load(shot)
    img = b.copy() * gain
    wd = level - elev                      # water depth at pixel
    wet = (wd > 0) & (level > -1641)
    if wet.any():
        a = 1 - np.exp(-np.clip(wd, 0, None) / 45.0)
        a = np.clip(0.25 + 0.75 * a, 0, 0.97) * wet
        deep = np.clip(wd / 900, 0, 1)[..., None]
        shallow_c = np.array([0.55, 0.47, 0.18]); deep_c = np.array([0.36, 0.16, 0.03])   # BGR teal -> navy
        wc = shallow_c * (1 - deep) + deep_c * deep
        # sky reflection gradient top->bottom
        H = img.shape[0]; g = np.linspace(1.25, 0.85, H)[:, None, None]
        wc = wc * g
        img = img * (1 - a[..., None]) + wc * a[..., None]
        # shoreline: thin bright band where water meets ground
        sh = np.exp(-((wd - 1.5) / 5.0) ** 2) * (wd > 0) * (wd < 14)
        sh = cv2.GaussianBlur(sh.astype(np.float32), (0, 0), 0.8)
        img = img * (1 - 0.55 * sh[..., None]) + np.array([0.92, 0.95, 0.96]) * 0.55 * sh[..., None]
    hz = (np.clip((d - 0.35) / 0.65, 0, 1) ** 1.8)[..., None] * HAZE.get(shot, 0.55)
    hz[sky] = 1
    img = img * (1 - hz) + SKY * hz
    return np.clip(img, 0, 1)
if __name__ == '__main__':
    rows = []
    for shot in ['wide', 'top', 'south', 'proval', 'central', 'north']:
        rows.append(np.hstack([cv2.resize(frame(shot, L), (480, 270)) for L in (0, -10, -500, -1500)]))
    cv2.imwrite('/home/claude/bk/water_test.jpg', (np.vstack(rows) * 255).astype(np.uint8))
