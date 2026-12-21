# Hadal Stories Ep7 - sperm whale 3D reconstructions (Cycles CPU). Usage: python3 whale.py <shot>
# Shots: hook, descend, dark, hunt, pod, away, thumb. Frames -> /home/claude/sw/anim/<shot>/####.jpg (8 fps)
import bpy, math, sys, os, numpy as np
from mathutils import Vector
SHOT = sys.argv[-1]
SPP = int(os.environ.get('SPP', '20')); RW, RH = int(os.environ.get('RW', '768')), int(os.environ.get('RH', '432'))
VERT = os.environ.get('VERT') == '1'
if VERT: RW, RH = RH, RW
NFR = int(os.environ.get('NF', '0'))
OUT = f'/home/claude/sw/anim/{SHOT}{"_v" if VERT else ""}'; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.samples = SPP; S.cycles.use_denoising = True
S.cycles.max_bounces = 4; S.cycles.diffuse_bounces = 2; S.cycles.glossy_bounces = 2; S.cycles.transparent_max_bounces = 12
S.render.resolution_x, S.render.resolution_y = RW, RH; S.render.use_persistent_data = True
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Base Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 93
DEEP = SHOT in ('hook', 'dark', 'hunt', 'away', 'thumb')
FOG = (0.0015, 0.006, 0.012) if DEEP else (0.012, 0.075, 0.12)
FOGD = 0.03 if DEEP else 0.022

# ---------------- world ----------------
w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; nt = w.node_tree
bg = nt.nodes['Background']
if DEEP:
    bg.inputs['Color'].default_value = (*FOG, 1)
