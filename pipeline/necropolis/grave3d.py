# Hadal Stories Ep11 - whale-graveyard 3D reconstructions (Cycles CPU). Usage: python3 grave3d.py <shot>
# Shots: descend, sink, find, field, fall, minke, thumb. Frames -> /home/claude/wg/anim/<shot>/####.jpg (8 fps)
# Helpers (fog, whale body, snow, lights, camera) are shared with Ep10 (pipeline/beaked/whale3d.py). Bones, seafloor and the
# submersible are generic reconstructions: beaked-whale skulls with long rostra, vertebrae, ribs; a generic deep submersible.
# distinct beak, small dorsal fin set far back, small flippers, unnotched flukes; males with a pair of teeth/tusks).
import bpy, math, sys, os, numpy as np
from mathutils import Vector
SHOT = sys.argv[-1]
SPP = int(os.environ.get('SPP', '16')); RW, RH = int(os.environ.get('RW', '768')), int(os.environ.get('RH', '432'))
VERT = os.environ.get('VERT') == '1'
if VERT: RW, RH = RH, RW
NFR = int(os.environ.get('NF', '0'))
OUT = f'/home/claude/wg/anim/{SHOT}{"_v" if VERT else ""}'; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.samples = SPP; S.cycles.use_denoising = True
S.cycles.max_bounces = 4; S.cycles.diffuse_bounces = 2; S.cycles.glossy_bounces = 2; S.cycles.transparent_max_bounces = 8
S.render.resolution_x, S.render.resolution_y = RW, RH; S.render.use_persistent_data = True
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Base Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 93
SHALLOW = False
MID = SHOT in ('sink', 'descend')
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
RNG = np.random.default_rng(7)

