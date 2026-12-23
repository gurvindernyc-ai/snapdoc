# 3D reconstructions for "We Drained the Congo" (labelled on screen as reconstructions, not footage)
# modes: blindfish (Lamprologus lethops, Lower Congo), clams (vesicomyid clams + bacterial mats, Congo fan lobes ~5,000 m)
import bpy, math, sys, os, numpy as np, mathutils
mode = sys.argv[sys.argv.index('--') + 1]
NF = int(os.environ.get('NF', '64')); SPP = int(os.environ.get('SPP', '16'))
RW, RH = int(os.environ.get('RW', '960')), int(os.environ.get('RH', '540'))
OUT = os.environ.get('OUT', '/home/claude/cg/anim')
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SPP; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = RW, RH
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.frame_start, sc.frame_end = 1, NF; sc.render.use_persistent_data = True
sc.cycles.max_bounces = 6; sc.cycles.transmission_bounces = 6
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.004, 0.018, 0.035, 1); bg.inputs['Strength'].default_value = 1.0
def principled(name, col, rough=0.5, trans=0.0, alpha=1.0, sss=0.0, emit=None, ior=1.33, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = col + (1,); b.inputs['Roughness'].default_value = rough
    b.inputs['Transmission Weight'].default_value = trans; b.inputs['IOR'].default_value = ior
    b.inputs['Alpha'].default_value = alpha
    if sss: b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Radius'].default_value = (1.0, 0.5, 0.4)
    if coat: b.inputs['Coat Weight'].default_value = coat
    if emit: b.inputs['Emission Color'].default_value = emit[0] + (1,); b.inputs['Emission Strength'].default_value = emit[1]
    return m
def spot(loc, tgt, energy, size=40, col=(0.8, 0.9, 1.0), soft=0.5):
    l = bpy.data.lights.new('sp', 'SPOT'); l.energy = energy; l.spot_size = math.radians(size); l.spot_blend = 0.7; l.color = col; l.shadow_soft_size = soft
    o = bpy.data.objects.new('sp', l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (mathutils.Vector(tgt) - mathutils.Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def area(loc, tgt, energy, size=4, col=(0.7, 0.85, 1.0)):
    l = bpy.data.lights.new('ar', 'AREA'); l.energy = energy; l.size = size; l.color = col
    o = bpy.data.objects.new('ar', l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (mathutils.Vector(tgt) - mathutils.Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 35
cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 2.8
def campath(keys):
    for f, p, t in keys:
        cam.location = p; cam.rotation_euler = (mathutils.Vector(t) - mathutils.Vector(p)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.dof.focus_distance = (mathutils.Vector(t) - mathutils.Vector(p)).length
        cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f); cam.data.keyframe_insert('dof.focus_distance', frame=f)
def loft(name, L, prof, nt=28, sx=1.0, sz=1.0, droop=None):
    """body of revolution along x: prof(u)->(half-width, half-height, z-offset); u 0 head ... 1 tail"""
    nx = 60; verts = []; faces = []
    for i in range(nx + 1):
        u = i / nx; x = (0.5 - u) * L; hw, hh, zo = prof(u)
        for j in range(nt):
            a = 2 * math.pi * j / nt
            verts.append((x, hw * math.cos(a) * sx, hh * math.sin(a) * sz + zo))
    for i in range(nx):
        for j in range(nt):
            a = i * nt + j; b = i * nt + (j + 1) % nt
            faces.append((a, b, b + nt, a + nt))
    verts.append(((0.5) * L + 0.001, 0, prof(0)[2])); verts.append(((-0.5) * L - 0.001, 0, prof(1)[2]))
    hi, ti = len(verts) - 2, len(verts) - 1
    for j in range(nt): faces.append((hi, (j + 1) % nt, j)); faces.append((ti, nx * nt + j, nx * nt + (j + 1) % nt))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    return o
def fin(name, pts, thick=0.004):
    me = bpy.data.meshes.new(name); me.from_pydata([(x, y, z) for x, y, z in pts], [], [tuple(range(len(pts)))]); me.update()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = thick; sub = o.modifiers.new('sub', 'SUBSURF'); sub.levels = 1; sub.render_levels = 1
    return o
def specks(n, box, z0, mat, r=0.01, drift=(0.05, 0.0, -0.2), seed=1):
    rng = np.random.default_rng(seed)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r); proto = bpy.context.object; proto.data.materials.append(mat)
    for k in range(n):
        o = proto.copy(); o.data = proto.data; sc.collection.objects.link(o)
        x, y, z = rng.uniform(-box[0] / 2, box[0] / 2), rng.uniform(-box[1] / 2, box[1] / 2), rng.uniform(z0, z0 + box[2])
        o.location = (x, y, z); o.keyframe_insert('location', frame=1)
        o.location = (x + drift[0] * rng.uniform(0.5, 1.5), y + drift[1], z + drift[2] * rng.uniform(0.5, 1.5)); o.keyframe_insert('location', frame=NF)
    proto.hide_render = True
snowm = principled('snow', (0.7, 0.75, 0.8), 0.6, emit=((0.5, 0.6, 0.7), 0.6))
def lethops(name, L=0.11, loc=(0, 0, 0), rot=0.0, phase=0.0):
    # blind, depigmented cichlid: elongate cichlid body, pale pinkish-white skin, eyes reduced and covered by skin,
    # long dorsal fin, rounded tail (Roberts & Stewart 1976; Schobert et al. 2013; Aardema et al. 2020)
    def prof(u):
        sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(max((x - a) / (b - a), 0), 1))
        if u < 0.25: d = 0.5 + 0.5 * math.sin(math.pi / 2 * u / 0.25)
        elif u < 0.72: d = 1 - 0.58 * sm(0.25, 0.72, u)
        else: d = 0.42 - 0.08 * sm(0.72, 1.0, u)
        hh = 0.15 * L * d; hw = 0.055 * L * (0.6 + 0.4 * d)
        return hw, hh, 0.0
    body = loft(name, L, prof)
    skin = bpy.data.materials.new(name + 'm'); skin.use_nodes = True; b = skin.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.86, 0.68, 0.66, 1); b.inputs['Roughness'].default_value = 0.35
    b.inputs['Subsurface Weight'].default_value = 0.35; b.inputs['Subsurface Radius'].default_value = (1.0, 0.35, 0.3); b.inputs['Coat Weight'].default_value = 0.4
    nt = skin.node_tree; vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 900
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.12; nt.links.new(vor.outputs['Distance'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    body.data.materials.append(skin)
    finm = principled(name + 'f', (0.95, 0.86, 0.84), 0.3, trans=0.45, sss=0.2, alpha=0.85)
    parts = [body]
    df = fin(name + 'df', [(0.20 * L, 0, 0.08 * L), (-0.10 * L, 0, 0.06 * L), (-0.36 * L, 0, 0.03 * L), (-0.44 * L, 0, 0.08 * L), (-0.30 * L, 0, 0.13 * L), (0.0, 0, 0.15 * L), (0.18 * L, 0, 0.12 * L)]); df.data.materials.append(finm); parts.append(df)
    af = fin(name + 'af', [(-0.05 * L, 0, -0.08 * L), (-0.38 * L, 0, -0.05 * L), (-0.44 * L, 0, -0.10 * L), (-0.12 * L, 0, -0.14 * L)]); af.data.materials.append(finm); parts.append(af)
    tf = fin(name + 'tf', [(-0.46 * L, 0, 0.05 * L), (-0.58 * L, 0, 0.10 * L), (-0.66 * L, 0, 0.07 * L), (-0.68 * L, 0, 0.0), (-0.66 * L, 0, -0.07 * L), (-0.58 * L, 0, -0.10 * L), (-0.46 * L, 0, -0.05 * L)]); tf.data.materials.append(finm); parts.append(tf)
    for o_ in bpy.context.selected_objects: o_.select_set(False)
    bpy.context.view_layer.objects.active = tf; bpy.context.scene.cursor.location = (-0.46 * L, 0, 0); tf.select_set(True)
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR'); tf.select_set(False)
    for sgn in (-1, 1):
        p = fin(name + 'pf', [(0.22 * L, sgn * 0.07 * L, -0.02 * L), (0.08 * L, sgn * 0.16 * L, -0.03 * L), (0.02 * L, sgn * 0.13 * L, -0.05 * L), (0.16 * L, sgn * 0.07 * L, -0.04 * L)])
        p.data.materials.append(finm); parts.append(p)
        # reduced eye: a faint pale bump under the skin, no dark pupil
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.012 * L, location=(0.40 * L, sgn * 0.058 * L, 0.035 * L)); e = bpy.context.object
        e.data.materials.append(principled(name + 'e', (0.86, 0.72, 0.70), 0.4, sss=0.3)); parts.append(e)
    for p in parts:
        if 's' in p.modifiers: p.modifiers['s'].thickness = 0.0012
    root = bpy.data.objects.new(name + '_root', None); sc.collection.objects.link(root)
    for p in parts: p.parent = root
    root.location = loc; root.rotation_euler = (0, 0, rot)
    # gentle tail beat
    for f in range(1, NF + 1, 4):
        tf.rotation_euler = (0, 0, 0.22 * math.sin(f * 0.5 + phase)); tf.keyframe_insert('rotation_euler', frame=f)
    return root
if mode == 'blindfish':
    # 1 BU = 1 m. Dark, turbulent deep water over a rocky bed; sediment and bubbles streaming upward (upwelling)
    rng = np.random.default_rng(4)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=120, y_subdivisions=120, size=4, location=(0, 0.6, -0.22)); g = bpy.context.object
    for v in g.data.vertices:
        x, y = v.co.x, v.co.y; v.co.z = 0.06 * math.sin(x * 4.1 + 1) * math.cos(y * 3.3) + 0.03 * math.sin(x * 11 + y * 7)
    for p in g.data.polygons: p.use_smooth = True
    rock = bpy.data.materials.new('rock'); rock.use_nodes = True; nt = rock.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.05, 0.045, 0.04, 1); b.inputs['Roughness'].default_value = 0.9
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 9; nz.inputs['Detail'].default_value = 12
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.8; nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    g.data.materials.append(rock)
    for k in range(14):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=rng.uniform(0.08, 0.3), location=(rng.uniform(-1.5, 1.5), rng.uniform(0.2, 2.2), -0.22))
        o = bpy.context.object; o.scale = (rng.uniform(0.8, 1.8), rng.uniform(0.7, 1.4), rng.uniform(0.4, 0.8))
        tx = bpy.data.textures.new('c', 'CLOUDS'); tx.noise_scale = 0.15; d = o.modifiers.new('d', 'DISPLACE'); d.texture = tx; d.strength = 0.08
        o.data.materials.append(rock)
    fish = []
    for k, (p, r, L) in enumerate([((0, 0.15, 0.0), 0.12, 0.11), ((0.25, 0.6, 0.06), -0.3, 0.09), ((-0.28, 0.8, -0.04), 2.9, 0.10)]):
        f = lethops(f'l{k}', L, p, r, phase=k * 1.3); fish.append(f)
        f.keyframe_insert('location', frame=1); f.location = (p[0] + 0.05 * math.cos(r), p[1] + 0.05 * math.sin(r), p[2] + 0.015); f.keyframe_insert('location', frame=NF)
        f.rotation_euler = (0.04, 0.03 * (-1) ** k, r); f.keyframe_insert('rotation_euler', frame=1); f.rotation_euler = (-0.04, -0.02, r + 0.12); f.keyframe_insert('rotation_euler', frame=NF)
    silt = principled('silt', (0.45, 0.38, 0.28), 0.8, emit=((0.35, 0.3, 0.22), 0.35))
    specks(420, (3, 3, 1.6), -0.2, silt, 0.0025, (0.25, 0.05, 0.45), seed=2)
    bub = principled('bub', (0.9, 0.95, 1.0), 0.02, trans=1.0, ior=1.0)
    for k in range(30):
        x, y = rng.normal(0, 0.5), rng.normal(0.6, 0.5); r = rng.uniform(0.003, 0.009); z0 = rng.uniform(-0.2, 0.4)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z0)); o = bpy.context.object; o.data.materials.append(bub)
        o.keyframe_insert('location', frame=1); o.location = (x + 0.1, y, z0 + rng.uniform(0.5, 0.9)); o.keyframe_insert('location', frame=NF)
    spot((0.1, -0.6, 1.4), (0, 0.4, 0), 120, 45, (0.85, 0.80, 0.65), soft=0.3)
    area((-1.2, -0.6, 0.3), (0, 0.4, 0), 8, 2, (0.6, 0.7, 0.75))
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.02, 0.018, 0.01, 1)
    campath([(1, (0.05, -0.22, 0.04), (0.0, 0.15, 0.0)), (NF, (-0.03, -0.19, 0.03), (-0.02, 0.17, 0.0))])
    cam.data.lens = 45; cam.data.dof.aperture_fstop = 2.8