else:   # vertical gradient: bright cyan up, dark blue down
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(sep.outputs['Z'], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[0].color = (0.004, 0.02, 0.04, 1)
    ramp.color_ramp.elements[1].position = 0.85; ramp.color_ramp.elements[1].color = (0.10, 0.42, 0.55, 1)
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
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

def skin_mat(name, col, rough=0.55, wr=0.25):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough
    tc = nt.nodes.new('ShaderNodeTexCoord')
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.inputs['Scale'].default_value = 9.0; wv.inputs['Distortion'].default_value = 6.0; wv.inputs['Detail'].default_value = 6
    nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
    ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 3.0; ns.inputs['Detail'].default_value = 8
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = wr * 2.4; nt.links.new(wv.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    # belly lighter: z of object coords
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -1.4; mr.inputs['From Max'].default_value = -0.4; nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; nt.links.new(mr.outputs[0], mix.inputs['Factor'])
    mix.inputs[6].default_value = tuple(min(1, c * 1.9) for c in col) + (1,); mix.inputs[7].default_value = col + (1,)
    mix2 = nt.nodes.new('ShaderNodeMix'); mix2.data_type = 'RGBA'; mix2.blend_type = 'MULTIPLY'; mix2.inputs['Factor'].default_value = 0.35
    nt.links.new(mix.outputs[2], mix2.inputs[6]); nt.links.new(ns.outputs['Fac'], mix2.inputs[7]); nt.links.new(mix2.outputs[2], b.inputs['Base Color'])
    return m

# ---------------- whale mesh ----------------
def prof(u):
    """u: 0 tail tip .. 1 snout. returns half-height, half-width, z-centre, superellipse n"""
    if u > 0.66:      # box head
        k = (u - 0.66) / 0.34
        hh = 1.55 + 0.1 * k; hw = 1.25 - 0.1 * k; n = 2.8
        if u > 0.955: f = (u - 0.955) / 0.045; s = math.sqrt(max(0.0, 1 - f ** 2)); hh *= 0.35 + 0.65 * s; hw *= 0.25 + 0.75 * s
        zc = 0.15 * k
    else:
        k = u / 0.66
        hh = 0.24 + 1.31 * k ** 0.8; hw = 0.10 + 1.15 * k ** 0.95; n = 2.0 + 0.8 * k ** 4; zc = 0.0
        for uc, amp, wd in ((0.36, 0.20, 0.035), (0.30, 0.06, 0.012), (0.27, 0.05, 0.012), (0.24, 0.04, 0.012)):
            bump = amp * math.exp(-((u - uc) / wd) ** 2); hh += bump; zc += bump * 0.5
        if u < 0.2: hh *= 1.0 + 0.5 * (1 - u / 0.2)      # laterally compressed, deep tail stock
    return hh, hw, zc, n

def whale(L=16.0, col=(0.16, 0.15, 0.15)):
    NX, NT = 90, 36; V = []; F = []; U = []
    for i in range(NX + 1):
        u = i / NX; x = (u - 0.62) * L
        hh, hw, zc, n = prof(u); hh *= L / 16; hw *= L / 16; zc *= L / 16
        for j in range(NT):
            a = 2 * math.pi * j / NT; ca, sa = math.cos(a), math.sin(a)
            y = hw * np.sign(ca) * abs(ca) ** (2 / n); z = hh * np.sign(sa) * abs(sa) ** (2 / n) + zc
            if u > 0.5:
                k = min(1, (u - 0.5) / 0.2); zn = (z - zc) / hh
                y *= 1 - k * 0.38 * (1 - (zn + 1) / 2) ** 1.5      # wedge-shaped head, narrower below
            V.append((x, y, z)); U.append(u)
    for i in range(NX):
        for j in range(NT):
            a = i * NT + j; b = i * NT + (j + 1) % NT; F.append((a, b, b + NT, a + NT))
    # caps
    t0 = len(V); V.append(((0 - 0.62) * L - 0.05, 0, 0)); U.append(0.0)
    for j in range(NT): F.append((t0, (j + 1) % NT, j))
    t1 = len(V); V.append(((1 - 0.62) * L + 0.02, 0, 0.15 * L / 16)); U.append(1.0)
    base = NX * NT
    for j in range(NT): F.append((t1, base + j, base + (j + 1) % NT))
    # flukes: flat swept triangle wings at tail
    fx = (0.0 - 0.62) * L; span = L * 0.135
    for sgn in (1, -1):
        pts = [(fx + 0.5, 0, 0), (fx + 0.05, sgn * span * 0.55, 0), (fx - 0.45, sgn * span, 0), (fx - 0.85, sgn * span * 0.92, 0), (fx - 0.45, sgn * span * 0.35, 0), (fx - 0.2, sgn * 0.04, 0)]
        k0 = len(V); th = 0.09
        for p in pts: V.append((p[0], p[1], th)); U.append(-0.02)
        for p in pts: V.append((p[0], p[1], -th)); U.append(-0.02)
        n_ = len(pts); top = list(range(k0, k0 + n_)); bot = list(range(k0 + n_, k0 + 2 * n_))
        F.append(tuple(top) if sgn > 0 else tuple(reversed(top))); F.append(tuple(reversed(bot)) if sgn > 0 else tuple(bot))
        for q in range(n_):
            a, b = q, (q + 1) % n_
            F.append((top[a], top[b], bot[b], bot[a]) if sgn > 0 else (top[b], top[a], bot[a], bot[b]))
    # pectoral fins (small paddles)
    for sgn in (1, -1):
        px = (0.6 - 0.62) * L; hh, hw, zc, n = prof(0.6)
        sc_ = L / 16; hwp = hw * sc_ * 0.8
        pts = [(px + 0.45 * sc_, sgn * hwp, -0.8 * sc_), (px - 0.3 * sc_, sgn * (hwp + 0.9 * sc_), -1.35 * sc_), (px - 0.75 * sc_, sgn * (hwp + 0.8 * sc_), -1.3 * sc_), (px - 0.4 * sc_, sgn * hwp, -0.85 * sc_)]
        k0 = len(V)
        for p in pts: V.append(p); U.append(0.6)
        for p in pts: V.append((p[0], p[1], p[2] + 0.08 * sc_)); U.append(0.6)
        F.append(tuple(range(k0, k0 + 4))); F.append(tuple(range(k0 + 7, k0 + 3, -1)))
        for q in range(4): a, b = q, (q + 1) % 4; F.append((k0 + a, k0 + 4 + a, k0 + 4 + b, k0 + b))
    # lower jaw: thin rod under the head
    NJ, NJT = 24, 12; j0 = len(V)
    for i in range(NJ + 1):
        u = 0.70 + 0.255 * i / NJ; x = (u - 0.62) * L; r = 0.28 * (1 - 0.6 * (i / NJ) ** 2) * L / 16
        for j in range(NJT):
            a = 2 * math.pi * j / NJT
            V.append((x, 0.9 * r * math.cos(a) , -1.42 * L / 16 + 0.6 * r * math.sin(a))); U.append(u)
    for i in range(NJ):
        for j in range(NJT):
            a = j0 + i * NJT + j; b = j0 + i * NJT + (j + 1) % NJT; F.append((a, b, b + NJT, a + NJT))
    me = bpy.data.meshes.new('whale'); me.from_pydata(V, [], F); me.update()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new('whale', me); S.collection.objects.link(o)
    o.data.materials.append(skin_mat('skin', col))
    sub = o.modifiers.new('sub', 'SUBSURF'); sub.levels = 1; sub.render_levels = 1
    o['U'] = 0
    REST[o.name] = (np.array(V, dtype=np.float32), np.array(U, dtype=np.float32), L)
    return o
REST = {}
def swim(o, t, amp=0.55, freq=0.32, phase=0.0):
    """vertical fluke-stroke undulation; t seconds"""
    V, U, L = REST[o.name]; P = V.copy()
    a = amp * L / 16 * np.clip(1 - U, 0, 1.05) ** 2.2
    P[:, 2] += a * np.sin(2 * math.pi * freq * t - 3.2 * (1 - U) + phase)
    # fluke pitch follows slope
    o.data.vertices.foreach_set('co', P.ravel()); o.data.update()

# ---------------- squid ----------------
def squid(loc, s=1.0):
    m = bpy.data.materials.new('squid'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.55, 0.14, 0.10, 1); b.inputs['Roughness'].default_value = 0.35
    b.inputs['Subsurface Weight'].default_value = 0.3; b.inputs['Subsurface Radius'].default_value = (0.3, 0.1, 0.08)
    root = bpy.data.objects.new('squid', None); S.collection.objects.link(root); root.location = loc; root.scale = (s, s, s)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1)
    man = bpy.context.object; man.scale = (0.32, 0.07, 0.07)
    for v in man.data.vertices:
        if v.co.x > 0: v.co.y *= 1 - 0.75 * v.co.x; v.co.z *= 1 - 0.75 * v.co.x
    man.location = (0.18, 0, 0); man.data.materials.append(m); man.parent = root
    for p in man.data.polygons: p.use_smooth = True
    arms = []
    for k in range(10):
        a = 2 * math.pi * k / 10; ln = 0.38 if k < 8 else 0.6
        crv = bpy.data.curves.new(f'arm{k}', 'CURVE'); crv.dimensions = '3D'; crv.bevel_depth = 0.012 if k < 8 else 0.007; crv.bevel_resolution = 2
        sp = crv.splines.new('POLY'); sp.points.add(7)
        ob = bpy.data.objects.new(f'arm{k}', crv); S.collection.objects.link(ob); ob.parent = root; ob.data.materials.append(m)
        arms.append((ob, a, ln))
    for sgn in (1, -1):   # fins
        bpy.ops.mesh.primitive_plane_add(size=1); fn = bpy.context.object; fn.scale = (0.12, 0.07, 1); fn.location = (0.44, sgn * 0.06, 0); fn.rotation_euler = (0, 0, sgn * 0.5)
        fn.data.materials.append(m); fn.parent = root
    return root, arms
def squid_pose(arms, t, flare=0.0):
    for ob, a, ln in arms:
        sp = ob.data.splines[0]
        for i, p in enumerate(sp.points):
            f = i / 7; r = 0.035 + flare * 0.12 * f
            x = -f * ln; w = 0.03 * math.sin(3 * t + a * 2 + f * 4) * f
            p.co = (x, r * math.cos(a) + w, r * math.sin(a) + w, 1)

# ---------------- sound pulses ----------------
def cap_mesh(half=26, NR=8, NT=40):
    V = []; F = []
    for i in range(NR + 1):
        th = math.radians(half) * i / NR
        for j in range(NT):
            ph = 2 * math.pi * j / NT; V.append((math.cos(th), math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph)))
    for i in range(NR):
        for j in range(NT):
            a = i * NT + j; b = i * NT + (j + 1) % NT; F.append((a, b, b + NT, a + NT))
    me = bpy.data.meshes.new('cap'); me.from_pydata(V, [], F); me.update()
    for p in me.polygons: p.use_smooth = True
    return me
