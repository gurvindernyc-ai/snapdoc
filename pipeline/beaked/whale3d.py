# Hadal Stories Ep10 - beaked whale 3D reconstructions (Cycles CPU). Usage: python3 whale3d.py <shot>
# Shots: abyss, glide, dive, spade, surface, ginkgo, seamount, thumb. Frames -> /home/claude/bw/anim/<shot>/####.jpg (8 fps)
# Body shapes are generic Mesoplodon/Ziphius reconstructions from published descriptions (spindle body, small melon,
# distinct beak, small dorsal fin set far back, small flippers, unnotched flukes; males with a pair of teeth/tusks).
import bpy, math, sys, os, numpy as np
from mathutils import Vector
SHOT = sys.argv[-1]
SPP = int(os.environ.get('SPP', '16')); RW, RH = int(os.environ.get('RW', '768')), int(os.environ.get('RH', '432'))
VERT = os.environ.get('VERT') == '1'
if VERT: RW, RH = RH, RW
NFR = int(os.environ.get('NF', '0'))
OUT = f'/home/claude/bw/anim/{SHOT}{"_v" if VERT else ""}'; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.samples = SPP; S.cycles.use_denoising = True
S.cycles.max_bounces = 4; S.cycles.diffuse_bounces = 2; S.cycles.glossy_bounces = 2; S.cycles.transparent_max_bounces = 8
S.render.resolution_x, S.render.resolution_y = RW, RH; S.render.use_persistent_data = True
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Base Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 93
SHALLOW = SHOT in ('surface',)
MID = SHOT in ('glide', 'dive')
FOG = (0.02, 0.11, 0.16) if SHALLOW else ((0.004, 0.022, 0.04) if MID else (0.0012, 0.005, 0.011))
FOGD = 0.06 if SHALLOW else (0.05 if MID else 0.055)

w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
if MID:
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(sep.outputs['Z'], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[0].color = (*[c * 0.25 for c in FOG], 1)
    ramp.color_ramp.elements[1].position = 0.9; ramp.color_ramp.elements[1].color = ((0.16, 0.5, 0.62, 1) if SHALLOW else (0.03, 0.14, 0.22, 1))
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
else:
    bg.inputs['Color'].default_value = (*FOG, 1)
bg.inputs['Strength'].default_value = 1.0

def fogify(m):
    N = m.node_tree.nodes; L = m.node_tree.links
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL'); src = out.inputs['Surface'].links[0].from_socket
    cam = N.new('ShaderNodeCameraData'); mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = -FOGD
    ex = N.new('ShaderNodeMath'); ex.operation = 'EXPONENT'; inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    L.new(cam.outputs['View Distance'], mul.inputs[0]); L.new(mul.outputs[0], ex.inputs[0]); L.new(ex.outputs[0], inv.inputs[1])
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*FOG, 1)
    mx = N.new('ShaderNodeMixShader'); L.new(inv.outputs[0], mx.inputs['Fac']); L.new(src, mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs['Surface'])