elif mode == 'clams':
    # ~5,000 m deep, Congo fan lobes: dark mud, white/yellow bacterial mats, black reduced patches,
    # clusters of vesicomyid clams (Christineconcha regab, Abyssogena southwardae), tubular foraminifers (Bathysiphon)
    rng = np.random.default_rng(8)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=240, y_subdivisions=240, size=14, location=(0, 4.0, 0)); g = bpy.context.object
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.0, 0.004, 0.008, 1)
    for v in g.data.vertices:
        x, y = v.co.x, v.co.y; v.co.z = 0.04 * math.sin(x * 1.7) * math.cos(y * 1.3) + 0.012 * math.sin(x * 9 + y * 6)
    for p in g.data.polygons: p.use_smooth = True
    mud = bpy.data.materials.new('mud'); mud.use_nodes = True; nt = mud.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 1.0
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.4; nz.inputs['Detail'].default_value = 6
    ramp = nt.nodes.new('ShaderNodeValToRGB'); E_ = ramp.color_ramp.elements
    E_[0].position = 0.38; E_[0].color = (0.012, 0.011, 0.01, 1); E_[1].position = 0.52; E_[1].color = (0.10, 0.085, 0.065, 1)
    nt.links.new(nz.outputs['Fac'], ramp.inputs[0])
    nz2 = nt.nodes.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 2.2; nz2.inputs['Detail'].default_value = 10; nz2.inputs['Roughness'].default_value = 0.65
    ramp2 = nt.nodes.new('ShaderNodeValToRGB'); E2 = ramp2.color_ramp.elements
    E2[0].position = 0.52; E2[0].color = (0, 0, 0, 1); E2[1].position = 0.57; E2[1].color = (1, 1, 1, 1)
    nt.links.new(nz2.outputs['Fac'], ramp2.inputs[0])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.inputs[7].default_value = (0.55, 0.50, 0.36, 1)
    nt.links.new(ramp2.outputs[0], mix.inputs['Factor']); nt.links.new(ramp.outputs[0], mix.inputs[6]); nt.links.new(mix.outputs[2], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.3; nt.links.new(nz2.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    g.data.materials.append(mud)
    shell = bpy.data.materials.new('shell'); shell.use_nodes = True; sb = shell.node_tree.nodes['Principled BSDF']
    sb.inputs['Base Color'].default_value = (0.30, 0.26, 0.20, 1); sb.inputs['Roughness'].default_value = 0.7; sb.inputs['Coat Weight'].default_value = 0.2
    snt = shell.node_tree; wv = snt.nodes.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value = 30; wv.wave_type = 'RINGS'
    sbp = snt.nodes.new('ShaderNodeBump'); sbp.inputs['Strength'].default_value = 0.15; snt.links.new(wv.outputs['Fac'], sbp.inputs['Height']); snt.links.new(sbp.outputs['Normal'], sb.inputs['Normal'])
    def clam(loc, s, rz, tilt):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=loc); o = bpy.context.object
        o.scale = (s, s * 0.38, s * 0.26); o.rotation_euler = (tilt, rng.uniform(-0.4, 0.4), rz); o.location.z -= s * 0.2
        for p in o.data.polygons: p.use_smooth = True
        o.data.materials.append(shell); return o
    for cx_, cy_, n in ((0.0, 0.6, 26), (0.9, 1.4, 18), (-1.1, 1.8, 20), (1.6, 2.8, 14)):
        for k in range(n):
            clam((cx_ + rng.normal(0, 0.22), cy_ + rng.normal(0, 0.18), rng.uniform(-0.01, 0.03)), rng.uniform(0.05, 0.09), rng.uniform(0, 3.14), rng.uniform(0.3, 1.1))
    tube = principled('tube', (0.30, 0.25, 0.19), 0.8)
    for k in range(40):
        x, y = rng.uniform(-2.5, 2.5), rng.uniform(-0.2, 3.8); h = rng.uniform(0.04, 0.12)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=h, location=(x, y, h / 2)); o = bpy.context.object
        o.rotation_euler = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0); o.data.materials.append(tube)
    specks(380, (5, 5, 1.2), 0.0, snowm, 0.003, (0.04, 0, -0.12), seed=5)
    spot((-0.8, -1.8, 1.6), (0, 0.9, 0), 170, 42, (0.92, 0.95, 1.0), soft=0.25)
    spot((1.0, -1.6, 1.4), (0.2, 1.0, 0), 110, 42, (0.95, 0.92, 0.85), soft=0.25)
    campath([(1, (-0.5, -0.7, 0.75), (0.0, 0.9, 0.0)), (NF, (0.3, -0.5, 0.6), (0.2, 1.1, 0.0))])
    cam.data.lens = 30; cam.data.dof.aperture_fstop = 4.0
for o in sc.objects:
    if o.animation_data and o.animation_data.action:
        for fc in getattr(o.animation_data.action, 'fcurves', []):
            for kp in fc.keyframe_points: kp.interpolation = 'BEZIER'
os.makedirs(f'{OUT}/{mode}', exist_ok=True)
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 94
only = os.environ.get('ONLY')
frames = [int(x) for x in only.split(',')] if only else range(1, NF + 1)
for f in frames:
    sc.frame_set(f); sc.render.filepath = f'{OUT}/{mode}/{f:04d}.jpg'; bpy.ops.render.render(write_still=True)
print('DONE', mode, flush=True)
