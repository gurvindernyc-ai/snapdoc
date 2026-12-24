# Ep10 thumbnail: ginkgo-toothed beaked whale 3D render (labelled reconstruction) + glowing BW43 pulse trace + headline
import numpy as np, cv2, cairocffi as cairo, math
B = '/home/claude/bw'; W, H = 1920, 1080
im = cv2.imread(f'{B}/anim/thumb/0030.jpg'); im = cv2.resize(im, (W, H)).astype(np.float32) / 255
im = np.clip((im - 0.01) * 1.9, 0, 1) ** 0.85
m_ = np.zeros((H, W), np.uint8); cv2.circle(m_, (1432, 38), 45, 255, -1)
im = cv2.inpaint((im * 255).astype(np.uint8), m_, 9, cv2.INPAINT_TELEA).astype(np.float32) / 255
SH = 520; edge = np.median(im[:, :40], axis=(0, 1)); im = np.concatenate([np.tile(edge, (H, SH, 1)), im[:, :W - SH]], axis=1)
im[:, SH:SH + 120] = im[:, SH:SH + 120] * np.linspace(0, 1, 120)[None, :, None] + edge * (1 - np.linspace(0, 1, 120))[None, :, None]
yy, xx = np.mgrid[0:H, 0:W]; vig = 1 - 0.55 * (((xx - W * 0.6) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 2; im *= np.clip(vig, 0.25, 1)[..., None]
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
buf[..., :3] = (im * 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
# pulse train: slanted upsweep ticks across the lower third
for k in range(9):
    if k == 8: break
    x = 760 + k * 105; y0, y1 = 1010, 870; a = 0.35 + 0.65 * (k / 8)
    for lw, al in ((26, 0.08), (12, 0.25), (4, 1.0)):
        c.set_source_rgba(0.5, 0.92, 1.0, al * a); c.set_line_width(lw); c.move_to(x, y0); c.line_to(x + 18, y1); c.stroke()
def t(s, x, y, size, col):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(x, y); c.text_path(s); c.set_source_rgba(0, 0, 0, 0.85); c.set_line_width(14); c.stroke_preserve(); c.set_source_rgba(*col, 1); c.fill()
t('HEARD.', 70, 230, 190, (1, 1, 1)); t('NEVER', 70, 420, 190, (0.5, 0.92, 1.0)); t('SEEN.', 70, 600, 190, (0.5, 0.92, 1.0))
t('BW43', 1700, 1000, 64, (1.0, 0.8, 0.3))
c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(30); c.set_source_rgba(1, 1, 1, 0.75); c.move_to(40, H - 36); c.show_text('3D reconstruction')
surf.flush(); out = cv2.resize(buf[..., :3].copy(), (1280, 720), interpolation=cv2.INTER_AREA)
cv2.imwrite(f'{B}/thumb.jpg', out, [cv2.IMWRITE_JPEG_QUALITY, 92]); print('thumb ok')