def bone_mat(name, crust=0.0, mat_white=0.0):
    """pale bone; crust>0 mixes in a patchy black Fe-Mn coating (fossils)"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.75
    tc = nt.nodes.new('ShaderNodeTexCoord'); ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 9.0; ns.inputs['Detail'].default_value = 8
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(ns.outputs['Fac'], cr.inputs[0])
    base = (0.62, 0.58, 0.48) if crust < 0.5 else (0.45, 0.40, 0.32)
    cr.color_ramp.elements[0].position = 0.3; cr.color_ramp.elements[0].color = (base[0] * 0.75, base[1] * 0.72, base[2] * 0.68, 1)
    cr.color_ramp.elements[1].position = 0.75; cr.color_ramp.elements[1].color = (*base, 1)
    last = cr.outputs['Color']
    if crust > 0:
        n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 3.5; n2.inputs['Detail'].default_value = 6; nt.links.new(tc.outputs['Object'], n2.inputs['Vector'])
        c2 = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(n2.outputs['Fac'], c2.inputs[0])
        c2.color_ramp.elements[0].position = 0.62 - 0.25 * crust; c2.color_ramp.elements[1].position = 0.66 - 0.25 * crust + 0.04
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; nt.links.new(c2.outputs['Color'], mx.inputs['Factor'])
        mx.inputs[6].default_value = (0.07, 0.058, 0.045, 1); nt.links.new(last, mx.inputs[7]); last = mx.outputs[2]
    if mat_white > 0:
        n3 = nt.nodes.new('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 14; n3.inputs['Detail'].default_value = 10; nt.links.new(tc.outputs['Object'], n3.inputs['Vector'])
        c3 = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(n3.outputs['Fac'], c3.inputs[0]); c3.color_ramp.elements[0].position = 0.38; c3.color_ramp.elements[1].position = 0.5
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; nt.links.new(c3.outputs['Color'], mx.inputs['Factor'])
        nt.links.new(last, mx.inputs[6]); mx.inputs[7].default_value = (0.92, 0.92, 0.88, 1); last = mx.outputs[2]
    nt.links.new(last, b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.35; nt.links.new(ns.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    m.name = 'bone_' + name; return m

def seafloor(size=40, n=140, rough=0.25, seed=3, z0=0.0, slope=(0.0, 0.0)):
    xs = np.linspace(-size / 2, size / 2, n); X, Y = np.meshgrid(xs, xs); rng = np.random.default_rng(seed)
    Z = z0 + slope[0] * X + slope[1] * Y
    for k in range(14):
        cx, cy, s, a = rng.uniform(-size / 2, size / 2), rng.uniform(-size / 2, size / 2), rng.uniform(2, 8), rng.uniform(-0.5, 0.6)
        Z += a * np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * s * s))
    Z += rough * 0.08 * rng.normal(size=Z.shape)
    V = [(X[i, j], Y[i, j], Z[i, j]) for i in range(n) for j in range(n)]
    Fc = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(n - 1) for j in range(n - 1)]
    me = bpy.data.meshes.new('ground'); me.from_pydata(V, [], Fc); me.update(); g = bpy.data.objects.new('ground', me); S.collection.objects.link(g)
    for p in me.polygons: p.use_smooth = True
    m = bpy.data.materials.new('rock_silt'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.97
    tc = nt.nodes.new('ShaderNodeTexCoord'); ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 2.2; ns.inputs['Detail'].default_value = 10
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (0.045, 0.042, 0.037, 1); cr.color_ramp.elements[1].color = (0.12, 0.11, 0.095, 1)
    nt.links.new(ns.outputs['Fac'], cr.inputs[0]); nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    vn = nt.nodes.new('ShaderNodeTexVoronoi'); vn.inputs['Scale'].default_value = 30; nt.links.new(tc.outputs['Object'], vn.inputs['Vector'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.25; nt.links.new(vn.outputs['Distance'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    g.data.materials.append(m)
    def h(x, y):
        i = int(np.clip((y + size / 2) / size * (n - 1), 0, n - 1)); j = int(np.clip((x + size / 2) / size * (n - 1), 0, n - 1)); return float(Z[i, j])
    return g, h

def join(objs, name, mat):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); o = bpy.context.object; o.name = name
    o.data.materials.clear(); o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    return o

def skull(L=1.0, mat=None):
    """beaked-whale skull: compact cranium with raised crests + long dense rostrum (the 'beak'); +x points forward"""
    parts = []
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=1.0); c = bpy.context.object; c.scale = (0.22 * L, 0.20 * L, 0.15 * L); parts.append(c)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1.0, location=(0.04 * L, 0, 0.10 * L)); c = bpy.context.object; c.scale = (0.09 * L, 0.14 * L, 0.06 * L); parts.append(c)
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.075 * L, radius2=0.016 * L, depth=0.95 * L, location=(0.62 * L, 0, -0.03 * L)); c = bpy.context.object
    c.rotation_euler = (0, math.radians(90), 0); c.scale = (0.75, 1.0, 1.0); parts.append(c)
    for sgn in (1, -1):   # zygomatic / maxillary flanges
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1.0, location=(0.14 * L, sgn * 0.13 * L, -0.02 * L)); c = bpy.context.object; c.scale = (0.13 * L, 0.04 * L, 0.05 * L); parts.append(c)
    o = join(parts, 'skull', mat); bpy.ops.object.transform_apply(location=False, rotation=True, scale=True); return o

def rostrum(L=1.0, mat=None):
    bpy.ops.mesh.primitive_cone_add(vertices=14, radius1=0.08 * L, radius2=0.015 * L, depth=0.9 * L); c = bpy.context.object
    c.rotation_euler = (0, math.radians(90), 0); c.scale = (0.7, 1.0, 1.0); bpy.ops.object.transform_apply(rotation=True, scale=True)
    c.data.materials.append(mat); return c

def vertebra(s=1.0, mat=None):
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.10 * s, depth=0.16 * s); c = bpy.context.object; c.rotation_euler = (0, math.radians(90), 0); parts.append(c)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.17 * s)); c = bpy.context.object; c.scale = (0.05 * s, 0.03 * s, 0.22 * s); c.rotation_euler = (0, math.radians(-12), 0); parts.append(c)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.02 * s)); c = bpy.context.object; c.scale = (0.05 * s, 0.30 * s, 0.022 * s); parts.append(c)
    o = join(parts, 'vert', mat); bv = o.modifiers.new('bv', 'BEVEL'); bv.width = 0.012 * s; bv.segments = 2; return o

def rib(length=1.0, r=0.02, mat=None, side=1):
    cu = bpy.data.curves.new('rib', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 3
    sp = cu.splines.new('BEZIER'); n = 5; sp.bezier_points.add(n - 1)
    for k in range(n):
        a = math.pi * 0.55 * k / (n - 1); p = sp.bezier_points[k]
        p.co = (0.03 * k * length, side * length * 0.55 * math.sin(a), -length * 0.55 * (1 - math.cos(a)) * 0.9); p.handle_left_type = p.handle_right_type = 'AUTO'
    o = bpy.data.objects.new('rib', cu); S.collection.objects.link(o); o.data.materials.append(mat); return o

def brittle(loc, rot, s=1.0, mat=None):
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.014 * s, depth=0.006 * s); parts.append(bpy.context.object)
    for k in range(5):
        a = 2 * math.pi * k / 5 + rot
        cu = bpy.data.curves.new('arm', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.0025 * s; sp = cu.splines.new('POLY'); sp.points.add(5)
        for q in range(6):
            d = 0.012 * s + 0.018 * s * q; w = 0.35 * math.sin(q * 0.9 + k)
            sp.points[q].co = (d * math.cos(a + w * 0.3), d * math.sin(a + w * 0.3), -0.001 * q, 1)
        o = bpy.data.objects.new('arm', cu); S.collection.objects.link(o); bpy.context.view_layer.objects.active = o; o.select_set(True)
        bpy.ops.object.convert(target='MESH'); parts.append(bpy.context.object)
    o = join(parts, 'brittle', mat); o.location = loc; return o

def submersible(mat_w, mat_o):
    """generic deep submersible (not a model of any real vehicle): white hull, orange top, two lamps"""
    parts = []
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0); c = bpy.context.object; c.scale = (2.6, 1.15, 1.2)
    body = c; body.data.materials.append(mat_w)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.2, 0, 1.05)); top = bpy.context.object; top.scale = (3.6, 1.5, 0.5); top.data.materials.append(mat_o)
    bv = top.modifiers.new('bv', 'BEVEL'); bv.width = 0.2; bv.segments = 3
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-2.7, 0, 0.6)); fin = bpy.context.object; fin.scale = (0.6, 0.08, 1.2); fin.data.materials.append(mat_o)
    lamps = []
    for y in (-0.7, 0.7):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(2.45, y, -0.55)); l_ = bpy.context.object; l_.data.materials.append(emis_mat('lamp', (1.0, 0.97, 0.9), 60)); lamps.append(l_)
    root = bpy.data.objects.new('sub', None); S.collection.objects.link(root)
    for o in [body, top, fin] + lamps: o.parent = root
    return root

def scatter_bones(h, n=60, area_=(-9, 9, -2, 18), seed=11, crust=0.7):
    rng = np.random.default_rng(seed); objs = []
    mats = [bone_mat(f'f{k}', crust=crust + 0.1 * k) for k in range(3)]
    for k in range(n):
        x, y = rng.uniform(area_[0], area_[1]), rng.uniform(area_[2], area_[3]); kind = rng.choice(['skull', 'rostrum', 'rostrum', 'vert'])
        m = mats[k % 3]; s = rng.uniform(0.85, 1.25)
        o = skull(s, m) if kind == 'skull' else rostrum(s, m) if kind == 'rostrum' else vertebra(s * 0.9, m)
        o.location = (x, y, h(x, y) + (0.04 if kind != 'skull' else 0.02)); o.rotation_euler = (rng.uniform(-0.15, 0.15), rng.uniform(-0.2, 0.2), rng.uniform(0, 6.28))
        objs.append(o)
    return objs

def finish(frame_fn, NF_):
    for m in list(bpy.data.materials):
        if m.name.startswith(('skin', 'snow', 'rock', 'bone', 'hull', 'plain', 'clam', 'osedax', 'star', 'subw', 'subo')): fogify(m)
    nf = NFR or NF_
    frames = [int(os.environ.get('F', '30'))] if (SHOT == 'thumb' or os.environ.get('F')) else range(nf)
    for f in frames:
        frame_fn(f); bpy.context.view_layer.update(); clear_snow(cam)
        S.render.filepath = f'{OUT}/{f:04d}.jpg'; bpy.ops.render.render(write_still=True); print('F', SHOT, f, flush=True)
    print('DONE', SHOT)

if SHOT == 'descend':
    NF = 40
    sub = submersible(plain_mat('subw', (0.8, 0.8, 0.78), 0.4), plain_mat('subo', (0.85, 0.32, 0.04), 0.45))
    for y in (-0.7, 0.7):
        sp_ = spot((0, 0, 0), (10, 0, -6), 1500, 0.55, (1.0, 0.96, 0.88)); sp_.parent = sub; sp_.location = (2.5, y, -0.55)
        sp_.rotation_euler = (Vector((6, 0, -5))).to_track_quat('-Z', 'Y').to_euler()
    area((0, -6, 8), (0, 0, 0), 50, 6, (0.2, 0.4, 0.6))
    snow(900, ((-14, 14), (-10, 14), (-30, 8)), glow=0.05)
    def frame(f):
        u = f / NF; sub.location = (0.6 * u, 3.0, 1.5 - 7.0 * u); sub.rotation_euler = (0.03 * math.sin(u * 5), 0.12, math.radians(-25)); bpy.context.view_layer.update()
        look(cam, (-4.5, -7.5, -1.0 - 6.5 * u), (0.4, 3.0, 0.3 - 7.0 * u)); cam.data.lens = 28
    finish(frame, NF)
elif SHOT == 'sink':
    NF = 44
    W1 = whale(7.5, back=(0.10, 0.10, 0.11), belly=(0.33, 0.31, 0.29), name='carcass', beak=0.6)
    area((0, 0, 14), (0, 0, 0), 900, 12, (0.3, 0.55, 0.8)); area((0, -6, -6), (0, 0, 0), 60, 6, (0.15, 0.35, 0.5))
    snow(800, ((-14, 14), (-10, 14), (-25, 10)), glow=0.04)
    def frame(f):
        t = f / FPS; u = f / NF
        W1.location = (0, 3.0, 2.0 - 6.0 * u); W1.rotation_euler = (math.radians(160 + 4 * u), math.radians(8 - 6 * u), math.radians(20 + 6 * u)); bpy.context.view_layer.update()
        look(cam, (-3.0, -9.0, -1.5 - 5.0 * u), (0, 3.0, 1.2 - 6.0 * u)); cam.data.lens = 26
    finish(frame, NF)
elif SHOT == 'find':
    NF = 44
    g, h = seafloor(24, 120, 0.4, seed=5)
    m = bone_mat('find', crust=0.3); sk = skull(1.5, m); sk.location = (0.0, 0.0, h(0.0, 0) + 0.07); sk.rotation_euler = (0.10, -0.05, math.radians(-25))
    r2 = rostrum(1.4, bone_mat('find2', crust=0.45)); r2.location = (-1.6, 1.4, h(-1.6, 1.4) + 0.05); r2.rotation_euler = (0, 0.05, math.radians(-50))
    v1 = vertebra(0.9, bone_mat('find3', crust=0.7)); v1.location = (1.7, 1.2, h(1.7, 1.2) + 0.03); v1.rotation_euler = (0.2, 0.1, 1.0)
    sweep = spot((0, -5, 4), (0, 0, 0), 2600, 0.42, (1.0, 0.96, 0.88))
    snow(500, ((-8, 8), (-8, 8), (-1, 6)), glow=0.03)
    def frame(f):
        u = f / NF; tx = lerp((-4.5, 2.0, 0), (0.5, 0.15, 0), ss(u * 1.6))
        sweep.location = (tx[0] - 0.5, -4.5, 3.6); sweep.rotation_euler = (Vector(tx) - Vector(sweep.location)).to_track_quat('-Z', 'Y').to_euler()
        look(cam, lerp((-1.0, -4.8, 2.1), (-0.2, -3.1, 1.25), ss(u)), (0.45, 0.2, 0.0)); cam.data.lens = 32
    finish(frame, NF)
elif SHOT in ('field', 'thumb'):
    NF = 48
    g, h = seafloor(44, 160, 0.3, seed=9, slope=(0.0, 0.02))
    bones = scatter_bones(h, 70, (-10, 10, -3, 20), seed=12)
    for x, y in ((-2.5, 3.0), (3.0, 7.0)):
        l = spot((x, y - 4, 5.5), (x, y + 2, 0), 3200, 0.75, (1.0, 0.96, 0.9))
    area((0, 8, 12), (0, 8, 0), 120, 20, (0.4, 0.55, 0.7))
    snow(700, ((-12, 12), (-6, 24), (-1, 9)), glow=0.03)
    def frame(f):
        u = f / NF
        if SHOT == 'thumb': look(cam, (0.4, -4.0, 2.4), (0.6, 6.0, -0.2)); cam.data.lens = 26
        else: look(cam, lerp((-3.0, -5.5, 3.2), (1.5, -2.5, 2.4), ss(u)), lerp((-1.0, 6.0, 0.0), (1.5, 9.0, 0.0), u)); cam.data.lens = 26
    finish(frame, NF)
elif SHOT == 'fall':
    NF = 44
    g, h = seafloor(12, 100, 0.25, seed=21)
    bm = bone_mat('fall', crust=0.0, mat_white=1.0)
    verts = []
    for k in range(3):
        v = vertebra(1.25, bm); x = -0.25 + 0.24 * k; v.location = (x, 0.02 * k, h(x, 0) + 0.10); v.rotation_euler = (0.05 * k, 0.0, 0.08 * k); verts.append(v)
    om = emis_mat('osedax', (0.85, 0.12, 0.10), 0.6); om.name = 'osedax'
    rng = np.random.default_rng(3)
    for k in range(320):   # Osedax: tiny red plumes rooted in the bone
        v = verts[k % 3]; a = rng.uniform(0, 6.28)
        bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.003, radius2=0.007, depth=0.025)
        c = bpy.context.object; c.data.materials.append(om)
        c.location = (v.location.x + rng.uniform(-0.1, 0.1), v.location.y + 0.124 * math.cos(a), v.location.z + 0.124 * math.sin(a)); c.rotation_euler = (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 0)
    sm = plain_mat('star', (0.55, 0.42, 0.40), 0.6)
    for k in range(9):
        x, y = rng.uniform(-0.9, 0.9), rng.uniform(-0.7, 0.7)
        if abs(y) < 0.2 and abs(x) < 0.5: y += 0.45
        brittle((x, y, h(x, y) + 0.01), rng.uniform(0, 6), rng.uniform(0.9, 1.4), sm)
    cm = plain_mat('clam', (0.78, 0.75, 0.68), 0.5)
    for k in range(14):
        x, y = rng.uniform(-0.8, 0.8), rng.uniform(-0.6, 0.6)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=1.0, location=(x, y, h(x, y) + 0.005)); c = bpy.context.object
        c.scale = (0.045, 0.028, 0.016); c.rotation_euler = (rng.uniform(0.3, 0.9), 0, rng.uniform(0, 6)); c.data.materials.append(cm)
    spot((-0.8, -1.8, 1.6), (0, 0, 0), 150, 0.7, (1.0, 0.96, 0.9)); spot((1.4, -1.0, 1.2), (0, 0, 0), 60, 0.8, (0.8, 0.9, 1.0))
    snow(120, ((-2, 2), (0.3, 3), (0.2, 2.0)), glow=0.02)
    def frame(f):
        u = f / NF; a = math.radians(-115 + 40 * ss(u))
        look(cam, (1.6 * math.cos(a), 1.6 * math.sin(a), 0.75 - 0.2 * u), (0.0, 0.0, h(0, 0) + 0.08)); cam.data.lens = 30
    finish(frame, NF)
elif SHOT == 'minke':
    NF = 48
    g, h = seafloor(24, 130, 0.25, seed=31)
    bm = bone_mat('minke', crust=0.0, mat_white=0.35)
    n = 34; xs = np.linspace(-2.6, 1.9, n)
    for k, x in enumerate(xs):
        s = 0.75 + 0.55 * math.sin(math.pi * min(1, (k + 3) / (n * 0.8))) if k < n - 4 else 0.7
        y = 0.12 * math.sin(x * 0.8)
        v = vertebra(s * 0.9, bm); v.location = (x, y, h(x, y) + 0.09 * s); v.rotation_euler = (0.0, 0.0, 0.1 * math.cos(x * 0.8))
        if 10 <= k <= 24 and k % 1 == 0:
            for side in (1, -1):
                if (k + (side > 0)) % 2 == 0: continue
                r_ = rib(0.75 * s, 0.018, bm, side); r_.location = (x, y + side * 0.06, h(x, y) + 0.12); r_.rotation_euler = (side * -1.15, 0.0, 0.0)
    sk = bpy.data.objects.new('skullroot', None); S.collection.objects.link(sk)
    parts = []
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0); c = bpy.context.object; c.scale = (0.45, 0.42, 0.18); parts.append(c)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.42, radius2=0.04, depth=1.1, location=(0.6, 0, 0)); c = bpy.context.object; c.rotation_euler = (math.radians(45), math.radians(90), 0); c.scale = (0.3, 1.0, 1.0); parts.append(c)
    skl = join(parts, 'mskull', bm); bv = skl.modifiers.new('bv', 'BEVEL'); bv.width = 0.03; bv.segments = 3
    skl.location = (2.65, 0.1, h(2.65, 0.1) + 0.12); skl.rotation_euler = (0.05, 0.02, 0.05)
    for side in (1, -1):
        j = rib(1.35, 0.035, bm, side); j.location = (2.3, side * 0.35, h(2.3, 0.3) + 0.06); j.rotation_euler = (side * -1.45, 0.0, math.radians(90 + side * 8))
    spot((-2.0, -3.6, 3.0), (0, 0, 0), 2200, 0.85, (1.0, 0.96, 0.9)); spot((3.5, -2.5, 2.6), (2.0, 0, 0), 1200, 0.7, (0.85, 0.92, 1.0))
    snow(500, ((-6, 6), (-6, 4), (-0.3, 4)), glow=0.03)
    def frame(f):
        u = f / NF
        look(cam, lerp((-3.8, -3.4, 1.9), (3.4, -3.0, 1.5), ss(u)), lerp((-1.8, 0.2, 0.0), (2.4, 0.1, 0.0), ss(u))); cam.data.lens = 28
    finish(frame, NF)
