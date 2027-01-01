# Hadal Stories S33 "They Went Looking for a Shipwreck 2 km Down. It Was Made of Asphalt" - Blender 3D shots
# (labelled RECONSTRUCTION in the film). Simplified models, not measured: a flower-like asphalt extrusion ("tar lily")
# with curved, internally layered petals, hydrate-like staining at the petal bases and Lamellibranchia tube worms in a crack
# (NOAA EX1402L3 Dive 12 summary), plus a second, less flower-like lily. The ~60 m / two-part / ~5 m relief layout follows
# the sidescan target description; petal sizes are not in the sources and are illustrative.
# Usage: python3 lily3d.py -- <shot> <out_dir> [nframes]
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, noise
argv = sys.argv[sys.argv.index('--') + 1:]
SHOT, OUTD = argv[0], argv[1]; NF = int(argv[2]) if len(argv) > 2 else 28
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

def mat(name, color, rough=0.8, emit=None, emit_s=0.0, metal=0.0, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = emit_s
    return m
def asphalt_mat():
    # glossy black asphalt with fine layer bands (wave texture along the petal's local Z) and a lighter, matte silt dusting
    m = bpy.data.materials.new('asphalt'); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Metallic'].default_value = 0.0
    tc = N.new('ShaderNodeTexCoord')
    wv = N.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'; wv.inputs['Scale'].default_value = 5.0
    wv.inputs['Distortion'].default_value = 3.0; wv.inputs['Detail'].default_value = 3.0
    L.new(tc.outputs['Object'], wv.inputs['Vector'])
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 3.0; n.inputs['Detail'].default_value = 8
    r = N.new('ShaderNodeValToRGB'); e = r.color_ramp.elements
    e[0].position = 0.45; e[0].color = (0.012, 0.011, 0.010, 1); e[1].position = 0.75; e[1].color = (0.20, 0.18, 0.15, 1)   # black -> silt
    L.new(n.outputs['Fac'], r.inputs['Fac'])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs['Factor'].default_value = 0.35
    L.new(r.outputs['Color'], mx.inputs['A']); mx.inputs['B'].default_value = (0.05, 0.045, 0.04, 1)
    mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 0.6
    L.new(wv.outputs['Fac'], mul.inputs[0]); L.new(mul.outputs['Value'], mx.inputs['Factor'])
    L.new(mx.outputs['Result'], b.inputs['Base Color'])
    rr = N.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.18; rr.inputs['To Max'].default_value = 0.85
    L.new(n.outputs['Fac'], rr.inputs['Value']); L.new(rr.outputs['Result'], b.inputs['Roughness'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.35
    add = N.new('ShaderNodeMath'); add.operation = 'ADD'
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 30; n2.inputs['Detail'].default_value = 6
    L.new(n2.outputs['Fac'], add.inputs[0]); L.new(wv.outputs['Fac'], add.inputs[1])
    L.new(add.outputs['Value'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m
M_ASP = asphalt_mat()
M_SED = mat('sed', (0.16, 0.15, 0.12), rough=0.97)
M_STAIN = mat('stain', (0.62, 0.60, 0.50), rough=0.9)          # pale staining (hydrate signs) at petal bases
M_TUBE = mat('tube', (0.72, 0.64, 0.50), rough=0.55)
M_PLUME = mat('plume', (0.75, 0.08, 0.05), rough=0.5, emit=(0.5, 0.04, 0.02), emit_s=0.3)
M_SNOW = mat('snow', (0.9, 0.9, 0.9), emit=(0.85, 0.9, 0.95), emit_s=0.5)
M_ROV = mat('rov', (0.85, 0.85, 0.82), rough=0.4); M_ROVY = mat('rovy', (0.95, 0.6, 0.1), rough=0.45)
M_LAMP = mat('lamp', (1, 1, 1), emit=(1.0, 0.96, 0.88), emit_s=30)

def petal(name, base, ang, L_, W_, H_, tilt, curl, thick, layers, seed):
    """a curved, tapering sheet leaving the centre at angle `ang`, rising then curling outward; stacked `layers` shells"""
    objs = []
    for li in range(layers):
        bm = bmesh.new(); nu, nv = 18, 9; grid = []
        off = li * thick * 1.3
        for i in range(nu + 1):
            u = i / nu; row = []
            w = W_ * (math.sin(math.pi * min(1, u * 1.05)) ** 0.65 + 0.05) * (1 - 0.12 * li)
            r = 0.25 + L_ * u * (1 - 0.08 * li)
            z = H_ * (math.sin(math.pi * 0.5 * min(1, u / 0.55)) - curl * max(0, u - 0.55) ** 2) + off
            r += tilt * z * 0.25
            for j in range(nv + 1):
                v = (j / nv - 0.5) * 2
                cup = 0.22 * W_ * v * v * (0.3 + u)          # cupped cross-section
                nz = noise.noise(Vector((u * 3 + seed, v * 2, li))) * 0.18 * W_
                x, y = r, v * w / 2
                row.append(bm.verts.new((x, y, z + cup + nz - off * 0.2)))
            grid.append(row)
        for i in range(nu):
            for j in range(nv):
                bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
        me = bpy.data.meshes.new(name + str(li)); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name + str(li), me); S.collection.objects.link(o); o.data.materials.append(M_ASP)
        sd = o.modifiers.new('s', 'SOLIDIFY'); sd.thickness = thick; sd.offset = -1
        ss = o.modifiers.new('ss', 'SUBSURF'); ss.levels = 1; ss.render_levels = 2
        for p in me.polygons: p.use_smooth = True
        o.location = base; o.rotation_euler = (0, 0, ang); objs.append(o)
    return objs

def lily(cx, cy, scale, rings, flower=True, seed=0):
    random.seed(seed)
    # central mound
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(cx, cy, 0.0)); c = bpy.context.object
    c.scale = (1.5 * scale, 1.3 * scale, 1.2 * scale); bpy.ops.object.transform_apply(scale=True)
    t = bpy.data.textures.new('cm' + str(seed), 'CLOUDS'); t.noise_scale = 0.6; dm = c.modifiers.new('d', 'DISPLACE'); dm.texture = t; dm.strength = 0.45 * scale
    c.data.materials.append(M_ASP); bpy.ops.object.shade_smooth()
    for ri, (n, L_, W_, H_, curl) in enumerate(rings):
        for k in range(n):
            ang = 2 * math.pi * k / n + ri * 0.35 + random.uniform(-0.12, 0.12)
            if not flower and random.random() < 0.35: continue          # broken, less flower-like
            Ls = L_ * scale * random.uniform(0.8, 1.15); Hs = H_ * scale * random.uniform(0.8, 1.2)
            petal(f'p{seed}_{ri}_{k}', (cx, cy, -0.2 * scale), ang, Ls, W_ * scale * random.uniform(0.85, 1.15), Hs,
                  tilt=random.uniform(0.5, 1.2), curl=curl * (1 if flower else 0.3), thick=0.10 * scale, layers=3 if flower else 2, seed=seed * 13 + k)
            # pale staining where the petal meets the seafloor
            a = ang; d_ = (0.6 + 0.25 * Ls)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1, location=(cx + math.cos(a) * d_, cy + math.sin(a) * d_, -0.15))
            st = bpy.context.object; st.scale = (0.55 * scale, 0.35 * scale, 0.05); st.rotation_euler = (0, 0, a); st.data.materials.append(M_STAIN)
    return c

# tar lily #1 (flower, ~20 m across, ~5 m relief) and #2 (less flower-like), 32 m apart: the whole target ~55-60 m long in two parts
lily(0, 0, 2.0, [(9, 2.6, 1.5, 2.2, 3.5), (8, 3.6, 2.0, 1.4, 2.5), (11, 4.6, 2.2, 0.7, 1.2)], flower=True, seed=1)
lily(32, 5, 1.8, [(7, 2.4, 1.6, 1.4, 1.5), (9, 3.8, 2.2, 0.6, 0.6)], flower=False, seed=2)
# tube worms (Lamellibranchia) growing out of a crack on lily #1
bpy.context.view_layer.update(); _dg = bpy.context.evaluated_depsgraph_get()
_hit = False
for _deg in range(-40, 320, 7):                      # the top face of a petal, seen from above, on the camera side
    for _r in (6.0, 5.0, 7.0, 4.0):
        _o = Vector((_r * math.cos(math.radians(_deg)), _r * math.sin(math.radians(_deg)), 30))
        _h, CRACK, NOR, _i, _ob, _m = S.ray_cast(_dg, _o, (0, 0, -1))
        if _h and _ob.name.startswith('p1_') and NOR.z > 0.6:
            _hit = True; break
    if _hit: break
if not _hit: CRACK, NOR = Vector((2.3, -1.1, 2.1)), Vector((0.6, -0.6, 0.5)).normalized()
OUTW = Vector((CRACK.x, CRACK.y, 0)).normalized()
print('crack at', tuple(round(x, 2) for x in CRACK), 'normal', tuple(round(x, 2) for x in NOR), flush=True)
_tan = NOR.cross(Vector((0, 0, 1))).normalized()
bpy.ops.mesh.primitive_cube_add(size=1, location=CRACK); cr = bpy.context.object; cr.scale = (0.9, 0.06, 0.2)
cr.rotation_euler = (0, 0, math.atan2(_tan.y, _tan.x)); cr.data.materials.append(mat('crack', (0.002, 0.002, 0.002), rough=1.0))
for k in range(26):
    base = CRACK + _tan * random.uniform(-0.4, 0.4) + NOR * 0.02
    L_ = random.uniform(0.6, 1.3); cx_ = bpy.data.curves.new(f'tw{k}', 'CURVE'); cx_.dimensions = '3D'; cx_.bevel_depth = random.uniform(0.012, 0.02)
    cx_.bevel_resolution = 2; sp = cx_.splines.new('BEZIER'); sp.bezier_points.add(2)
    d = (NOR * 0.8 + OUTW * 0.3 + _tan * random.uniform(-0.5, 0.5)).normalized()
    pts = [base, base + d * L_ * 0.5 + Vector((0, 0, 0.08)), base + d * L_ + Vector((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), random.uniform(-0.05, 0.2)))]
    for p, co in zip(sp.bezier_points, pts):
        p.co = co; p.handle_left_type = p.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(f'tw{k}', cx_); S.collection.objects.link(o); o.data.materials.append(M_TUBE)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.028, location=pts[-1]); pl = bpy.context.object; pl.scale = (1, 1, 2.2); pl.data.materials.append(M_PLUME)