def skin_mat(name, back, belly, scars=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.42; b.inputs['Specular IOR Level'].default_value = 0.55
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -0.25; mr.inputs['From Max'].default_value = 0.12; nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; nt.links.new(mr.outputs[0], mix.inputs['Factor'])
    mix.inputs[6].default_value = belly + (1,); mix.inputs[7].default_value = back + (1,)
    ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 6.0; ns.inputs['Detail'].default_value = 6; nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
    m2 = nt.nodes.new('ShaderNodeMix'); m2.data_type = 'RGBA'; m2.blend_type = 'MULTIPLY'; m2.inputs['Factor'].default_value = 0.3
    nt.links.new(mix.outputs[2], m2.inputs[6]); nt.links.new(ns.outputs['Fac'], m2.inputs[7]); last = m2.outputs[2]
    if False and scars > 0:   # pale linear scars (males rake each other with their teeth)
        wv = nt.nodes.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value = 2.2; wv.inputs['Distortion'].default_value = 1.2; wv.inputs['Detail'].default_value = 2
        wv.bands_direction = 'DIAGONAL'; nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
        cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = 0.93; cr.color_ramp.elements[1].position = 0.985; nt.links.new(wv.outputs['Fac'], cr.inputs[0])
        m3 = nt.nodes.new('ShaderNodeMix'); m3.data_type = 'RGBA'; nt.links.new(cr.outputs['Color'], m3.inputs['Factor'])
        m3.inputs[7].default_value = (0.75, 0.74, 0.7, 1); nt.links.new(last, m3.inputs[6]); last = m3.outputs[2]
        mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = scars
        nt.links.new(cr.outputs['Color'], mul.inputs[0])
    nt.links.new(last, b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.08; nt.links.new(ns.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

# profile control points (u: 0 tail tip .. 1 beak tip) -> radius, z-centre (fractions of length)
CP = [(0.00, 0.010, 0), (0.06, 0.022, 0), (0.16, 0.046, 0), (0.32, 0.074, 0), (0.50, 0.085, 0), (0.66, 0.080, 0.002), (0.77, 0.069, 0.006),
      (0.85, 0.053, 0.009), (0.90, 0.034, 0.000), (0.94, 0.020, -0.010), (0.975, 0.013, -0.013), (1.00, 0.004, -0.014)]
def prof(u):
    us = [c[0] for c in CP]; r = float(np.interp(u, us, [c[1] for c in CP])); zc = float(np.interp(u, us, [c[2] for c in CP]))
    return r, zc
REST = {}
def whale(L=5.0, back=(0.12, 0.115, 0.11), belly=(0.30, 0.29, 0.27), tusks=False, scars=0.0, name='whale', beak=1.0):
    NX, NT = 110, 32; V = []; F = []; U = []
    for i in range(NX + 1):
        u = i / NX; x = (u - 0.55) * L; r, zc = prof(u)
        if u > 0.9: r *= beak ** 0.3
        hh = r * L; hw = r * L * 0.9; zc *= L
        if u < 0.22: hw *= 0.5 + 0.5 * (u / 0.22)          # laterally compressed tail stock
        melon = 0.16 * math.exp(-((u - 0.86) / 0.035) ** 2)
        for j in range(NT):
            a = 2 * math.pi * j / NT; ca, sa = math.cos(a), math.sin(a)
            y = hw * ca; z = hh * sa * ((1 + melon) if sa > 0 else 1.0) + zc
            V.append((x, y, z)); U.append(u)
    for i in range(NX):
        for j in range(NT):
            a = i * NT + j; b = i * NT + (j + 1) % NT; F.append((a, b, b + NT, a + NT))
    t0 = len(V); V.append(((0 - 0.55) * L - 0.01, 0, 0)); U.append(0.0)
    for j in range(NT): F.append((t0, (j + 1) % NT, j))
    t1 = len(V); r1, z1 = prof(1.0); V.append(((1 - 0.55) * L + 0.01, 0, z1 * L)); U.append(1.0)
    base = NX * NT
    for j in range(NT): F.append((t1, base + j, base + (j + 1) % NT))
    def slab(pts, th, uval):
        k0 = len(V); n_ = len(pts)
        for p in pts: V.append((p[0], p[1] + th, p[2]) if len(p) == 3 and uval == 'fin' else (p[0], p[1], p[2] + th)); U.append(0.33 if uval == 'fin' else -0.02 if uval == 'fluke' else 0.68)
        for p in pts: V.append((p[0], p[1] - th, p[2]) if uval == 'fin' else (p[0], p[1], p[2] - th)); U.append(U[-n_])
        top = list(range(k0, k0 + n_)); bot = list(range(k0 + n_, k0 + 2 * n_))
        F.append(tuple(top)); F.append(tuple(reversed(bot)))
        for q in range(n_): a, b = q, (q + 1) % n_; F.append((top[a], bot[a], bot[b], top[b]))
    # flukes (no median notch), span ~ 25% of length
    fx = -0.55 * L; sp = 0.125 * L
    for sgn in (1, -1):
        pts = [(fx + 0.10 * L, 0, 0), (fx + 0.03 * L, sgn * sp * 0.6, 0), (fx - 0.035 * L, sgn * sp, 0), (fx - 0.06 * L, sgn * sp * 0.9, 0), (fx - 0.03 * L, sgn * sp * 0.3, 0), (fx - 0.01 * L, 0, 0)]
        if sgn < 0: pts = list(reversed(pts))
        slab(pts, 0.012 * L, 'fluke')
    # small falcate dorsal fin set far back
    dx = (0.30 - 0.55) * L; r, zc = prof(0.30); top = r * L * 0.95
    slab([(dx + 0.06 * L, 0, top - 0.01 * L), (dx - 0.01 * L, 0, top + 0.05 * L), (dx - 0.035 * L, 0, top + 0.052 * L), (dx - 0.03 * L, 0, top - 0.005 * L)], 0.006 * L, 'fin')
    # small flippers, tucked
    for sgn in (1, -1):
        px = (0.69 - 0.55) * L; r, zc = prof(0.69); hw = r * L * 0.85
        pts = [(px + 0.02 * L, sgn * hw, -0.4 * r * L), (px - 0.06 * L, sgn * (hw + 0.07 * L), -0.75 * r * L), (px - 0.08 * L, sgn * (hw + 0.065 * L), -0.8 * r * L), (px - 0.02 * L, sgn * hw, -0.55 * r * L)]
        if sgn < 0: pts = list(reversed(pts))
        slab(pts, 0.006 * L, 'flip')
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o)
    o.data.materials.append(skin_mat('skin_' + name, back, belly, scars))
    sub = o.modifiers.new('sub', 'SUBSURF'); sub.levels = 1; sub.render_levels = 1
    REST[o.name] = (np.array(V, dtype=np.float32), np.array(U, dtype=np.float32), L)
    if tusks:   # a pair of teeth erupting from the lower jaw, tips just showing (as in adult males)
        tm = bpy.data.materials.new('tooth'); tm.use_nodes = True; tb = tm.node_tree.nodes['Principled BSDF']
        tb.inputs['Base Color'].default_value = (0.85, 0.8, 0.68, 1); tb.inputs['Roughness'].default_value = 0.35
        u = 0.93; r, zc = prof(u)
        for sgn in (1, -1):
            bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.009 * L, radius2=0.003 * L, depth=0.022 * L)
            c = bpy.context.object; c.data.materials.append(tm)
            c.location = ((u - 0.55) * L, sgn * r * L * 0.8, zc * L + 0.55 * r * L); c.rotation_euler = (sgn * -0.25, -0.15, 0); c.parent = o
            c['tooth'] = True
    return o
def swim(o, t, amp=0.5, freq=0.45, phase=0.0):
    V, U, L = REST[o.name]; P = V.copy()
    a = amp * 0.03 * L * np.clip(1 - U / 0.75, 0, 1.05) ** 2.0
    P[:, 2] += a * np.sin(2 * math.pi * freq * t - 3.0 * (1 - U) + phase)
    o.data.vertices.foreach_set('co', P.ravel()); o.data.update()

def snow(n=500, box=((-30, 30), (-30, 30), (-15, 15)), seed=1, glow=0.012):
    rng = np.random.default_rng(seed)
    m = bpy.data.materials.new('snow'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.7, 0.72, 0.7, 1); b.inputs['Emission Color'].default_value = (0.5, 0.62, 0.68, 1); b.inputs['Emission Strength'].default_value = glow
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.011); src = bpy.context.object; src.data.materials.append(m); src.hide_render = True
    root = bpy.data.objects.new('snowroot', None); S.collection.objects.link(root)
    for k in range(n):
        o = bpy.data.objects.new('s', src.data); S.collection.objects.link(o); o.parent = root
        o.location = tuple(rng.uniform(*box[i]) for i in range(3)); s_ = rng.uniform(0.5, 1.7); o.scale = (s_, s_, s_); o.visible_shadow = False
        SNOW.append(o)
    return root
