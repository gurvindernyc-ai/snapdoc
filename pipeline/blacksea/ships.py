# 3D reconstructions: greek (400 BC merchantman on its side, >2 km), sinop (Byzantine trader upright, 324 m), reef (methane microbial reefs)
import bpy, bmesh, math, sys, os, numpy as np, mathutils
mode = sys.argv[sys.argv.index('--')+1]
NF = int(os.environ.get('NF', '64')); SPP = int(os.environ.get('SPP', '32'))
RW, RH = int(os.environ.get('RW', '960')), int(os.environ.get('RH', '540'))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SPP; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = RW, RH; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - High Contrast'
sc.frame_start, sc.frame_end = 1, NF
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.0, 0.004, 0.008, 1)
def mat(name, col, rough=0.9, bump=0.0, scale=20.0, wave=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = col + (1,); b.inputs['Roughness'].default_value = rough
    if bump:
        tex = nt.nodes.new('ShaderNodeTexWave' if wave else 'ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = scale
        if wave: tex.inputs['Distortion'].default_value = 1.5; tex.inputs['Detail'].default_value = 4
        else: tex.inputs['Detail'].default_value = 10
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
        nt.links.new(tex.outputs[1 if wave else 0], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 0.45
        mix.inputs[6].default_value = col + (1,); nt.links.new(tex.outputs[1 if wave else 0], mix.inputs[7]); nt.links.new(mix.outputs[2], b.inputs['Base Color'])
    return m
def add(obj, m):
    obj.data.materials.append(m); return obj
def seabed(size=120, col=(0.05, 0.045, 0.04), z=0.0, slope=0.0):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=200, y_subdivisions=200, size=size, location=(0, 0, z))
    g = bpy.context.object
    for v in g.data.vertices:
        x, y = v.co.x, v.co.y
        v.co.z = 0.25*math.sin(x*0.31)*math.cos(y*0.27) + 0.08*math.sin(x*1.7+y*1.3) + slope*y
    for p in g.data.polygons: p.use_smooth = True
    return add(g, mat('mud', col, 1.0, 0.35, 6.0))
def hull(L=23.0, B=6.4, D=2.4, wood=(0.16, 0.10, 0.06), name='hull'):
    nx, nt = 60, 24; verts = []; faces = []
    for i in range(nx+1):
        u = i/nx; x = (u-0.5)*L
        bw = B/2*max(0.02, (1-abs(2*u-1)**2.2))**0.55
        sheer = D + 0.9*abs(2*u-1)**3 + (1.6*max(0, u-0.9)/0.1)**2*0.6 + (1.2*max(0, 0.08-u)/0.08)**2*0.5
        for j in range(nt+1):
            a = math.pi*j/nt
            yy = -bw*math.cos(a); zz = -D*0.9*math.sin(a)**1.3*(0.35+0.65*(1-abs(2*u-1)**3)) + D
            if j in (0, nt): zz = sheer
            verts.append((x, yy, zz - D*0.2))
    for i in range(nx):
        for j in range(nt):
            a = i*(nt+1)+j; faces.append((a, a+1, a+nt+2, a+nt+1))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = 0.12
    add(o, mat('planks', wood, 0.85, 0.6, 3.0, wave=True))
    parts = [o]
    wm = mat('wood2', tuple(c*1.15 for c in wood), 0.9, 0.3, 30)
    for k in range(9):   # rowing benches / thwarts
        x = -L*0.32 + k*L*0.075; u = x/L+0.5; bw = B/2*max(0.02, (1-abs(2*u-1)**2.2))**0.55
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, D*0.62)); bb = bpy.context.object; bb.scale = (0.28, bw*1.85, 0.09); add(bb, wm); parts.append(bb)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.16, depth=12.0, location=(-L*0.04, 0, D*0.6+6.0)); mast = bpy.context.object; add(mast, wm); parts.append(mast)
    for sgn in (-1, 1):   # twin steering oars at the stern quarter
        bpy.ops.mesh.primitive_cube_add(size=1, location=(L*0.43, sgn*(B*0.36), D*0.55)); r = bpy.context.object
        r.scale = (0.12, 0.5, 2.6); r.rotation_euler = (0, math.radians(-28), 0); add(r, wm); parts.append(r)
    # parent all to an empty
    e = bpy.data.objects.new(name+'_root', None); sc.collection.objects.link(e)
    for p in parts: p.parent = e
    return e
