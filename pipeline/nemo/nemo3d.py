# Hadal Stories S27 (Point Nemo Short) - vertical 3D reconstructions (Cycles CPU). Usage: python3 nemo3d.py <shot>
# Shots: reentry  - night over the empty South Pacific; a spacecraft breaks up and its glowing fragments streak towards the horizon
#        descent  - the camera sinks through dark water to a bare, unvisited abyssal plain (depth is an estimate: ~3,651 m, Wessel 2010)
# Frames -> /home/claude/pn/anim/<shot>/####.jpg (8 fps). Generic reconstructions: no real vehicle, no real footage.
import bpy, math, sys, os, numpy as np
from mathutils import Vector
SHOT = sys.argv[-1]
SPP = int(os.environ.get('SPP', '10')); RW, RH = int(os.environ.get('RW', '432')), int(os.environ.get('RH', '768'))
NF = int(os.environ.get('NF', '40')); FPS = 8
OUT = f'/home/claude/pn/anim/{SHOT}'; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.samples = SPP; S.cycles.use_denoising = True
S.cycles.max_bounces = 3; S.cycles.diffuse_bounces = 1; S.cycles.glossy_bounces = 2; S.cycles.transmission_bounces = 1
S.render.resolution_x, S.render.resolution_y = RW, RH; S.render.use_persistent_data = True
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Base Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 93
rng = np.random.default_rng(7)

def camera(lens=24):
    c = bpy.data.cameras.new('cam'); c.lens = lens; c.clip_end = 5000; o = bpy.data.objects.new('cam', c); S.collection.objects.link(o); S.camera = o; return o
def look(cam, p, t):
    cam.location = p; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
def lerp(a, b, f): return tuple(a[i] + (b[i] - a[i]) * f for i in range(len(a)))
def ss(f): f = min(max(f, 0), 1); return f * f * (3 - 2 * f)
def emis(name, col, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    for n in list(N): N.remove(n)
    e = N.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*col, 1); e.inputs['Strength'].default_value = strength
    o = N.new('ShaderNodeOutputMaterial'); L.new(e.outputs[0], o.inputs['Surface']); return m, e
