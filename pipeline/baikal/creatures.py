# 3D reconstructions for "We Drained Lake Baikal" (labelled on screen as reconstructions, not footage)
# modes: fish (golomyanka, Comephorus baicalensis), seal (Baikal seal, Pusa sibirica),
#        telescope (Baikal-GVD optical-module strings, schematic), hydrate (methane hydrate in lakebed mud)
import bpy, math, sys, os, numpy as np, mathutils
mode = sys.argv[sys.argv.index('--') + 1]
NF = int(os.environ.get('NF', '64')); SPP = int(os.environ.get('SPP', '16'))
RW, RH = int(os.environ.get('RW', '960')), int(os.environ.get('RH', '540'))
OUT = os.environ.get('OUT', '/home/claude/bk/anim')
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
    s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = thick; sub = o.modifiers.new('sub', 'SUBSURF'); sub.levels = 2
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
def golomyanka(name, L=0.2, loc=(0, 0, 0), rot=0.0):
    # big head (~1/4 of length), tapering body, nearly transparent pale pink, huge wing-like pectoral fins
    def prof(u):
        if u < 0.26: hw = 0.11 * L * (0.55 + 0.45 * math.sin(math.pi / 2 * u / 0.26)); hh = 0.12 * L * (0.5 + 0.5 * math.sin(math.pi / 2 * u / 0.26))
        else: k = (u - 0.26) / 0.74; hw = 0.11 * L * (1 - k) ** 1.1 + 0.004 * L; hh = 0.12 * L * (1 - k) ** 1.2 + 0.006 * L
        return hw, hh, 0.0
    body = loft(name, L, prof)
    skin = principled(name + 'm', (1.0, 0.78, 0.74), 0.08, trans=0.97, ior=1.2, coat=0.8)
    body.data.materials.append(skin)
    finm = principled(name + 'f', (1.0, 0.88, 0.86), 0.15, trans=0.6, ior=1.1, alpha=0.8)
    parts = [body]
    for sgn in (-1, 1):
        p = fin(name + 'pf', [(0.18 * L, sgn * 0.08 * L, 0), (-0.02 * L, sgn * 0.55 * L, -0.02 * L), (-0.28 * L, sgn * 0.5 * L, -0.04 * L), (-0.12 * L, sgn * 0.09 * L, -0.01 * L)])
        p.data.materials.append(finm); parts.append(p)
    df = fin(name + 'df', [(0.05 * L, 0, 0.09 * L), (-0.42 * L, 0, 0.03 * L), (-0.40 * L, 0, 0.07 * L), (-0.05 * L, 0, 0.14 * L)]); df.data.materials.append(finm); parts.append(df)
    af = fin(name + 'af', [(-0.02 * L, 0, -0.09 * L), (-0.42 * L, 0, -0.025 * L), (-0.40 * L, 0, -0.06 * L), (-0.06 * L, 0, -0.13 * L)]); af.data.materials.append(finm); parts.append(af)
    eye = principled(name + 'e', (0.02, 0.02, 0.03), 0.1)
    for sgn in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.022 * L, location=(0.40 * L, sgn * 0.07 * L, 0.03 * L)); e = bpy.context.object; e.data.materials.append(eye); parts.append(e)
    # faint spine and gut visible through the body
    bpy.ops.mesh.primitive_cylinder_add(radius=0.006 * L, depth=0.7 * L, location=(-0.1 * L, 0, 0.01 * L), rotation=(0, math.pi / 2, 0)); sp = bpy.context.object
    sp.data.materials.append(principled(name + 's', (0.9, 0.55, 0.45), 0.4)); parts.append(sp)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05 * L, location=(0.12 * L, 0, -0.03 * L)); gut = bpy.context.object; gut.scale = (1.6, 0.8, 0.8)
    gut.data.materials.append(principled(name + 'gut', (0.75, 0.35, 0.3), 0.5)); parts.append(gut)
    root = bpy.data.objects.new(name + '_root', None); sc.collection.objects.link(root)
    for p in parts: p.parent = root
    root.location = loc; root.rotation_euler = (0, 0, rot)
    return root
