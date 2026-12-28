# Hadal Stories Ep13 "The Deepest Things Humans Have Left in the Ocean" - Blender 3D shots (Cycles CPU).
# Every shot is labelled in the film as a 3D reconstruction / illustration, not footage. Objects are simplified:
#  bomb    - a generic finned bomb casing half-buried in abyssal clay (the real B43 has never been located: ILLUSTRATION)
#  sub     - broken pieces of a generic submarine pressure hull and sail on the seafloor (simplified, not Thresher's real debris field)
#  engine  - a crumpled rocket-engine nozzle bell with cooling tubes lying in sediment (simplified F-1 shape)
#  nereus  - yellow float blocks and frame pieces of a lost robot on a trench floor (simplified)
#  bag     - a plastic bag lying on trench sediment (simplified)
#  amph    - amphipods (small crustaceans) swimming in lamp light on a trench floor
#  descent - camera sinking through marine snow into darkness (title / ending)
# Usage: python3 deep3d.py <shot>   (env SPP, RW, RH, NF, F) -> /home/claude/wg/anim/<shot>/####.jpg (8 fps)
import bpy, math, sys, os, numpy as np
from mathutils import Vector
SHOT = sys.argv[-1]
SPP = int(os.environ.get('SPP', '12')); RW, RH = int(os.environ.get('RW', '768')), int(os.environ.get('RH', '432'))
NFR = int(os.environ.get('NF', '0'))
OUT = f"/home/claude/wg/anim/{os.environ.get('OUTN', SHOT)}"; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.samples = SPP; S.cycles.use_denoising = True
S.cycles.max_bounces = 3; S.cycles.diffuse_bounces = 1; S.cycles.glossy_bounces = 1; S.cycles.transparent_max_bounces = 6; S.cycles.transmission_bounces = 2
S.render.resolution_x, S.render.resolution_y = RW, RH; S.render.use_persistent_data = True
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Base Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 93
FOG = (0.0015, 0.006, 0.012); FOGD = 0.07
w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (*FOG, 1)

def fogify(m):
    N = m.node_tree.nodes; L = m.node_tree.links
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL'); src = out.inputs['Surface'].links[0].from_socket
    cam = N.new('ShaderNodeCameraData'); mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = -FOGD
    ex = N.new('ShaderNodeMath'); ex.operation = 'EXPONENT'; inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    L.new(cam.outputs['View Distance'], mul.inputs[0]); L.new(mul.outputs[0], ex.inputs[0]); L.new(ex.outputs[0], inv.inputs[1])
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*FOG, 1)
    mx = N.new('ShaderNodeMixShader'); L.new(inv.outputs[0], mx.inputs['Fac']); L.new(src, mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs['Surface'])

SNOW = []
def snow(n=500, box=((-30, 30), (-30, 30), (-15, 15)), seed=1, glow=0.008, rad=0.009):
    rng = np.random.default_rng(seed)
    m = bpy.data.materials.new('snow'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.7, 0.72, 0.7, 1); b.inputs['Emission Color'].default_value = (0.5, 0.62, 0.68, 1); b.inputs['Emission Strength'].default_value = glow
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rad); src = bpy.context.object; src.data.materials.append(m); src.hide_render = True
    for k in range(n):
        o = bpy.data.objects.new('s', src.data); S.collection.objects.link(o)
        o.location = tuple(rng.uniform(*box[i]) for i in range(3)); s_ = rng.uniform(0.5, 1.7); o.scale = (s_, s_, s_); o.visible_shadow = False
        SNOW.append((o, Vector(o.location), rng.uniform(0.02, 0.06)))
def move_snow(t, cam, rmin=0.8):
    for o, p0, v in SNOW:
        o.location = (p0.x + 0.03 * math.sin(t * 0.3 + p0.y), p0.y, p0.z - v * t)
        o.hide_render = (Vector(o.location) - cam.location).length < rmin
