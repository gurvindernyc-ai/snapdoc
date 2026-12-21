# Render drained Black Sea terrain stills: beauty + height pass (for 2D water compositing)
import bpy, numpy as np, sys, math, mathutils
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
shots = args or ['wide']
D = np.load('/home/claude/bs/bs_height.npz'); E = D['elev']; lons = D['lons']; lats = D['lats']
step = 1
PAD = 260
E = np.where(E > 0, E * 0.35, E)
E = np.pad(E, PAD, mode='constant', constant_values=15.0)
from scipy import ndimage as _nd
rng_ = np.random.default_rng(7); nz = _nd.gaussian_filter(rng_.normal(size=E.shape), 18) * 900
ring = np.ones(E.shape, bool); ring[PAD:-PAD, PAD:-PAD] = False
E = np.where(ring, np.maximum(15 + nz, 3), E)
E = np.where(E > 0, _nd.gaussian_filter(np.maximum(E, 0), 1.5), E)
lons = np.concatenate([lons[0] - 0.02*np.arange(PAD,0,-1), lons, lons[-1] + 0.02*np.arange(1,PAD+1)])
lats = np.concatenate([lats[0] + 0.02*np.arange(PAD,0,-1), lats, lats[-1] - 0.02*np.arange(1,PAD+1)])
ny, nx = E.shape
KX = 111.32*math.cos(math.radians(43.5))*0.02*step/10.0   # BU per cell (1 BU = 10 km)
KY = 110.6*0.02*step/10.0
EX = 25.0 / 10000.0      # BU per metre (25x vertical exaggeration)
def lonlat(lon, lat):
    return ((lon-lons[0])/(0.02)*KX*step/step, -((lats[0]-lat)/0.02)*KY)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
xs = np.arange(nx)*KX; ys = -np.arange(ny)*KY
X, Y = np.meshgrid(xs, ys)
Z = E*EX
verts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
idx = np.arange(nx*ny).reshape(ny, nx)
a = idx[:-1,:-1].ravel(); b = idx[:-1,1:].ravel(); c = idx[1:,1:].ravel(); d = idx[1:,:-1].ravel()
faces = np.stack([a,b,c,d],1)
me = bpy.data.meshes.new('terrain')
me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel().astype(np.float32))
me.loops.add(faces.size); me.loops.foreach_set('vertex_index', faces.ravel().astype(np.int32))
me.polygons.add(len(faces)); me.polygons.foreach_set('loop_start', (np.arange(len(faces))*4).astype(np.int32))
me.polygons.foreach_set('loop_total', np.full(len(faces),4,np.int32))
me.update(); me.validate()
for p in me.polygons: p.use_smooth = True
# colours by elevation
def col(e):
    e = np.asarray(e, float); c = np.zeros(e.shape+(3,))
    t = np.clip(-e/2212, 0, 1)
    sea_shelf = np.array([0.42,0.38,0.30]); sea_slope = np.array([0.22,0.20,0.18]); sea_deep = np.array([0.075,0.07,0.068])
    s1 = np.clip(t/0.07,0,1)[...,None]; s2 = np.clip((t-0.07)/0.6,0,1)[...,None]
    cs = sea_shelf*(1-s1) + sea_slope*s1; cs = cs*(1-s2) + sea_deep*s2
    lt = np.clip(e/850,0,1)[...,None]
    cl = np.array([0.20,0.24,0.13])*(1-lt) + np.array([0.45,0.42,0.38])*lt
    return np.where((e<0)[...,None], cs, cl)
