# Hadal trench seep colony — procedural Blender scene (Cycles)
import bpy, math, random, sys
from mathutils import Vector, Euler

random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.unit_settings.system = 'METRIC'

def mat(name, color, rough=0.8, sss=0.0, sss_col=None, emit=None, emit_s=0.0, bump=None, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss
        b.inputs['Subsurface Radius'].default_value = sss_col or (1.0, 0.3, 0.2)
        b.inputs['Subsurface Scale'].default_value = 0.01
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = emit_s
    return m

def noisy_mat(name, c1, c2, scale=3.0, rough=0.95, bump_strength=0.4, bump_scale=18.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N['Principled BSDF']; b.inputs['Roughness'].default_value = rough
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8
    r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (*c1, 1); r.color_ramp.elements[1].color = (*c2, 1)
    L.new(n.outputs['Fac'], r.inputs['Fac']); L.new(r.outputs['Color'], b.inputs['Base Color'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = bump_scale; n2.inputs['Detail'].default_value = 10
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump_strength
    L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

M_SED = noisy_mat('sediment', (0.17, 0.16, 0.14), (0.36, 0.34, 0.29), scale=2.5)
M_ROCK = noisy_mat('rock', (0.08, 0.08, 0.08), (0.24, 0.23, 0.21), scale=1.2, bump_strength=0.8, bump_scale=6)
M_MAT = noisy_mat('bactmat', (0.30, 0.27, 0.17), (0.62, 0.57, 0.40), scale=6, rough=0.8, bump_strength=0.2)
M_TUBE = mat('tube', (0.50, 0.43, 0.32), rough=0.55, sss=0.15, sss_col=(0.9, 0.8, 0.6))
M_PLUME = mat('plume', (0.70, 0.02, 0.02), rough=0.35, sss=0.6, sss_col=(1.0, 0.15, 0.1))
M_CLAM = noisy_mat('clam', (0.42, 0.38, 0.30), (0.66, 0.62, 0.52), scale=40, rough=0.5, bump_strength=0.3, bump_scale=120)
M_HULL = mat('hull', (0.88, 0.88, 0.86), rough=0.35, spec=0.6)
M_STRIPE = mat('stripe', (0.85, 0.30, 0.04), rough=0.4)
M_GLASS = mat('dark', (0.02, 0.03, 0.04), rough=0.08, spec=0.9)
M_LAMP = mat('lamp', (1, 1, 1), emit=(1.0, 0.95, 0.85), emit_s=40)
M_SNOW = mat('snow', (0.9, 0.9, 0.9), emit=(0.85, 0.9, 0.95), emit_s=0.6)

# ---------- terrain ----------
def plane(name, size, subdiv, loc=(0, 0, 0), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=subdiv, y_subdivisions=subdiv, size=size, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name
    return o

def displace(o, tex_type, scale, strength, depth=4, mid=0.5):
    t = bpy.data.textures.new(o.name + '_t' + str(len(o.modifiers)), tex_type)
    if tex_type == 'CLOUDS':
        t.noise_scale = scale; t.noise_depth = depth
    else:
        t.noise_scale = scale
    md = o.modifiers.new('d', 'DISPLACE'); md.texture = t; md.strength = strength; md.mid_level = mid
    md.texture_coords = 'GLOBAL'
    return md

floor = plane('floor', 120, 400)
displace(floor, 'CLOUDS', 6.0, 1.2); displace(floor, 'CLOUDS', 0.6, 0.12)
floor.data.materials.append(M_SED)
bpy.ops.object.shade_smooth()

for side, y in ((-1, -26), (1, 22)):
    w = plane('wall%d' % side, 90, 220, loc=(0, y, 10), rot=(math.radians(90 - side * 18), 0, 0))
    displace(w, 'CLOUDS', 4.0, 4.0 * side); displace(w, 'CLOUDS', 0.8, 0.5 * side)
    w.data.materials.append(M_ROCK)
    bpy.ops.object.shade_smooth()

# fault scarp: a low ridge of rock running through the seep zone
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.8, 0.0))
ridge = bpy.context.object; ridge.name = 'ridge'; ridge.scale = (40, 1.2, 0.9)
bpy.ops.object.modifier_add(type='SUBSURF'); ridge.modifiers[-1].levels = 5; ridge.modifiers[-1].render_levels = 5
displace(ridge, 'CLOUDS', 0.7, 0.8); ridge.data.materials.append(M_ROCK)
bpy.ops.object.shade_smooth()

# evaluated floor height lookup (ray cast down)
dg = bpy.context.evaluated_depsgraph_get()
def ground(x, y):
    hit, loc, nrm, idx, ob, mtx = S.ray_cast(dg, Vector((x, y, 20)), Vector((0, 0, -1)))
    return (loc.z, nrm) if hit else (0.0, Vector((0, 0, 1)))

# ---------- prototype meshes ----------
coll_proto = bpy.data.collections.new('proto'); S.collection.children.link(coll_proto)
def to_proto(o):
    for c in o.users_collection: c.objects.unlink(o)
    coll_proto.objects.link(o); o.hide_render = False; o.location = (0, 0, -500)
    return o

def make_worm(name, h, r, bend):
    # curved tube with a red plume
    cu = bpy.data.curves.new(name + 'c', 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(2)
    pts = [(0, 0, 0), (bend * 0.4, 0, h * 0.5), (bend, bend * 0.3, h)]
    for p, c in zip(sp.bezier_points, pts):
        p.co = c; p.handle_left_type = p.handle_right_type = 'AUTO'
    cu.bevel_depth = r; cu.bevel_resolution = 2; cu.resolution_u = 6
    o = bpy.data.objects.new(name, cu); S.collection.objects.link(o)
    o.data.materials.append(M_TUBE)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    # plume: cluster of thin cones
    for k in range(18):
        a = k / 14 * math.tau + random.uniform(-0.2, 0.2); tilt = random.uniform(0.25, 0.9)
        ln = r * random.uniform(11, 17)
        bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=r * 0.55, radius2=r * 0.08, depth=ln,
                                        location=(bend + math.cos(a) * math.sin(tilt) * ln * 0.5, bend * 0.3 + math.sin(a) * math.sin(tilt) * ln * 0.5, h + math.cos(tilt) * ln * 0.5),
                                        rotation=(-math.sin(a) * tilt, math.cos(a) * tilt, 0))
        c = bpy.context.object; c.data.materials.append(M_PLUME)
        c.select_set(True)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.join()
    bpy.ops.object.shade_smooth()
    return to_proto(o)

WORMS = [make_worm('worm%d' % i, h=random.uniform(0.22, 0.55), r=random.uniform(0.0035, 0.006),
                   bend=random.uniform(-0.10, 0.10)) for i in range(8)]

def make_clam(name):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1)
    o = bpy.context.object; o.name = name; o.scale = (0.05, 0.028, 0.018)
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(M_CLAM); bpy.ops.object.shade_smooth()
    return to_proto(o)
CLAM = make_clam('clam')

def make_snow():
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.006)
    o = bpy.context.object; o.name = 'snow'; o.data.materials.append(M_SNOW)
    return to_proto(o)
SNOW = make_snow()

# ---------- scatter with linked instances via a single mesh of points + instancing ----------
def scatter(name, protos, positions):
    """positions: list of (loc, rot_z, scale, normal). Builds per-proto vertex clouds instanced by verts."""
    groups = {}
    for loc, rz, sc, nrm, pi in positions:
        groups.setdefault(pi, []).append((loc, rz, sc, nrm))
    for pi, items in groups.items():
        proto = protos[pi]
        for (loc, rz, sc, nrm) in items:
            inst = bpy.data.objects.new(name, proto.data)
            inst.location = loc
            tilt = Vector((0, 0, 1)).rotation_difference(nrm.lerp(Vector((0, 0, 1)), 0.5)).to_euler()
            inst.rotation_euler = (tilt.x + random.uniform(-0.15, 0.15), tilt.y + random.uniform(-0.15, 0.15), rz)
            inst.scale = (sc, sc, sc)
            S.collection.objects.link(inst)

# seep patches along the fault (y ~ 0..1)
patches = []
for i in range(46):
    x = random.uniform(-26, 26)
    y = 0.6 + math.sin(x * 0.35) * 0.8 + random.uniform(-0.9, 0.5)
    patches.append((x, y, random.uniform(0.6, 2.2)))
patches += [(0.5, 0.2, 2.6), (-2.2, 0.9, 2.0), (2.8, 0.1, 1.8)]   # hero patches near origin
CLAMBED = (-7.0, -2.5, 1.6)

pos_w, pos_c = [], []
for (px, py, pr) in patches:
    dens_w = int(pr * pr * 85); dens_c = int(pr * pr * 40)
    for _ in range(dens_w):
        a = random.uniform(0, math.tau); d = pr * math.sqrt(random.random()) ** 1.2
        x, y = px + math.cos(a) * d, py + math.sin(a) * d * 0.6
        z, nrm = ground(x, y)
        pos_w.append((Vector((x, y, z - 0.01)), random.uniform(0, math.tau), random.uniform(0.7, 1.35), nrm, random.randrange(len(WORMS))))
    for _ in range(dens_c):
        a = random.uniform(0, math.tau); d = pr * 1.15 * math.sqrt(random.random())
        x, y = px + math.cos(a) * d, py + math.sin(a) * d * 0.6
        z, nrm = ground(x, y)
        pos_c.append((Vector((x, y, z - 0.004)), random.uniform(0, math.tau), random.uniform(0.7, 1.3), nrm, 0))
    # bacterial mat disc under the patch
    bpy.ops.mesh.primitive_circle_add(vertices=40, radius=pr * 1.3, fill_type='NGON', location=(px, py, 0))
    mo = bpy.context.object; mo.scale = (1, 0.65, 1)
    sw = mo.modifiers.new('sw', 'SHRINKWRAP'); sw.target = floor; sw.wrap_method = 'PROJECT'; sw.use_project_z = True
    sw.use_negative_direction = True; sw.use_positive_direction = True; sw.offset = 0.004
    bpy.ops.object.modifier_add(type='SUBSURF'); mo.modifiers[-1].levels = 2; mo.modifiers[-1].render_levels = 3
    mo.modifiers.move(len(mo.modifiers) - 1, 0)
    mo.data.materials.append(M_MAT)

px, py, pr = CLAMBED
for _ in range(900):
    a = random.uniform(0, math.tau); d = pr * math.sqrt(random.random())
    x, y = px + math.cos(a) * d, py + math.sin(a) * d * 0.7
    z, nrm = ground(x, y)
    pos_c.append((Vector((x, y, z - 0.004)), random.uniform(0, math.tau), random.uniform(0.7, 1.4), nrm, 0))
for _ in range(60):
    a = random.uniform(0, math.tau); d = pr * math.sqrt(random.random())
    x, y = px + math.cos(a) * d, py + math.sin(a) * d * 0.7
    z, nrm = ground(x, y)
    pos_w.append((Vector((x, y, z - 0.01)), random.uniform(0, math.tau), random.uniform(0.7, 1.2), nrm, random.randrange(len(WORMS))))
print('worms', len(pos_w), 'clams', len(pos_c))
scatter('w', WORMS, pos_w)
scatter('c', [CLAM], pos_c)

# marine snow in the water column
pos_s = []
for _ in range(3500):
    pos_s.append((Vector((random.uniform(-14, 14), random.uniform(-12, 8), random.uniform(0.2, 9))), 0, random.uniform(0.5, 1.8), Vector((0, 0, 1)), 0))
scatter('s', [SNOW], pos_s)

# ---------- submersible ----------
def submersible(loc, rot_z):
    parts = []
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(0, 0, 0))
    hull = bpy.context.object; hull.scale = (3.6, 1.4, 1.35); hull.data.materials.append(M_HULL); parts.append(hull)
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.3, 0, 1.25)); fin = bpy.context.object
    fin.scale = (3.4, 0.12, 0.35); fin.data.materials.append(M_STRIPE); parts.append(fin)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.55, location=(3.25, 0, -0.15))
    win = bpy.context.object; win.data.materials.append(M_GLASS); parts.append(win)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -1.25)); skid = bpy.context.object
    skid.scale = (4.6, 1.6, 0.12); skid.data.materials.append(M_STRIPE); parts.append(skid)
    for sy in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.14, depth=0.25, location=(3.0, sy * 0.95, -0.75), rotation=(0, math.radians(70), 0))
        lp = bpy.context.object; lp.data.materials.append(M_LAMP); parts.append(lp)
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.08, depth=1.6, location=(-3.9, sy * 0.9, 0.0), rotation=(0, math.radians(90), 0))
        th = bpy.context.object; th.data.materials.append(M_GLASS); parts.append(th)
    # manipulator arm
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.07, depth=1.4, location=(3.4, -0.7, -1.0), rotation=(0, math.radians(120), 0))
    arm = bpy.context.object; arm.data.materials.append(M_GLASS); parts.append(arm)
    for p in parts: p.select_set(True)
    bpy.context.view_layer.objects.active = hull
    bpy.ops.object.join()
    sub = bpy.context.object; sub.name = 'sub'
    sub.location = loc; sub.rotation_euler = (0, math.radians(-6), rot_z)
    return sub