if mode == 'fish':
    # scale: 1 BU = 1 m. A few golomyankas hovering motionless in dark open water, lit by a beam from above
    rng = np.random.default_rng(3)
    fish = []
    for k, (p, r, L) in enumerate([((0, 0, 0), 0.25, 0.20), ((0.55, 0.45, 0.25), -0.4, 0.17), ((-0.6, 0.7, -0.2), 0.9, 0.19), ((0.9, 1.6, 0.5), 0.1, 0.16), ((-1.2, 2.2, 0.35), -0.6, 0.18), ((1.6, 3.0, -0.3), 0.5, 0.2)]):
        f = golomyanka(f'g{k}', L, p, r); fish.append(f)
        f.keyframe_insert('location', frame=1); f.location = (p[0] + 0.03 * math.cos(r), p[1] + 0.03, p[2] + 0.02 * (-1) ** k); f.keyframe_insert('location', frame=NF)
        f.rotation_euler = (0.05 * (-1) ** k, 0.04, r); f.keyframe_insert('rotation_euler', frame=1); f.rotation_euler = (-0.05 * (-1) ** k, -0.03, r + 0.08); f.keyframe_insert('rotation_euler', frame=NF)
    spot((0.2, -0.3, 3.0), (0, 0.6, 0), 260, 50, (0.75, 0.88, 1.0), soft=0.3)
    area((-1.5, -1.0, 0.4), (0, 0.5, 0), 25, 2, (0.6, 0.8, 1.0))
    area((1.2, 1.0, -0.8), (0, 0.5, 0), 12, 2, (1.0, 0.85, 0.8))
    specks(500, (5, 6, 3), -1.5, snowm, 0.0025, (0.05, 0, -0.12))
    campath([(1, (0.22, -0.42, 0.08), (0.0, 0.02, 0.0)), (NF, (0.02, -0.36, 0.05), (-0.03, 0.1, 0.0))])
    cam.data.lens = 40; cam.data.dof.aperture_fstop = 2.0
