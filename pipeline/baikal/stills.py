import sys, numpy as np, cv2, cairocffi as cairo
sys.path.insert(0, '/home/claude/snapdoc/pipeline/baikal'); import film as F
ts = [float(x) for x in sys.argv[1:]]
ims = []
for tt in ts:
    im, L, kind = F.base(tt)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, F.W, F.H); buf = np.ndarray((F.H, F.W, 4), np.uint8, surf.get_data())
    if im is None: buf[:] = 0; buf[..., 3] = 255
    else: buf[..., :3] = (np.clip(im, 0, 1) * 255).astype(np.uint8); buf[..., 3] = 255
    surf.mark_dirty(); c = cairo.Context(surf); F.overlay(c, tt, L, kind); surf.flush()
    ims.append(cv2.resize(buf[..., :3].copy(), (640, 360)))
while len(ims) % 3: ims.append(np.zeros_like(ims[0]))
cv2.imwrite('/home/claude/bk/stills.jpg', np.vstack([np.hstack(ims[i:i+3]) for i in range(0, len(ims), 3)]))
