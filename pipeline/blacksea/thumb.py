import numpy as np, cv2, cairocffi as cairo, sys
sys.path.insert(0,'/home/claude/bs'); import water as WT
W,H=1280,720
bg = WT.frame('burgas', -1650); bg = cv2.resize(bg,(W,H))
ship = cv2.imread('/home/claude/bs/anim/greekA/0044.jpg').astype(np.float32)/255
ship = cv2.resize(ship,(int(W*0.78),int(H*0.78)))
# radial mask for ship inset blended into the dark basin floor
h,w = ship.shape[:2]; yy,xx = np.mgrid[0:h,0:w]
m = np.clip(1.6*(1 - np.sqrt(((xx-w/2)/(w/2))**2+((yy-h/2)/(h/2))**2)),0,1)[...,None]
img = bg*0.55
x0,y0 = -60, H-h+40
y1,x1 = max(y0,0), max(x0,0)
sub = img[y1:y0+h, x1:x0+w]; s2 = ship[y1-y0:, x1-x0:][:sub.shape[0],:sub.shape[1]]; m2 = m[y1-y0:, x1-x0:][:sub.shape[0],:sub.shape[1]]
img[y1:y0+h, x1:x0+w] = sub*(1-m2) + np.clip(s2*1.5,0,1)*m2
img = np.clip(img,0,1)
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); buf = np.ndarray((H,W,4),np.uint8,surf.get_data())
buf[...,:3] = (img*255).astype(np.uint8); buf[...,3]=255; surf.mark_dirty(); c = cairo.Context(surf)
def t(s,x,y,size,col):
    c.select_font_face('Inter',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    c.move_to(x+4,y+4); c.set_source_rgba(0,0,0,0.75); c.show_text(s); c.move_to(x,y); c.set_source_rgba(*col,1); c.show_text(s)
t('2,400 YEARS.', 650, 150, 82, (1.0,0.80,0.32))
t('STILL INTACT.', 650, 245, 82, (0.97,0.97,0.98))
c.select_font_face('Inter',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD); c.set_font_size(30)
c.set_source_rgba(0.02,0.05,0.09,0.75); c.rectangle(650,295,390,50); c.fill()
c.move_to(665,331); c.set_source_rgba(0.45,0.88,1.0,1); c.show_text('BLACK SEA  \u22122,000 m')
surf.flush(); cv2.imwrite('/home/claude/bs/thumb.jpg', buf[...,:3].copy(), [cv2.IMWRITE_JPEG_QUALITY, 92])
