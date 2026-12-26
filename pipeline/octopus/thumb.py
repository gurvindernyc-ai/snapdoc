# Ep12 thumbnail: 3D dumbo-octopus render (labelled reconstruction) + to-scale depth bar + headline
import numpy as np, cv2, cairocffi as cairo
B = '/home/claude/wg'; W, H = 1920, 1080
fr = cv2.imread(f'{B}/anim/thumb/0030.jpg')              # 1080p render of the dumbo shot (s14/s15), 3D reconstruction
fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_LANCZOS4)
M = np.float32([[1.15, 0, -W * 0.15 * 0.5 + 330], [0, 1.15, -H * 0.15 * 0.5 - 110]])   # push in, move the octopus right
im = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
im = np.clip((im - 0.005) * 1.35, 0, 1) ** 0.85
yy, xx = np.mgrid[0:H, 0:W]; vig = 1 - 0.5 * (((xx - W * 0.66) / W) ** 2 + ((yy - H * 0.5) / H) ** 2) * 2; im *= np.clip(vig, 0.3, 1)[..., None]
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
buf[..., :3] = (im * 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
g = cairo.LinearGradient(0, 0, 1000, 0); g.add_color_stop_rgba(0, 0, 0.01, 0.02, 0.8); g.add_color_stop_rgba(1, 0, 0.01, 0.02, 0); c.set_source(g); c.rectangle(0, 0, 1000, H); c.fill()
def t(s, x, y, size, col, lw=14):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(x, y); c.text_path(s); c.set_source_rgba(0, 0, 0, 0.85); c.set_line_width(lw); c.stroke_preserve(); c.set_source_rgba(*col, 1); c.fill()
# to-scale depth bar 0-7,000 m with the record marked
X, Y0, Y1 = 90, 90, 990
c.set_source_rgba(0.8, 0.85, 0.9, 0.9); c.set_line_width(5); c.move_to(X, Y0); c.line_to(X, Y1); c.stroke()
for k in range(8):
    y = Y0 + (Y1 - Y0) * k / 7; c.move_to(X - 14, y); c.line_to(X + 14, y); c.stroke()
yr = Y0 + (Y1 - Y0) * 6957 / 7000
c.set_source_rgba(1.0, 0.78, 0.3, 1); c.arc(X, yr, 20, 0, 6.283); c.fill()
t('0 m', X + 30, Y0 + 18, 44, (0.85, 0.9, 0.95), 10)
t('THE DEEPER,', 170, 300, 150, (1, 1, 1)); t('THE STRANGER', 170, 460, 150, (1, 1, 1))
t('6,957 m', X + 40, yr + 30, 150, (1.0, 0.78, 0.3))
c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(30); c.set_source_rgba(1, 1, 1, 0.75); c.move_to(W - 300, H - 36); c.show_text('3D reconstruction')
surf.flush(); out = cv2.resize(buf[..., :3].copy(), (1280, 720), interpolation=cv2.INTER_AREA)
cv2.imwrite(f'{B}/thumb.jpg', out, [cv2.IMWRITE_JPEG_QUALITY, 92]); print('thumb ok')