def spot(loc, tgt, energy, size=35, col=(0.85, 0.92, 1.0)):
    l = bpy.data.lights.new('sp', 'SPOT'); l.energy = energy; l.spot_size = math.radians(size); l.spot_blend = 0.6; l.color = col; l.shadow_soft_size = 0.4
    o = bpy.data.objects.new('sp', l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (mathutils.Vector(tgt)-mathutils.Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def snow(n=500, box=(40, 40, 18), z0=0.0):
    rng = np.random.default_rng(1); m = mat('snow', (0.8, 0.8, 0.75), 0.5); m.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (0.5,0.5,0.45,1); m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 0.4
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.025); proto = bpy.context.object; proto.data.materials.append(m)
    for k in range(n):
        o = proto.copy(); o.data = proto.data; sc.collection.objects.link(o)
        x, y, z = rng.uniform(-box[0]/2, box[0]/2), rng.uniform(-box[1]/2, box[1]/2), rng.uniform(z0, z0+box[2])
        o.location = (x, y, z); o.keyframe_insert('location', frame=1); o.location = (x+0.3, y, z-1.2); o.keyframe_insert('location', frame=NF)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 28
cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 4.0
def campath(p0, p1, tgt0, tgt1):
    for f, p, t in ((1, p0, tgt0), (NF, p1, tgt1)):
        cam.location = p; cam.rotation_euler = (mathutils.Vector(t)-mathutils.Vector(p)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.dof.focus_distance = (mathutils.Vector(t)-mathutils.Vector(p)).length
        cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f); cam.data.keyframe_insert('dof.focus_distance', frame=f)
if mode == 'greek':
    seabed(col=(0.045, 0.04, 0.036))
    h = hull(); h.rotation_euler = (math.radians(74), 0, math.radians(18)); h.location = (0, 0, 1.6)
    # partially sunk into mud
    spot((-8, -14, 14), (0, 0, 1), 16000, 42); spot((10, -12, 12), (2, 0, 1), 10000, 42, (1.0, 0.92, 0.8)); spot((0, 10, 12), (0, 0, 1), 4000, 50, (0.6, 0.75, 1.0))
    snow(450, (50, 50, 16))
    if os.environ.get('ALT'):
        campath((6, -9, 2.4), (9, -6, 2.0), (6, 0, 1.6), (9.5, 0, 1.3))
    else:
        campath((-13, -17, 3.6), (-1, -19, 2.8), (0, 0, 1.2), (2, 0, 1.0))
elif mode == 'sinop':
    seabed(col=(0.07, 0.065, 0.055), slope=0.12)
    h = hull(L=16, B=5, D=2.0, wood=(0.13, 0.085, 0.05), name='sin'); h.location = (0, 0, -0.6); h.rotation_euler = (math.radians(6), math.radians(-4), math.radians(-30))
    for ch in h.children:
        if ch.dimensions.z > 8: ch.scale.z = 0.55; ch.location.z -= 1.6   # broken mast stump
    spot((-6, -12, 10), (0, 0, 0), 6000, 45); spot((8, -9, 9), (0, 0, 0), 4000, 45, (1.0, 0.9, 0.78))
    snow(350, (40, 40, 14), -1)
    campath((14, -16, 5), (4, -18, 3.2), (0, 0, 0.5), (-1, 0, 0.6))
elif mode == 'reef':
    seabed(col=(0.06, 0.055, 0.05))
    rng = np.random.default_rng(5); mm = mat('mat', (0.32, 0.20, 0.22), 0.95, 0.9, 9.0); cm = mat('carb', (0.30, 0.28, 0.25), 1.0, 0.6, 4.0)
    for k in range(26):
        x, y = rng.normal(0, 6), rng.normal(0, 6); hgt = rng.uniform(0.8, 4.0); r = rng.uniform(0.25, 0.7)
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r*1.4, radius2=r*0.6, depth=hgt, location=(x, y, hgt/2))
        o = bpy.context.object; d = o.modifiers.new('sub', 'SUBSURF'); d.levels = 2
        tx = bpy.data.textures.new('t', 'CLOUDS'); tx.noise_scale = 0.4; dm = o.modifiers.new('d', 'DISPLACE'); dm.texture = tx; dm.strength = 0.35
        o.data.materials.append(mm if k % 3 else cm)
        for p in o.data.polygons: p.use_smooth = True
    # methane bubbles rising
    bm_ = mat('bub', (0.9, 0.95, 1.0), 0.05); bm_.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = 1.0
    for k in range(60):
        x, y = rng.normal(0, 4), rng.normal(0, 4); z0 = rng.uniform(0, 6)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rng.uniform(0.04, 0.1), location=(x, y, z0)); o = bpy.context.object; o.data.materials.append(bm_)
        o.keyframe_insert('location', frame=1); o.location.z = z0 + rng.uniform(4, 7); o.keyframe_insert('location', frame=NF)
    spot((-7, -11, 9), (0, 0, 1.5), 7000, 50); spot((8, -9, 8), (0, 0, 1.5), 4500, 50, (1.0, 0.85, 0.75))
    campath((-10, -15, 3.0), (2, -14, 2.4), (0, 0, 1.6), (0.5, 0, 1.8))
for o in sc.objects:
    if o.animation_data and o.animation_data.action:
        for fc in getattr(o.animation_data.action, 'fcurves', []):
            for kp in fc.keyframe_points: kp.interpolation = 'BEZIER'
os.makedirs(f'/home/claude/bs/anim/{mode}', exist_ok=True)
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 94
only = os.environ.get('ONLY')
frames = [int(only)] if only else range(1, NF+1)
for f in frames:
    sc.frame_set(f); sc.render.filepath = f'/home/claude/bs/anim/{mode}/{f:04d}.jpg'; bpy.ops.render.render(write_still=True)
print('DONE', mode, flush=True)
