# Animated shot renderer (Cycles, CPU-friendly): fake depth fog + light-beam cones instead of volumes
import bpy, sys, math, time, os
from mathutils import Vector, Euler, Matrix
args = sys.argv[sys.argv.index('--') + 1:]
BLEND, SHOT = args[0], args[1]
FR = 8                       # render fps (interpolated to 30 later)
RES = (432, 768)
bpy.ops.wm.open_mainfile(filepath=BLEND)
S = bpy.context.scene
ns = {}; exec(open('/home/claude/blend/scene_helpers.py').read(), ns)
submersible = ns['submersible']

# ---- remove volume, add distance fog into every surface material ----
FOG = (0.004, 0.016, 0.022)
for o in S.objects:
    if o.type == 'MESH' and any(m and m.name == 'water' for m in o.data.materials): o.hide_render = True
def fogify(m, density=0.11):
    if not m.use_nodes or m.name in ('beam', 'water'): return
    nt = m.node_tree; N = nt.nodes; L = nt.links
    out = next((n for n in N if n.type == 'OUTPUT_MATERIAL'), None)
    if out is None or not out.inputs['Surface'].is_linked: return
    src = out.inputs['Surface'].links[0].from_socket
    cam = N.new('ShaderNodeCameraData')
    mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = -density
    ex = N.new('ShaderNodeMath'); ex.operation = 'EXPONENT'
    inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    L.new(cam.outputs['View Distance'], mul.inputs[0]); L.new(mul.outputs[0], ex.inputs[0]); L.new(ex.outputs[0], inv.inputs[1])
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*FOG, 1); em.inputs['Strength'].default_value = 1.0
    mix = N.new('ShaderNodeMixShader')
    L.new(inv.outputs[0], mix.inputs['Fac']); L.new(src, mix.inputs[1]); L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs['Surface'])
for m in list(bpy.data.materials): fogify(m)
S.world.node_tree.nodes['Background'].inputs['Color'].default_value = (*FOG, 1)

# ---- beam material ----
BM = bpy.data.materials.new('beam'); BM.use_nodes = True
N = BM.node_tree.nodes; Lk = BM.node_tree.links; N.remove(N['Principled BSDF'])
tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); Lk.new(tc.outputs['Object'], sep.inputs[0])
mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -1.0; mr.inputs['From Max'].default_value = 1.0
mr.inputs['To Min'].default_value = 0.0; mr.inputs['To Max'].default_value = 1.0
Lk.new(sep.outputs['Z'], mr.inputs['Value'])           # 1 near apex (+Z), 0 at far base
pw = N.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 1.6; Lk.new(mr.outputs[0], pw.inputs[0])
lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
fac = N.new('ShaderNodeMath'); fac.operation = 'SUBTRACT'; fac.inputs[0].default_value = 1.0; Lk.new(lw.outputs['Facing'], fac.inputs[1])
f2 = N.new('ShaderNodeMath'); f2.operation = 'POWER'; f2.inputs[1].default_value = 2.0; Lk.new(fac.outputs[0], f2.inputs[0])
mm = N.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; Lk.new(pw.outputs[0], mm.inputs[0]); Lk.new(f2.outputs[0], mm.inputs[1])
ms = N.new('ShaderNodeMath'); ms.operation = 'MULTIPLY'; ms.inputs[1].default_value = 0.22; Lk.new(mm.outputs[0], ms.inputs[0])
em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.75, 0.9, 0.95, 1); Lk.new(ms.outputs[0], em.inputs['Strength'])
tr = N.new('ShaderNodeBsdfTransparent'); add = N.new('ShaderNodeAddShader')
Lk.new(tr.outputs[0], add.inputs[0]); Lk.new(em.outputs[0], add.inputs[1]); Lk.new(add.outputs[0], N['Material Output'].inputs['Surface'])

def beam(light, length=9.0, strength=0.55):
    r = length * math.tan(light.data.spot_size / 2) * 0.85
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=r, radius2=0.03, depth=length, end_fill_type='NOTHING')
    c = bpy.context.object; c.data.materials.append(BM)
    c.parent = light; c.location = (0, 0, -length / 2); c.rotation_euler = (0, 0, 0)
    for a in ('visible_shadow', 'visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter'):
        try: setattr(c, a, False)
        except Exception: pass
    return c

def spot(loc, target, energy=6000, size=55, color=(1.0, 0.95, 0.86), with_beam=False, parent=None):
    bpy.ops.object.light_add(type='SPOT', location=loc)
    L = bpy.context.object; L.data.energy = energy; L.data.spot_size = math.radians(size); L.data.spot_blend = 0.7
    L.data.color = color; L.data.shadow_soft_size = 0.15
    d = (Vector(target) - Vector(loc)).normalized()
    L.rotation_euler = Vector((0, 0, -1)).rotation_difference(d).to_euler()
    if parent:
        mw = L.matrix_world.copy(); L.parent = parent; L.matrix_world = mw
    if with_beam: beam(L)
    return L