def area(loc, tgt, energy, size=4, col=(0.6, 0.78, 1.0)):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = energy; l.size = size; l.color = col
    o = bpy.data.objects.new('a', l); S.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def camera(lens=28):
    c = bpy.data.cameras.new('cam'); c.lens = lens; c.clip_end = 300; o = bpy.data.objects.new('cam', c); S.collection.objects.link(o); S.camera = o; return o
def cam_lamps(cam, energy=1400, ang=0.9):
    for x in (-0.9, 0.9):
        l = bpy.data.lights.new('sp', 'SPOT'); l.energy = energy; l.spot_size = ang; l.spot_blend = 0.7; l.color = (1.0, 0.95, 0.86); l.shadow_soft_size = 0.3
        o = bpy.data.objects.new('sp', l); S.collection.objects.link(o); o.parent = cam; o.location = (x, 0.5, 0.2); o.rotation_euler = (math.radians(-3), math.radians(-x * 4), 0)
def look(cam, p, t):
    cam.location = p; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
def lerp(a, b, f): return tuple(a[i] + (b[i] - a[i]) * f for i in range(len(a)))
def ss(f): f = min(max(f, 0), 1); return f * f * (3 - 2 * f)
def mat(name, col, rough=0.8, metal=0.0, emit=None, es=0.0, sss=0.0, trans=0.0, alpha=1.0):
    m = bpy.data.materials.new('plain_' + name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = es
    if sss: b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Radius'].default_value = (0.6, 0.4, 0.3); b.inputs['Subsurface Scale'].default_value = 0.02
    if trans: b.inputs['Transmission Weight'].default_value = trans
    if alpha < 1: b.inputs['Alpha'].default_value = alpha
    return m
def rust(name, c1, c2, c3, scale=6.0, bump=0.5, metal=0.3):
    m = bpy.data.materials.new('plain_' + name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.85; b.inputs['Metallic'].default_value = metal
    tc = N.new('ShaderNodeTexCoord'); n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 10; L.new(tc.outputs['Object'], n.inputs['Vector'])
    r = N.new('ShaderNodeValToRGB'); e = r.color_ramp.elements; e[0].position = 0.35; e[0].color = (*c1, 1); e[1].position = 0.72; e[1].color = (*c2, 1)
    e3 = e.new(0.52); e3.color = (*c3, 1); L.new(n.outputs['Fac'], r.inputs['Fac']); L.new(r.outputs['Color'], b.inputs['Base Color'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 40; L.new(tc.outputs['Object'], n2.inputs['Vector'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def seafloor(size=40, n=150, rough=0.25, seed=3, cols=((0.07, 0.055, 0.045), (0.17, 0.14, 0.11)), bumps=0.4, ridge=0.0):
    xs = np.linspace(-size / 2, size / 2, n); X, Y = np.meshgrid(xs, xs); rng = np.random.default_rng(seed); Z = np.zeros_like(X)
    for k in range(14):
        cx, cy, s, a = rng.uniform(-size / 2, size / 2), rng.uniform(-size / 2, size / 2), rng.uniform(2, 8), rng.uniform(-bumps, bumps * 1.2)
        Z += a * np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * s * s))
    if ridge: Z += ridge * np.clip(Y - 6, 0, None) ** 1.6     # trench wall rising behind
    Z += rough * 0.06 * rng.normal(size=Z.shape)
    V = [(X[i, j], Y[i, j], Z[i, j]) for i in range(n) for j in range(n)]
    Fc = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(n - 1) for j in range(n - 1)]
    me = bpy.data.meshes.new('ground'); me.from_pydata(V, [], Fc); me.update(); g = bpy.data.objects.new('ground', me); S.collection.objects.link(g)
    for p in me.polygons: p.use_smooth = True
    m = bpy.data.materials.new('plain_silt'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.97
    tc = nt.nodes.new('ShaderNodeTexCoord'); ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 1.6; ns.inputs['Detail'].default_value = 10
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (*cols[0], 1); cr.color_ramp.elements[1].color = (*cols[1], 1)
    nt.links.new(ns.outputs['Fac'], cr.inputs[0]); nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    vn = nt.nodes.new('ShaderNodeTexNoise'); vn.inputs['Scale'].default_value = 25; nt.links.new(tc.outputs['Object'], vn.inputs['Vector'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.2; nt.links.new(vn.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    g.data.materials.append(m)
    def h(x, y):
        i = int(np.clip((y + size / 2) / size * (n - 1), 0, n - 1)); j = int(np.clip((x + size / 2) / size * (n - 1), 0, n - 1)); return float(Z[i, j])
    return g, h

def lathe(name, prof, m, seg=40, axis='z', closed=True, noise=0.0, seed=0, crumple=None):
    """prof: list of (r, z). revolve around z."""
    rng = np.random.default_rng(seed); V = []; Fc = []; nr = len(prof)
    for k in range(seg):
        a = 2 * math.pi * k / seg
        for j, (r, z) in enumerate(prof):
            rr = r * (1 + noise * rng.normal())
            if crumple: rr *= crumple(a, z)
            V.append((rr * math.cos(a), rr * math.sin(a), z))
    for k in range(seg):
        k2 = (k + 1) % seg
        for j in range(nr - 1): Fc.append((k * nr + j, k2 * nr + j, k2 * nr + j + 1, k * nr + j + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], Fc); me.update(); o = bpy.data.objects.new(name, me); S.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    o.data.materials.append(m); return o
def box(name, size, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m); return o
def cyl(name, r, d, loc, rot, m, v=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot); o = bpy.context.object; o.name = name; o.data.materials.append(m); return o
def dent(o, s=0.08, sc=1.2):
    t = bpy.data.textures.new(o.name + 'd', 'CLOUDS'); t.noise_scale = sc; md = o.modifiers.new('dent', 'DISPLACE'); md.texture = t; md.strength = s
def parent(objs, root):
    for o in objs: o.parent = root

def finish(frame_fn, NF_, cam):
    for m in list(bpy.data.materials):
        if m.name.startswith(('snow', 'plain')): fogify(m)
    nf = NFR or NF_
    frames = [int(os.environ.get('F'))] if os.environ.get('F') else range(nf)
    for f in frames:
        frame_fn(f); bpy.context.view_layer.update(); move_snow(f / FPS, cam)
        S.render.filepath = f'{OUT}/{f:04d}.jpg'; bpy.ops.render.render(write_still=True); print('F', SHOT, f, flush=True)
    print('DONE', SHOT)

FPS = 8; cam = camera()
M_DARK = mat('dark', (0.01, 0.01, 0.01), 1.0)

if SHOT == 'bomb':
    # generic finned bomb casing half-buried in abyssal clay, ~4,900 m (ILLUSTRATION: never located)
    NF = 48; g, h = seafloor(36, 150, 0.3, seed=11, bumps=0.25)
    M = rust('bomb', (0.10, 0.11, 0.10), (0.22, 0.12, 0.06), (0.24, 0.24, 0.22), scale=5, bump=0.35, metal=0.5)
    L = 3.8; R = 0.23
    prof = [(0.001, 0), (0.12, 0.05), (0.2, 0.2), (R, 0.5), (R, 2.9), (0.2, 3.3), (0.13, 3.6), (0.12, L)]
    b = lathe('bomb', prof, M, 36, noise=0.004, seed=2)
    fins = [box(f'fin{k}', (0.02, 0.42, 0.55), (0, 0, 0), M) for k in range(4)]
    for k, f_ in enumerate(fins):
        a = k * math.pi / 2 + 0.3; f_.location = (0.33 * math.cos(a), 0.33 * math.sin(a), 3.45); f_.rotation_euler = (0, 0, a + math.pi / 2)
    root = bpy.data.objects.new('broot', None); S.collection.objects.link(root); parent([b] + fins, root)
    root.rotation_euler = (math.radians(86), math.radians(4), math.radians(25)); root.location = (-1.6, 0, h(0, 0) - 0.16)
    for k in range(18):   # scattered aircraft fragments
        rng = np.random.default_rng(k); x, y = rng.uniform(-7, 7), rng.uniform(-3, 9)
        if abs(x) < 2.5 and abs(y) < 2: continue
        d = box(f'frag{k}', (rng.uniform(0.2, 1.1), rng.uniform(0.1, 0.6), 0.03), (x, y, h(x, y) + 0.02), rust('fr', (0.18, 0.18, 0.18), (0.3, 0.16, 0.08), (0.35, 0.35, 0.33), 8),
                rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 3))); dent(d, 0.04, 0.4)
    area((0, -2, 9), (0, 0, 0), 15, 8, (0.35, 0.5, 0.7)); cam_lamps(cam, 1600, 0.7)
    snow(700, ((-8, 8), (-8, 10), (-0.5, 7)))
    def frame(f):
        u = ss(f / NF); look(cam, lerp((-4.5, -6.5, 3.8), (-2.8, -4.4, 1.6), u), lerp((0.0, 0.5, 0.0), (0.0, 0.2, 0.2), u)); cam.data.lens = 30
    finish(frame, NF, cam)

elif SHOT == 'sub':
    # broken sections of a generic submarine pressure hull and its sail on the seafloor (SIMPLIFIED)
    NF = 48; g, h = seafloor(60, 160, 0.4, seed=5, bumps=0.6)
    M = rust('hull', (0.06, 0.065, 0.065), (0.14, 0.08, 0.045), (0.09, 0.09, 0.085), scale=0.6, bump=0.5)
    R = 4.0
    def crum_a(a, z): return 1 - 0.12 * max(0, math.sin(a * 3 + z)) * (z > 9)
    p1 = lathe('hullA', [(R * 0.98, 0), (R, 2), (R, 10), (R * 0.96, 12)], M, 48, crumple=crum_a, seed=1); dent(p1, 0.25, 1.0)
    p1.rotation_euler = (0, math.radians(90), math.radians(15)); p1.location = (-8, 2, h(-8, 2) + R * 0.6)
    p1b = lathe('hullAi', [(R * 0.97, 0.05), (R * 0.97, 11.9)], M_DARK, 48); p1b.rotation_euler = p1.rotation_euler; p1b.location = p1.location
    sail = box('sail', (5.5, 1.6, 4.2), (6, -3, 0), M, rot=(0, 0, 0)); dent(sail, 0.15, 0.8)
    plane = box('plane', (1.6, 7.0, 0.25), (6, -3, 1.2), M); plane.rotation_euler = (0.2, 0, 0)
    sroot = bpy.data.objects.new('sroot', None); S.collection.objects.link(sroot); sail.parent = sroot; plane.parent = sroot
    sroot.location = (4, -2, h(4, -2) + 1.4); sroot.rotation_euler = (math.radians(-18), math.radians(8), math.radians(-35))
    for k in range(40):
        rng = np.random.default_rng(100 + k); x, y = rng.uniform(-18, 18), rng.uniform(-10, 18)
        d = box(f'deb{k}', (rng.uniform(0.3, 2.4), rng.uniform(0.2, 1.4), rng.uniform(0.05, 0.4)), (x, y, h(x, y) + 0.05), M, rot=(rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 3)))
    for k in range(6):   # pipe fragments
        rng = np.random.default_rng(300 + k); x, y = rng.uniform(-14, 14), rng.uniform(-6, 12)
        cyl(f'pipe{k}', rng.uniform(0.1, 0.35), rng.uniform(1.5, 5), (x, y, h(x, y) + 0.2), (math.pi / 2, 0, rng.uniform(0, 3)), M, 12)
    area((0, 0, 30), (0, 0, 0), 900, 30, (0.35, 0.5, 0.7)); cam_lamps(cam, 6000, 1.0)
    snow(800, ((-20, 20), (-15, 20), (-1, 14)))
    def frame(f):
        u = ss(f / NF); look(cam, lerp((-17, -13, 7), (-4, -13, 5), u), lerp((-6, 2, 2.0), (2, -1, 1.5), u)); cam.data.lens = 24
    finish(frame, NF, cam)

elif SHOT == 'engine':
    # crumpled rocket-engine nozzle bell with cooling tubes in sediment, ~4,300 m (SIMPLIFIED F-1 shape)
    NF = 48; g, h = seafloor(36, 150, 0.3, seed=21, bumps=0.3)
    M = rust('engine', (0.07, 0.065, 0.06), (0.2, 0.13, 0.08), (0.13, 0.12, 0.11), scale=1.2, bump=0.8, metal=0.6)
    prof = [(0.45, 0), (0.42, 0.3), (0.55, 0.7), (0.8, 1.2), (1.05, 1.8), (1.3, 2.5), (1.52, 3.3), (1.72, 4.1), (1.85, 4.6)]
    def crum(a, z): return 1 + 0.18 * math.sin(3 * a + 1) * (z / 4.6) ** 2 - 0.22 * max(0, math.cos(a - 0.6)) * (z / 4.6) ** 3
    bell = lathe('bell', prof, M, 180, noise=0.003, crumple=crum, seed=4)
    md = bell.modifiers.new('sol', 'SOLIDIFY'); md.thickness = 0.04
    for v in bell.data.vertices:
        a = math.atan2(v.co.y, v.co.x); k = 0.03 * max(0.0, math.cos(a * 45)) ** 0.5; rr = math.hypot(v.co.x, v.co.y)
        if rr > 1e-3: v.co.x *= 1 + k / rr; v.co.y *= 1 + k / rr   # longitudinal cooling tubes
    dent(bell, 0.12, 0.9)
    eroot = bpy.data.objects.new('eroot', None); S.collection.objects.link(eroot); bell.parent = eroot
    ch = lathe('chamber', [(0.001, -1.4), (0.5, -1.3), (0.55, -0.6), (0.45, 0.0)], M, 32); ch.parent = eroot
    eroot.rotation_euler = (math.radians(78), math.radians(-6), math.radians(-25)); eroot.location = (0, 0, h(0, 0) + 1.25)
    for k in range(14):
        rng = np.random.default_rng(50 + k); x, y = rng.uniform(-6, 6), rng.uniform(-2, 8)
        cyl(f'tb{k}', 0.03, rng.uniform(0.5, 2.0), (x, y, h(x, y) + 0.04), (math.pi / 2, 0, rng.uniform(0, 3)), M, 8)
    area((0, -2, 10), (0, 0, 0), 15, 8, (0.35, 0.5, 0.7)); cam_lamps(cam, 1500, 0.75)
    snow(700, ((-8, 8), (-8, 10), (-0.5, 7)))
    def frame(f):
        u = ss(f / NF); look(cam, lerp((-11.0, -7.0, 3.6), (-8.6, -4.0, 2.6), u), lerp((0.4, -0.5, 1.0), (0.6, 0.2, 1.1), u)); cam.data.lens = 28
    finish(frame, NF, cam)

elif SHOT == 'nereus':
    # yellow float blocks and frame pieces of a lost robot on a trench floor, ~9,990 m (SIMPLIFIED)
    NF = 48; g, h = seafloor(40, 150, 0.35, seed=31, bumps=0.3, ridge=0.25, cols=((0.08, 0.075, 0.065), (0.2, 0.18, 0.15)))
    Y = mat('yel', (0.85, 0.6, 0.05), 0.55); Wt = mat('wht', (0.8, 0.8, 0.78), 0.5); Mt = rust('frame', (0.2, 0.2, 0.2), (0.3, 0.2, 0.1), (0.4, 0.4, 0.4), 10)
    for k in range(16):
        rng = np.random.default_rng(700 + k); x, y = rng.uniform(-5, 5), rng.uniform(-3, 6)
        s = rng.uniform(0.15, 0.7); d = box(f'y{k}', (s * rng.uniform(1, 2.2), s, s * 0.6), (x, y, h(x, y) + 0.05), Y if k % 4 else Wt, rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 3)))
        dent(d, 0.05, 0.2)
    for k in range(7):
        rng = np.random.default_rng(800 + k); x, y = rng.uniform(-5, 5), rng.uniform(-2, 6)
        cyl(f'rod{k}', 0.04, rng.uniform(0.8, 2.5), (x, y, h(x, y) + 0.06), (math.pi / 2, 0, rng.uniform(0, 3)), Mt, 8)
    cyl('sphere_half', 0.3, 0.2, (1.2, 1.5, h(1.2, 1.5) + 0.1), (0.3, 0.2, 0), Wt)
    area((0, -2, 10), (0, 1, 0), 12, 8, (0.35, 0.5, 0.7)); cam_lamps(cam, 1200, 0.75)
    snow(700, ((-8, 8), (-8, 10), (-0.5, 7)))
    def frame(f):
        u = ss(f / NF); look(cam, lerp((-3.5, -7.0, 3.4), (1.0, -6.0, 2.4), u), lerp((-0.6, 1.4, 0.0), (0.6, 1.6, 0.0), u)); cam.data.lens = 28
    finish(frame, NF, cam)

elif SHOT == 'bag':
    # a plastic bag lying on trench sediment, ~10,898 m (SIMPLIFIED)
    NF = 48; g, h = seafloor(30, 150, 0.3, seed=41, bumps=0.2, ridge=0.3, cols=((0.09, 0.085, 0.075), (0.21, 0.19, 0.16)))
    PM = mat('plastic', (0.7, 0.72, 0.7), 0.3, trans=0.45)
    n = 40; V = []; Fc = []
    for i in range(n):
        for j in range(n):
            x = (i / (n - 1) - 0.5) * 0.7; y = (j / (n - 1) - 0.5) * 1.0
            V.append([x, y, 0])
    for i in range(n - 1):
        for j in range(n - 1): Fc.append((i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1))
    V = np.array(V); V0 = V.copy()
    me = bpy.data.meshes.new('bag'); me.from_pydata(V.tolist(), [], Fc); me.update(); bag = bpy.data.objects.new('bag', me); S.collection.objects.link(bag)
    for p in me.polygons: p.use_smooth = True
    bag.data.materials.append(PM); sol = bag.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.004
    z0 = h(0, 0); bag.location = (0, 0, z0 + 0.02); bag.rotation_euler = (0, 0, 0.5)
    rng = np.random.default_rng(3); ph = rng.uniform(0, 6, 6)
    def shape(t):
        P = V0.copy(); x, y = P[:, 0], P[:, 1]
        z = 0.012 + 0.014 * np.sin(x * 14 + ph[0]) * np.cos(y * 10 + ph[1]) + 0.006 * np.sin(x * 31 + y * 23 + ph[2])
        z += 0.06 * np.exp(-((x + 0.1) ** 2 + (y - 0.32) ** 2) / 0.01)    # a puffed fold near the handles
        z += (0.05 * np.clip(y - 0.28, 0, None) / 0.22) * (0.5 + 0.5 * np.sin(t * 0.9 + x * 6))   # handles lift in the current
        lift = np.exp(-((y - 0.5) ** 2) / 0.004) * (np.abs(x) > 0.12) * 0.08
        P[:, 2] = z + lift; P[:, 0] *= 1 - 0.25 * np.clip(y - 0.3, 0, None) / 0.2
        bag.data.vertices.foreach_set('co', P.ravel()); bag.data.update()
    area((0, -2, 8), (0, 0, 0), 8, 6, (0.35, 0.5, 0.7)); cam_lamps(cam, 220, 0.7)
    snow(600, ((-5, 5), (-5, 7), (-0.3, 5)))
    def frame(f):
        t = f / FPS; u = ss(f / NF); shape(t)
        look(cam, lerp((-0.6, -2.6, 1.5), (-0.3, -1.5, 0.75), u), lerp((0.0, 0.1, z0), (0.0, 0.05, z0 + 0.02), u)); cam.data.lens = 32
    finish(frame, NF, cam)

elif SHOT == 'amph':
    # amphipods swimming in lamp light over a trench floor
    NF = 48; g, h = seafloor(24, 130, 0.3, seed=51, bumps=0.2, cols=((0.09, 0.085, 0.075), (0.21, 0.19, 0.16)))
    AM = mat('amph', (0.85, 0.62, 0.5), 0.35, sss=0.5)
    def amphipod(name):
        root = bpy.data.objects.new(name, None); S.collection.objects.link(root); segs = []
        for k in range(9):   # curved segmented body
            a = -0.6 + k * 0.15; r = 0.06 * (1 - abs(k - 3.5) / 7)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1); s = bpy.context.object; s.data.materials.append(AM); bpy.ops.object.shade_smooth()
            s.scale = (0.05, r * 0.7, r); s.location = (0.33 * math.sin(a), 0, 0.33 * math.cos(a) - 0.33); s.parent = root; segs.append(s)
        for k in range(7):
            l = cyl(f'{name}l{k}', 0.006, 0.12, (-0.12 + k * 0.035, 0, -0.07), (0, 0.3, 0), AM, 6); l.parent = root
        for k in (-1, 1):
            an = cyl(f'{name}a{k}', 0.004, 0.22, (-0.3, 0.02 * k, 0.04), (0, -1.1, 0.2 * k), AM, 6); an.parent = root
        return root
    rng = np.random.default_rng(9); A = []
    for k in range(22):
        r = amphipod(f'am{k}'); p = np.array([rng.uniform(-1.8, 1.8), rng.uniform(-1.0, 2.5), rng.uniform(0.1, 1.4)]); s = rng.uniform(0.6, 1.1)
        r.scale = (s, s, s); A.append((r, p, rng.uniform(0, 6), rng.normal(size=3) * 0.15))
    z0 = h(0, 0)
    area((0, -2, 6), (0, 0, 0), 6, 5, (0.35, 0.5, 0.7)); cam_lamps(cam, 300, 0.75)
    snow(500, ((-4, 4), (-3, 5), (-0.2, 3)))
    def frame(f):
        t = f / FPS
        for r, p, ph, v in A:
            q = p + v * t + 0.08 * np.array([math.sin(t * 2 + ph), math.cos(t * 1.7 + ph), math.sin(t * 2.3 + ph)])
            r.location = (q[0], q[1], z0 + q[2]); r.rotation_euler = (0.3 * math.sin(t * 3 + ph), 0, math.atan2(v[1], v[0]) + math.pi)
        u = ss(f / NF); look(cam, lerp((-0.6, -3.4, 1.4), (0.2, -2.6, 1.0), u), (0.0, 0.6, z0 + 0.5)); cam.data.lens = 30
    finish(frame, NF, cam)

elif SHOT == 'descent':
    # camera sinking through marine snow, faint seafloor appearing far below (title / ending)
    NF = 48; g, h = seafloor(60, 120, 0.3, seed=61, bumps=0.5)
    area((0, 0, 30), (0, 0, 0), 300, 30, (0.35, 0.5, 0.7)); cam_lamps(cam, 2500, 1.0)
    snow(1800, ((-10, 10), (-10, 10), (0, 40)), glow=0.05, rad=0.02)
    def frame(f):
        u = f / NF; z = 34 - 28 * ss(u); look(cam, (0, -2, z), (0, 1.5, z - 6)); cam.data.lens = 24
    finish(frame, NF, cam)
