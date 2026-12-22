import numpy as np, cv2, cairocffi as cairo, sys
sys.path.insert(0, '/home/claude/snapdoc/pipeline/baikal'); import water as WT
W, H = 1280, 720
bg = WT.frame('central', -1480); bg = cv2.resize(bg, (W, H), interpolation=cv2.INTER_AREA)
# punch up contrast a little and darken the top for text
img = np.clip((bg - 0.5) * 1.15 + 0.5, 0, 1)
g = np.linspace(0.55, 1.0, H)[:, None, None]; img = img * np.clip(g * 1.1, 0, 1)
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
buf[..., :3] = (img * 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
def t(s, x, y, size, col):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    c.move_to(x + 4, y + 4); c.set_source_rgba(0, 0, 0, 0.8); c.show_text(s); c.move_to(x, y); c.set_source_rgba(*col, 1); c.show_text(s)
t('WE DRAINED', 50, 120, 84, (0.97, 0.97, 0.98))
t('LAKE BAIKAL', 50, 215, 84, (1.0, 0.80, 0.32))
c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(34)
c.set_source_rgba(0.02, 0.05, 0.09, 0.78); c.rectangle(50, 245, 420, 54); c.fill()
c.move_to(66, 284); c.set_source_rgba(0.45, 0.88, 1.0, 1); c.show_text('DEEPEST LAKE  \u22121,642 m')
surf.flush(); cv2.imwrite('/home/claude/bk/thumb.jpg', buf[..., :3].copy(), [cv2.IMWRITE_JPEG_QUALITY, 92])
print('thumb ok')