SUB = None
def add_sub(loc, rot_z, lights=True):
    global SUB
    SUB = submersible(loc, rot_z)
    if lights:
        for sy in (-1, 1):
            off = Euler((0, math.radians(-6), rot_z)).to_matrix() @ Vector((3.1, sy * 0.95, -0.8))
            bpy.ops.object.light_add(type='SPOT', location=Vector(loc) + off)
            L = bpy.context.object; L.data.energy = 9000; L.data.spot_size = math.radians(58); L.data.spot_blend = 0.6
            L.data.color = (1.0, 0.95, 0.86); L.data.shadow_soft_size = 0.12
            fwd = Euler((0, math.radians(-6), rot_z)).to_matrix() @ Vector((1, sy * 0.08, -0.62))
            L.rotation_euler = Vector((0, 0, -1)).rotation_difference(fwd.normalized()).to_euler()
    return SUB

def spot(loc, target, energy=6000, size=55, color=(1.0, 0.95, 0.86)):
    bpy.ops.object.light_add(type='SPOT', location=loc)
    L = bpy.context.object; L.data.energy = energy; L.data.spot_size = math.radians(size); L.data.spot_blend = 0.7
    L.data.color = color; L.data.shadow_soft_size = 0.15
    d = (Vector(target) - Vector(loc)).normalized()
    L.rotation_euler = Vector((0, 0, -1)).rotation_difference(d).to_euler()
    return L