elif mode == 'seal':
    # Baikal seal ~1.3 m: plump silver-grey body, small head, big dark eyes, fore-flippers; swims past through blue light
    def prof(u):
        sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(max((x - a) / (b - a), 0), 1))
        head = 0.13 * math.sqrt(max(0.0, 1 - ((u - 0.075) / 0.085) ** 2)) if u < 0.16 else 0.0
        neck = 0.12 + 0.09 * sm(0.13, 0.30, u)
        tail = 1 - 0.85 * sm(0.70, 1.0, u)
        r = max(head, neck * tail if u >= 0.10 else head)
        r += 0.03 * math.sin(math.pi * min(max((u - 0.25) / 0.5, 0), 1))
        return r, r * 0.9, 0.0
    body = loft('seal', 1.3, prof, nt=32)
    fur = bpy.data.materials.new('fur'); fur.use_nodes = True; nt = fur.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.45; b.inputs['Coat Weight'].default_value = 0.5; b.inputs['Sheen Weight'].default_value = 0.3
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[0].color = (0.55, 0.57, 0.58, 1)
    ramp.color_ramp.elements[1].position = 0.6; ramp.color_ramp.elements[1].color = (0.22, 0.23, 0.25, 1)
    mapr = nt.nodes.new('ShaderNodeMapRange'); mapr.inputs['From Min'].default_value = -0.2; mapr.inputs['From Max'].default_value = 0.2
    nt.links.new(sep.outputs['Z'], mapr.inputs['Value']); nt.links.new(mapr.outputs[0], ramp.inputs[0])
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 40
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 0.25
    nt.links.new(ramp.outputs[0], mix.inputs[6]); nt.links.new(noise.outputs['Color'], mix.inputs[7]); nt.links.new(mix.outputs[2], b.inputs['Base Color'])
    body.data.materials.append(fur)
    eye = principled('eye', (0.01, 0.01, 0.012), 0.05, coat=1.0)
    parts = [body]
    for sgn in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03, location=(0.59, sgn * 0.075, 0.04)); e = bpy.context.object; e.data.materials.append(eye); parts.append(e)
        f = fin('ff', [(0.32, sgn * 0.17, -0.08), (0.18, sgn * 0.34, -0.17), (0.08, sgn * 0.32, -0.16), (0.16, sgn * 0.16, -0.10)], 0.03); f.data.materials.append(fur); parts.append(f)
        hf = fin('hf', [(-0.58, sgn * 0.02, 0), (-0.86, sgn * 0.20, 0.0), (-0.90, sgn * 0.10, 0.0), (-0.88, sgn * 0.02, 0.0)], 0.025); hf.data.materials.append(fur); parts.append(hf)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.022, location=(0.648, 0, -0.01)); n = bpy.context.object; n.data.materials.append(eye); parts.append(n)
    root = bpy.data.objects.new('seal_root', None); sc.collection.objects.link(root)
    for p in parts: p.parent = root
    for f_, x, ry in ((1, -2.6, 0.08), (NF // 2, -0.2, -0.06), (NF, 2.2, 0.08)):
        root.location = (x, 0.0, 0.05 * math.sin(f_ / 6)); root.rotation_euler = (0, ry, 0.06); root.keyframe_insert('location', frame=f_); root.keyframe_insert('rotation_euler', frame=f_)
    # rippling surface light from above (shallow water under ice)
    spot((0, 0.3, 4.0), (0, 0, 0), 900, 70, (0.75, 0.9, 1.0), soft=1.0)
    area((-2, -2, 1), (0, 0, 0), 60, 3, (0.5, 0.75, 1.0)); area((2.5, 1.5, -1), (0, 0, 0), 25, 3, (0.4, 0.6, 0.9))
    bg.inputs['Color'].default_value = (0.01, 0.05, 0.09, 1)
    specks(400, (8, 6, 3), -1.5, snowm, 0.004, (0.1, 0, -0.1))
    campath([(1, (-0.6, -2.4, 0.15), (-0.9, 0, 0.0)), (NF, (0.6, -2.3, 0.1), (1.0, 0, 0.0))])
    cam.data.lens = 30; cam.data.dof.aperture_fstop = 4.0
elif mode == 'telescope':
    # schematic: vertical cables anchored to a flat lakebed, glass spheres (optical modules) at intervals; faint blue flash
    cable = principled('cable', (0.05, 0.05, 0.05), 0.5)
    glass = principled('glass', (0.9, 0.95, 1.0), 0.03, trans=1.0, ior=1.5)
    pmt = principled('pmt', (0.6, 0.45, 0.25), 0.2, emit=((0.35, 0.6, 1.0), 0.0))
    rng = np.random.default_rng(2); flashers = []
    strings = [(math.cos(a) * 30, math.sin(a) * 30) for a in np.linspace(0, 2 * math.pi, 8, endpoint=False)] + [(0, 0)]
    for (x, y) in strings:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=600, location=(x, y, 300)); c = bpy.context.object; c.data.materials.append(cable)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.4)); an = bpy.context.object; an.scale = (1.2, 1.2, 0.8); an.data.materials.append(principled('anc', (0.12, 0.12, 0.13), 0.7))
        for z in np.arange(40, 600, 15.0):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, location=(x + 0.25, y, z)); s = bpy.context.object; s.data.materials.append(glass)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.17, location=(x + 0.25, y, z - 0.03)); s2 = bpy.context.object; s2.scale.z = 0.6; s2.data.materials.append(pmt)
    # each optical module near the track blinks
    pe = pmt.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
    for f_, v in ((1, 0.0), (int(NF * 0.58), 0.0), (int(NF * 0.62), 1.2), (int(NF * 0.8), 0.0), (NF, 0.0)):
        pe.default_value = v; pe.keyframe_insert('default_value', frame=f_)
    spot((-20, -60, 200), (0, 0, 120), 4.0e6, 40, (0.5, 0.7, 1.0), soft=3)
    spot((2.5, -3, 88), (0.25, 0, 85), 450, 35, (0.7, 0.85, 1.0), soft=0.5)
    area((40, -40, 40), (0, 0, 60), 3.0e4, 30, (0.4, 0.6, 1.0))
    specks(700, (80, 80, 120), 60, snowm, 0.05, (0.2, 0, -1.5))
    campath([(1, (1.05, -0.95, 84.4), (0.25, 0, 85.1)), (NF, (1.25, -0.55, 85.6), (0.25, 0, 85.2))])
    cam.data.lens = 28; cam.data.dof.aperture_fstop = 4; cam.data.clip_end = 2000
