import numpy as np, cv2, cairocffi as cairo, sys
sys.path.insert(0, '/home/claude/snapdoc/pipeline/congo'); import water as WT
W, H = 1280, 720
bg = WT.frame('gorge', -205); bg = cv2.resize(bg, (W, H), interpolation=cv2.INTER_AREA)
M = np.float32([[1.25, 0, -0.25 * W / 2], [0, 1.25, -0.25 * H / 2 + 60]]); bg = cv2.warpAffine(bg, M, (W, H), borderMode=cv2.BORDER_REFLECT)
img = np.clip((bg - 0.5) * 1.2 + 0.5, 0, 1)
g = np.linspace(0.5, 1.0, H)[:, None, None]; img = img * np.clip(g * 1.15, 0, 1)
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
buf[..., :3] = (img * 255).astype(np.uint8); buf[..., 3] = 255; surf.mark_dirty(); c = cairo.Context(surf)
def t(s, x, y, size, col):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    c.move_to(x + 4, y + 4); c.set_source_rgba(0, 0, 0, 0.8); c.show_text(s); c.move_to(x, y); c.set_source_rgba(*col, 1); c.show_text(s)
t('WE DRAINED', 50, 115, 84, (0.97, 0.97, 0.98))
t('THE CONGO', 50, 210, 92, (1.0, 0.80, 0.32))
c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(34)
c.set_source_rgba(0.02, 0.05, 0.09, 0.8); c.rectangle(50, 240, 520, 54); c.fill()
c.move_to(66, 279); c.set_source_rgba(0.45, 0.88, 1.0, 1); c.show_text('DEEPEST RIVER ON EARTH')
c.set_font_size(64); c.move_to(1004, 664); c.set_source_rgba(0, 0, 0, 0.8); c.show_text('220 m'); c.move_to(1000, 660); c.set_source_rgba(0.45, 0.88, 1.0, 1); c.show_text('220 m')
surf.flush(); cv2.imwrite('/home/claude/cg/thumb.jpg', buf[..., :3].copy(), [cv2.IMWRITE_JPEG_QUALITY, 92])
print('thumb ok')
