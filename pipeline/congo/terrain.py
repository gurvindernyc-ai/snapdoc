# Render drained-Congo terrain stills (beauty + height pass for 2D water compositing).
# usage: python3 terrain.py -- river|ocean shot [shot...]
import bpy, numpy as np, sys, math, mathutils, os
from scipy import ndimage as nd
args = sys.argv[sys.argv.index('--') + 1:]
MODE, shots = args[0], args[1:]
CG = '/home/claude/cg'
RIVERISH = MODE in ('river', 'gorge', 'rapids', 'estuary')
if RIVERISH:
    D = np.load(f'{CG}/{MODE}_height.npz'); E = D['elev'].astype(float); REL = D['rel'].astype(float); R = float(D['lons'][1] - D['lons'][0])
    EX = 5.0 / 10000.0; LAT0 = 5.0; HOFF, HSC = 600.0, 2000.0; PAD = 120 if MODE == 'river' else 200
else:
    D = np.load(f'{CG}/ocean_height.npz'); E = D['elev'].astype(float); REL = E.copy(); R = 0.01
    EX = 20.0 / 10000.0; LAT0 = 6.0; HOFF, HSC = 6000.0, 8000.0; PAD = 90
lons, lats = D['lons'], D['lats']
E = np.pad(E, PAD, mode='edge'); REL = np.pad(REL, PAD, mode='edge')
rng = np.random.default_rng(7)
ring = np.ones(E.shape, bool); ring[PAD:-PAD, PAD:-PAD] = False
nz = nd.gaussian_filter(rng.normal(size=E.shape), 10); nz = nz / nz.std()
Eb = nd.gaussian_filter(E, 18)
E = np.where(ring, Eb + nz * (60 if RIVERISH else 120), E); REL = np.where(ring, nd.gaussian_filter(REL, 18), REL)
lons = np.concatenate([lons[0] - R * np.arange(PAD, 0, -1), lons, lons[-1] + R * np.arange(1, PAD + 1)])
lats = np.concatenate([lats[0] + R * np.arange(PAD, 0, -1), lats, lats[-1] - R * np.arange(1, PAD + 1)])
ny, nx = E.shape
KX = 111.32 * math.cos(math.radians(LAT0)) * R / 10.0; KY = 110.6 * R / 10.0      # 1 BU = 10 km
def lonlat(lon, lat): return ((lon - lons[0]) / R * KX, -((lats[0] - lat) / R) * KY)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
X, Y = np.meshgrid(np.arange(nx) * KX, -np.arange(ny) * KY)
verts = np.stack([X.ravel(), Y.ravel(), (E * EX).ravel()], 1)
idx = np.arange(nx * ny).reshape(ny, nx)
faces = np.stack([idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()], 1)
me = bpy.data.meshes.new('terrain')
me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel().astype(np.float32))
me.loops.add(faces.size); me.loops.foreach_set('vertex_index', faces.ravel().astype(np.int32))
me.polygons.add(len(faces)); me.polygons.foreach_set('loop_start', (np.arange(len(faces)) * 4).astype(np.int32))
me.polygons.foreach_set('loop_total', np.full(len(faces), 4, np.int32)); me.update(); me.validate()
me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
def colour():
    if RIVERISH:
        t = np.clip(-REL / 220, 0, 1)[..., None]
        bedA = np.array([0.30, 0.25, 0.18]); bedB = np.array([0.10, 0.085, 0.075])        # wet sand -> dark bedrock
        cb = bedA * (1 - t ** 0.5) + bedB * t ** 0.5
        wall = np.array([0.17, 0.15, 0.13])
        lt = np.clip(REL / 450, 0, 2)[..., None]
        forest = np.array([0.035, 0.075, 0.03]); sav = np.array([0.13, 0.15, 0.06]); rock = np.array([0.30, 0.27, 0.22])
        g = nd.gaussian_filter(rng.normal(size=REL.shape), 6 * 0.004 / R); g = (g - g.min()) / (g.max() - g.min())
        cl = forest * (1 - g[..., None] * 0.7) + sav * g[..., None] * 0.7
        cl = cl * (1 - np.clip((lt - 1.25) / 0.3, 0, 1)) + rock * np.clip((lt - 1.25) / 0.3, 0, 1)
        k1 = np.clip((REL + 1) / 6, 0, 1)[..., None]; k2 = np.clip((REL - 20) / 25, 0, 1)[..., None]
        out = cb * (1 - k1) + wall * k1
        return out * (1 - k2) + cl * k2
    t = np.clip(-E / 5000, 0, 1)[..., None]
    shelf = np.array([0.27, 0.23, 0.17]); mid = np.array([0.15, 0.13, 0.11]); deep = np.array([0.075, 0.07, 0.068])
    c = shelf * (1 - np.clip(t / 0.25, 0, 1)) + mid * np.clip(t / 0.25, 0, 1)
    c = c * (1 - np.clip((t - 0.3) / 0.6, 0, 1)) + deep * np.clip((t - 0.3) / 0.6, 0, 1)
    lr = E - nd.gaussian_filter(E, 14)
    dark = np.clip(-lr / 500, 0, 1)[..., None]; lite = np.clip(lr / 300, 0, 1)[..., None]
    c = c * (1 - 0.55 * dark) + np.array([0.04, 0.035, 0.03]) * 0.55 * dark
    c = c * (1 - 0.3 * lite) + np.array([0.33, 0.29, 0.22]) * 0.3 * lite
    landc = np.array([0.07, 0.11, 0.05]); k = np.clip(E / 15, 0, 1)[..., None]
    return c * (1 - k) + landc * k