def world_grad(top, bottom, strength=1.0, stars=False):
    w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(sep.outputs['Z'], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.5; ramp.color_ramp.elements[0].color = (*bottom, 1)
    ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = (*top, 1)
    col = ramp.outputs['Color']
    if stars:
        vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 380
        nt.links.new(tc.outputs['Generated'], vor.inputs['Vector'])
        thr = nt.nodes.new('ShaderNodeMath'); thr.operation = 'LESS_THAN'; thr.inputs[1].default_value = 0.05; nt.links.new(vor.outputs['Distance'], thr.inputs[0])
        msk = nt.nodes.new('ShaderNodeMath'); msk.operation = 'MULTIPLY'; nt.links.new(thr.outputs[0], msk.inputs[0]); nt.links.new(sep.outputs['Z'], msk.inputs[1])
        gt = nt.nodes.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.53; nt.links.new(sep.outputs['Z'], gt.inputs[0])
        m2 = nt.nodes.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; nt.links.new(thr.outputs[0], m2.inputs[0]); nt.links.new(gt.outputs[0], m2.inputs[1])
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; nt.links.new(m2.outputs[0], mix.inputs['Factor'])
        nt.links.new(col, mix.inputs['A']); mix.inputs['B'].default_value = (0.9, 0.92, 1.0, 1); col = mix.outputs['Result']
    nt.links.new(col, bg.inputs['Color']); bg.inputs['Strength'].default_value = strength

def finish(frame_fn, cam):
    frames = [int(os.environ['F'])] if os.environ.get('F') else range(NF)
    for f in frames:
        S.frame_set(f); frame_fn(f)
        S.render.filepath = f'{OUT}/{f:04d}.jpg'; bpy.ops.render.render(write_still=True); print('F', SHOT, f, flush=True)
    print('DONE', SHOT)

if SHOT == 'reentry':
    # dark sea + night sky; a breaking-up spacecraft: a bright head with a train of fragments, each with a short glowing streak
    world_grad((0.0015, 0.002, 0.006), (0.012, 0.016, 0.03), 1.0, stars=True)
    bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 0, 0)); sea = bpy.context.object
    m = bpy.data.materials.new('sea'); m.use_nodes = True; N = m.node_tree.nodes; b = N['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.002, 0.006, 0.01, 1); b.inputs['Roughness'].default_value = 0.12
    tex = N.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = 60; tex.inputs['Detail'].default_value = 8
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.35
    m.node_tree.links.new(tex.outputs['Fac'], bump.inputs['Height']); m.node_tree.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    sea.data.materials.append(m)
    cam = camera(20)
    # fragments travel along a shallow descending line from upper-left to the horizon on the right
    P0 = Vector((-300, 520, 210)); P1 = Vector((260, 820, 14))
    head_m, head_e = emis('head', (1.0, 0.62, 0.3), 45)
    frag = []
    for k in range(26):
        mm, ee = emis(f'fr{k}', (1.0, 0.35 + 0.25 * rng.random(), 0.1), 12 + 18 * rng.random())
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.2 + 1.8 * rng.random(), segments=10, ring_count=6); o = bpy.context.object; o.data.materials.append(mm)
        # streak: thin stretched cylinder trailing behind
        bpy.ops.mesh.primitive_cylinder_add(radius=0.6, depth=1, vertices=8); tr = bpy.context.object
        tm, te = emis(f'tr{k}', (1.0, 0.3, 0.08), 5); tr.data.materials.append(tm)
        frag.append((o, tr, rng.uniform(-0.06, 0.0), rng.normal(0, 9, 3), ee, te))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=4.5, segments=16, ring_count=8); head = bpy.context.object; head.data.materials.append(head_m)
    bpy.ops.mesh.primitive_cylinder_add(radius=2.2, depth=1, vertices=12); htr = bpy.context.object; htr.data.materials.append(emis('htr', (1.0, 0.45, 0.15), 9)[0])
    glow = bpy.data.lights.new('g', 'POINT'); glow.energy = 9e6; glow.color = (1.0, 0.6, 0.35); gl = bpy.data.objects.new('g', glow); S.collection.objects.link(gl)
    dirv = (P1 - P0).normalized()
    def place_streak(tr, pos, length, back):
        tr.scale = (1, 1, length); tr.location = pos - back * (length / 2)
        tr.rotation_euler = back.to_track_quat('Z', 'Y').to_euler()
    def frame(f):
        u = f / max(1, NF - 1)
        hp = P0.lerp(P1, 0.15 + 0.8 * u)
        head.location = hp; gl.location = hp + Vector((0, -30, 10)); glow.energy = 9e6 * (1.0 - 0.6 * u)
        place_streak(htr, hp, 160 + 80 * u, dirv)
        head.scale = [1.0 - 0.5 * u] * 3
        for k, (o, tr, lag, jit, ee, te) in enumerate(frag):
            split = 0.05 + k * 0.025                 # fragments peel off one after another
            if u < split:
                o.hide_render = tr.hide_render = True; continue
            o.hide_render = tr.hide_render = False
            age = u - split
            pos = P0.lerp(P1, 0.15 + 0.8 * u - 0.04 - lag * 2 - 0.12 * age) + Vector(jit) * (1.5 + 9 * age) + Vector((0, 0, -60 * age * age))
            o.location = pos; place_streak(tr, pos, 45 + 140 * age, dirv)
            ee.inputs['Strength'].default_value = max(2.0, 28 * (1 - age * 1.3)); te.inputs['Strength'].default_value = max(0.6, 5 * (1 - age * 1.4))
        look(cam, lerp((0, -40, 9), (14, -30, 8), ss(u)), lerp((-40, 900, 150), (60, 1000, 110), ss(u)))
    finish(frame, cam)

