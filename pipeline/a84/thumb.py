import sys, math, numpy as np, cv2, cairocffi as cairo
sys.path.insert(0,'/home/claude'); sys.argv=['x','999']
W,H=1280,720
bg=cv2.imread('anim/reveal/0029.jpg'); bg=cv2.resize(bg,(1344,756))
base=bg[36:36+H, 0:W].copy()
yy,xx=np.mgrid[0:H,0:W]; v=np.clip(1-0.8*(((xx-W*0.7)/W)**2+((yy-H*0.75)/H)**2),0.25,1)
base=(base*v[:,:,None]*0.95).astype(np.uint8)
buf=np.zeros((H,W,4),np.uint8); buf[:,:,:3]=base; buf[:,:,3]=255
s=cairo.ImageSurface.create_for_data(memoryview(buf.reshape(-1)),cairo.FORMAT_ARGB32,W,H); c=cairo.Context(s)
# dark water band between ice and floor
g=cairo.LinearGradient(0,60,0,460); g.add_color_stop_rgba(0,0.01,0.03,0.05,1); g.add_color_stop_rgba(0.55,0.01,0.03,0.05,0.85); g.add_color_stop_rgba(1,0.01,0.03,0.05,0); c.set_source(g); c.rectangle(0,60,W,400); c.fill()
# ice shelf slab with a gap (broken off) on right
def slab(x0,x1):
    c.set_source_rgb(0.88,0.94,0.99); c.move_to(x0,40)
    for x in range(int(x0),int(x1)+1,20): c.line_to(x,40+5*math.sin(x*.07))
    c.line_to(x1,175)
    for x in range(int(x1),int(x0)-1,-20): c.line_to(x,175+7*math.sin(x*.09+1))
    c.close_path(); c.fill()
    c.set_source_rgba(0.5,0.72,0.85,0.9); c.rectangle(x0,160,x1-x0,16); c.fill()
c.set_source_rgb(0.70,0.78,0.86); c.rectangle(0,0,W,60); c.fill()
slab(-10,560)
# light pouring through the gap
g=cairo.LinearGradient(0,60,0,700); g.add_color_stop_rgba(0,0.7,0.92,1,0.45); g.add_color_stop_rgba(1,0.7,0.92,1,0)
c.set_source(g); c.move_to(570,60); c.line_to(1280,60); c.line_to(1280,700); c.line_to(760,700); c.close_path(); c.fill()
# crack edge highlight
c.set_source_rgba(0.3,0.45,0.6,1); c.set_line_width(5); c.move_to(560,40)
for k in range(6): c.line_to(560+(9 if k%2 else -7),40+(k+1)*135/6)
c.stroke()
def T(txt,x,y,size,col,stroke=True):
    c.select_font_face('Inter',0,1); c.set_font_size(size); c.move_to(x,y); c.text_path(txt)
    c.set_source_rgba(0,0,0,0.85); c.set_line_width(size*0.16); c.set_line_join(1); c.stroke_preserve(); c.set_source_rgb(*col); c.fill()
T("SEALED",40,330,150,(1,1,1)); T("FOR CENTURIES",44,440,104,(1.0,0.80,0.30))
c.select_font_face('Inter',0,1); c.set_font_size(30); c.set_source_rgba(1,1,1,0.9); c.move_to(48,500); c.show_text('REAL 2025 EXPEDITION  ·  ANTARCTICA')
s.flush(); out=buf[:,:,:3].copy()
cv2.imwrite('thumb.jpg',out,[cv2.IMWRITE_JPEG_QUALITY,92]); print('ok')