C = col(E).reshape(-1,3)
attr = me.color_attributes.new('col','FLOAT_COLOR','POINT')
attr.data.foreach_set('color', np.hstack([C, np.ones((len(C),1))]).ravel().astype(np.float32))
h = me.attributes.new('h','FLOAT','POINT'); h.data.foreach_set('value', ((E+2300)/5000).ravel().astype(np.float32))
ob = bpy.data.objects.new('terrain', me); sc.collection.objects.link(ob)
# beauty material
m = bpy.data.materials.new('beauty'); m.use_nodes = True; nt = m.node_tree; bsdf = nt.nodes['Principled BSDF']
ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'col'
noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 900; noise.inputs['Detail'].default_value = 8
mix = nt.nodes.new('ShaderNodeMix'); mix.data_type='RGBA'; mix.blend_type='MULTIPLY'; mix.inputs['Factor'].default_value = 0.35
nt.links.new(ca.outputs['Color'], mix.inputs[6]); nt.links.new(noise.outputs['Color'], mix.inputs[7])
nt.links.new(mix.outputs[2], bsdf.inputs['Base Color']); bsdf.inputs['Roughness'].default_value = 0.95
bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.08
nt.links.new(noise.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
# height material (emission = h)
mh = bpy.data.materials.new('height'); mh.use_nodes = True; nh = mh.node_tree
for n in list(nh.nodes): nh.nodes.remove(n)
at = nh.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'h'
em = nh.nodes.new('ShaderNodeEmission'); out = nh.nodes.new('ShaderNodeOutputMaterial')
nh.links.new(at.outputs['Fac'], em.inputs['Color']); nh.links.new(em.outputs[0], out.inputs['Surface'])
ob.data.materials.append(m)
bpy.ops.mesh.primitive_plane_add(size=1, location=(nx*KX/2, -ny*KY/2, -9000*EX))
gp = bpy.context.object; gp.scale = (1, 1, 1)
gm = bpy.data.materials.new('ground'); gm.use_nodes = True; gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.20,0.235,0.13,1)
gm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1; gp.data.materials.append(gm)
gpm = bpy.data.materials.new('gh'); gpm.use_nodes=True; nn=gpm.node_tree
for n in list(nn.nodes): nn.nodes.remove(n)
e2 = nn.nodes.new('ShaderNodeEmission'); e2.inputs['Color'].default_value=((2300+10)/5000,)*3+(1,); o2 = nn.nodes.new('ShaderNodeOutputMaterial'); nn.links.new(e2.outputs[0], o2.inputs['Surface'])
# light + world
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun','SUN')); sc.collection.objects.link(sun)
sun.data.energy = 4.0; sun.data.angle = math.radians(2); sun.rotation_euler = (math.radians(66), 0, math.radians(-50))
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.42,0.52,0.66,1); bg.inputs['Strength'].default_value = 0.45
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_end = 2000
SHOTS = {  # name: (target lon,lat,z_m), (cam lon,lat,height_m_above), lens
  'wide':  ((34.4,43.9,-1500), (33.6,39.2,52000), 30),
  'nw':    ((31.0,45.2,-60),   (30.2,42.9,30000), 34),
  'sinop': ((35.2,42.1,-600),  (35.6,40.9,18000), 38),
  'burgas':((30.2,42.9,-1900), (28.3,42.0,16000), 32),
  'bos':   ((29.1,41.35,-60),  (28.2,40.45,14000), 45),
  'top':   ((34.6,43.95,0),     (34.6,43.93,700000), 50),
}
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(__import__('os').environ.get('SPP','48'))
sc.cycles.use_denoising = True; sc.render.resolution_x = int(__import__('os').environ.get('RW','2560')); sc.render.resolution_y = int(__import__('os').environ.get('RH','1440'))
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
def place(name):
    (tlo,tla,tz),(clo,cla,ch),lens = SHOTS[name]
    tx,ty = lonlat(tlo,tla); cx,cy = lonlat(clo,cla)
    cam.location = (cx, cy, ch*EX if name!='top' else 185)
    d = mathutils.Vector((tx,ty,tz*EX)) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z','Y').to_euler(); cam.data.lens = lens
for s in shots:
    place(s)
    ob.data.materials[0] = m; gp.data.materials[0] = gm; sc.cycles.samples = int(__import__('os').environ.get('SPP','48')); sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth='8'; sc.render.filepath = f'/home/claude/bs/still_{s}.png'
    bpy.ops.render.render(write_still=True)
    ob.data.materials[0] = mh; gp.data.materials[0] = gpm;  sc.cycles.samples = 1; sc.cycles.use_denoising=False; sc.view_settings.view_transform='Raw'; sc.view_settings.look='None'
    sc.render.filter_size = 0.01
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth='16'; sc.render.image_settings.color_mode='RGB'
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
    sc.render.filepath = f'/home/claude/bs/height_{s}.png'
    bpy.ops.render.render(write_still=True)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.45
    sc.cycles.use_denoising=True; sc.render.filter_size = 1.5
    print('DONE', s, flush=True)
