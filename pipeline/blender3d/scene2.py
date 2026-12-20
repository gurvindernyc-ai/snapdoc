import bpy, math, random, sys
from mathutils import Vector
MODE = sys.argv[sys.argv.index('--') + 1]          # nodules | trench
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

def mat(name, color, rough=0.8, emit=None, emit_s=0.0, spec=0.5, trans=0.0, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    if trans: b.inputs['Transmission Weight'].default_value = trans
    if alpha < 1: b.inputs['Alpha'].default_value = alpha
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = emit_s
    return m

def noisy_mat(name, c1, c2, scale=3.0, rough=0.95, bump_strength=0.4, bump_scale=18.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']; b.inputs['Roughness'].default_value = rough
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8
    r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (*c1, 1); r.color_ramp.elements[1].color = (*c2, 1)
    L.new(n.outputs['Fac'], r.inputs['Fac']); L.new(r.outputs['Color'], b.inputs['Base Color'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = bump_scale; n2.inputs['Detail'].default_value = 10
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump_strength
    L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def plane(name, size, subdiv, loc=(0, 0, 0), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=subdiv, y_subdivisions=subdiv, size=size, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; return o

def displace(o, scale, strength, depth=4):
    t = bpy.data.textures.new(o.name + str(len(o.modifiers)), 'CLOUDS'); t.noise_scale = scale; t.noise_depth = depth
    md = o.modifiers.new('d', 'DISPLACE'); md.texture = t; md.strength = strength; md.texture_coords = 'GLOBAL'

M_SNOW = mat('snow', (0.9, 0.9, 0.9), emit=(0.85, 0.9, 0.95), emit_s=0.6)
M_HULL = mat('hull', (0.88, 0.88, 0.86), rough=0.35, spec=0.6); M_STRIPE = mat('stripe', (0.85, 0.30, 0.04), rough=0.4)
M_GLASS = mat('dark', (0.02, 0.03, 0.04), rough=0.08, spec=0.9); M_LAMP = mat('lamp', (1, 1, 1), emit=(1.0, 0.95, 0.85), emit_s=40)
for m in (M_HULL, M_STRIPE, M_GLASS, M_LAMP): m.use_fake_user = True

coll_proto = bpy.data.collections.new('proto'); S.collection.children.link(coll_proto)
def to_proto(o):
    for c in o.users_collection: c.objects.unlink(o)
    coll_proto.objects.link(o); o.location = (0, 0, -500); return o

if MODE == 'nodules':
    floor = plane('floor', 90, 360); displace(floor, 8.0, 0.35); displace(floor, 0.5, 0.03)
    floor.data.materials.append(noisy_mat('ooze', (0.30, 0.25, 0.19), (0.47, 0.40, 0.31), scale=3, bump_strength=0.25))
    bpy.ops.object.shade_smooth()
    M_NOD = noisy_mat('nodule', (0.025, 0.022, 0.018), (0.13, 0.10, 0.07), scale=25, rough=0.75, bump_strength=0.9, bump_scale=60)
    protos = []
    for i in range(6):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
        o = bpy.context.object; o.scale = (random.uniform(0.8, 1.2), random.uniform(0.7, 1.0), random.uniform(0.45, 0.65))
        bpy.ops.object.transform_apply(scale=True)
        displace(o, 0.35, 0.25); displace(o, 0.08, 0.05)
        bpy.ops.object.modifier_apply(modifier=o.modifiers[0].name); bpy.ops.object.modifier_apply(modifier=o.modifiers[0].name)
        o.data.materials.append(M_NOD); bpy.ops.object.shade_smooth(); protos.append(to_proto(o))
    dg = bpy.context.evaluated_depsgraph_get()
    def ground(x, y):
        hit, loc, *_ = S.ray_cast(dg, Vector((x, y, 10)), Vector((0, 0, -1)))
        return loc.z if hit else 0.0
    n = 0
    for _ in range(24000):
        if random.random() < 0.30:
            x, y = random.uniform(-3, 5), random.uniform(-2.5, 6)
        else:
            x, y = random.uniform(-14, 14), random.uniform(-6, 22)
        if (x - 0.5) ** 2 + (y - 1.2) ** 2 < 0.55 ** 2: continue      # chamber footprint
        o = bpy.data.objects.new('n', protos[random.randrange(6)].data)
        s = random.uniform(0.03, 0.075)
        o.location = (x, y, ground(x, y) - s * 0.25); o.scale = (s, s, s)
        o.rotation_euler = (random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), random.uniform(0, 6.28))
        S.collection.objects.link(o); n += 1
    print('nodules', n)
    # benthic chamber lander: tripod frame + clear chamber + sensor pods
    M_FRAME = mat('frame', (0.75, 0.72, 0.68), rough=0.45); M_YEL = mat('float', (0.95, 0.65, 0.05), rough=0.4)
    M_CH = mat('chamber', (0.85, 0.9, 0.95), rough=0.05, trans=0.9)
    cx, cy, cz = 0.5, 1.2, ground(0.5, 1.2)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.25, depth=0.32, location=(cx, cy, cz + 0.14)); bpy.context.object.data.materials.append(M_CH)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.27, depth=0.04, location=(cx, cy, cz + 0.31)); bpy.context.object.data.materials.append(M_FRAME)
    for k in range(3):
        a = k / 3 * math.tau
        lx, ly = cx + math.cos(a) * 0.9, cy + math.sin(a) * 0.9
        d = Vector((cx - lx, cy - ly, 1.3)); L = d.length; mid = Vector((lx, ly, cz)) + d / 2
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.025, depth=L, location=mid,
                                            rotation=Vector((0, 0, 1)).rotation_difference(d.normalized()).to_euler())
        bpy.context.object.data.materials.append(M_FRAME)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, location=(cx, cy, cz + 1.45)); bpy.context.object.data.materials.append(M_YEL)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.05, depth=0.4, location=(cx + 0.18, cy, cz + 0.55)); bpy.context.object.data.materials.append(M_GLASS)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.04, depth=0.5, location=(cx - 0.15, cy + 0.1, cz + 0.6)); bpy.context.object.data.materials.append(M_STRIPE)
    # a few glass-sponge stalks for life
    M_SP = mat('sponge', (0.85, 0.83, 0.75), rough=0.5)
    for _ in range(14):
        x, y = random.uniform(-6, 8), random.uniform(2, 16)
        h = random.uniform(0.3, 0.8); z = ground(x, y)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.006, depth=h, location=(x, y, z + h / 2)); bpy.context.object.data.materials.append(M_SP)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, location=(x, y, z + h)); o = bpy.context.object; o.scale = (1, 1, 1.6); o.data.materials.append(M_SP)