CAP = None
PULSES = []
def pulse_obj(col=(0.35, 0.85, 1.0)):
    global CAP
    if CAP is None: CAP = cap_mesh()
    m = bpy.data.materials.new('pulse'); m.use_nodes = True; N = m.node_tree.nodes; Lk = m.node_tree.links; N.remove(N['Principled BSDF'])
    lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
    inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; Lk.new(lw.outputs['Facing'], inv.inputs[1])
    pw = N.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.5; Lk.new(inv.outputs[0], pw.inputs[0])
    sv = N.new('ShaderNodeValue'); sv.name = 'STR'; sv.outputs[0].default_value = 0.0
    mm = N.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; Lk.new(pw.outputs[0], mm.inputs[0]); Lk.new(sv.outputs[0], mm.inputs[1])
    # radial fade toward cap rim (object coord x near cos(half))
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); Lk.new(tc.outputs['Object'], sep.inputs[0])
    mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = math.cos(math.radians(26)); mr.inputs['From Max'].default_value = 0.985; Lk.new(sep.outputs['X'], mr.inputs['Value'])
    m2 = N.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; Lk.new(mm.outputs[0], m2.inputs[0]); Lk.new(mr.outputs[0], m2.inputs[1])
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*col, 1); Lk.new(m2.outputs[0], em.inputs['Strength'])
    tr = N.new('ShaderNodeBsdfTransparent'); add = N.new('ShaderNodeAddShader'); Lk.new(tr.outputs[0], add.inputs[0]); Lk.new(em.outputs[0], add.inputs[1])
    Lk.new(add.outputs[0], N['Material Output'].inputs['Surface'])
    o = bpy.data.objects.new('pulse', CAP); o.data = CAP.copy(); o.data.materials.append(m); S.collection.objects.link(o)
    o.visible_shadow = False; o.hide_render = True
    PULSES.append(o); return o