SNOW = []
def clear_snow(cam, rmin=0.8):
    for o in SNOW: o.hide_render = (o.matrix_world.translation - cam.location).length < rmin
def area(loc, tgt, energy, size=4, col=(0.75, 0.88, 1.0)):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = energy; l.size = size; l.color = col
    o = bpy.data.objects.new('a', l); S.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def spot(loc, tgt, energy, ang=0.6, col=(0.9, 0.95, 1.0)):
    l = bpy.data.lights.new('sp', 'SPOT'); l.energy = energy; l.spot_size = ang; l.spot_blend = 0.6; l.color = col; l.shadow_soft_size = 0.3
    o = bpy.data.objects.new('sp', l); S.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def camera(lens=30):
    c = bpy.data.cameras.new('cam'); c.lens = lens; c.clip_end = 300; o = bpy.data.objects.new('cam', c); S.collection.objects.link(o); S.camera = o; return o
def look(cam, p, t):
    cam.location = p; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
def lerp(a, b, f): return tuple(a[i] + (b[i] - a[i]) * f for i in range(len(a)))
def ss(f): f = min(max(f, 0), 1); return f * f * (3 - 2 * f)
def emis_mat(name, col, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; N.remove(N['Principled BSDF'])
    e = N.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*col, 1); e.inputs['Strength'].default_value = strength
    m.node_tree.links.new(e.outputs[0], N['Material Output'].inputs['Surface']); return m