else:
    floor = plane('floor', 70, 320); displace(floor, 5.0, 0.6); displace(floor, 0.5, 0.05)
    floor.data.materials.append(noisy_mat('sed', (0.26, 0.25, 0.23), (0.48, 0.46, 0.42), scale=3, bump_strength=0.3))
    bpy.ops.object.shade_smooth()
    M_ROCK = noisy_mat('rock', (0.07, 0.07, 0.07), (0.22, 0.21, 0.20), scale=1.2, bump_strength=0.8, bump_scale=6)
    for side, y in ((-1, -12), (1, 14)):
        w = plane('wall%d' % side, 70, 200, loc=(0, y, 8), rot=(math.radians(90 - side * 22), 0, 0))
        displace(w, 3.0, 3.0 * side); displace(w, 0.6, 0.4 * side); w.data.materials.append(M_ROCK); bpy.ops.object.shade_smooth()
    dg = bpy.context.evaluated_depsgraph_get()
    def ground(x, y):
        hit, loc, *_ = S.ray_cast(dg, Vector((x, y, 10)), Vector((0, 0, -1)))
        return loc.z if hit else 0.0
    # the bag: crumpled thin sheet with two handle loops
    M_BAG = mat('bag', (0.82, 0.85, 0.86), rough=0.3, trans=0.6, spec=0.7)
    bx, by = 0.3, 0.8; bz = ground(bx, by)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=120, y_subdivisions=160, size=1, location=(bx, by, bz + 0.06))
    bag = bpy.context.object; bag.scale = (0.34, 0.48, 1); bag.rotation_euler = (0.04, -0.03, 0.5)
    t = bpy.data.textures.new('crumple', 'VORONOI'); t.noise_scale = 0.04
    md = bag.modifiers.new('c', 'DISPLACE'); md.texture = t; md.strength = 0.03; md.texture_coords = 'GLOBAL'
    t2 = bpy.data.textures.new('fold', 'CLOUDS'); t2.noise_scale = 0.12
    md2 = bag.modifiers.new('f', 'DISPLACE'); md2.texture = t2; md2.strength = 0.11
    sol = bag.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.0015; md2.texture_coords = 'GLOBAL'
    bag.data.materials.append(M_BAG); bpy.ops.object.shade_smooth()
    import mathutils
    rz = mathutils.Matrix.Rotation(0.5, 3, 'Z')
    for hx in (-0.09, 0.09):
        off = rz @ Vector((hx, 0.27, 0))
        bpy.ops.mesh.primitive_torus_add(major_radius=0.065, minor_radius=0.006, location=(bx + off.x, by + off.y, bz + 0.07), rotation=(0.35, 0.0, 0.5))
        bpy.context.object.data.materials.append(M_BAG)
    # sparse life: a few sea cucumbers and amphipods
    M_HOLO = mat('holo', (0.62, 0.42, 0.40), rough=0.5)
    for _ in range(6):
        x, y = random.uniform(-4, 5), random.uniform(1.5, 9)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1, location=(x, y, ground(x, y) + 0.03))
        o = bpy.context.object; o.scale = (0.12, 0.045, 0.035); o.rotation_euler = (0, 0, random.uniform(0, 6.28)); o.data.materials.append(M_HOLO)

