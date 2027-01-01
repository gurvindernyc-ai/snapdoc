# Hadal Stories S34 "A Robot Found a Golden Orb 2 Miles Down…" - Blender 3D shots (labelled RECONSTRUCTION in the film).
# Simplified models: a smooth gold dome a little over 10 cm wide with a torn hole near its base, stuck to a basalt cobble among
# small white glass sponges (NOAA 2023; PeerJ 22011), and the anemone Relicanthus daphneae rebuilt on top of it (pink column,
# long tapering tentacles; sizes of this individual are unknown, so they are illustrative). Usage: python3 orb3d.py -- <shot> <out_dir> [nframes]
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, noise
argv = sys.argv[sys.argv.index('--') + 1:]
SHOT, OUTD = argv[0], argv[1]; NF = int(argv[2]) if len(argv) > 2 else 28
random.seed(5)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

def mat(name, color, rough=0.8, emit=None, emit_s=0.0, metal=0.0, sss=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if sss: b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Radius'].default_value = (0.02, 0.01, 0.008)
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = emit_s
    return m
def gold_mat():
    m = bpy.data.materials.new('gold'); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Metallic'].default_value = 0.0; b.inputs['Roughness'].default_value = 0.28
    b.inputs['Coat Weight'].default_value = 0.6; b.inputs['Coat Roughness'].default_value = 0.15
    tc = N.new('ShaderNodeTexCoord'); wv = N.new('ShaderNodeTexWave'); wv.bands_direction = 'Z'; wv.inputs['Scale'].default_value = 70
    wv.inputs['Distortion'].default_value = 14; L.new(tc.outputs['Object'], wv.inputs['Vector'])
    r = N.new('ShaderNodeValToRGB'); e = r.color_ramp.elements
    e[0].position = 0.1; e[0].color = (0.70, 0.45, 0.10, 1); e[1].position = 0.95; e[1].color = (0.80, 0.56, 0.15, 1)
    L.new(wv.outputs['Fac'], r.inputs['Fac']); L.new(r.outputs['Color'], b.inputs['Base Color'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.08; bp.inputs['Distance'].default_value = 0.002
    L.new(wv.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m
M_GOLD = gold_mat()
M_HOLE = mat('hole', (0.10, 0.05, 0.01), rough=0.95)
M_ROCK = mat('rock', (0.018, 0.018, 0.02), rough=0.75)
M_SED = mat('sed', (0.17, 0.16, 0.14), rough=0.97)
M_SPONGE = mat('sponge', (0.85, 0.84, 0.80), rough=0.7, sss=0.2)
M_COL = mat('col', (0.45, 0.06, 0.16), rough=0.5, sss=0.4)
M_TEN = mat('ten', (0.75, 0.42, 0.62), rough=0.45, sss=0.5)
M_SNOW = mat('snow', (0.9, 0.9, 0.9), emit=(0.85, 0.9, 0.95), emit_s=0.5)
M_ROV = mat('rov', (0.75, 0.75, 0.72), rough=0.4)

# basalt cobble, centred at the origin; the orb sits on its upper face at ORB
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1, location=(0, 0, 0.05)); rk = bpy.context.object
rk.scale = (0.2, 0.16, 0.1); bpy.ops.object.transform_apply(scale=True)
t = bpy.data.textures.new('rk', 'VORONOI'); t.noise_scale = 0.08; dm = rk.modifiers.new('d', 'DISPLACE'); dm.texture = t; dm.strength = 0.015
rk.data.materials.append(M_ROCK); bpy.ops.object.shade_smooth()
ORB = Vector((0.01, -0.015, 0.142))
# the gold dome (~11 cm wide, ~7 cm tall), its torn hole facing the camera side
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1, location=ORB); orb = bpy.context.object
orb.scale = (0.056, 0.054, 0.038); bpy.ops.object.transform_apply(scale=True)
bm = bmesh.new(); bm.from_mesh(orb.data)
for v in bm.verts:
    if v.co.z < ORB.z: v.co.z = ORB.z - 0.004 * (1 - ((v.co.x - ORB.x) ** 2 + (v.co.y - ORB.y) ** 2) / 0.0031)   # flattened underside
    v.co += v.normal * noise.noise(v.co * 60) * 0.0015
bm.to_mesh(orb.data); bm.free(); orb.data.materials.append(M_GOLD); bpy.ops.object.shade_smooth()
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1, location=ORB + Vector((0.018, -0.045, 0.008))); hole = bpy.context.object
hole.scale = (0.016, 0.006, 0.011); hole.rotation_euler = (0.2, 0, 0.35); hole.data.materials.append(M_HOLE)
# small white glass sponges on nearby cobbles and the seafloor
for k in range(34):
    a = random.uniform(0, 2 * math.pi); r = random.uniform(0.25, 1.6)
    x, y = math.cos(a) * r, math.sin(a) * r
    if abs(x) < 0.2 and abs(y) < 0.17: continue
    h = random.uniform(0.04, 0.14)
    bpy.ops.mesh.primitive_cone_add(vertices=14, radius1=h * 0.18, radius2=h * 0.32, depth=h, location=(x, y, h / 2 - 0.02), end_fill_type='NOTHING')
    sp = bpy.context.object; sp.rotation_euler = (random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), 0)
    sd = sp.modifiers.new('s', 'SOLIDIFY'); sd.thickness = 0.004; sp.data.materials.append(M_SPONGE); bpy.ops.object.shade_smooth()