def plain_mat(name, col, rough=0.8, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; return m

FPS = 8
cam = camera()
if SHOT == 'abyss':
    NF = 48
    snow(900, ((-12, 12), (-6, 30), (-40, 6)), glow=0.08)
    area((0, 8, 30), (0, 8, 0), 2500, 14, (0.35, 0.6, 1.0))
    def frame(f):
        u = f / NF; look(cam, (0, -2, 2 - 8 * u), (0.3, 20, -3 - 8 * u)); cam.data.lens = 28
elif SHOT == 'glide':
    NF = 56
    W1 = whale(5.0, scars=0.5)
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 1.6; sun.angle = 0.3; sun.color = (0.6, 0.85, 1.0)
    so = bpy.data.objects.new('sun', sun); S.collection.objects.link(so); so.rotation_euler = (math.radians(12), math.radians(8), 0)
    area((0, -4, -6), (0, 0, 0), 60, 6, (0.2, 0.45, 0.6))
    snow(500, ((-14, 14), (-6, 14), (-6, 6)))
    def frame(f):
        t = f / FPS; u = f / NF; swim(W1, t, 0.9, 0.5)
        W1.location = (-5.5 + 10.5 * u, 2.0, 0.2 * math.sin(t * 0.6)); W1.rotation_euler = (0.03 * math.sin(t), math.radians(-3), math.radians(4))
        bpy.context.view_layer.update()
        look(cam, lerp((-2.5, -7.5, -0.6), (1.5, -7.0, -0.8), ss(u)), lerp((-1.5, 2, 0.1), (3.0, 2, 0.0), u)); cam.data.lens = 30
elif SHOT == 'dive':
    NF = 48
    W1 = whale(5.0, scars=0.4)
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 1.4; sun.angle = 0.3; sun.color = (0.6, 0.85, 1.0)
    so = bpy.data.objects.new('sun', sun); S.collection.objects.link(so); so.rotation_euler = (math.radians(5), 0, 0)
    snow(600, ((-12, 12), (-6, 14), (-25, 8)))
    def frame(f):
        t = f / FPS; u = f / NF; swim(W1, t, 1.0, 0.55)
        W1.location = (-2.0 + 3.0 * u, 3.0, 2.5 - 9.0 * u); W1.rotation_euler = (0, math.radians(62), math.radians(-8))
        bpy.context.view_layer.update()
        look(cam, (0.5, -6.5, -4.5), lerp((-1.2, 3, 1.0), (0.8, 3, -4.5), ss(u))); cam.data.lens = 26
elif SHOT == 'spade':
    NF = 56
    W1 = whale(5.2, back=(0.05, 0.055, 0.065), belly=(0.42, 0.42, 0.42), tusks=True, beak=1.1)
    area((-2, -4, 6), (0, 0, 0), 520, 3, (0.5, 0.7, 1.0)); area((6, 5, -1), (0, 0, 0), 240, 4, (0.3, 0.6, 1.0)); area((-6, 3, 3), (0, 0, 0), 200, 4, (0.35, 0.65, 1.0))
    snow(450, ((-10, 10), (-10, 10), (-6, 6)))
    def frame(f):
        t = f / FPS; u = f / NF; swim(W1, t, 0.6, 0.4)
        W1.location = (0.3 * t, 0, 0); W1.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
        a = math.radians(-120 + 70 * u); cx = W1.location.x + 0.6
        look(cam, (cx + 6.5 * math.cos(a), 6.5 * math.sin(a), 1.2 - 0.6 * u), (cx, 0, 0)); cam.data.lens = 34
elif SHOT == 'surface':
    NF = 64
    W1 = whale(4.4, back=(0.16, 0.15, 0.14), belly=(0.36, 0.35, 0.33), tusks=False)
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0)); pl = bpy.context.object
    sm = bpy.data.materials.new('surf'); sm.use_nodes = True; N = sm.node_tree.nodes; Lk = sm.node_tree.links; N.remove(N['Principled BSDF'])
    tc = N.new('ShaderNodeTexCoord'); ns = N.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 0.35; ns.inputs['Detail'].default_value = 5; Lk.new(tc.outputs['Object'], ns.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = 0.35; cr.color_ramp.elements[0].color = (0.05, 0.2, 0.26, 1); cr.color_ramp.elements[1].position = 0.75; cr.color_ramp.elements[1].color = (0.35, 0.62, 0.7, 1)
    Lk.new(ns.outputs['Fac'], cr.inputs[0]); e = N.new('ShaderNodeEmission'); e.inputs['Strength'].default_value = 1.0; Lk.new(cr.outputs['Color'], e.inputs['Color']); sm.name = 'surf'
    Lk.new(e.outputs[0], N['Material Output'].inputs['Surface']); pl.data.materials.append(sm)
    # ship hull seen from below (dark silhouette at the surface), stern toward the whale
    bpy.ops.mesh.primitive_cube_add(size=1, location=(9.0, 6.0, -1.0)); hull = bpy.context.object; hull.scale = (24, 4.2, 2.0)
    for v in hull.data.vertices:
        if v.co.z < 0: v.co.y *= 0.35          # V-shaped keel
        if v.co.x < 0 and v.co.z < 0: v.co.z *= 0.6   # stern rises
    bv = hull.modifiers.new('bv', 'BEVEL'); bv.width = 0.15; bv.segments = 3
    hull.data.materials.append(plain_mat('hull', (0.015, 0.02, 0.025), 0.6))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=0.25, location=(-2.4, 6.0, -1.5)); pr = bpy.context.object; pr.rotation_euler = (0, math.radians(90), 0); pr.data.materials.append(plain_mat('prop', (0.05, 0.05, 0.05), 0.5, 0.8))
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 2.6; sun.angle = 0.2; sun.color = (0.75, 0.95, 1.0)
    so = bpy.data.objects.new('sun', sun); S.collection.objects.link(so); so.rotation_euler = (math.radians(8), math.radians(5), 0)
    snow(300, ((-15, 15), (-8, 18), (-12, -0.5)), glow=0.2)
    def frame(f):
        t = f / FPS; u = f / NF; swim(W1, t, 0.9, 0.5)
        W1.location = (-12.0 + 7.5 * u, 4.0, -6.0 + 4.8 * ss(u)); W1.rotation_euler = (0, math.radians(-28 + 22 * u), math.radians(6)); bpy.context.view_layer.update()
        look(cam, (-6.5, -9.0, -5.2), lerp((-7.5, 4.0, -3.6), (-4.0, 4.5, -2.4), u)); cam.data.lens = 26
