# Hadal Stories Ep13 (from S29 "The Deepest Shipwreck on Earth"), landscape 768x432 - Blender 3D shots (labelled RECONSTRUCTION in the film).
# A simplified destroyer escort (not a measured model of DE-413): hull in two pieces ~10 m apart (EYOS 2022),
# shell holes in the hull and a triple torpedo-tube mount (BBC 2022), resting on a sediment slope in darkness,
# lit only by a submersible's lamps. Usage: blender-python wreck3d.py -- <shot> <out_dir> [nframes]
import bpy, bmesh, math, random, sys
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
SHOT, OUTD = argv[0], argv[1]; NF = int(argv[2]) if len(argv) > 2 else 48
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

def mat(name, color, rough=0.8, emit=None, emit_s=0.0, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = emit_s
    return m
def rust_mat(name, c1, c2, c3, scale=6.0, bump=0.6):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.85; b.inputs['Metallic'].default_value = 0.25
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 10; n.inputs['Roughness'].default_value = 0.65
    r = N.new('ShaderNodeValToRGB'); e = r.color_ramp.elements
    e[0].position = 0.35; e[0].color = (*c1, 1); e[1].position = 0.7; e[1].color = (*c2, 1)
    e3 = r.color_ramp.elements.new(0.52); e3.color = (*c3, 1)
    L.new(n.outputs['Fac'], r.inputs['Fac']); L.new(r.outputs['Color'], b.inputs['Base Color'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 40; n2.inputs['Detail'].default_value = 8
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
    L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m
M_HULL = rust_mat('hull', (0.07, 0.075, 0.075), (0.26, 0.11, 0.04), (0.20, 0.19, 0.17), scale=5)
M_DARK = mat('dark', (0.01, 0.01, 0.01), rough=1.0)
M_GUN = rust_mat('gun', (0.12, 0.12, 0.12), (0.28, 0.14, 0.07), (0.25, 0.25, 0.24), scale=12, bump=0.4)
M_SED = mat('sed', (0.22, 0.20, 0.17), rough=0.97)
M_SNOW = mat('snow', (0.9, 0.9, 0.9), emit=(0.85, 0.9, 0.95), emit_s=0.5)
M_SUB = mat('sub', (0.85, 0.85, 0.82), rough=0.4); M_SUBY = mat('suby', (0.9, 0.55, 0.1), rough=0.45)
M_LAMP = mat('lamp', (1, 1, 1), emit=(1.0, 0.96, 0.88), emit_s=30)

def box(name, size, loc, m=M_HULL, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m); return o
def cyl(name, r, d, loc, rot, m=M_GUN, v=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.data.materials.append(m); return o

def hull_piece(name, x0, x1, L=93.0, B=10.0, D=6.5):
    """Hull section from x0..x1 along a ship of length L (x=0 at stern). Bow tapers to a point, sheer rises at the bow."""
    bm = bmesh.new(); rings = []
    xs = [x0 + (x1 - x0) * k / 24 for k in range(25)]
    for x in xs:
        u = x / L
        half = B / 2 * (1 - max(0, (u - 0.72) / 0.28) ** 1.6 * 0.96) * (1 - 0.25 * max(0, (0.08 - u) / 0.08))
        top = D + 1.4 * max(0, (u - 0.65) / 0.35) ** 2
        keel = 0.0 + 2.0 * max(0, (u - 0.9) / 0.1) ** 2
        prof = [(-half * 0.25, keel), (-half * 0.8, keel + 0.6), (-half, D * 0.4), (-half * 1.02, top), (-half * 0.97, top + 0.35), (half * 0.97, top + 0.35), (half * 1.02, top), (half, D * 0.4), (half * 0.8, keel + 0.6), (half * 0.25, keel)]
        rings.append([bm.verts.new((x, y, z)) for y, z in prof])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(len(a)):
            k2 = (k + 1) % len(a); bm.faces.new((a[k], a[k2], b[k2], b[k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o); o.data.materials.append(M_HULL)
    md = o.modifiers.new('bev', 'BEVEL'); md.width = 0.08; md.segments = 2
    t = bpy.data.textures.new(name + 'd', 'CLOUDS'); t.noise_scale = 1.4
    dm = o.modifiers.new('dent', 'DISPLACE'); dm.texture = t; dm.strength = 0.18
    return o

def shell_holes(o, pts):
    cs = []
    for k, (x, z, side, r) in enumerate(pts):
        c = cyl(f'hole{k}', r, 3.0, (x, side * 5.0, z), (math.pi / 2, 0, 0), m=M_DARK, v=14)
        c.scale = (1, random.uniform(0.7, 1.1), 1); c.hide_render = True
        b = o.modifiers.new(f'h{k}', 'BOOLEAN'); b.object = c; b.operation = 'DIFFERENCE'; b.solver = 'EXACT'; cs.append(c)
    return cs

parts = []
# ---- stern piece (x 0..44): deckhouse aft, 5-inch gun, depth-charge racks ----
P1 = hull_piece('stern', 0.0, 44.0)
H1 = shell_holes(P1, [(19, 4.2, 1, 0.55), (23, 3.0, 1, 0.45), (26.5, 4.6, 1, 0.85), (22, 2.6, -1, 0.5)])
g1 = [P1, box('dh_a', (12, 6.5, 2.4), (30, 0, 7.6)), cyl('gun_a', 0.25, 6.5, (12, 0, 8.2), (0, math.pi / 2 + 0.12, 0)),
      box('mount_a', (3.2, 3.0, 1.8), (15, 0, 7.4), m=M_GUN)]
for k in range(2):
    g1.append(cyl(f'rack{k}', 0.45, 4.0, (3.5, -2.2 + 4.4 * k, 7.0), (0, math.pi / 2, 0)))
# ---- bow piece (x 54..93): bridge, funnel, triple torpedo tubes, forward gun ----
P2 = hull_piece('bow', 54.0, 93.0)
H2 = shell_holes(P2, [(60, 3.5, 1, 0.6), (66, 4.2, 1, 0.5), (72, 2.8, 1, 0.42), (63, 5.0, -1, 0.7)])
g2 = [P2, box('bridge', (9, 7, 3.2), (72, 0, 8.4)), box('bridge2', (5, 5.5, 2.2), (71, 0, 11.0)),
      cyl('mast', 0.18, 9, (69.5, 0, 15.5), (0, 0.15, 0)), box('funnel', (3.0, 2.6, 4.2), (62.5, 0, 9.0)),
      cyl('gun_f', 0.25, 6.5, (82, 0, 8.9), (0, math.pi / 2 - 0.05, 0)), box('mount_f', (3.2, 3.0, 1.8), (79, 0, 8.2), m=M_GUN),
      box('tt_base', (3.2, 3.2, 0.6), (57.5, 0, 7.0), m=M_GUN)]
for k in range(3):   # triple torpedo-tube mount (BBC 2022: "a trio of torpedo tubes")
    g2.append(cyl(f'tt{k}', 0.38, 7.5, (57.5, -0.85 + 0.85 * k, 7.75), (0, math.pi / 2, 0.06)))
def rusticles(x0, x1, n):
    out = []
    for k in range(n):
        x = random.uniform(x0, x1); side = random.choice((-1, 1)); u = x / 93.0
        half = 5 * (1 - max(0, (u - 0.72) / 0.28) ** 1.6 * 0.96)
        bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=random.uniform(0.08, 0.2), radius2=0.01, depth=random.uniform(0.6, 2.2),
                                        location=(x, side * (half + 0.12), 6.3), rotation=(math.pi, 0, 0))
        o = bpy.context.object; o.location.z -= o.dimensions.z / 2; o.data.materials.append(M_HULL); out.append(o)
    return out
def group(name, objs, centre, off, rot):
    e = bpy.data.objects.new(name, None); S.collection.objects.link(e); e.location = centre; bpy.context.view_layer.update()
    for o in objs:
        mw = o.matrix_world.copy(); o.parent = e; o.matrix_parent_inverse = e.matrix_world.inverted()
    e.location = Vector(centre) + Vector(off); e.rotation_euler = rot; return e
GS = group('G_stern', g1 + H1 + rusticles(2, 43, 45), (22, 0, 3), (0, 0, -1.4), (0.08, -0.02, 0.05))
GB = group('G_bow', g2 + H2 + rusticles(55, 85, 35), (73, 0, 3), (0, 1.5, -1.2), (-0.10, 0.05, -0.08))   # ~10 m gap between the two pieces, bow pitched into the slope
# ---- seafloor slope with debris ----
bpy.ops.mesh.primitive_grid_add(x_subdivisions=260, y_subdivisions=200, size=1, location=(48, 0, 0)); fl = bpy.context.object
fl.scale = (240, 180, 1); bpy.ops.object.transform_apply(scale=True)
for v in fl.data.vertices: v.co.z = -0.035 * (v.co.y) - 0.012 * (v.co.x - 48)
t = bpy.data.textures.new('fl', 'CLOUDS'); t.noise_scale = 9; dm = fl.modifiers.new('d', 'DISPLACE'); dm.texture = t; dm.strength = 1.6
t2 = bpy.data.textures.new('fl2', 'CLOUDS'); t2.noise_scale = 0.7; dm2 = fl.modifiers.new('d2', 'DISPLACE'); dm2.texture = t2; dm2.strength = 0.12
fl.data.materials.append(M_SED); bpy.ops.object.shade_smooth()
for k in range(40):   # scattered debris
    x = random.uniform(40, 60); y = random.uniform(-14, 14)
    b = box(f'deb{k}', (random.uniform(0.3, 1.8), random.uniform(0.2, 1.2), random.uniform(0.1, 0.5)), (x, y, -0.6 - 0.035 * y - 0.012 * (x - 48)),
            m=M_HULL, rot=(random.uniform(0, 3), random.uniform(0, 3), random.uniform(0, 3)))
# ---- submersible (stylised; labelled reconstruction) ----
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1); sub = bpy.context.object; sub.scale = (2.5, 1.1, 1.5)
bpy.ops.object.transform_apply(scale=True); sub.data.materials.append(M_SUB); bpy.ops.object.shade_smooth()
top = box('suby', (3.6, 1.6, 0.8), (0, 0, 1.45), m=M_SUBY); top.parent = sub
lamps = []
for k, y in enumerate((-0.8, 0.8)):
    l = cyl(f'lampg{k}', 0.18, 0.2, (2.35, y, -0.6), (0, math.pi / 2, 0), m=M_LAMP); l.parent = sub
    bpy.ops.object.light_add(type='SPOT', location=(2.5, y, -0.6)); sp = bpy.context.object; sp.parent = sub
    sp.data.energy = 9000; sp.data.spot_size = math.radians(55); sp.data.spot_blend = 0.6; sp.data.color = (1.0, 0.95, 0.86)
    sp.rotation_euler = (0, math.radians(90 + 35), 0); sp.data.shadow_soft_size = 0.4; lamps.append(sp)
# ---- marine snow + water ----
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.03); sn = bpy.context.object; sn.data.materials.append(M_SNOW); sn.location = (0, 0, -999)
for _ in range(2500):
    o = bpy.data.objects.new('s', sn.data); o.location = (random.uniform(-10, 110), random.uniform(-40, 40), random.uniform(0, 45))
    s_ = random.uniform(0.5, 1.6); o.scale = (s_, s_, s_); S.collection.objects.link(o)
bpy.ops.mesh.primitive_cube_add(size=1, location=(48, 0, 20)); vol = bpy.context.object; vol.scale = (260, 200, 70)
vm = bpy.data.materials.new('water'); vm.use_nodes = True; N = vm.node_tree.nodes; N.remove(N['Principled BSDF'])
pv = N.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = (0.30, 0.55, 0.62, 1); pv.inputs['Density'].default_value = 0.012
pv.inputs['Anisotropy'].default_value = 0.6; pv.inputs['Absorption Color'].default_value = (0.22, 0.5, 0.6, 1)
vm.node_tree.links.new(pv.outputs['Volume'], N['Material Output'].inputs['Volume']); vol.data.materials.append(vm)
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True; W.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0.004, 0.008, 1)
# weak fill so the far piece reads in silhouette
bpy.ops.object.light_add(type='AREA', location=(48, -30, 40)); fill = bpy.context.object; fill.data.energy = 14000; fill.data.size = 60
fill.data.color = (0.45, 0.65, 0.85); fill.rotation_euler = (math.radians(35), 0, 0)
bpy.ops.object.camera_add(); cam = bpy.context.object; S.camera = cam; cam.data.lens = 22; cam.data.clip_end = 600

def look(o, target):
    d = Vector(target) - o.location; o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
def lerp(a, b, u): return [a[i] + (b[i] - a[i]) * u for i in range(3)]
def ease(u): return u * u * (3 - 2 * u)
# shot paths: (cam0, cam1, target0, target1, sub0, sub1)  sub=None -> lamps follow the camera (POV of the submersible)
P = {
 'reveal':  ((112, -30, 38), (99, -26, 19), (75, 1.5, 3), (72, 1.5, 5), None, None),                 # descending onto the bow in the dark
 'sub':     ((44, -34, 14), (56, -30, 12), (64, 1, 5), (62, 1, 6), (52, -6, 18), (70, -4, 16)),   # submersible passes over the bow
 'torpedo': ((51, -8, 11), (60, -7.5, 10.5), (57.5, 1.5, 7.3), (58.5, 1.5, 7.4), None, None),         # close on the triple torpedo tubes
 'holes':   ((17, 19, 6.5), (28, 18, 5.5), (21, 0, 3), (25, 0, 3), None, None),                    # shell holes in the stern piece
 'split':   ((48, -62, 44), (48, -70, 52), (48, 0, 2), (48, 0, 2), (40, -12, 24), (54, -12, 28)), # wide: two pieces ~10 m apart
}
c0, c1, t0, t1, s0, s1 = P[SHOT]
if s0 is None:
    sub.hide_render = True
    for ch in sub.children: ch.hide_render = True
    for sp in lamps: sp.hide_render = True
    for k, y in enumerate((-1.2, 1.2)):
        bpy.ops.object.light_add(type='SPOT'); sp = bpy.context.object; sp.parent = cam; sp.location = (y, -1.0, 0.2)
        sp.rotation_euler = (math.radians(-4), 0, 0); sp.data.energy = 3500; sp.data.spot_size = math.radians(60); sp.data.spot_blend = 0.7
        sp.data.color = (1.0, 0.95, 0.86); sp.data.shadow_soft_size = 0.5
S.render.engine = 'CYCLES'; cy = S.cycles; cy.device = 'CPU'; cy.samples = 14; cy.use_denoising = True
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 1; cy.volume_bounces = 0; cy.volume_step_rate = 4.0
S.render.resolution_x, S.render.resolution_y = 768, 432
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 92
import os; os.makedirs(OUTD, exist_ok=True)
for f in range(NF):
    u = ease(f / max(1, NF - 1))
    cam.location = lerp(c0, c1, u); look(cam, lerp(t0, t1, u))
    if s0 is not None:
        sub.location = lerp(s0, s1, u); sub.rotation_euler = (0, math.radians(6), math.atan2(s1[1] - s0[1], s1[0] - s0[0]))
    S.render.filepath = f'{OUTD}/{f + 1:04d}.jpg'; bpy.ops.render.render(write_still=True)
    print(SHOT, f + 1, NF, flush=True)