def sub_rig(loc, rot_z, beams=True):
    sub = submersible((0, 0, 0), 0)
    bpy.ops.object.select_all(action='DESELECT'); sub.select_set(True); bpy.context.view_layer.objects.active = sub
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    sub.location = loc; sub.rotation_euler = (0, math.radians(-6), rot_z)
    bpy.context.view_layer.update()
    for sy in (-1, 1):
        p = sub.matrix_world @ Vector((3.1, sy * 0.95, -0.8))
        fwd = sub.matrix_world.to_3x3() @ Vector((1, sy * 0.08, -0.62))
        spot(p, p + fwd, energy=9000, size=58, with_beam=beams, parent=sub)
    return sub

CAM = S.camera
tgt = bpy.data.objects.new('tgt', None); S.collection.objects.link(tgt)
c = CAM.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
def cam_move(f0, f1, p0, p1, t0, t1, lens=26):
    CAM.data.lens = lens
    for f, p, t in ((f0, p0, t0), (f1, p1, t1)):
        CAM.location = p; CAM.keyframe_insert('location', frame=f)
        tgt.location = t; tgt.keyframe_insert('location', frame=f)
def key(o, f, loc=None, rot=None):
    if loc is not None: o.location = loc; o.keyframe_insert('location', frame=f)
    if rot is not None: o.rotation_euler = rot; o.keyframe_insert('rotation_euler', frame=f)
def snow_drift(n, dx=0.25, dz=-0.35):
    e = bpy.data.objects.new('snowdrift', None); S.collection.objects.link(e)
    for o in S.objects:
        if o.name.startswith('s') and o.type == 'MESH' and o.data.name.startswith('Icosphere'):
            o.parent = e
    key(e, 1, loc=(0, 0, 0)); key(e, n, loc=(dx, 0, dz))
def hide(p):
    for o in S.objects:
        if o.name.startswith(p): o.hide_render = True
def dof(focus, fstop=2.8):
    CAM.data.dof.use_dof = True; CAM.data.dof.focus_distance = focus; CAM.data.dof.aperture_fstop = fstop

SH = {}
def shot(f):
    SH[f.__name__] = f; return f

# ======== nodules (dark oxygen) ========
@shot
def a_descent():
    n = 56; sub = sub_rig((0.5, 2.0, 9.0), math.radians(20)); key(sub, 1, loc=(0.5, 2.0, 9.0)); key(sub, n, loc=(1.2, 3.0, 5.2))
    spot((-3.5, -6.0, 8.0), (1.0, 2.5, 7.0), energy=1400, size=30, color=(0.7, 0.85, 1.0))
    cam_move(1, n, (-3.5, -6.0, 6.5), (-3.2, -5.5, 4.4), (0.5, 2.0, 7.0), (1.2, 3.0, 3.6), lens=28); snow_drift(n); return n
@shot
def a_plain():
    n = 48; sub = sub_rig((-1.5, 3.0, 3.0), math.radians(70)); key(sub, 1, loc=(-1.5, 3.0, 3.0)); key(sub, n, loc=(0.5, 5.0, 2.9))
    spot((0.0, -4.0, 3.0), (0.8, 2.5, 0), energy=3000, size=60)
    cam_move(1, n, (0.0, -4.5, 1.5), (0.4, -2.6, 1.2), (0.6, 3.0, 0.0), (0.9, 4.5, 0.0), lens=22); snow_drift(n); return n
@shot
def a_lander():
    n = 52; spot((-1.2, -1.6, 2.2), (0.5, 1.2, 0.4), energy=900, size=45, with_beam=True)
    spot((2.5, -0.5, 1.6), (0.5, 1.2, 0.4), energy=250, size=40, color=(0.75, 0.85, 1.0))
    cam_move(1, n, (-1.3, -1.5, 0.9), (0.6, -2.0, 0.85), (0.5, 1.2, 0.55), (0.5, 1.2, 0.5), lens=28); snow_drift(n); return n
@shot
def a_nclose():
    n = 44; hide('s'); spot((0.0, -1.6, 1.4), (1.6, 0.0, 0), energy=300, size=50)
    cam_move(1, n, (1.6, -1.5, 0.30), (1.75, -0.9, 0.24), (1.9, 0.2, 0.0), (2.0, 0.8, 0.0), lens=35); dof(0.9, 2.4); return n