# shared: marine snow, water, world, render
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.006); sn = bpy.context.object; sn.data.materials.append(M_SNOW); to_proto(sn)
for _ in range(3000):
    o = bpy.data.objects.new('s', sn.data); o.location = (random.uniform(-12, 12), random.uniform(-10, 12), random.uniform(0.2, 8))
    sc = random.uniform(0.5, 1.8); o.scale = (sc, sc, sc); S.collection.objects.link(o)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 8)); vol = bpy.context.object; vol.scale = (80, 70, 22)
vm = bpy.data.materials.new('water'); vm.use_nodes = True; N = vm.node_tree.nodes; N.remove(N['Principled BSDF'])
pv = N.new('ShaderNodeVolumePrincipled')
pv.inputs['Color'].default_value = (0.35, 0.62, 0.70, 1); pv.inputs['Density'].default_value = 0.035
pv.inputs['Anisotropy'].default_value = 0.55; pv.inputs['Absorption Color'].default_value = (0.25, 0.55, 0.65, 1)
vm.node_tree.links.new(pv.outputs['Volume'], N['Material Output'].inputs['Volume']); vol.data.materials.append(vm)
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True
W.node_tree.nodes['Background'].inputs['Color'].default_value = (0.0, 0.010, 0.018, 1)
S.render.engine = 'CYCLES'; cy = S.cycles; cy.device = 'CPU'; cy.samples = 32; cy.use_denoising = True
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 1; cy.transmission_bounces = 3; cy.volume_bounces = 0
cy.volume_step_rate = 2.0; cy.use_light_tree = True
S.render.resolution_x, S.render.resolution_y = 1080, 1920
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
bpy.ops.object.camera_add(); S.camera = bpy.context.object
bpy.ops.wm.save_as_mainfile(filepath=f'/home/claude/s3d/{MODE}.blend'); print('saved', MODE)