elif SHOT in ('ginkgo', 'thumb'):
    NF = 56
    W1 = whale(4.8, back=(0.10, 0.10, 0.11), belly=(0.20, 0.20, 0.21), tusks=True, scars=0.3)
    area((-2, -3, 5), (0, 0, 0), 230, 3, (0.55, 0.75, 1.0)); area((4, -2, -3), (1, 0, 0), 120, 3, (0.25, 0.55, 0.9)); area((-6, 4, 1), (0, 0, 0), 80, 4, (0.3, 0.6, 1.0))
    snow(450, ((-8, 10), (-8, 8), (-5, 5)))
    def frame(f):
        t = f / FPS; u = f / NF; swim(W1, t, 0.6, 0.45)
        W1.location = (-2.0 + 0.45 * t, 0, 0); W1.rotation_euler = (0, 0, math.radians(-6)); bpy.context.view_layer.update()
        hx = W1.location.x + 2.1
        if SHOT == 'thumb': look(cam, (hx + 2.4, -2.9, 0.45), (hx - 0.7, 0, 0.05)); cam.data.lens = 32
        else: look(cam, lerp((hx + 2.8, -3.6, 0.6), (hx + 0.2, -3.2, 0.25), ss(u)), lerp((hx - 0.8, 0, 0.0), (hx - 1.6, 0, 0.0), u)); cam.data.lens = 32