# ---------- water volume + world ----------
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -2, 8))
vol = bpy.context.object; vol.name = 'water'; vol.scale = (80, 70, 22)
vm = bpy.data.materials.new('water'); vm.use_nodes = True
N = vm.node_tree.nodes; N.remove(N['Principled BSDF'])
pv = N.new('ShaderNodeVolumePrincipled')
pv.inputs['Color'].default_value = (0.35, 0.62, 0.70, 1)
pv.inputs['Density'].default_value = 0.035
pv.inputs['Anisotropy'].default_value = 0.55
pv.inputs['Absorption Color'].default_value = (0.25, 0.55, 0.65, 1)
vm.node_tree.links.new(pv.outputs['Volume'], N['Material Output'].inputs['Volume'])
vol.data.materials.append(vm)

W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True
W.node_tree.nodes['Background'].inputs['Color'].default_value = (0.0, 0.010, 0.018, 1)
W.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0

# ---------- render settings ----------
S.render.engine = 'CYCLES'
cy = S.cycles; cy.device = 'CPU'; cy.samples = 96; cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 1; cy.transmission_bounces = 2; cy.volume_bounces = 0
cy.volume_step_rate = 2.0; cy.volume_max_steps = 256; cy.use_light_tree = True
S.render.resolution_x, S.render.resolution_y = 1080, 1920
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
S.view_settings.exposure = 0.0
S.render.film_transparent = False

bpy.ops.object.camera_add(); CAM = bpy.context.object; S.camera = CAM
CAM.data.lens = 28; CAM.data.sensor_width = 36
CAM.data.dof.use_dof = False

def aim(cam, loc, target, lens=28, focus=None, fstop=2.8, roll=0):
    cam.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    q = d.to_track_quat('-Z', 'Y'); e = q.to_euler(); e.rotate_axis('Z', math.radians(roll)); cam.rotation_euler = e
    cam.data.lens = lens
    if focus:
        cam.data.dof.use_dof = True; cam.data.dof.focus_distance = focus; cam.data.dof.aperture_fstop = fstop
    else:
        cam.data.dof.use_dof = False

for _m in (M_HULL, M_STRIPE, M_GLASS, M_LAMP): _m.use_fake_user = True
bpy.ops.wm.save_as_mainfile(filepath='/home/claude/blend/hadal_base.blend')
print('saved')