for k in range(14):
    a = random.uniform(0, 2 * math.pi); r = random.uniform(0.6, 2.2)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(math.cos(a) * r, math.sin(a) * r, 0.0)); c = bpy.context.object
    c.scale = (random.uniform(0.1, 0.3), random.uniform(0.1, 0.25), random.uniform(0.06, 0.14)); c.data.materials.append(M_ROCK)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=120, y_subdivisions=120, size=1, location=(0, 0, -0.08)); fl = bpy.context.object
fl.scale = (12, 12, 1); bpy.ops.object.transform_apply(scale=True)
t = bpy.data.textures.new('fl', 'CLOUDS'); t.noise_scale = 0.4; dm = fl.modifiers.new('d', 'DISPLACE'); dm.texture = t; dm.strength = 0.05
fl.data.materials.append(M_SED); bpy.ops.object.shade_smooth()

# the anemone, rebuilt on the base (only in the 'anemone' shot)
TENS = []
if SHOT == 'anemone':
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.05, depth=0.13, location=ORB + Vector((0, 0, 0.07))); col = bpy.context.object
    bm = bmesh.new(); bm.from_mesh(col.data)
    for v in bm.verts:
        zz = (v.co.z + 0.065) / 0.13; v.co.x *= 1 + 0.25 * zz; v.co.y *= 1 + 0.25 * zz
    bm.to_mesh(col.data); bm.free(); col.data.materials.append(M_COL); bpy.ops.object.shade_smooth()
    top = ORB + Vector((0, 0, 0.135))
    for k in range(70):
        a = 2 * math.pi * k / 70 + random.uniform(-0.05, 0.05); ring = 0.045 + 0.018 * (k % 3)
        cu = bpy.data.curves.new(f'tn{k}', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.004; cu.bevel_resolution = 2
        sp = cu.splines.new('NURBS'); npts = 8; sp.points.add(npts - 1); sp.use_endpoint_u = True; sp.order_u = 4
        tp = bpy.data.curves.new(f'tp{k}', 'CURVE'); tp.dimensions = '2D'; tsp = tp.splines.new('POLY'); tsp.points.add(1)
        tsp.points[0].co = (0, 1, 0, 1); tsp.points[1].co = (1, 0.15, 0, 1)
        tpo = bpy.data.objects.new(f'tpo{k}', tp); S.collection.objects.link(tpo); tpo.hide_render = True
        cu.taper_object = tpo
        o = bpy.data.objects.new(f'tn{k}', cu); S.collection.objects.link(o); o.data.materials.append(M_TEN)
        TENS.append((sp, a, ring, random.uniform(0.2, 0.55), random.uniform(0, 6.28), top))
def pose_tentacles(ph):
    for sp, a, ring, L_, p0, top in TENS:
        d = Vector((math.cos(a), math.sin(a), 0))
        for i, pt in enumerate(sp.points):
            u = i / (len(sp.points) - 1)
            sway = 0.06 * math.sin(ph + p0 + u * 4) * u + 0.03 * noise.noise(Vector((p0, u * 3, ph * 0.3))) * u
            pos = top + d * (ring + L_ * u * 0.8) + Vector((0, 0, (0.05 + 0.08 * (p0 % 1)) * math.sin(math.pi * u * 0.6) - (0.10 + 0.1 * (p0 % 0.7)) * u * u))
            pos += Vector((-d.y, d.x, 0)) * sway + Vector((0.04 * u * u, 0, 0))                  # a gentle current along +x
            if u > 0.85: pos += Vector((0, 0, 0.02 * math.sin(p0 * 3)))                           # coiled tips
            pt.co = (*pos, 1)

# ROV suction sampler (only in 'collect'): a hose and nozzle coming in from the upper right
if SHOT == 'collect':
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.02, depth=0.5, location=(0, 0, 0)); noz = bpy.context.object; noz.data.materials.append(M_ROV)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.03, depth=0.04, location=(0, 0, -0.25)); lip = bpy.context.object; lip.parent = noz; lip.data.materials.append(M_ROV)

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.0012); sn = bpy.context.object; sn.data.materials.append(M_SNOW); sn.location = (0, 0, -999)
for _ in range(900):
    o = bpy.data.objects.new('s', sn.data); o.location = (random.uniform(-1.5, 1.5), random.uniform(-1.5, 1.5), random.uniform(0.05, 1.5))
    s_ = random.uniform(0.5, 1.5); o.scale = (s_, s_, s_); S.collection.objects.link(o)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.0)); vol = bpy.context.object; vol.scale = (14, 14, 2.4)