elif SHOT == 'seamount':
    NF = 80
    n = 120; xs = np.linspace(-30, 30, n); X, Y = np.meshgrid(xs, xs); rng = np.random.default_rng(4)
    Z = -6 + 0.25 * Y - 0.15 * X
    for k in range(18):
        cx, cy, s, a = rng.uniform(-30, 30), rng.uniform(-30, 30), rng.uniform(1.5, 7), rng.uniform(-1.5, 2.5)
        Z += a * np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * s * s))
    Z += 0.15 * rng.normal(size=Z.shape)
    V = [(X[i, j], Y[i, j], Z[i, j]) for i in range(n) for j in range(n)]; Fc = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(n - 1) for j in range(n - 1)]
    me = bpy.data.meshes.new('ground'); me.from_pydata(V, [], Fc); me.update(); g = bpy.data.objects.new('ground', me); S.collection.objects.link(g)
    for p in me.polygons: p.use_smooth = True
    rm = bpy.data.materials.new('rock'); rm.use_nodes = True; b = rm.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.95
    nN = rm.node_tree.nodes; tcn = nN.new('ShaderNodeTexCoord'); vn = nN.new('ShaderNodeTexVoronoi'); vn.inputs['Scale'].default_value = 1.6; rm.node_tree.links.new(tcn.outputs['Object'], vn.inputs['Vector'])
    crr = nN.new('ShaderNodeValToRGB'); crr.color_ramp.elements[0].color = (0.05, 0.045, 0.04, 1); crr.color_ramp.elements[1].color = (0.24, 0.21, 0.17, 1); rm.node_tree.links.new(vn.outputs['Distance'], crr.inputs[0]); rm.node_tree.links.new(crr.outputs['Color'], b.inputs['Base Color'])
    bp = nN.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.6; rm.node_tree.links.new(vn.outputs['Distance'], bp.inputs['Height']); rm.node_tree.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    g.data.materials.append(rm)
    # an autonomous acoustic recorder on the slope (generic: frame, hydrophone mast, float)
    gz = float(Z[n // 2, n // 2]); fm = plain_mat('frame', (0.5, 0.5, 0.52), 0.4, 0.8); fl = plain_mat('float', (0.9, 0.45, 0.05), 0.4)
    for k in range(3):
        a = 2 * math.pi * k / 3
        bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=1.6, location=(0.45 * math.cos(a), 0.45 * math.sin(a), gz + 0.7)); c = bpy.context.object
        c.rotation_euler = (0.3 * math.sin(a), -0.3 * math.cos(a), 0); c.data.materials.append(fm)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=3.0, location=(0, 0, gz + 2.3)); bpy.context.object.data.materials.append(fm)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45, location=(0, 0, gz + 4.0)); bpy.context.object.data.materials.append(fl)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, location=(0.12, -0.3, gz + 1.45)); bpy.context.object.data.materials.append(emis_mat('led', (0.2, 1.0, 0.6), 30))
    spot((-1.5, -9, gz + 3.2), (0, 0, gz + 1.5), 900, 0.7, (0.85, 0.92, 1.0))
    snow(450, ((-10, 10), (-12, 8), (gz - 1, gz + 8)))
    def frame(f):
        u = f / NF; look(cam, lerp((-2.2, -10.5, gz + 3.0), (-1.0, -6.0, gz + 2.0), ss(u)), (0, 0, gz + 1.8)); cam.data.lens = 30

for m in list(bpy.data.materials):
    if m.name.startswith(('skin', 'snow', 'rock', 'frame', 'float', 'hull', 'prop', 'tooth', 'surf')): fogify(m)
if NFR: NF = NFR
frames = [int(os.environ.get('F', '30'))] if (SHOT == 'thumb' or os.environ.get('F')) else range(NF)
for f in frames:
    frame(f); bpy.context.view_layer.update(); clear_snow(cam)
    S.render.filepath = f'{OUT}/{f:04d}.jpg'; bpy.ops.render.render(write_still=True)
    print('F', SHOT, f, flush=True)
print('DONE', SHOT)