elif SHOT == 'descent':
    # fog-coloured water that darkens with depth; marine snow; ends on a flat, featureless clay plain under a faint light
    FOG = (0.0015, 0.006, 0.012)
    w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; bgn = w.node_tree.nodes['Background']; bgn.inputs['Color'].default_value = (*FOG, 1)
    xs = np.linspace(-40, 40, 120); X, Y = np.meshgrid(xs, xs); Z = np.zeros_like(X)
    for k in range(10):
        f_ = 0.08 * 1.8 ** k; ph = rng.uniform(0, 6.3, 2); Z += 0.35 / (1.7 ** k) * np.sin(f_ * X + ph[0]) * np.cos(f_ * 0.8 * Y + ph[1])
    me = bpy.data.meshes.new('floor'); verts = [(X[i, j], Y[i, j], Z[i, j]) for i in range(120) for j in range(120)]
    faces = [(i * 120 + j, i * 120 + j + 1, (i + 1) * 120 + j + 1, (i + 1) * 120 + j) for i in range(119) for j in range(119)]
    me.from_pydata(verts, [], faces); me.update(); fl = bpy.data.objects.new('floor', me); S.collection.objects.link(fl)
    for p in me.polygons: p.use_smooth = True
    m = bpy.data.materials.new('clay'); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; b = N['Principled BSDF']
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0; nz.inputs['Detail'].default_value = 10
    rp = N.new('ShaderNodeValToRGB'); rp.color_ramp.elements[0].color = (0.11, 0.06, 0.04, 1); rp.color_ramp.elements[1].color = (0.24, 0.14, 0.09, 1)   # reddish-brown pelagic clay
    L.new(nz.outputs['Fac'], rp.inputs[0]); L.new(rp.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.95
    bm = N.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = 0.25; nz2 = N.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 40
    L.new(nz2.outputs['Fac'], bm.inputs['Height']); L.new(bm.outputs['Normal'], b.inputs['Normal'])
    # distance fog
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL'); src = out.inputs['Surface'].links[0].from_socket
    cd = N.new('ShaderNodeCameraData'); mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = -0.11
    ex = N.new('ShaderNodeMath'); ex.operation = 'EXPONENT'; inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    L.new(cd.outputs['View Distance'], mul.inputs[0]); L.new(mul.outputs[0], ex.inputs[0]); L.new(ex.outputs[0], inv.inputs[1])
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*FOG, 1); mx = N.new('ShaderNodeMixShader')
    L.new(inv.outputs[0], mx.inputs['Fac']); L.new(src, mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs['Surface'])
    fl.data.materials.append(m)
    # a few manganese-nodule-like dark lumps (typical of red-clay plains)
    nm = bpy.data.materials.new('nod'); nm.use_nodes = True; nb = nm.node_tree.nodes['Principled BSDF']; nb.inputs['Base Color'].default_value = (0.03, 0.025, 0.022, 1); nb.inputs['Roughness'].default_value = 0.6
    for k in range(70):
        x, y = rng.uniform(-8, 8), rng.uniform(-2, 16)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rng.uniform(0.04, 0.12), location=(x, y, 0.02)); o = bpy.context.object; o.scale.z = 0.6; o.data.materials.append(nm)
    # marine snow
    sm = emis('snow', (0.55, 0.65, 0.7), 0.6)[0]
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.012); src_s = bpy.context.object; src_s.data.materials.append(sm); src_s.hide_render = True
    snow = []
    for k in range(700):
        o = bpy.data.objects.new('s', src_s.data); S.collection.objects.link(o); o.location = (rng.uniform(-6, 6), rng.uniform(-6, 10), rng.uniform(0.2, 40)); snow.append(o)
    cam = camera(22)
    lamp = bpy.data.lights.new('l', 'SPOT'); lamp.energy = 0; lamp.spot_size = 1.4; lamp.spot_blend = 1.0; lamp.color = (0.85, 0.92, 1.0)
    lo = bpy.data.objects.new('l', lamp); S.collection.objects.link(lo)
    def frame(f):
        u = f / max(1, NF - 1)
        z = 34 - 32.2 * ss(min(1, u * 1.15))
        look(cam, (0, -2.0 + 1.2 * u, z), (0, 6.0 + 1.0 * u, z - 1.5 - 2.5 * (1 - u)))
        lo.location = (0.3, -2.2 + 1.2 * u, z + 0.4); lo.rotation_euler = (Vector((0, 7, 0)) - Vector(lo.location)).to_track_quat('-Z', 'Y').to_euler()
        lamp.energy = 1500 * ss((u - 0.45) / 0.4)
        for k, o in enumerate(snow):
            o.hide_render = abs(o.location.z - z) > 9
    finish(frame, cam)