vm = bpy.data.materials.new('water'); vm.use_nodes = True; N = vm.node_tree.nodes; N.remove(N['Principled BSDF'])
pv = N.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = (0.30, 0.55, 0.62, 1); pv.inputs['Density'].default_value = 0.35
pv.inputs['Anisotropy'].default_value = 0.6; pv.inputs['Absorption Color'].default_value = (0.22, 0.5, 0.6, 1)
vm.node_tree.links.new(pv.outputs['Volume'], N['Material Output'].inputs['Volume']); vol.data.materials.append(vm)
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True; W.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0.004, 0.008, 1)
bpy.ops.object.camera_add(); cam = bpy.context.object; S.camera = cam; cam.data.lens = 24; cam.data.clip_start = 0.01; cam.data.clip_end = 30
for k, y in enumerate((-0.08, 0.08)):
    bpy.ops.object.light_add(type='SPOT'); s_ = bpy.context.object; s_.parent = cam; s_.location = (y, -0.06, 0.02)
    s_.data.energy = {'close': 2.5}.get(SHOT, 6); s_.data.spot_size = math.radians(50); s_.data.spot_blend = 0.7; s_.data.color = (1.0, 0.95, 0.86); s_.data.shadow_soft_size = 0.02
def look(o, target):
    d = Vector(target) - o.location; o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
def lerp(a, b, u): return [a[i] + (b[i] - a[i]) * u for i in range(3)]
def ease(u): return u * u * (3 - 2 * u)
O = tuple(ORB)
P = {
 'find':    ((0.42, -0.60, 0.44), (0.22, -0.40, 0.32), tuple(ORB + Vector((-0.05, 0.05, -0.02))), O),   # the orb is in the light from the first frame (hook)                                      # lamp pan onto the orb
 'close':   ((0.10, -0.30, 0.34), (0.06, -0.20, 0.26), O, tuple(ORB + Vector((0.015, -0.04, 0.004)))),              # push in to the torn hole
 'collect': ((0.22, -0.40, 0.32), (0.21, -0.38, 0.31), tuple(ORB + Vector((0, 0, 0.06))), tuple(ORB + Vector((0, 0, 0.04)))),
 'anemone': ((0.50, -0.78, 0.40), (0.68, -0.56, 0.38), tuple(ORB + Vector((0.05, 0, 0.08))), tuple(ORB + Vector((0.05, 0, 0.08)))),
 'gone':    ((0.50, -0.78, 0.40), (0.68, -0.56, 0.38), tuple(ORB + Vector((0.05, 0, 0.08))), tuple(ORB + Vector((0.05, 0, 0.08)))),
}
c0, c1, t0, t1 = P[SHOT]
S.render.engine = 'CYCLES'; cy = S.cycles; cy.device = 'CPU'; cy.samples = 14; cy.use_denoising = True
cy.max_bounces = 4; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 1; cy.volume_bounces = 0; cy.volume_step_rate = 4.0
S.render.resolution_x, S.render.resolution_y = 450, 800
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 92
os.makedirs(OUTD, exist_ok=True)
ONLY = [int(x) for x in os.environ.get('ONLY', '').split(',') if x]
for f in range(NF):
    if ONLY and f not in ONLY: continue
    u = ease(f / max(1, NF - 1))
    cam.location = lerp(c0, c1, u); look(cam, lerp(t0, t1, u))
    if TENS: pose_tentacles(f * 0.35)
    if SHOT == 'collect':
        p = Vector(lerp((ORB.x + 0.12, ORB.y + 0.02, ORB.z + 0.40), (ORB.x + 0.02, ORB.y, ORB.z + 0.29), u))
        noz.location = p; noz.rotation_euler = (0, math.radians(-25), 0)
    S.render.filepath = f'{OUTD}/{f + 1:04d}.jpg'; bpy.ops.render.render(write_still=True)
    print(SHOT, f + 1, NF, flush=True)
