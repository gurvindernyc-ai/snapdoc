# Hadal Stories S32 "Why Is There a Car 5 km Under the Pacific?" - Blender 3D shots (labelled RECONSTRUCTION in the film).
# Simplified models, not measured: an aircraft carrier resting upright on the seabed, its hangar deck under the flight deck,
# the aft (#3) elevator opening the NOAA ROV used to enter the hangar (Delgado, Naval History Aug 2025), and a boxy
# 1940-41 Ford wagon: black, wood panels rotted away (Live Science 2025), shredded soft top, chrome bumper, spare tire
# on the back (NOAA image captions). Usage: python3 york3d.py -- <shot> <out_dir> [nframes]
import bpy, bmesh, math, random, sys, os
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
SHOT, OUTD = argv[0], argv[1]; NF = int(argv[2]) if len(argv) > 2 else 32
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

def mat(name, color, rough=0.8, emit=None, emit_s=0.0, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = emit_s
    return m
def rust_mat(name, c1, c2, c3, scale=6.0, bump=0.6, metal=0.25, rough=0.85):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 10; n.inputs['Roughness'].default_value = 0.65
    r = N.new('ShaderNodeValToRGB'); e = r.color_ramp.elements
    e[0].position = 0.35; e[0].color = (*c1, 1); e[1].position = 0.7; e[1].color = (*c2, 1)
    e3 = r.color_ramp.elements.new(0.52); e3.color = (*c3, 1)
    L.new(n.outputs['Fac'], r.inputs['Fac']); L.new(r.outputs['Color'], b.inputs['Base Color'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 40; n2.inputs['Detail'].default_value = 8
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
    L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m
M_HULL = rust_mat('hull', (0.08, 0.085, 0.085), (0.24, 0.11, 0.05), (0.21, 0.20, 0.18), scale=3)
M_DECK = rust_mat('deck', (0.10, 0.09, 0.08), (0.20, 0.16, 0.12), (0.16, 0.15, 0.13), scale=2, bump=0.3, metal=0.05)
M_STEEL = rust_mat('steel', (0.12, 0.12, 0.12), (0.30, 0.15, 0.07), (0.25, 0.24, 0.22), scale=10, bump=0.4)
M_CAR = rust_mat('car', (0.018, 0.018, 0.02), (0.13, 0.065, 0.03), (0.085, 0.08, 0.075), scale=7, bump=0.5, metal=0.4, rough=0.6)
M_CHROME = rust_mat('chrome', (0.55, 0.56, 0.57), (0.30, 0.18, 0.10), (0.42, 0.42, 0.42), scale=14, bump=0.2, metal=0.9, rough=0.35)
M_TIRE = rust_mat('tire', (0.03, 0.03, 0.03), (0.12, 0.11, 0.10), (0.06, 0.06, 0.06), scale=20, bump=0.3, metal=0.0, rough=0.95)
M_TOP = rust_mat('top', (0.14, 0.13, 0.11), (0.06, 0.06, 0.05), (0.22, 0.2, 0.17), scale=18, bump=0.8, metal=0.0, rough=1.0)
M_DARK = mat('dark', (0.005, 0.005, 0.006), rough=1.0)
M_SED = mat('sed', (0.13, 0.12, 0.10), rough=0.97)
M_SILT = mat('silt', (0.15, 0.14, 0.12), rough=1.0)
M_SNOW = mat('snow', (0.9, 0.9, 0.9), emit=(0.85, 0.9, 0.95), emit_s=0.5)
M_ANEM = mat('anem', (0.85, 0.75, 0.70), rough=0.6, emit=(0.5, 0.35, 0.3), emit_s=0.15)
M_ROV = mat('rov', (0.85, 0.85, 0.82), rough=0.4); M_ROVY = mat('rovy', (0.95, 0.6, 0.1), rough=0.45)
M_LAMP = mat('lamp', (1, 1, 1), emit=(1.0, 0.96, 0.88), emit_s=30)

def box(name, size, loc, m=M_HULL, rot=(0, 0, 0), bev=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m)
    if bev:
        md = o.modifiers.new('bev', 'BEVEL'); md.width = bev; md.segments = 3
    return o
def cyl(name, r, d, loc, rot, m=M_STEEL, v=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.data.materials.append(m); return o
def blob(name, scale, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.scale = scale; bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o

# ---------------- carrier (simplified; x = 0 at the stern, ~245 m long) ----------------
L, B, D = 245.0, 25.0, 14.0
def hull():
    bm = bmesh.new(); rings = []
    for k in range(41):
        x = L * k / 40; u = x / L
        half = B / 2 * (1 - max(0, (u - 0.78) / 0.22) ** 1.7 * 0.95) * (1 - 0.18 * max(0, (0.06 - u) / 0.06))
        keel = 4.0 * max(0, (u - 0.9) / 0.1) ** 2
        prof = [(-half * 0.3, keel), (-half * 0.85, keel + 1.2), (-half, D * 0.45), (-half * 1.02, D), (half * 1.02, D), (half, D * 0.45), (half * 0.85, keel + 1.2), (half * 0.3, keel)]
        rings.append([bm.verts.new((x, y, z)) for y, z in prof])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(len(a)):
            k2 = (k + 1) % len(a); bm.faces.new((a[k], a[k2], b[k2], b[k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    me = bpy.data.meshes.new('hull'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('hull', me); S.collection.objects.link(o); o.data.materials.append(M_HULL)
    t = bpy.data.textures.new('hd', 'CLOUDS'); t.noise_scale = 3; dm = o.modifiers.new('dent', 'DISPLACE'); dm.texture = t; dm.strength = 0.35
    return o
hull()
HZ0, HZ1 = D, D + 5.6           # hangar deck floor / flight-deck underside
FD = HZ1 + 0.35                 # flight deck centre
EX0, EX1, EW = 44.0, 57.0, 13.0 # aft (#3) elevator opening
# hangar floor (inside), walls with openings, beams
box('hfloor', (190, 22, 0.4), (112, 0, HZ0 - 0.2), m=M_DECK)
for side in (-1, 1):
    x = 16.0
    while x < 205:
        w = random.uniform(7, 11)
        box(f'wall{side}{x:.0f}', (w, 0.35, HZ1 - HZ0), (x + w / 2, side * 11.3, (HZ0 + HZ1) / 2), m=M_HULL); x += w + random.uniform(3.5, 6)
x = 18.0
while x < 205:
    box(f'beam{x:.0f}', (0.45, 22.6, 0.7), (x, 0, HZ1 - 0.35), m=M_STEEL); x += 5.0
for x in range(22, 205, 15):
    for y in (-7.5, 7.5):
        cyl(f'stan{x}{y}', 0.22, HZ1 - HZ0, (x, y, (HZ0 + HZ1) / 2), (0, 0, 0), v=10)
# flight deck slab with the aft elevator hole, overhanging the hull
FW = 30.0
box('fd_aft', (EX0 - 2, FW, 0.7), ((EX0 + 2) / 2, 0, FD), m=M_DECK)
box('fd_fwd', (240 - EX1, FW, 0.7), ((EX1 + 240) / 2, 0, FD), m=M_DECK)
box('fd_p', (EX1 - EX0, (FW - EW) / 2, 0.7), ((EX0 + EX1) / 2, -(EW / 2 + (FW - EW) / 4), FD), m=M_DECK)
box('fd_s', (EX1 - EX0, (FW - EW) / 2, 0.7), ((EX0 + EX1) / 2, (EW / 2 + (FW - EW) / 4), FD), m=M_DECK)
box('well_floor_debris', (EW - 1, EW - 1, 0.3), ((EX0 + EX1) / 2, 0, HZ0 + 0.15), m=M_SILT)
# island, funnel, mast (starboard)
box('island', (26, 6, 9), (128, 13.5, FD + 4.8), m=M_HULL, bev=0.3); box('island2', (14, 5, 5), (126, 13.5, FD + 11.5), m=M_HULL, bev=0.3)
box('funnel', (12, 5.5, 8), (138, 13.5, FD + 12), m=M_HULL, bev=0.6); cyl('mast', 0.35, 16, (122, 13.5, FD + 20), (0, 0.05, 0), v=10)
# debris in the elevator well and on the hangar floor
for k in range(60):
    x = random.uniform(EX0 - 4, 110); y = random.uniform(-10, 10)
    if 58 < x < 74 and -8 < y < -1.5: continue     # keep the car's bay clear
    box(f'deb{k}', (random.uniform(0.3, 2.5), random.uniform(0.2, 1.4), random.uniform(0.08, 0.5)), (x, y, HZ0 + 0.15),
        m=random.choice((M_STEEL, M_HULL)), rot=(random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(0, 3)))
# silt over the hangar floor
bpy.ops.mesh.primitive_grid_add(x_subdivisions=160, y_subdivisions=40, size=1, location=(100, 0, HZ0 + 0.02)); hs = bpy.context.object
hs.scale = (170, 21.5, 1); bpy.ops.object.transform_apply(scale=True)
t = bpy.data.textures.new('hs', 'CLOUDS'); t.noise_scale = 2.5; dm = hs.modifiers.new('d', 'DISPLACE'); dm.texture = t; dm.strength = 0.25
hs.data.materials.append(M_SILT); bpy.ops.object.shade_smooth()

# ---------------- the car (simplified 1940-41 Ford wagon, ~4.9 m) ----------------
car = []
CX, CY, CZ, CYAW = 66.0, -4.6, HZ0 + 0.05, 0.12
car.append(box('c_body', (4.5, 1.78, 0.62), (0, 0, 0.72), m=M_CAR, bev=0.18))
car.append(box('c_hood', (1.55, 1.05, 0.46), (1.55, 0, 1.12), m=M_CAR, bev=0.2))
car.append(box('c_grille', (0.12, 0.62, 0.55), (2.33, 0, 0.98), m=M_CHROME, bev=0.05))
car.append(box('c_cabin', (2.95, 1.74, 0.82), (-0.62, 0, 1.43), m=M_CAR, bev=0.1))
car.append(box('c_top', (2.9, 1.66, 0.12), (-0.62, 0, 1.88), m=M_TOP, rot=(0.02, -0.03, 0)))
for k, (x, w) in enumerate(((0.55, 0.85), (-0.45, 0.85), (-1.42, 0.8))):   # rectangular windows (dark)
    for side in (-1, 1):
        car.append(box(f'c_win{k}{side}', (w, 0.04, 0.48), (x, side * 0.885, 1.5), m=M_DARK))
for side in (-1, 1):   # split windshield
    car.append(box(f'c_ws{side}', (0.05, 0.72, 0.5), (0.86, side * 0.42, 1.5), m=M_DARK, rot=(0, -0.35, 0)))
car.append(box('c_rearwin', (0.04, 1.4, 0.46), (-2.11, 0, 1.5), m=M_DARK))
for side in (-1, 1):
    car.append(blob(f'c_ff{side}', (0.95, 0.25, 0.36), (1.45, side * 0.82, 0.74), M_CAR))
    car.append(blob(f'c_rf{side}', (0.8, 0.24, 0.34), (-1.45, side * 0.82, 0.70), M_CAR))
    car.append(blob(f'c_hl{side}', (0.16, 0.16, 0.16), (2.0, side * 0.72, 1.12), M_CHROME))
    car.append(box(f'c_trim{side}', (0.9, 0.03, 0.05), (1.5, side * 1.06, 0.9), m=M_CHROME))
    for x in (1.45, -1.45):
        car.append(cyl(f'c_wh{side}{x}', 0.36, 0.24, (x, side * 0.86, 0.34), (math.pi / 2, 0, 0), m=M_TIRE))
for x in (2.45, -2.4):
    car.append(cyl(f'c_bump{x}', 0.07, 1.95, (x, 0, 0.5), (math.pi / 2, 0, 0), m=M_CHROME, v=12))
car.append(box('c_plate', (0.03, 0.42, 0.16), (2.52, 0, 0.66), m=M_STEEL))
bpy.ops.mesh.primitive_torus_add(major_radius=0.33, minor_radius=0.11, location=(-2.28, 0, 1.0), rotation=(0, math.pi / 2, 0))
sp = bpy.context.object; sp.data.materials.append(M_TIRE); car.append(sp)
for k in range(14):   # anemones and silt patches on the car
    car.append(blob(f'c_an{k}', [random.uniform(0.04, 0.09)] * 3, (random.uniform(-2, 2), random.uniform(-0.8, 0.8), random.uniform(1.05, 1.95)), M_ANEM))
for k in range(10):
    car.append(blob(f'c_si{k}', (random.uniform(0.3, 0.7), random.uniform(0.2, 0.5), 0.05), (random.uniform(-1.8, 2.0), random.uniform(-0.6, 0.6), random.choice((1.27, 1.93))), M_SILT))
ce = bpy.data.objects.new('CAR', None); S.collection.objects.link(ce)
for o in car: o.parent = ce
ce.location = (CX, CY, CZ); ce.rotation_euler = (0.0, 0.015, CYAW)

# ---------------- seabed ----------------
bpy.ops.mesh.primitive_grid_add(x_subdivisions=200, y_subdivisions=160, size=1, location=(110, 0, 2.6)); fl = bpy.context.object
fl.scale = (520, 420, 1); bpy.ops.object.transform_apply(scale=True)
t = bpy.data.textures.new('fl', 'CLOUDS'); t.noise_scale = 18; dm = fl.modifiers.new('d', 'DISPLACE'); dm.texture = t; dm.strength = 2.4
fl.data.materials.append(M_SED); bpy.ops.object.shade_smooth()

# ---------------- ROV (stylised, labelled reconstruction) ----------------
rov = box('rov', (3.0, 1.9, 1.4), (0, 0, 0), m=M_ROV, bev=0.1); top = box('rovy', (3.1, 2.0, 0.6), (0, 0, 1.0), m=M_ROVY, bev=0.1); top.parent = rov
lamps = []
for k, y in enumerate((-0.7, 0.7)):
    l = cyl(f'lampg{k}', 0.16, 0.2, (1.55, y, -0.5), (0, math.pi / 2, 0), m=M_LAMP); l.parent = rov
    bpy.ops.object.light_add(type='SPOT', location=(1.7, y, -0.5)); s_ = bpy.context.object; s_.parent = rov
    s_.data.energy = 60000; s_.data.spot_size = math.radians(50); s_.data.spot_blend = 0.6; s_.data.color = (1.0, 0.95, 0.86)
    s_.rotation_euler = (0, math.radians(90 + 30), 0); lamps.append(s_)

# ---------------- marine snow + water + world ----------------
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.03); sn = bpy.context.object; sn.data.materials.append(M_SNOW); sn.location = (0, 0, -999)
def snow(n, x0, x1, y0, y1, z0, z1, smax=1.6):
    for _ in range(n):
        o = bpy.data.objects.new('s', sn.data); o.location = (random.uniform(x0, x1), random.uniform(y0, y1), random.uniform(z0, z1))
        s_ = random.uniform(0.5, smax); o.scale = (s_, s_, s_); S.collection.objects.link(o)
if SHOT == 'carrier': snow(2500, -90, 90, -90, 40, 3, 70, 4.0)
else: snow(1800, 40, 90, -11, 11, HZ0 + 0.3, 40, 1.4)
bpy.ops.mesh.primitive_cube_add(size=1, location=(110, 0, 30)); vol = bpy.context.object; vol.scale = (560, 460, 80)
vm = bpy.data.materials.new('water'); vm.use_nodes = True; N = vm.node_tree.nodes; N.remove(N['Principled BSDF'])
pv = N.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = (0.30, 0.55, 0.62, 1)
pv.inputs['Density'].default_value = 0.010 if SHOT == 'carrier' else 0.02
pv.inputs['Anisotropy'].default_value = 0.6; pv.inputs['Absorption Color'].default_value = (0.22, 0.5, 0.6, 1)
vm.node_tree.links.new(pv.outputs['Volume'], N['Material Output'].inputs['Volume']); vol.data.materials.append(vm)
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True; W.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0.004, 0.008, 1)
if SHOT == 'carrier':
    bpy.ops.object.light_add(type='AREA', location=(60, -90, 90)); fill = bpy.context.object; fill.data.energy = 220000; fill.data.size = 160
    fill.data.color = (0.45, 0.65, 0.85); fill.rotation_euler = (math.radians(45), 0, math.radians(-15))
bpy.ops.object.camera_add(); cam = bpy.context.object; S.camera = cam; cam.data.lens = 20; cam.data.clip_end = 900

def look(o, target):
    d = Vector(target) - o.location; o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
def lerp(a, b, u): return [a[i] + (b[i] - a[i]) * u for i in range(3)]
def ease(u): return u * u * (3 - 2 * u)
CAR_C = (CX, CY, CZ + 1.0)
# shot paths: (cam0, cam1, target0, target1, rov0, rov1)  rov=None -> lamps follow the camera (POV of the robot)
P = {
 'reveal':  ((78.5, 2.0, HZ0 + 3.0), (75.0, 0.8, HZ0 + 2.6), (70, 9.0, HZ0 + 3.2), CAR_C, None, None),       # lamp pan through the dark hangar onto the car
 'carrier': ((-58, -50, 40), (-40, -45, 33), (95, 2, 10), (100, 2, 12), (40, -26, 30), (50, -14, 28)),      # the carrier on the seabed, ROV near the aft elevator
 'shaft':   ((50.5, -0.5, FD + 9), (52.0, -1.5, HZ0 + 2.8), ((EX0 + EX1) / 2 + 2, -1, HZ0), CAR_C, None, None),  # down the aft elevator well, turning to the car
 'car':     ((60.8, 0.6, HZ0 + 2.4), (68.2, -0.2, HZ0 + 1.9), (65.2, -4.6, HZ0 + 0.95), (68.5, -4.5, HZ0 + 0.75), None, None),  # along the car to the plate
}
c0, c1, t0, t1, r0, r1 = P[SHOT]
if r0 is None:
    rov.hide_render = True
    for ch in rov.children: ch.hide_render = True
    for s_ in lamps: s_.hide_render = True
    for k, y in enumerate((-0.9, 0.9)):
        bpy.ops.object.light_add(type='SPOT'); s_ = bpy.context.object; s_.parent = cam; s_.location = (y, -0.6, 0.15)
        s_.rotation_euler = (math.radians(-3), 0, 0); s_.data.energy = (520 if SHOT == 'car' else 650); s_.data.spot_size = math.radians(48); s_.data.spot_blend = 0.65
        s_.data.color = (1.0, 0.95, 0.86); s_.data.shadow_soft_size = 0.3
    cam.data.lens = 18
S.render.engine = 'CYCLES'; cy = S.cycles; cy.device = 'CPU'; cy.samples = 12; cy.use_denoising = True
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 1; cy.volume_bounces = 0; cy.volume_step_rate = 4.0
S.render.resolution_x, S.render.resolution_y = 450, 800
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 92
os.makedirs(OUTD, exist_ok=True)
ONLY = [int(x) for x in os.environ.get('ONLY', '').split(',') if x]
for f in range(NF):
    if ONLY and f not in ONLY: continue
    u = ease(f / max(1, NF - 1))
    cam.location = lerp(c0, c1, u); look(cam, lerp(t0, t1, u))
    if r0 is not None:
        rov.location = lerp(r0, r1, u); rov.rotation_euler = (0, math.radians(8), math.atan2(r1[1] - r0[1], r1[0] - r0[0]))
    S.render.filepath = f'{OUTD}/{f + 1:04d}.jpg'; bpy.ops.render.render(write_still=True)
    print(SHOT, f + 1, NF, flush=True)