import json
from bpy_extras.object_utils import world_to_camera_view
META = {}
def fire_pulses(emitters, t, speed=9.0, life=1.6, peak=6.0):
    META.setdefault('p', []).append([(te, tuple(org), tuple(d)) for te, org, d in emitters if 0 <= t - te < life])
    META['speed'] = speed; META['life'] = life; META['peak'] = peak
    if os.environ.get('P3D') != '1': return
    """emitters: list of (t_emit, origin Vector, direction Vector). Pool of pulse objects reused."""
    act = [(t - te, org, d) for te, org, d in emitters if 0 <= t - te < life]
    while len(PULSES) < len(act): pulse_obj()
    for k, o in enumerate(PULSES):
        if k >= len(act): o.hide_render = True; continue
        age, org, d = act[k]; r = 0.3 + speed * age
        if (org - S.camera.location).length - r < 1.5: o.hide_render = True; continue
        o.hide_render = False; o.location = org; o.scale = (r, r, r)
        o.rotation_euler = d.to_track_quat('X', 'Z').to_euler()
        st = 0.35 * peak * (1 - age / life) ** 1.6 / (1 + 0.1 * r)
        o.active_material.node_tree.nodes['STR'].outputs[0].default_value = st

# ---------------- particles (marine snow) ----------------
def snow(n=500, box=((-30, 30), (-30, 30), (-15, 15)), seed=1):
    rng = np.random.default_rng(seed)
    m = bpy.data.materials.new('snow'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.7, 0.72, 0.7, 1); b.inputs['Emission Color'].default_value = (0.5, 0.6, 0.65, 1); b.inputs['Emission Strength'].default_value = 0.04 if DEEP else 0.15
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.04); src = bpy.context.object; src.data.materials.append(m); src.hide_render = True
    root = bpy.data.objects.new('snowroot', None); S.collection.objects.link(root)
    for k in range(n):
        o = bpy.data.objects.new('s', src.data); S.collection.objects.link(o); o.parent = root
        o.location = tuple(rng.uniform(*box[i]) for i in range(3)); s_ = rng.uniform(0.5, 1.6); o.scale = (s_, s_, s_); o.visible_shadow = False
        SNOW.append(o)
    return root
