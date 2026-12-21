# Thumbnail: 3D render (labelled reconstruction) + glowing sound arcs from the nose + headline
import sys, json, math, numpy as np, cv2, cairocffi as cairo
sys.path.insert(0, '/home/claude/snapdoc/pipeline/spermwhale'); sys.path.insert(0, '/home/claude/sw')
B = '/home/claude/sw'; W, H = 1920, 1080
im = cv2.imread(f'{B}/anim/thumb/0022.jpg'); im = cv2.resize(im, (W, H)).astype(np.float32) / 255
im = np.clip((im - 0.015) * 1.8, 0, 1) ** 0.9
yy, xx = np.mgrid[0:H, 0:W]; vig = 1 - 0.55 * (((xx - W * 0.55) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 2; im *= np.clip(vig, 0.25, 1)[..., None]
m = json.load(open(f'{B}/anim/thumb/0022.json'))
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
buf[..., :3] = (im * 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
p = m['pulses'][0]; cx, cy = p[1] * W, p[2] * H; ang = math.atan2(p[5] * H, p[4] * W)
for k in range(5):
    r = 80 + k * 90; a = 1 - k * 0.15
    for wdt, al in ((34, 0.10), (16, 0.25), (6, 1.0)):
        c.set_source_rgba(0.55, 0.92, 1.0, al * a); c.set_line_width(wdt); c.new_path(); c.arc(cx, cy, r, ang - 0.55, ang + 0.55); c.stroke()
g = cairo.RadialGradient(cx, cy, 0, cx, cy, 120); g.add_color_stop_rgba(0, 0.75, 0.95, 1, 0.8); g.add_color_stop_rgba(1, 0.75, 0.95, 1, 0); c.set_source(g); c.arc(cx, cy, 120, 0, 6.283); c.fill()
def t(s, x, y, size, col, center=False):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    w = c.text_extents(s)[4]; xx = x - w / 2 if center else x
    c.move_to(xx, y); c.text_path(s); c.set_source_rgba(0, 0, 0, 0.85); c.set_line_width(14); c.stroke_preserve(); c.set_source_rgba(*col, 1); c.fill()
TX = 70
t('LOUDEST', TX, 200, 165, (1, 1, 1)); t('ANIMAL', TX, 365, 165, (1, 1, 1)); t('ON EARTH', TX, 510, 135, (1.0, 0.8, 0.3))
c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(30); c.set_source_rgba(1, 1, 1, 0.75); c.move_to(40, H - 36); c.show_text('3D reconstruction')
surf.flush(); out = cv2.resize(buf[..., :3].copy(), (1280, 720), interpolation=cv2.INTER_AREA)
cv2.imwrite(f'{B}/thumb.jpg', out, [cv2.IMWRITE_JPEG_QUALITY, 92]); print('thumb ok', cx, cy, ang)
