# Ep13 thumbnail: 3D bomb illustration (labelled) + to-scale depth bar 0-11 km (marker at ~4,900 m, bar continues to 10,898 m) + headline
import numpy as np, cv2, cairocffi as cairo
B = '/home/claude/wg'; W, H = 1920, 1080
fr = cv2.imread(f'{B}/anim/bombthumb/0018.jpg'); fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_LANCZOS4)
M = np.float32([[1.45, 0, -W * 0.45 * 0.5 - 120], [0, 1.45, -H * 0.45 * 0.5 - 170]])
im = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
im = np.clip((im - 0.005) * 1.3, 0, 1) ** 0.85
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
buf[..., :3] = (im * 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
g = cairo.LinearGradient(0, 0, 0, 560); g.add_color_stop_rgba(0, 0, 0.01, 0.02, 0.85); g.add_color_stop_rgba(1, 0, 0.01, 0.02, 0); c.set_source(g); c.rectangle(0, 0, W, 560); c.fill()
def t(s, x, y, size, col, lw=14):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(x, y); c.text_path(s); c.set_source_rgba(0, 0, 0, 0.85); c.set_line_width(lw); c.stroke_preserve(); c.set_source_rgba(*col, 1); c.fill()
X, Y0, Y1 = 1800, 60, 1020
c.set_source_rgba(0.8, 0.85, 0.9, 0.9); c.set_line_width(6); c.move_to(X, Y0); c.line_to(X, Y1); c.stroke()
for k in range(12):
    y = Y0 + (Y1 - Y0) * k / 11; c.move_to(X - 16, y); c.line_to(X + 16, y); c.stroke()
yb = Y0 + (Y1 - Y0) * 4900 / 11000; yd = Y0 + (Y1 - Y0) * 10898 / 11000
c.set_source_rgba(1.0, 0.78, 0.3, 1); c.arc(X, yb, 22, 0, 6.283); c.fill()
c.set_source_rgba(0.45, 0.88, 1.0, 1); c.arc(X, yd, 16, 0, 6.283); c.fill()
c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(52); e = c.text_extents('4,900 m')
t('4,900 m', X - 40 - e[4], yb + 18, 52, (1.0, 0.78, 0.3), 10)
c.set_font_size(52); e = c.text_extents('10.9 km')
t('10.9 km', X - 40 - e[4], yd + 14, 52, (0.45, 0.88, 1.0), 10)
t('A LOST H-BOMB', 70, 190, 168, (1, 1, 1)); t("ISN'T EVEN THE DEEPEST", 70, 340, 116, (1.0, 0.78, 0.3))
c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(30); c.set_source_rgba(1, 1, 1, 0.75); c.move_to(60, H - 36); c.show_text('Illustration')
surf.flush(); out = cv2.resize(buf[..., :3].copy(), (1280, 720), interpolation=cv2.INTER_AREA)
cv2.imwrite(f'{B}/thumb.jpg', out, [cv2.IMWRITE_JPEG_QUALITY, 92]); print('thumb ok')