SNOW = []
def clear_snow(cam, rmin=3.0):
    for o in SNOW: o.hide_render = (o.matrix_world.translation - cam.location).length < rmin

def area(loc, tgt, energy, size=8, col=(0.75, 0.88, 1.0)):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = energy * (6.5 if DEEP else 2.5); l.size = size; l.color = col
    o = bpy.data.objects.new('a', l); S.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def camera(lens=30):
    c = bpy.data.cameras.new('cam'); c.lens = lens; c.clip_end = 400; o = bpy.data.objects.new('cam', c); S.collection.objects.link(o); S.camera = o; return o
def look(cam, p, t):
    cam.location = p; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
def lerp(a, b, f): return tuple(a[i] + (b[i] - a[i]) * f for i in range(len(a)))
def ss(f): f = min(max(f, 0), 1); return f * f * (3 - 2 * f)
def head_tip(o):
    return o.matrix_world @ Vector(((1 - 0.62) * REST[o.name][2] + 0.1, 0, 0.12 * REST[o.name][2] / 16))
def fwd(o): return (o.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()

# ---------------- shots ----------------
FPS = 8
cam = camera()
if SHOT in ('hook', 'thumb'):
    W1 = whale(); NF = 48
    area((-6, -10, 14), (0, 0, 0), 900, 10, (0.45, 0.65, 1.0)); area((14, 8, 3), (0, 0, 0), 500, 6, (0.4, 0.8, 1.0))
    snow(400, ((-25, 25), (-25, 25), (-10, 10)))
    W1.rotation_euler = (0, math.radians(-4), math.radians(205)); W1.location = (0, 0, 0)
    em = [(0.4 + 0.55 * k, None, None) for k in range(12)]
    def frame(f):
        t = f / FPS; swim(W1, t, 0.45, 0.3)
        W1.location = (-0.35 * t * math.cos(math.radians(25)), -0.35 * t * math.sin(math.radians(25)), 0); bpy.context.view_layer.update()
        fire_pulses([(te, head_tip(W1), fwd(W1)) for te, _, _ in em], t, speed=8.0, life=2.2, peak=9.0)
        if SHOT == 'thumb': look(cam, (3.0, -30.0, -1.5), (-10.0, -2.6, 2.8)); cam.data.lens = 30
        else: look(cam, lerp((-5.0, -17.5, 2.0), (-6.5, -15.5, 1.0), ss(f / NF)), lerp((-4.0, -1.8, 0.4), (-6.0, -2.6, 0.3), f / NF)); cam.data.lens = 30
elif SHOT == 'descend':
    W1 = whale(); NF = 56
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 2.2; sun.angle = 0.25; sun.color = (0.7, 0.9, 1.0)
    so = bpy.data.objects.new('sun', sun); S.collection.objects.link(so); so.rotation_euler = (math.radians(15), math.radians(10), 0)
    area((0, -12, -12), (0, 0, 0), 400, 12, (0.2, 0.5, 0.7))
    snow(500, ((-35, 35), (-35, 35), (-25, 15)))
    def frame(f):
        t = f / FPS; swim(W1, t, 0.6, 0.35)
        p = lerp((-6, 0, 6), (4, 0, -4.5), f / NF); W1.location = p; W1.rotation_euler = (0, math.radians(38), 0)
        bpy.context.view_layer.update()
        look(cam, lerp((2, -24, -3), (3.5, -21, -5), ss(f / NF)), lerp((-3, 0, 2.5), (3, 0, -3), f / NF)); cam.data.lens = 32
elif SHOT == 'dark':
    W1 = whale(); NF = 64
    area((0, -8, 16), (0, 0, 0), 700, 14, (0.4, 0.6, 1.0)); area((-10, 10, 2), (0, 0, 0), 300, 8, (0.3, 0.7, 1.0))
    snow(450, ((-35, 35), (-25, 25), (-12, 12)))
    em = [0.3 + 0.5 * k for k in range(20)]
    def frame(f):
        t = f / FPS; swim(W1, t, 0.5, 0.3)
        W1.location = (-8 + 1.9 * t, 0, 0); W1.rotation_euler = (0, math.radians(3), 0); bpy.context.view_layer.update()
        fire_pulses([(te, head_tip(W1), fwd(W1)) for te in em], t, speed=10.0, life=1.8, peak=7.0)
        cx = W1.location.x + 1.0; look(cam, (cx - 3 + 1.5 * f / NF, -21, 1.5), (cx, 0, 0)); cam.data.lens = 28
elif SHOT == 'hunt':
    W1 = whale(); NF = 64
    sq, arms = squid((0, 0, 0), 1.0)
    area((2, -3, 6), (0, 0, 0), 40, 3, (0.5, 0.7, 1.0)); area((-18, -8, 8), (-15, 0, 0), 500, 12, (0.3, 0.6, 1.0))
    snow(400, ((-30, 8), (-12, 12), (-8, 8)))
    def frame(f):
        t = f / FPS; u = f / NF
        swim(W1, t, 0.55, 0.4)
        hx = -34 + 31 * ss(u * 1.05)          # head x
        W1.location = (hx - (1 - 0.62) * 16, 0.3, -0.3); W1.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
        dist = -sq.location.x + hx
        # regular clicks first, buzz when within ~9 m
        ems = []; te = 0.2
        while te < t:
            hx_te = -34 + 31 * ss(te / (NF / FPS) * 1.05); d_te = abs(hx_te - sq.location.x)
            ems.append(te); te += 0.5 if d_te > 14 else 0.125
        fire_pulses([(e, head_tip(W1), fwd(W1)) for e in ems], t, speed=9.0, life=1.2, peak=5.0)
        sq.location = (0.05 * t + 0.5 * ss(u * 1.6 - 0.6), 0, 0.1 * math.sin(t)); sq.rotation_euler = (0, 0.1, math.radians(180) + 0.1 * math.sin(t * 0.7))
        squid_pose(arms, t, flare=ss(u * 2 - 1.0))
        look(cam, lerp((3.2, -3.4, 0.7), (2.8, -4.4, 0.8), u), lerp((-3.0, 0, 0), (-4.0, 0, 0), u)); cam.data.lens = 26
        cam.data.dof.use_dof = True; cam.data.dof.focus_distance = 4.0; cam.data.dof.aperture_fstop = 5.6
elif SHOT == 'pod':
    NF = 56
    Ws = [whale(16.0), whale(11.0, (0.12, 0.11, 0.115)), whale(5.0, (0.13, 0.12, 0.125))]
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 2.5; sun.angle = 0.25; sun.color = (0.7, 0.9, 1.0)
    so = bpy.data.objects.new('sun', sun); S.collection.objects.link(so); so.rotation_euler = (math.radians(10), 0, 0)
    area((0, -10, -12), (0, 0, 0), 300, 12, (0.2, 0.5, 0.7))
    snow(400, ((-35, 35), (-35, 35), (-20, 15)))
    base = [(-4, 3, 1.0), (-1, -3.5, -1.5), (4.5, -1.2, -3.2)]
    coda = [(0.5, 0), (0.75, 0), (1.0, 0), (1.12, 0), (1.24, 0), (2.4, 1), (2.6, 1), (2.8, 1), (2.92, 1), (3.04, 1), (4.3, 2), (4.45, 2), (4.6, 2), (5.2, 0), (5.45, 0), (5.7, 0), (5.82, 0), (5.94, 0)]
    def frame(f):
        t = f / FPS
        for k, o in enumerate(Ws):
            swim(o, t, 0.5, 0.3 + 0.08 * k, phase=k)
            o.location = (base[k][0] + 1.2 * t, base[k][1], base[k][2] + 0.2 * math.sin(t * 0.5 + k)); o.rotation_euler = (0, math.radians(-4), math.radians(-6 + 5 * k))
        bpy.context.view_layer.update()
        fire_pulses([(te, head_tip(Ws[k]), fwd(Ws[k])) for te, k in coda], t, speed=7.0, life=1.0, peak=5.0)
        look(cam, lerp((-6, -27, -3), (2, -25, -4), f / NF), lerp((0, 0, -0.5), (6, 0, -1.2), f / NF)); cam.data.lens = 30
elif SHOT == 'away':
    W1 = whale(); NF = 56
    area((0, -8, 16), (0, 0, 0), 900, 14, (0.4, 0.6, 1.0)); area((-12, -6, 2), (4, 4, -2), 400, 8, (0.3, 0.7, 1.0))
    snow(450, ((-35, 45), (-30, 30), (-15, 15)))
    em = [0.4 + 0.5 * k for k in range(16)]
    def frame(f):
        t = f / FPS; swim(W1, t, 0.5, 0.3)
        W1.location = (2 + 1.5 * t, 3 + 1.1 * t, -0.6 * t); W1.rotation_euler = (0, math.radians(14), math.radians(36)); bpy.context.view_layer.update()
        fire_pulses([(te, head_tip(W1), fwd(W1)) for te in em], t, speed=10.0, life=1.8, peak=6.0)
        look(cam, (-9, -12, 2.5), lerp((1, 1, -0.5), (4, 5, -2.5), f / NF)); cam.data.lens = 30

for m in list(bpy.data.materials):
    if m.name.startswith(('skin', 'squid', 'snow')): fogify(m)
if NFR: NF = NFR
frames = [int(os.environ.get('F', '30'))] if (SHOT == 'thumb' or os.environ.get('F')) else range(NF)
for f in frames:
    frame(f); bpy.context.view_layer.update(); clear_snow(cam)
    rec = []
    for te, org, d in (META.get('p') or [[]])[-1]:
        o_ = Vector(org); a = world_to_camera_view(S, cam, o_); b = world_to_camera_view(S, cam, o_ + Vector(d) * 3.0)
        rec.append([round(f / FPS - te, 4), round(a.x, 4), round(1 - a.y, 4), round(a.z, 3), round(b.x - a.x, 4), round(a.y - b.y, 4)])
    open(f'{OUT}/{f:04d}.json', 'w').write(json.dumps({'pulses': rec, 'lens': cam.data.lens, 'speed': META.get('speed', 0), 'life': META.get('life', 1), 'peak': META.get('peak', 1)}))
    S.render.filepath = f'{OUT}/{f:04d}.jpg'; bpy.ops.render.render(write_still=True)
    print('F', SHOT, f, flush=True)
print('DONE', SHOT)