elif mode == 'hydrate':
    # lakebed mud with white methane-hydrate chunks exposed in a core-like cut; slow bubbles
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=160, y_subdivisions=160, size=8, location=(0, 0, 0)); g = bpy.context.object
    for v in g.data.vertices:
        x, y = v.co.x, v.co.y; v.co.z = 0.05 * math.sin(x * 2.1) * math.cos(y * 1.7) + 0.02 * math.sin(x * 7 + y * 5)
    for p in g.data.polygons: p.use_smooth = True
    mud = bpy.data.materials.new('mud'); mud.use_nodes = True; nt = mud.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.08, 0.07, 0.055, 1); b.inputs['Roughness'].default_value = 1.0
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 12; nz.inputs['Detail'].default_value = 10
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.5; nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    g.data.materials.append(mud)
    ice = principled('hyd', (0.85, 0.93, 1.0), 0.12, trans=0.7, sss=0.2, ior=1.31)
    rng = np.random.default_rng(9)
    for k in range(22):
        x, y = rng.normal(0, 0.6), rng.normal(0.2, 0.5); s = rng.uniform(0.04, 0.16)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=s, location=(x, y, rng.uniform(-0.06, 0.0)))
        o = bpy.context.object; o.scale = (rng.uniform(0.7, 1.6), rng.uniform(0.6, 1.3), rng.uniform(0.4, 0.9)); o.rotation_euler = tuple(rng.uniform(0, 3, 3))
        tx = bpy.data.textures.new('c', 'VORONOI'); tx.noise_scale = 0.08; d = o.modifiers.new('d', 'DISPLACE'); d.texture = tx; d.strength = s * 0.18
        o.data.materials.append(ice)
    bub = principled('bub', (0.9, 0.95, 1.0), 0.02, trans=1.0, ior=1.0)
    for k in range(40):
        x, y = rng.normal(0, 0.4), rng.normal(0.2, 0.3); r = rng.uniform(0.008, 0.02); z0 = rng.uniform(-0.2, 1.2)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z0)); o = bpy.context.object; o.data.materials.append(bub)
        o.keyframe_insert('location', frame=1); o.location = (x + 0.03, y, z0 + rng.uniform(0.6, 1.2)); o.keyframe_insert('location', frame=NF)
    spot((-1.5, -2.5, 2.2), (0, 0.2, 0), 520, 40, (0.85, 0.92, 1.0), soft=0.3)
    spot((2.0, -2.0, 1.6), (0, 0.2, 0), 260, 40, (1.0, 0.9, 0.8), soft=0.3)
    specks(300, (6, 6, 2.5), 0, snowm, 0.004, (0.05, 0, -0.15))
    campath([(1, (-0.9, -2.2, 0.9), (0, 0.2, 0.0)), (NF, (0.4, -1.9, 0.7), (0.1, 0.25, 0.0))])
    cam.data.lens = 32; cam.data.dof.aperture_fstop = 5.6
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