# seabed
bpy.ops.mesh.primitive_grid_add(x_subdivisions=220, y_subdivisions=180, size=1, location=(19, 3, -0.3)); fl = bpy.context.object
fl.scale = (260, 220, 1); bpy.ops.object.transform_apply(scale=True)
t = bpy.data.textures.new('fl', 'CLOUDS'); t.noise_scale = 6; dm = fl.modifiers.new('d', 'DISPLACE'); dm.texture = t; dm.strength = 0.6
fl.data.materials.append(M_SED); bpy.ops.object.shade_smooth()

# ROV (stylised, labelled reconstruction)
rov = bpy.data.objects.new('ROVROOT', None); S.collection.objects.link(rov)
def box(name, size, loc, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.name = name; o.scale = size; o.data.materials.append(m)
    md = o.modifiers.new('bev', 'BEVEL'); md.width = 0.08; md.segments = 2; o.parent = rov; return o
box('rov', (2.6, 1.7, 1.2), (0, 0, 0), M_ROV); box('rovy', (2.7, 1.8, 0.5), (0, 0, 0.85), M_ROVY)
lamps = []
for k, y in enumerate((-0.6, 0.6)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.14, depth=0.18, location=(1.35, y, -0.45), rotation=(0, math.pi / 2, 0))
    g = bpy.context.object; g.data.materials.append(M_LAMP); g.parent = rov
    bpy.ops.object.light_add(type='SPOT', location=(1.5, y, -0.45)); s_ = bpy.context.object; s_.parent = rov
    s_.data.energy = 9000; s_.data.spot_size = math.radians(55); s_.data.spot_blend = 0.6; s_.data.color = (1.0, 0.95, 0.86)
    s_.rotation_euler = (0, math.radians(90 + 35), 0); lamps.append(s_)

# marine snow, water volume, world
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.02); sn = bpy.context.object; sn.data.materials.append(M_SNOW); sn.location = (0, 0, -999)
def snow(n, x0, x1, y0, y1, z0, z1, smax=1.6):
    for _ in range(n):
        o = bpy.data.objects.new('s', sn.data); o.location = (random.uniform(x0, x1), random.uniform(y0, y1), random.uniform(z0, z1))
        s_ = random.uniform(0.5, smax); o.scale = (s_, s_, s_); S.collection.objects.link(o)