C = colour().reshape(-1, 3)
attr = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT')
attr.data.foreach_set('color', np.hstack([C, np.ones((len(C), 1))]).ravel().astype(np.float32))
h = me.attributes.new('h', 'FLOAT', 'POINT'); h.data.foreach_set('value', ((REL + HOFF) / HSC).ravel().astype(np.float32))
ob = bpy.data.objects.new('terrain', me); sc.collection.objects.link(ob)
m = bpy.data.materials.new('beauty'); m.use_nodes = True; nt = m.node_tree; bsdf = nt.nodes['Principled BSDF']
ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'col'
noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 700; noise.inputs['Detail'].default_value = 8
mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 0.3
nt.links.new(ca.outputs['Color'], mix.inputs[6]); nt.links.new(noise.outputs['Color'], mix.inputs[7])
nt.links.new(mix.outputs[2], bsdf.inputs['Base Color']); bsdf.inputs['Roughness'].default_value = 0.92
bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.1
nt.links.new(noise.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
mh = bpy.data.materials.new('height'); mh.use_nodes = True; nh = mh.node_tree
for n in list(nh.nodes): nh.nodes.remove(n)
at = nh.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'h'
em = nh.nodes.new('ShaderNodeEmission'); out = nh.nodes.new('ShaderNodeOutputMaterial')
nh.links.new(at.outputs['Fac'], em.inputs['Color']); nh.links.new(em.outputs[0], out.inputs['Surface'])
ob.data.materials.append(m)
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 4.2; sun.data.angle = math.radians(2); sun.rotation_euler = (math.radians(58 if RIVERISH else 68), 0, math.radians(-35 if RIVERISH else 20))
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.50, 0.58, 0.68, 1); bg.inputs['Strength'].default_value = 0.35
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 3000
SHOTS = {  # name: (target lon,lat,z_m), (cam lon,lat,height_m), lens
  'overview': ((13.95, -5.0, 0), (13.85, -6.95, 32000), 26),
  'malebo':   ((15.05, -4.45, 250), (14.88, -5.0, 9000), 30),
  'rapids':   ((14.875, -4.735, 200), (14.95, -4.84, 2600), 30),
  'gorge':    ((14.086, -5.009, -60), (14.098, -5.043, 3000), 30),
  'estuary':  ((12.62, -5.985, 0), (12.86, -6.19, 2400), 28),
  'shelf':    ((11.9, -6.1, -400), (12.85, -6.85, 50000), 28),
  'canyon':   ((11.15, -6.0, -1800), (11.55, -6.6, 30000), 28),
  'wide':     ((9.4, -6.0, -3500), (12.9, -8.7, 210000), 32),
}
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; SPP = int(os.environ.get('SPP', '20'))
sc.cycles.use_denoising = True; sc.render.resolution_x = int(os.environ.get('RW', '1920')); sc.render.resolution_y = int(os.environ.get('RH', '1080'))
def place(name):
    (tlo, tla, tz), (clo, cla, ch), lens = SHOTS[name]
    tx, ty = lonlat(tlo, tla); cx, cy = lonlat(clo, cla)
    cam.location = (cx, cy, ch * EX if RIVERISH else ch / 10000.0)
    d = mathutils.Vector((tx, ty, tz * EX)) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens
if __name__ == '__main__' and 'NORENDER' not in os.environ:
    for s in shots:
        place(s)
        ob.data.materials[0] = m; sc.cycles.samples = SPP; sc.cycles.use_denoising = True; sc.render.filter_size = 1.5
        sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
        bg.inputs['Strength'].default_value = 0.35
        sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'; sc.render.image_settings.color_mode = 'RGB'
        sc.render.filepath = f'{CG}/still_{s}.png'; bpy.ops.render.render(write_still=True)
        ob.data.materials[0] = mh; sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.view_settings.view_transform = 'Raw'; sc.view_settings.look = 'None'
        sc.render.filter_size = 0.01; bg.inputs['Strength'].default_value = 0.0
        sc.render.image_settings.color_depth = '16'; sc.render.filepath = f'{CG}/height_{s}.png'; bpy.ops.render.render(write_still=True)
        print('DONE', s, flush=True)
