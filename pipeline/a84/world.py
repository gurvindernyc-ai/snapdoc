# Builds two Blender worlds for the A-84 documentary: 'seafloor' (under-shelf community) and 'shelf' (ice shelf + iceberg above water)
import bpy, math, random, sys
from mathutils import Vector, Euler
MODE = sys.argv[sys.argv.index('--') + 1]
random.seed(84)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

def mat(name, color, rough=0.8, sss=0.0, emit=None, emit_s=0.0, trans=0.0, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Scale'].default_value = 0.02
    if trans: b.inputs['Transmission Weight'].default_value = trans
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = emit_s
    return m

def noisy(name, c1, c2, scale=3.0, rough=0.9, bump=0.4, bscale=18.0, sss=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']; b.inputs['Roughness'].default_value = rough
    if sss: b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Scale'].default_value = 0.02
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8
    r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (*c1, 1); r.color_ramp.elements[1].color = (*c2, 1)
    L.new(n.outputs['Fac'], r.inputs['Fac']); L.new(r.outputs['Color'], b.inputs['Base Color'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = bscale; n2.inputs['Detail'].default_value = 10
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
    L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def sponge_mat(name, c1, c2):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.95; b.inputs['Subsurface Weight'].default_value = 0.12; b.inputs['Subsurface Scale'].default_value = 0.02
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 9; n.inputs['Detail'].default_value = 8
    v = N.new('ShaderNodeTexVoronoi'); v.inputs['Scale'].default_value = 110
    r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (*c1, 1); r.color_ramp.elements[1].color = (*c2, 1)
    L.new(n.outputs['Fac'], r.inputs['Fac'])
    pr = N.new('ShaderNodeMapRange'); pr.inputs['From Min'].default_value = 0.0; pr.inputs['From Max'].default_value = 0.18
    L.new(v.outputs['Distance'], pr.inputs['Value'])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.inputs['B'].default_value = (0.08, 0.06, 0.04, 1)
    inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(pr.outputs[0], inv.inputs[1])
    L.new(inv.outputs[0], mix.inputs['Factor']); L.new(r.outputs['Color'], mix.inputs['A']); L.new(mix.outputs['Result'], b.inputs['Base Color'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 1.0; bp.inputs['Distance'].default_value = 0.01
    L.new(pr.outputs[0], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def displace(o, scale, strength, depth=4, kind='CLOUDS'):
    t = bpy.data.textures.new(o.name + str(len(o.modifiers)), kind)
    if kind == 'CLOUDS': t.noise_depth = depth
    t.noise_scale = scale
    md = o.modifiers.new('d', 'DISPLACE'); md.texture = t; md.strength = strength; md.texture_coords = 'GLOBAL'
    return md

def grid(name, size, sub, loc=(0, 0, 0), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=sub, y_subdivisions=sub, size=size, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; return o

M_HULL = mat('hull', (0.88, 0.88, 0.86), rough=0.35, spec=0.6); M_STRIPE = mat('stripe', (0.85, 0.30, 0.04), rough=0.4)
M_GLASS = mat('dark', (0.02, 0.03, 0.04), rough=0.08, spec=0.9); M_LAMP = mat('lamp', (1, 1, 1), emit=(1.0, 0.95, 0.85), emit_s=40)
for m in (M_HULL, M_STRIPE, M_GLASS, M_LAMP): m.use_fake_user = True

proto = bpy.data.collections.new('proto'); S.collection.children.link(proto)
def to_proto(o):
    for c in o.users_collection: c.objects.unlink(o)
    proto.objects.link(o); o.location = (0, 0, -500); return o

def join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join()
    o = bpy.context.object; o.name = name; return o

if MODE == 'seafloor':
    floor = grid('floor', 60, 300); displace(floor, 5.0, 0.6); displace(floor, 0.4, 0.06)
    floor.data.materials.append(noisy('gravel', (0.16, 0.15, 0.14), (0.34, 0.32, 0.29), scale=6, bump=0.7, bscale=60))
    bpy.ops.object.shade_smooth()
    dg = bpy.context.evaluated_depsgraph_get()
    def ground(x, y):
        hit, loc, nrm, *_ = S.ray_cast(dg, Vector((x, y, 10)), Vector((0, 0, -1)))
        return (loc.z if hit else 0.0)
    # dropstones
    M_ROCK = noisy('rock', (0.10, 0.10, 0.10), (0.28, 0.27, 0.25), scale=2, bump=0.8, bscale=8)
    rocks = []
    for i in range(5):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1); o = bpy.context.object
        displace(o, 0.6, 0.35); o.data.materials.append(M_ROCK); bpy.ops.object.shade_smooth(); rocks.append(to_proto(o))
    # vase / barrel sponges (revolved profile)
    M_SP1 = sponge_mat('sponge1', (0.42, 0.37, 0.26), (0.78, 0.72, 0.55))
    M_SP2 = sponge_mat('sponge2', (0.55, 0.38, 0.22), (0.86, 0.68, 0.45))
    sponges = []
    for i, (h, r, m) in enumerate(((0.55, 0.22, M_SP1), (0.8, 0.28, M_SP1), (0.4, 0.3, M_SP2), (1.0, 0.25, M_SP2))):
        bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=r, depth=h, end_fill_type='NOTHING', location=(0, 0, h / 2))
        o = bpy.context.object
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=10); bpy.ops.object.mode_set(mode='OBJECT')
        for v in o.data.vertices:
            z = (v.co.z + h / 2) / h; k = 0.55 + 0.65 * max(math.sin(min(max(z, 0), 1) * 2.4), 0) ** 0.8
            v.co.x *= k; v.co.y *= k
        sol = o.modifiers.new('s', 'SOLIDIFY'); sol.thickness = r * 0.18
        sub = o.modifiers.new('ss', 'SUBSURF'); sub.levels = 1; sub.render_levels = 2
        displace(o, 0.12, 0.05); displace(o, 0.03, 0.012)
        o.data.materials.append(m); bpy.ops.object.shade_smooth(); sponges.append(to_proto(o))
    # glass sponge stalks
    M_GL = mat('glass_sponge', (0.86, 0.86, 0.82), rough=0.5, sss=0.3)
    # branching soft corals
    M_CO1 = mat('coral_o', (0.85, 0.35, 0.18), rough=0.6, sss=0.5); M_CO2 = mat('coral_p', (0.80, 0.42, 0.55), rough=0.6, sss=0.5)
    corals = []
    for ci, m in enumerate((M_CO1, M_CO2, M_CO1)):
        parts = []
        def branch(p, d, l, r, depth):
            end = p + d * l
            mid = (p + end) / 2
            bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=r, depth=l, location=mid, rotation=Vector((0, 0, 1)).rotation_difference(d).to_euler())
            parts.append(bpy.context.object)
            if depth > 0:
                for k in range(2 + (depth > 1)):
                    nd = (d + Vector((random.uniform(-0.8, 0.8), random.uniform(-0.8, 0.8), random.uniform(0.1, 0.6)))).normalized()
                    branch(end, nd, l * random.uniform(0.6, 0.8), r * 0.7, depth - 1)
        branch(Vector((0, 0, 0)), Vector((0, 0, 1)), 0.18, 0.025, 3)
        o = join(parts, 'coral%d' % ci); o.data.materials.append(m); bpy.ops.object.shade_smooth(); corals.append(to_proto(o))
    # anemones
    M_AN = mat('anemone', (0.95, 0.90, 0.88), rough=0.5, sss=0.6)
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.04, depth=0.06, location=(0, 0, 0.03)); parts.append(bpy.context.object)
    for k in range(20):
        a = k / 20 * 6.283
        d = Vector((math.cos(a) * 0.7, math.sin(a) * 0.7, 0.6)).normalized()
        bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=0.006, radius2=0.001, depth=0.07, location=Vector((0, 0, 0.06)) + d * 0.035,
                                        rotation=Vector((0, 0, 1)).rotation_difference(d).to_euler()); parts.append(bpy.context.object)
    anem = join(parts, 'anemone'); anem.data.materials.append(M_AN); bpy.ops.object.shade_smooth(); to_proto(anem)
    # giant sea spider (pycnogonid): small body, 8 long jointed legs
    M_SS = mat('seaspider', (0.62, 0.20, 0.10), rough=0.55, sss=0.3)
    def sea_spider(name):
        parts = []
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.012); b = bpy.context.object; b.scale = (2.2, 1, 0.8); parts.append(b)
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.006, radius2=0.002, depth=0.03, location=(0.035, 0, 0.002), rotation=(0, math.radians(90), 0)); parts.append(bpy.context.object)
        for k in range(8):
            side = 1 if k < 4 else -1; i = k % 4
            base = Vector((-0.012 + i * 0.008, side * 0.008, 0.004))
            a = math.radians(side * (55 + i * 22 - 30))
            out = Vector((math.cos(a), math.sin(a), 0))
            p1 = base + out * 0.06 + Vector((0, 0, 0.05))
            p2 = base + out * 0.13 + Vector((0, 0, -0.01))
            for (pa, pb, r) in ((base, p1, 0.0035), (p1, p2, 0.0028)):
                d = (pb - pa); bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=r, depth=d.length, location=(pa + pb) / 2,
                                                                    rotation=Vector((0, 0, 1)).rotation_difference(d.normalized()).to_euler())
                parts.append(bpy.context.object)
        o = join(parts, name); o.data.materials.append(M_SS); bpy.ops.object.shade_smooth(); return o
    hero_spider = sea_spider('hero_spider')
    sp_proto = to_proto(sea_spider('spider_p'))
    # icefish: pale translucent elongated
    M_IF = mat('icefish', (0.80, 0.83, 0.85), rough=0.3, sss=0.6, trans=0.2)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1); f = bpy.context.object; f.scale = (0.16, 0.025, 0.03)
    bpy.ops.object.transform_apply(scale=True)
    for v in f.data.vertices:
        if v.co.x < 0: v.co.y *= 1 + v.co.x * 3; v.co.z *= 1 + v.co.x * 2.5
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.035, radius2=0.0, depth=0.05, location=(-0.17, 0, 0), rotation=(0, math.radians(90), 0))
    icefish = join([f, bpy.context.object], 'icefish'); icefish.data.materials.append(M_IF); bpy.ops.object.shade_smooth(); to_proto(icefish)

    def place(proto_obj, x, y, sc, rz=None, zoff=0.0, name='i'):
        o = bpy.data.objects.new(name, proto_obj.data); o.location = (x, y, ground(x, y) + zoff)
        o.scale = (sc, sc, sc); o.rotation_euler = (random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), rz if rz is not None else random.uniform(0, 6.28))
        S.collection.objects.link(o); return o
    # community: denser near origin, fading out
    for _ in range(900):
        r = random.random() ** 0.7 * 14; a = random.uniform(0, 6.283); x, y = r * math.cos(a), r * math.sin(a) + 3
        place(rocks[random.randrange(5)], x, y, random.uniform(0.015, 0.07), zoff=-0.01)
    def clear(x, y): return (x - 0.3) ** 2 + (y - 0.6) ** 2 > 1.6 ** 2
    for _ in range(140):
        r = random.random() ** 0.8 * 11; a = random.uniform(0, 6.283); x, y = r * math.cos(a), r * math.sin(a) + 3
        if not clear(x, y): continue
        place(sponges[random.randrange(4)], x, y, random.uniform(0.35, 1.1), zoff=-0.03, name='sp')
    for _ in range(140):
        r = random.random() ** 0.8 * 11; a = random.uniform(0, 6.283); x, y = r * math.cos(a), r * math.sin(a) + 3
        if not clear(x, y): continue
        place(corals[random.randrange(3)], x, y, random.uniform(0.8, 1.6), name='co')
    for _ in range(400):
        r = random.random() ** 0.8 * 10; a = random.uniform(0, 6.283); x, y = r * math.cos(a), r * math.sin(a) + 3
        place(anem, x, y, random.uniform(0.7, 1.5), name='an')
    for _ in range(14):
        r = random.random() * 8; a = random.uniform(0, 6.283); x, y = r * math.cos(a), r * math.sin(a) + 3
        place(sp_proto, x, y, random.uniform(0.9, 1.6), zoff=0.0, name='ss')
    for _ in range(8):
        x, y = random.uniform(-5, 5), random.uniform(-1, 8)
        place(icefish, x, y, random.uniform(0.9, 1.3), zoff=0.03, name='if')
    # hero arrangement near (0, 0): a big sponge, a coral, the hero spider and a resting icefish
    hs = place(sponges[1], 1.1, 1.5, 1.4, rz=0.3, zoff=-0.03, name='hero_sponge')
    place(corals[0], -0.5, 1.2, 1.8, name='hero_coral')
    hero_spider.location = (0.0, 0.2, ground(0.0, 0.2) + 0.045); hero_spider.scale = (1.7, 1.7, 1.7); hero_spider.rotation_euler = (0, 0, 0.6)
    place(icefish, 1.4, 0.8, 1.3, rz=2.6, zoff=0.03, name='hero_icefish')
    # marine snow
    M_SNOW = mat('snow', (0.9, 0.9, 0.9), emit=(0.85, 0.9, 0.95), emit_s=0.6)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.006); sn = bpy.context.object; sn.data.materials.append(M_SNOW); to_proto(sn)
    for _ in range(2500):
        o = bpy.data.objects.new('s', sn.data); o.location = (random.uniform(-10, 10), random.uniform(-8, 14), random.uniform(0.2, 8))
        sc = random.uniform(0.5, 1.8); o.scale = (sc, sc, sc); S.collection.objects.link(o)
    W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True