@shot
def a_macro():
    n = 48; hide('s'); spot((1.0, -1.2, 1.0), (1.8, 0.0, 0), energy=220, size=40)
    cam_move(1, n, (1.4, -0.6, 0.12), (2.1, -0.55, 0.12), (1.5, 0.1, 0.0), (2.2, 0.15, 0.0), lens=45); dof(0.65, 2.0); return n
@shot
def a_crane():
    n = 40; sub = sub_rig((-2.5, 5.0, 3.0), math.radians(40)); key(sub, 1, loc=(-2.5, 5.0, 3.0)); key(sub, n, loc=(-1.0, 6.5, 3.2))
    cam_move(1, n, (0.5, -2.0, 0.6), (0.5, -3.0, 3.0), (1.0, 3.0, 0.0), (0.0, 5.0, 0.5), lens=22); snow_drift(n); return n
@shot
def a_pullback():
    n = 53; spot((-1.2, -1.6, 2.2), (0.5, 1.2, 0.4), energy=900, size=45, with_beam=True)
    cam_move(1, n, (0.0, -0.9, 0.7), (-1.5, -4.5, 1.6), (0.5, 1.2, 0.5), (0.5, 1.5, 0.4), lens=28); snow_drift(n); return n

# ======== trench (plastic bag) ========
@shot
def b_reveal():
    n = 44; hide('s'); spot((0.0, -0.8, 1.2), (0.3, 0.9, 0), energy=220, size=45)
    cam_move(1, n, (-0.35, -0.15, 0.45), (0.25, -0.25, 0.5), (0.3, 0.85, 0.02), (0.3, 0.85, 0.02), lens=32); dof(0.95, 2.8); return n
@shot
def b_approach():
    n = 48; spot((-1.5, -4.5, 3.5), (-2.0, 3.5, 2.4), energy=900, size=25, color=(0.7, 0.85, 1.0))
    sub = sub_rig((-3.0, 4.5, 2.6), math.radians(-40)); key(sub, 1, loc=(-3.0, 4.5, 2.6)); key(sub, n, loc=(-1.2, 2.8, 2.2))
    cam_move(1, n, (-1.5, -4.5, 2.2), (-1.0, -3.2, 1.8), (0.0, 2.0, 0.5), (0.3, 1.2, 0.2), lens=24); snow_drift(n); return n
@shot
def b_descent():
    n = 52; sub = sub_rig((0.0, 3.0, 9.0), math.radians(-20)); key(sub, 1, loc=(0.0, 3.0, 9.5)); key(sub, n, loc=(-0.5, 2.5, 5.5))
    spot((-4.0, -5.0, 8.5), (0.0, 3.0, 7.5), energy=1400, size=30, color=(0.7, 0.85, 1.0))
    cam_move(1, n, (-4.0, -5.0, 7.0), (-3.5, -4.5, 4.8), (0.0, 3.0, 7.5), (-0.5, 2.5, 3.8), lens=26); snow_drift(n); return n
@shot
def b_glide():
    n = 60; spot((-2.0, -2.0, 1.8), (0.3, 0.8, 0.05), energy=900, size=40, with_beam=True)
    cam_move(1, n, (-0.9, -2.2, 0.25), (-0.15, -0.55, 0.2), (0.3, 0.8, 0.05), (0.35, 0.85, 0.0), lens=24); snow_drift(n); return n
@shot
def b_end():
    n = 82; hide('s'); spot((0.0, -0.8, 1.2), (0.3, 0.9, 0), energy=220, size=45)
    cam_move(1, n, (0.1, 0.25, 0.42), (-0.6, -0.9, 1.1), (0.3, 0.85, 0.02), (0.3, 0.85, 0.02), lens=32); dof(0.7, 4.0); return n

n = SH[SHOT]()
S.frame_start, S.frame_end = 1, n
S.render.fps = FR
S.render.engine = 'CYCLES'; S.render.use_persistent_data = True
cy = S.cycles; cy.samples = 6; cy.use_denoising = True; cy.max_bounces = 2; cy.diffuse_bounces = 1; cy.glossy_bounces = 1
cy.transmission_bounces = 2; cy.volume_bounces = 0; cy.use_light_tree = True
S.render.resolution_x, S.render.resolution_y = RES; S.render.resolution_percentage = 100
if len(args) > 2 and args[2] == 'test':
    S.frame_start = S.frame_end = n // 2
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 93
S.render.use_overwrite = False; S.render.use_placeholder = True
outd = f'/home/claude/s3d/anim/{SHOT}/'; os.makedirs(outd, exist_ok=True)
S.render.filepath = outd
t = time.time(); bpy.ops.render.render(animation=True); print('DONE', SHOT, n, round(time.time() - t, 1))
