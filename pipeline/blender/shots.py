import bpy, sys, math, time
from mathutils import Vector, Euler
args = sys.argv[sys.argv.index('--') + 1:]
shot, mode = args[0], args[1]          # mode: preview | final
bpy.ops.wm.open_mainfile(filepath='/home/claude/blend/hadal_base.blend')
S = bpy.context.scene
ns = {}
exec(open('/home/claude/blend/scene_helpers.py').read(), ns)
CAM = S.camera
aim, add_sub, spot = ns['aim'], ns['add_sub'], ns['spot']

def hide(name_prefix):
    for o in S.objects:
        if o.name.startswith(name_prefix): o.hide_render = True

if shot == 'descent':      # sub sinking into the dark, beams below
    add_sub((0, -3, 6.5), math.radians(8))
    spot((-3, -12, 9), (0, -3, 6.5), energy=1500, size=25, color=(0.7, 0.85, 1.0))
    aim(CAM, (-2.0, -14.5, 7.8), (0.6, -2.5, 4.6), lens=30)
elif shot == 'wide':       # colonies revealed along the fault
    add_sub((-3.5, 0.5, 4.2), math.radians(15))
    spot((-1, -5, 6), (0.5, 0.5, 0), energy=5000, size=70)
    aim(CAM, (-1.0, -9.5, 3.2), (0.8, 0.8, 0), lens=22)
elif shot == 'close':      # tube worms close-up
    hide('s')
    spot((0.4, -1.8, 1.6), (0.5, 0.25, 0.1), energy=260, size=45)
    spot((2.4, 1.5, 1.4), (0.5, 0.25, 0.2), energy=300, size=50, color=(0.8, 0.9, 1.0))
    aim(CAM, (0.35, -1.25, 0.32), (0.55, 0.3, 0.18), lens=40, focus=1.2, fstop=2.0)
elif shot == 'clams':
    hide('s')
    spot((-7.0, -4.2, 1.6), (-7.0, -2.4, 0), energy=220, size=55)
    aim(CAM, (-7.2, -3.9, 0.55), (-7.0, -2.4, -0.05), lens=32, focus=1.1, fstop=2.4)
elif shot == 'lowangle':   # skimming over the colony into darkness
    spot((-3, -3, 3), (4, 2, 0), energy=7000, size=60)
    aim(CAM, (-4.5, -0.6, 0.6), (6, 1.2, 0.0), lens=20)
elif shot == 'hover':      # sub hovering over a colony
    add_sub((3.5, 0.5, 2.6), math.radians(150))
    spot((-3, -6, 5), (2.5, -1.0, 2.6), energy=1200, size=25, color=(0.75, 0.85, 1.0))
    aim(CAM, (-2.5, -8.5, 1.2), (2.0, 0.0, 1.3), lens=26)
else:
    raise SystemExit('unknown shot')

cy = S.cycles
if mode == 'preview':
    S.render.resolution_percentage = 25; cy.samples = 12
else:
    S.render.resolution_percentage = int(args[3]) if len(args) > 3 else 100; cy.samples = int(args[2]) if len(args) > 2 else 96
S.render.threads_mode = 'AUTO'
S.render.image_settings.file_format = 'PNG'
S.render.filepath = f'/home/claude/blend/out/{shot}_{mode}.png'
t = time.time(); bpy.ops.render.render(write_still=True); print('RENDERED', shot, mode, round(time.time() - t, 1), 's')