if SHOT == 'pair': snow(2200, -30, 70, -40, 40, 0.5, 30, 3.0)
elif SHOT != 'sonar': snow(1800, -20, 20, -22, 16, 0.3, 26, 1.0 if SHOT == 'worms' else 1.5)
if SHOT != 'sonar':
    bpy.ops.mesh.primitive_cube_add(size=1, location=(19, 3, 15)); vol = bpy.context.object; vol.scale = (280, 240, 32)
    vm = bpy.data.materials.new('water'); vm.use_nodes = True; N = vm.node_tree.nodes; N.remove(N['Principled BSDF'])
    pv = N.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = (0.30, 0.55, 0.62, 1)
    pv.inputs['Density'].default_value = 0.012 if SHOT == 'pair' else (0.018 if SHOT == 'descent' else 0.03)
    pv.inputs['Anisotropy'].default_value = 0.6; pv.inputs['Absorption Color'].default_value = (0.22, 0.5, 0.6, 1)
    vm.node_tree.links.new(pv.outputs['Volume'], N['Material Output'].inputs['Volume']); vol.data.materials.append(vm)
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True; W.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0.004, 0.008, 1)
bpy.ops.object.camera_add(); cam = bpy.context.object; S.camera = cam; cam.data.lens = 20; cam.data.clip_end = 600