else:   # shelf: above-water ice shelf + iceberg, and the ice ceiling seen from below
    M_ICE = noisy('ice', (0.78, 0.86, 0.92), (0.95, 0.97, 0.99), scale=1.5, rough=0.45, bump=0.6, bscale=4, sss=0.4)
    M_ICEB = noisy('ice_under', (0.25, 0.45, 0.55), (0.55, 0.75, 0.82), scale=2, rough=0.3, bump=0.8, bscale=3, sss=0.3)
    # shelf: big slab (x<0), iceberg: slab (x>0) that will drift
    def slab(name, x0, x1, y0, y1, top, bottom):
        bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (top + bottom) / 2))
        o = bpy.context.object; o.name = name; o.scale = (x1 - x0, y1 - y0, top - bottom)
        bpy.ops.object.transform_apply(scale=True)
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=40); bpy.ops.object.mode_set(mode='OBJECT')
        displace(o, 6.0, 4.0); displace(o, 1.2, 0.8)
        o.data.materials.append(M_ICE); o.data.materials.append(M_ICEB)
        for p in o.data.polygons:
            if p.normal.z < -0.5: p.material_index = 1
        return o
    shelf = slab('shelf', -400, -2, -300, 300, 40, -110)
    berg = slab('berg', 2, 260, -200, 200, 38, -112)
    for o in (shelf, berg):
        displace(o, 25.0, 10.0); displace(o, 3.0, 1.6)
    sea = grid('sea', 2000, 200); displace(sea, 8.0, 0.8)
    msea = bpy.data.materials.new('sea'); msea.use_nodes = True
    b = msea.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0.01, 0.03, 0.05, 1); b.inputs['Roughness'].default_value = 0.08
    sea.data.materials.append(msea)
    W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True
    sky = W.node_tree.nodes.new('ShaderNodeTexSky')
    try: sky.sky_type = 'NISHITA'
    except Exception: pass
    try: sky.sun_elevation = math.radians(12); sky.sun_rotation = math.radians(200)
    except Exception: pass
    W.node_tree.links.new(sky.outputs[0], W.node_tree.nodes['Background'].inputs['Color'])
    W.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.35
    bpy.ops.object.light_add(type='SUN', rotation=(math.radians(70), 0, math.radians(200))); bpy.context.object.data.energy = 1.6

bpy.ops.object.camera_add(); S.camera = bpy.context.object
S.render.engine = 'CYCLES'
bpy.ops.wm.save_as_mainfile(filepath=f'/home/claude/a84/{MODE}.blend'); print('saved', MODE)
