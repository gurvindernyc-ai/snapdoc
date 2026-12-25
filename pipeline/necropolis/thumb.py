# Ep11 thumbnail: 3D whale-graveyard render (labelled reconstruction) + headline
import numpy as np, cv2, cairocffi as cairo
B = '/home/claude/wg'; W, H = 1920, 1080
fr = cv2.imread(f'{B}/anim/fall/0040.jpg')              # living whale fall shot (s08-s10), 3D reconstruction
fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_LANCZOS4)
M = np.float32([[1.25, 0, -W * 0.25 * 0.5 + 260], [0, 1.25, -H * 0.25 * 0.5 + 60]])   # push in and shift the bones right
im = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
im = np.clip((im - 0.005) * 1.45, 0, 1) ** 0.85
yy, xx = np.mgrid[0:H, 0:W]; vig = 1 - 0.5 * (((xx - W * 0.62) / W) ** 2 + ((yy - H * 0.55) / H) ** 2) * 2; im *= np.clip(vig, 0.3, 1)[..., None]
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
buf[..., :3] = (im * 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
g = cairo.LinearGradient(0, 0, 900, 0); g.add_color_stop_rgba(0, 0, 0.01, 0.02, 0.75); g.add_color_stop_rgba(1, 0, 0.01, 0.02, 0); c.set_source(g); c.rectangle(0, 0, 900, H); c.fill()
def t(s, x, y, size, col):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(x, y); c.text_path(s); c.set_source_rgba(0, 0, 0, 0.85); c.set_line_width(14); c.stroke_preserve(); c.set_source_rgba(*col, 1); c.fill()
t('WHALE', 70, 250, 200, (1, 1, 1)); t('GRAVEYARD', 70, 450, 170, (1, 1, 1))
t('7 KM DOWN', 70, 640, 120, (1.0, 0.78, 0.3)); t('5 MILLION YEARS', 70, 790, 96, (0.5, 0.92, 1.0))
c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(30); c.set_source_rgba(1, 1, 1, 0.75); c.move_to(40, H - 36); c.show_text('3D reconstruction')
surf.flush(); out = cv2.resize(buf[..., :3].copy(), (1280, 720), interpolation=cv2.INTER_AREA)
cv2.imwrite(f'{B}/thumb.jpg', out, [cv2.IMWRITE_JPEG_QUALITY, 92]); print('thumb ok')