def look(o, target):
    d = Vector(target) - o.location; o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
def lerp(a, b, u): return [a[i] + (b[i] - a[i]) * u for i in range(3)]
def ease(u): return u * u * (3 - 2 * u)

if SHOT == 'sonar':
    # top-down view with a very low sun from the side: bright faces toward the "sonar", long shadows (a sidescan-style look)
    for o in list(S.objects):
        if o.name.startswith(('rov', 'lampg')) or o == rov or o.parent == rov: o.hide_render = True
    M_ECHO = mat('echo', (0.55, 0.52, 0.46), rough=0.6)        # strong acoustic return: the lilies show bright, as hard targets do on sidescan
    for o in S.objects:
        if o.type == 'MESH' and o.active_material == M_ASP: o.data.materials[0] = M_ECHO
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 78; cam.location = (19, 3, 80); cam.rotation_euler = (0, 0, math.radians(90))
    bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object; sun.data.energy = 6; sun.data.angle = math.radians(1)
    sun.rotation_euler = (math.radians(80), 0, math.radians(-90))
    NF = 1
S.render.engine = 'CYCLES'; cy = S.cycles; cy.device = 'CPU'; cy.samples = 16 if SHOT == 'sonar' else 12; cy.use_denoising = True
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 1; cy.volume_bounces = 0; cy.volume_step_rate = 4.0
S.render.resolution_x, S.render.resolution_y = (900, 1600) if SHOT == 'sonar' else (450, 800)
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 92
os.makedirs(OUTD, exist_ok=True)
L1 = (0, 0, 1.2)
# shot paths: (cam0, cam1, target0, target1, rov0, rov1)   rov None -> the lamps ride on the camera (the robot's point of view)
P = {
 'sonar':   ((19, 3, 80), (19, 3, 80), (19, 3, 0), (19, 3, 0), None, None),
 'descent': ((-9.0, -15.0, 22.0), (-7.5, -12.5, 9.0), (3.0, 2.0, -1.0), (0.4, 0.0, 2.0), None, None),           # dropping down onto lily #1
 'reveal':  ((10.0, -6.8, 5.0), (5.0, -11.0, 4.6), (2.0, 3.0, 2.4), (-2.0, -0.4, 2.0), None, None),           # lamp pan across the petals
 'worms':   (tuple(CRACK + OUTW * 3.2 + Vector((0, 0, 1.6))), tuple(CRACK + OUTW * 2.3 + Vector((0, 0, 1.1))), tuple(CRACK + Vector((0, 0, 0.5))), tuple(CRACK + Vector((0, 0, 0.45))), None, None),       # into the crack with tube worms
 'pair':    ((7, -40, 9), (12, -42, 7.5), (14, 2, 1.5), (17, 2, 1.5), (2, -4, 9.0), (8, -2, 8.5)),        # wide: both lilies, ROV in frame
}
c0, c1, t0, t1, r0, r1 = P[SHOT]
if SHOT != 'sonar':
    if r0 is None:
        rov.hide_render = True
        for ch in rov.children: ch.hide_render = True
        for k, y in enumerate((-0.7, 0.7)):
            bpy.ops.object.light_add(type='SPOT'); s_ = bpy.context.object; s_.parent = cam; s_.location = (y, -0.5, 0.15)
            s_.rotation_euler = (math.radians(-3), 0, 0); s_.data.energy = {'worms': 500, 'reveal': 1400, 'descent': 6000}[SHOT]; s_.data.spot_size = math.radians(50); s_.data.spot_blend = 0.65
            s_.data.color = (1.0, 0.95, 0.86); s_.data.shadow_soft_size = 0.2
        cam.data.lens = 20 if SHOT != 'worms' else 28
    else:
        bpy.ops.object.light_add(type='AREA', location=(10, -40, 40)); fill = bpy.context.object; fill.data.energy = 30000; fill.data.size = 60
        fill.data.color = (0.45, 0.65, 0.85); fill.rotation_euler = (math.radians(50), 0, math.radians(-10))
ONLY = [int(x) for x in os.environ.get('ONLY', '').split(',') if x]
for f in range(NF):
    if ONLY and f not in ONLY: continue
    u = ease(f / max(1, NF - 1))
    if SHOT != 'sonar':
        cam.location = lerp(c0, c1, u); look(cam, lerp(t0, t1, u))
    if r0 is not None:
        rov.location = lerp(r0, r1, u); rov.rotation_euler = (0, math.radians(8), math.atan2(r1[1] - r0[1], r1[0] - r0[0]))
    S.render.filepath = f'{OUTD}/{f + 1:04d}.jpg'; bpy.ops.render.render(write_still=True)
    print(SHOT, f + 1, NF, flush=True)
