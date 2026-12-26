# Hadal Stories Ep12 - deep-sea octopus 3D reconstructions (Cycles CPU). Usage: python3 oct3d.py <shot>
# Shots: shallow, mother, glow, garden, casper, dumbo, trench, thumb. Frames -> /home/claude/wg/anim/<shot>/####.jpg (8 fps)
# World/fog, snow, lights, camera and seafloor helpers come from Ep11 (pipeline/necropolis/grave3d.py).
# Animals are generic procedural reconstructions based on published descriptions and photos:
#  - incirrate octopus (shallow octopus, Graneledone boreopacifica brooding, Muusoctopus robustus, 'Casper'): mantle, eyes, 8 sucker arms, little web
#  - cirrate octopus (Grimpoteuthis 'dumbo', Stauroteuthis syrtensis): ear-like fins, deep web, cirri, glowing sucker-photophores for Stauroteuthis
import bpy, math, sys, os, numpy as np
from mathutils import Vector
SHOT = sys.argv[-1]
SPP = int(os.environ.get('SPP', '16')); RW, RH = int(os.environ.get('RW', '768')), int(os.environ.get('RH', '432'))
NFR = int(os.environ.get('NF', '0'))
OUT = f'/home/claude/wg/anim/{SHOT}'; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.samples = SPP; S.cycles.use_denoising = True
S.cycles.max_bounces = 4; S.cycles.diffuse_bounces = 2; S.cycles.glossy_bounces = 2; S.cycles.transparent_max_bounces = 8; S.cycles.transmission_bounces = 3
S.render.resolution_x, S.render.resolution_y = RW, RH; S.render.use_persistent_data = True
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Base Contrast'
S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 93
SHALLOW = SHOT == 'shallow'
MID = SHOT in ('glow',)
FOG = (0.03, 0.16, 0.22) if SHALLOW else ((0.002, 0.012, 0.024) if MID else (0.0012, 0.005, 0.011))
FOGD = 0.07 if SHALLOW else 0.055

w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
if SHALLOW:
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(sep.outputs['Z'], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[0].color = (*[c * 0.4 for c in FOG], 1)
    ramp.color_ramp.elements[1].position = 0.9; ramp.color_ramp.elements[1].color = (0.25, 0.62, 0.72, 1)
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
else:
    bg.inputs['Color'].default_value = (*FOG, 1)
bg.inputs['Strength'].default_value = 1.0

def fogify(m):
    N = m.node_tree.nodes; L = m.node_tree.links
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL'); src = out.inputs['Surface'].links[0].from_socket
    cam = N.new('ShaderNodeCameraData'); mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = -FOGD
    ex = N.new('ShaderNodeMath'); ex.operation = 'EXPONENT'; inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    L.new(cam.outputs['View Distance'], mul.inputs[0]); L.new(mul.outputs[0], ex.inputs[0]); L.new(ex.outputs[0], inv.inputs[1])
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*FOG, 1)
    mx = N.new('ShaderNodeMixShader'); L.new(inv.outputs[0], mx.inputs['Fac']); L.new(src, mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs['Surface'])

SNOW = []
def snow(n=500, box=((-30, 30), (-30, 30), (-15, 15)), seed=1, glow=0.012):
    rng = np.random.default_rng(seed)
    m = bpy.data.materials.new('snow'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.7, 0.72, 0.7, 1); b.inputs['Emission Color'].default_value = (0.5, 0.62, 0.68, 1); b.inputs['Emission Strength'].default_value = glow
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.011); src = bpy.context.object; src.data.materials.append(m); src.hide_render = True
    root = bpy.data.objects.new('snowroot', None); S.collection.objects.link(root)
    for k in range(n):
        o = bpy.data.objects.new('s', src.data); S.collection.objects.link(o); o.parent = root
        o.location = tuple(rng.uniform(*box[i]) for i in range(3)); s_ = rng.uniform(0.5, 1.7); o.scale = (s_, s_, s_); o.visible_shadow = False
        SNOW.append(o)
    return root
def clear_snow(cam, rmin=1.0):
    for o in SNOW: o.hide_render = (o.matrix_world.translation - cam.location).length < rmin
def area(loc, tgt, energy, size=4, col=(0.75, 0.88, 1.0)):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = energy; l.size = size; l.color = col
    o = bpy.data.objects.new('a', l); S.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def spot(loc, tgt, energy, ang=0.6, col=(0.9, 0.95, 1.0)):
    l = bpy.data.lights.new('sp', 'SPOT'); l.energy = energy; l.spot_size = ang; l.spot_blend = 0.6; l.color = col; l.shadow_soft_size = 0.3
    o = bpy.data.objects.new('sp', l); S.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def camera(lens=30):
    c = bpy.data.cameras.new('cam'); c.lens = lens; c.clip_end = 300; o = bpy.data.objects.new('cam', c); S.collection.objects.link(o); S.camera = o; return o
def look(cam, p, t):
    cam.location = p; cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
def lerp(a, b, f): return tuple(a[i] + (b[i] - a[i]) * f for i in range(len(a)))
def ss(f): f = min(max(f, 0), 1); return f * f * (3 - 2 * f)
def plain_mat(name, col, rough=0.8, metal=0.0):
    m = bpy.data.materials.new('plain_' + name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; return m

def seafloor(size=40, n=140, rough=0.25, seed=3, z0=0.0, slope=(0.0, 0.0), cols=((0.045, 0.042, 0.037), (0.12, 0.11, 0.095)), bumps=0.5, hill=0.0):
    xs = np.linspace(-size / 2, size / 2, n); X, Y = np.meshgrid(xs, xs); rng = np.random.default_rng(seed)
    Z = z0 + slope[0] * X + slope[1] * Y + hill * np.exp(-(X ** 2 + (Y - 4) ** 2) / (2 * 6.0 ** 2))
    for k in range(14):
        cx, cy, s, a = rng.uniform(-size / 2, size / 2), rng.uniform(-size / 2, size / 2), rng.uniform(2, 8), rng.uniform(-bumps, bumps * 1.2)
        Z += a * np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * s * s))
    Z += rough * 0.08 * rng.normal(size=Z.shape)
    V = [(X[i, j], Y[i, j], Z[i, j]) for i in range(n) for j in range(n)]
    Fc = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(n - 1) for j in range(n - 1)]
    me = bpy.data.meshes.new('ground'); me.from_pydata(V, [], Fc); me.update(); g = bpy.data.objects.new('ground', me); S.collection.objects.link(g)
    for p in me.polygons: p.use_smooth = True
    m = bpy.data.materials.new('rock_silt'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.97
    tc = nt.nodes.new('ShaderNodeTexCoord'); ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 2.2; ns.inputs['Detail'].default_value = 10
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (*cols[0], 1); cr.color_ramp.elements[1].color = (*cols[1], 1)
    nt.links.new(ns.outputs['Fac'], cr.inputs[0]); nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    vn = nt.nodes.new('ShaderNodeTexVoronoi'); vn.inputs['Scale'].default_value = 30; nt.links.new(tc.outputs['Object'], vn.inputs['Vector'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.25; nt.links.new(vn.outputs['Distance'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    g.data.materials.append(m)
    def h(x, y):
        i = int(np.clip((y + size / 2) / size * (n - 1), 0, n - 1)); j = int(np.clip((x + size / 2) / size * (n - 1), 0, n - 1)); return float(Z[i, j])
    return g, h

# ---------------- octopus materials ----------------
def skin(name, col, sss=0.15, trans=0.0, rough=0.45, glow_suckers=0.0):
    """mottled skin; trans>0 = gelatinous/translucent (cirrates, Casper); glow_suckers>0 = blue-green dots on the oral side of the arms (Stauroteuthis)"""
    m = bpy.data.materials.new('skin_' + name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough; b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Radius'].default_value = (0.6, 0.25, 0.15)
    b.inputs['Subsurface Scale'].default_value = 0.05; b.inputs['Coat Weight'].default_value = 0.25
    if trans > 0: b.inputs['Transmission Weight'].default_value = trans
    tc = nt.nodes.new('ShaderNodeTexCoord'); ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 14.0; ns.inputs['Detail'].default_value = 6
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(ns.outputs['Fac'], cr.inputs[0])
    cr.color_ramp.elements[0].position = 0.35; cr.color_ramp.elements[0].color = (col[0] * 0.62, col[1] * 0.6, col[2] * 0.62, 1)
    cr.color_ramp.elements[1].position = 0.7; cr.color_ramp.elements[1].color = (*col, 1)
    nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.18; nt.links.new(ns.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    if glow_suckers > 0:   # UV: x = position along arm (0 base..1 tip), y = around the arm (0.5 = oral side)
        uv = nt.nodes.new('ShaderNodeUVMap'); sp = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(uv.outputs['UV'], sp.inputs[0])
        m1 = nt.nodes.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; m1.inputs[1].default_value = 110.0; nt.links.new(sp.outputs['X'], m1.inputs[0])
        s1 = nt.nodes.new('ShaderNodeMath'); s1.operation = 'SINE'; nt.links.new(m1.outputs[0], s1.inputs[0])
        g1 = nt.nodes.new('ShaderNodeMath'); g1.operation = 'GREATER_THAN'; g1.inputs[1].default_value = 0.8; nt.links.new(s1.outputs[0], g1.inputs[0])
        y2 = nt.nodes.new('ShaderNodeMath'); y2.operation = 'MULTIPLY_ADD'; y2.inputs[1].default_value = 2.0; y2.inputs[2].default_value = 0.5; nt.links.new(sp.outputs['Y'], y2.inputs[0])
        fr = nt.nodes.new('ShaderNodeMath'); fr.operation = 'FRACT'; nt.links.new(y2.outputs[0], fr.inputs[0])   # two opposite rows, so one always faces the camera
        d1 = nt.nodes.new('ShaderNodeMath'); d1.operation = 'SUBTRACT'; d1.inputs[1].default_value = 0.5; nt.links.new(fr.outputs[0], d1.inputs[0])
        a1 = nt.nodes.new('ShaderNodeMath'); a1.operation = 'ABSOLUTE'; nt.links.new(d1.outputs[0], a1.inputs[0])
        l1 = nt.nodes.new('ShaderNodeMath'); l1.operation = 'LESS_THAN'; l1.inputs[1].default_value = 0.11; nt.links.new(a1.outputs[0], l1.inputs[0])
        lt = nt.nodes.new('ShaderNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.92; nt.links.new(sp.outputs['X'], lt.inputs[0])
        gt = nt.nodes.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.12; nt.links.new(sp.outputs['X'], gt.inputs[0])
        p1 = nt.nodes.new('ShaderNodeMath'); p1.operation = 'MULTIPLY'; nt.links.new(g1.outputs[0], p1.inputs[0]); nt.links.new(l1.outputs[0], p1.inputs[1])
        p2 = nt.nodes.new('ShaderNodeMath'); p2.operation = 'MULTIPLY'; nt.links.new(p1.outputs[0], p2.inputs[0]); nt.links.new(lt.outputs[0], p2.inputs[1])
        p3 = nt.nodes.new('ShaderNodeMath'); p3.operation = 'MULTIPLY'; nt.links.new(p2.outputs[0], p3.inputs[0]); nt.links.new(gt.outputs[0], p3.inputs[1])
        p4 = nt.nodes.new('ShaderNodeMath'); p4.operation = 'MULTIPLY'; p4.inputs[1].default_value = glow_suckers; nt.links.new(p3.outputs[0], p4.inputs[0])
        b.inputs['Emission Color'].default_value = (0.25, 1.0, 0.75, 1); nt.links.new(p4.outputs[0], b.inputs['Emission Strength'])
    return m

# ---------------- procedural octopus ----------------
NS, NR = 30, 10          # samples along each arm, ring vertices
class Octopus:
    """mantle + eyes (+ fins) are static objects parented to a root; arms (+ web) are one mesh rebuilt each frame"""
    def __init__(self, name, L=1.0, col=(0.55, 0.22, 0.18), cirrate=False, web=0.12, trans=0.0, glow=0.0, mantle=(0.32, 0.28, 0.42), arm_r=0.075):
        self.L, self.cirrate, self.web, self.arm_r = L, cirrate, web, arm_r
        self.root = bpy.data.objects.new(name, None); S.collection.objects.link(self.root)
        self.mat = skin(name, col, sss=0.25 if trans == 0 else 0.4, trans=trans, glow_suckers=glow)
        self.body = skin(name + 'b', col, sss=0.25 if trans == 0 else 0.4, trans=trans) if glow > 0 else self.mat
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=1.0); mt = bpy.context.object
        mt.scale = (mantle[0] * L, mantle[1] * L, mantle[2] * L)
        if cirrate: mt.location = (0, 0, 0.3 * L)          # cirrates: upright bell-shaped body
        else: mt.location = (-0.12 * L, 0, 0.36 * L); mt.rotation_euler = (0, math.radians(-28), 0)
        mt.data.materials.append(self.body); mt.parent = self.root; bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=1.0); hd = bpy.context.object
        hd.scale = (0.2 * L, 0.24 * L, 0.16 * L); hd.location = (0.0 if cirrate else 0.05 * L, 0, 0.1 * L); hd.data.materials.append(self.body); hd.parent = self.root; bpy.ops.object.shade_smooth()
        eye = plain_mat(name + 'eye', (0.01, 0.01, 0.012), 0.15)
        for sg in (1, -1):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.055 * L); e = bpy.context.object
            e.location = ((0.06 if cirrate else 0.12) * L, sg * (0.22 if cirrate else 0.2) * L, (0.2 if cirrate else 0.16) * L); e.data.materials.append(eye); e.parent = self.root; bpy.ops.object.shade_smooth()
        self.fins = []
        if cirrate:   # ear-like fins on the mantle
            for sg in (1, -1):
                bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0); f = bpy.context.object
                f.scale = (0.2 * L, 0.05 * L, 0.13 * L); f.data.materials.append(self.body); bpy.ops.object.shade_smooth()
                piv = bpy.data.objects.new('finpiv', None); S.collection.objects.link(piv); piv.parent = self.root; piv.location = (0.0, sg * 0.22 * L, 0.42 * L)
                f.parent = piv; f.location = (0, sg * 0.17 * L, 0); self.fins.append((piv, sg))
        # arm mesh topology
        V, F, UV = [], [], []
        for a in range(8):
            base = len(V)
            for i in range(NS):
                for j in range(NR): V.append((0, 0, 0))
            for i in range(NS - 1):
                for j in range(NR):
                    p, q = base + i * NR + j, base + i * NR + (j + 1) % NR
                    F.append((p, q, q + NR, p + NR)); UV.append([(i / (NS - 1), j / NR), (i / (NS - 1), (j + 1) / NR), ((i + 1) / (NS - 1), (j + 1) / NR), ((i + 1) / (NS - 1), j / NR)])
            V.append((0, 0, 0)); tip = len(V) - 1
            for j in range(NR): F.append((base + (NS - 1) * NR + j, base + (NS - 1) * NR + (j + 1) % NR, tip)); UV.append([(1, 0.5)] * 3)
        self.nwebrow = 0
        if web > 0:   # membrane between neighbouring arms, up to `web` of arm length
            self.web0 = len(V); nw = max(2, int(NS * web)); self.nwebrow = nw
            for a in range(8):
                for i in range(nw):
                    for k in range(3): V.append((0, 0, 0))
            for a in range(8):
                for i in range(nw - 1):
                    for k in range(2):
                        p = self.web0 + (a * nw + i) * 3 + k; F.append((p, p + 1, p + 4, p + 3)); UV.append([(0, 0)] * 4)
        me = bpy.data.meshes.new(name + 'arms'); me.from_pydata(V, [], F); me.update()
        uvl = me.uv_layers.new(name='UVMap'); k = 0
        for poly, uvs in zip(me.polygons, UV):
            for li, uv_ in zip(poly.loop_indices, uvs): uvl.data[li].uv = uv_
        for p in me.polygons: p.use_smooth = True
        self.arms = bpy.data.objects.new(name + 'arms', me); S.collection.objects.link(self.arms); self.arms.parent = self.root; me.materials.append(self.mat)
        self.nv = len(V)

    def pose(self, t, spread=0.9, droop=0.6, curl=1.6, wave=0.35, freq=0.4, phase=0.0, flap=0.0, wrap=0.0, lens=None):
        """spread: radial angle of arms (rad from straight down, ~1.5 = horizontal); curl: tip curl (rad over arm);
        wave: travelling bend amplitude; wrap>0: arms bend inward/down (brooding pose); flap: fin flap amplitude"""
        L = self.L; P = np.zeros((self.nv, 3)); cent = []
        for a in range(8):
            ang = 2 * math.pi * (a + 0.5) / 8 + 0.08 * math.sin(a * 1.7)
            rad = np.array([math.cos(ang), math.sin(ang), 0.0]); up = np.array([0, 0, 1.0])
            ph = phase + a * 0.9
            p = np.array([0.04 * L, 0, 0.02 * L]) + rad * 0.12 * L - up * 0.02 * L
            theta = math.pi - (spread + 0.12 * math.sin(a * 2.3))   # angle from +z, in the radial plane
            pts = []; ds = (lens or 1.0) * L / (NS - 1) * (0.92 + 0.12 * math.sin(a * 3.1))
            for i in range(NS):
                s = i / (NS - 1)
                pts.append(p.copy())
                k = -curl * s ** 1.5 * 2.2 / NS * 2.0 + wave * 2.0 / NS * math.sin(2 * math.pi * freq * t - 6.0 * s + ph) * (0.3 + s) + wrap * 2.5 / NS * (1 - s)
                theta += k * 1.0
                theta = min(theta, math.pi * 0.995 + wrap)
                d = rad * math.sin(theta) + up * math.cos(theta)
                lat = np.cross(up, rad) * 0.25 * wave * math.sin(2 * math.pi * freq * 0.7 * t + ph + 2 * s)
                p = p + ds * (d + lat * 0.3)
            pts = np.array(pts); cent.append(pts)
            base = a * (NS * NR + 1)
            for i in range(NS):
                s = i / (NS - 1); r = self.arm_r * L * ((1 - s) ** 0.85 * 0.92 + 0.08)
                tng = pts[min(i + 1, NS - 1)] - pts[max(i - 1, 0)]; tng /= (np.linalg.norm(tng) + 1e-9)
                n1 = np.cross(tng, np.cross(rad, up)); n1 /= (np.linalg.norm(n1) + 1e-9); n2 = np.cross(tng, n1)
                for j in range(NR):
                    ga = 2 * math.pi * j / NR
                    P[base + i * NR + j] = pts[i] + r * (math.cos(ga) * n1 + math.sin(ga) * n2)
            P[base + NS * NR] = pts[-1] + 0.01 * L * (pts[-1] - pts[-2]) / (np.linalg.norm(pts[-1] - pts[-2]) + 1e-9)
        if self.nwebrow:
            nw = self.nwebrow
            for a in range(8):
                b_ = (a + 1) % 8
                for i in range(nw):
                    pa, pb = cent[a][i], cent[b_][i]; mid = (pa + pb) / 2 + np.array([0, 0, 0.03 * L * (i / nw)])
                    q = self.web0 + (a * nw + i) * 3
                    P[q], P[q + 1], P[q + 2] = pa, mid, pb
        self.arms.data.vertices.foreach_set('co', P.ravel()); self.arms.data.update()
        for piv, sg in self.fins: piv.rotation_euler = (sg * (0.25 + flap * math.sin(2 * math.pi * 0.55 * t)), 0, 0)

def finish(frame_fn, NF_, cam):
    for m in list(bpy.data.materials):
        if m.name.startswith(('skin', 'snow', 'rock', 'plain', 'egg', 'nod', 'spg')): fogify(m)
    nf = NFR or NF_
    frames = [int(os.environ.get('F', '30'))] if (SHOT == 'thumb' or os.environ.get('F')) else range(nf)
    for f in frames:
        frame_fn(f); bpy.context.view_layer.update(); clear_snow(cam)
        S.render.filepath = f'{OUT}/{f:04d}.jpg'; bpy.ops.render.render(write_still=True); print('F', SHOT, f, flush=True)
    print('DONE', SHOT)

def egg_mat():
    m = bpy.data.materials.new('egg'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.85, 0.82, 0.7, 1); b.inputs['Roughness'].default_value = 0.3; b.inputs['Subsurface Weight'].default_value = 0.6
    b.inputs['Subsurface Radius'].default_value = (0.5, 0.4, 0.3); b.inputs['Subsurface Scale'].default_value = 0.03; return m
def eggs(center, n=60, spread=(0.35, 0.35, 0.2), size=0.06, seed=3, parent=None):
    rng = np.random.default_rng(seed); m = egg_mat()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1.0); src = bpy.context.object; src.data.materials.append(m); src.hide_render = True
    bpy.ops.object.shade_smooth()
    for k in range(n):
        o = bpy.data.objects.new('egg', src.data); S.collection.objects.link(o)
        o.location = tuple(center[i] + rng.uniform(-spread[i], spread[i]) for i in range(3)); s_ = size * rng.uniform(0.8, 1.15); o.scale = (s_ * 0.55, s_ * 0.55, s_)
        o.rotation_euler = tuple(rng.uniform(-0.4, 0.4) for _ in range(3))
        if parent: o.parent = parent

FPS = 8
cam = camera()

if SHOT == 'shallow':
    # a shallow-water octopus on a rocky reef, sunlit (s03)
    NF = 40
    g, h = seafloor(30, 120, 0.8, seed=4, cols=((0.16, 0.14, 0.10), (0.42, 0.38, 0.28)), bumps=0.9)
    o = Octopus('shal', 1.0, (0.62, 0.32, 0.18), web=0.14); o.root.location = (0, 0, h(0, 0) + 0.32); o.root.rotation_euler = (0, 0, math.radians(200))
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.0; sun.color = (0.8, 0.95, 1.0); so = bpy.data.objects.new('sun', sun); S.collection.objects.link(so); so.rotation_euler = (0.3, 0.2, 0)
    area((0, -4, 6), (0, 0, 0), 300, 6, (0.6, 0.85, 1.0))
    snow(300, ((-6, 6), (-6, 6), (-1, 5)), glow=0.0)
    def frame(f):
        t = f / FPS; u = f / NF
        o.pose(t, spread=1.35, curl=2.2, wave=0.55, freq=0.35)
        o.root.location = (0.4 * u, 0.15 * u, h(0, 0) + 0.32 + 0.04 * math.sin(t))
        look(cam, lerp((-2.6, -2.4, 1.6), (-2.0, -2.2, 1.25), ss(u)), (0.1, 0.0, 0.25)); cam.data.lens = 34
    finish(frame, NF, cam)

elif SHOT == 'mother':
    # Graneledone boreopacifica brooding on a rock outcrop, 1,397 m, Monterey Canyon (s04-s06)
    NF = 48
    g, h = seafloor(16, 120, 0.45, seed=8, cols=((0.05, 0.048, 0.045), (0.15, 0.14, 0.13)), bumps=0.5, hill=0.0)
    z0 = h(0, 0)
    o = Octopus('mom', 0.8, (0.45, 0.25, 0.32), web=0.22, arm_r=0.095); o.root.location = (0, 0.0, z0 + 0.42); o.root.rotation_euler = (0, math.radians(8), math.radians(-90))
    eggs((0.0, -0.05, z0 + 0.08), n=90, spread=(0.32, 0.32, 0.07), size=0.06, seed=5)
    spot((-1.4, -3.0, 2.2), (0, 0, z0 + 0.3), 900, 0.5, (1.0, 0.96, 0.9)); spot((1.6, -2.6, 1.0), (0, 0, z0 + 0.3), 350, 0.5, (1.0, 0.96, 0.9))
    area((0, 2, 6), (0, 0, 0), 25, 6, (0.3, 0.45, 0.6))
    snow(500, ((-4, 4), (-4, 4), (-0.5, 4)), glow=0.03)
    def frame(f):
        t = f / FPS; u = f / NF
        o.pose(t, spread=0.95, curl=-0.5, wave=0.1, freq=0.22, lens=0.85)
        look(cam, lerp((-0.9, -2.8, z0 + 0.95), (-0.4, -2.0, z0 + 0.7), ss(u)), (0.0, 0.0, z0 + 0.3)); cam.data.lens = 34
    finish(frame, NF, cam)

elif SHOT == 'glow':
    # Stauroteuthis syrtensis in midwater: cirrate, deep web, suckers that glow blue-green (s07)
    NF = 48
    o = Octopus('stau', 1.0, (0.45, 0.16, 0.14), cirrate=True, web=0.62, trans=0.25, glow=6.0, mantle=(0.26, 0.24, 0.3), arm_r=0.05)
    area((0, -4, 3), (0, 0, 0), 110, 4, (0.45, 0.55, 0.7)); area((-3, -2, -3), (0, 0, 0), 50, 4, (0.3, 0.4, 0.6))
    snow(600, ((-6, 6), (-6, 6), (-4, 4)), glow=0.03)
    def frame(f):
        t = f / FPS; u = f / NF
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 0.3 * t)
        o.pose(t, spread=1.05 + 0.25 * pulse, curl=-0.6 + 0.8 * pulse, wave=0.15, freq=0.3, flap=0.3, lens=1.2)
        o.root.location = (0, 0, 0.25 * pulse); o.root.rotation_euler = (math.radians(18), 0, math.radians(30 + 20 * u))
        look(cam, lerp((-2.4, -2.4, -1.3), (-2.0, -1.9, -1.1), ss(u)), (0, 0, -0.2)); cam.data.lens = 32
    finish(frame, NF, cam)

elif SHOT == 'garden':
    # the Octopus Garden, ~3,200 m, Davidson Seamount: thousands of brooding Muusoctopus robustus on one hill (s08-s10)
    NF = 48
    g, h = seafloor(30, 150, 0.5, seed=12, cols=((0.05, 0.05, 0.048), (0.15, 0.145, 0.13)), bumps=0.35, hill=1.6)
    proto = Octopus('mus', 0.32, (0.72, 0.62, 0.55), web=0.16, arm_r=0.1); proto.pose(0, spread=0.45, curl=0.2, wave=0.0, wrap=0.3, lens=0.8)
    parts = [proto.arms] + [c for c in proto.root.children if c != proto.arms]
    rng = np.random.default_rng(3); n = 0
    for k in range(900):
        x, y = rng.uniform(-7, 7), rng.uniform(-1, 12)
        if (x ** 2 + (y - 4) ** 2) > 36 or rng.random() < 0.15: continue
        r_ = bpy.data.objects.new('m', None); S.collection.objects.link(r_)
        for c in parts:
            d = bpy.data.objects.new('mi', c.data); S.collection.objects.link(d); d.parent = r_; d.location = c.location; d.scale = c.scale; d.rotation_euler = c.rotation_euler
        sc = rng.uniform(0.75, 1.2); r_.scale = (sc, sc, sc)
        r_.location = (x, y, h(x, y) + 0.06); r_.rotation_euler = (math.radians(rng.uniform(-80, -60)), 0, rng.uniform(0, 6.28)); n += 1
        if n > 260: break
    proto.root.location = (0, -50, -50)
    for x, y in ((-2.5, 1.5), (2.5, 4.0)): spot((x, y - 5, 5.0), (x * 0.5, y + 3, 0.8), 3500, 0.8, (1.0, 0.96, 0.9))
    area((0, 6, 10), (0, 6, 0), 90, 16, (0.35, 0.5, 0.65))
    snow(700, ((-10, 10), (-6, 16), (-1, 7)), glow=0.03)
    def frame(f):
        u = f / NF
        if SHOT == 'thumb': look(cam, (0.0, -3.5, 3.2), (0.0, 4.5, 1.0))
        else: look(cam, lerp((-2.4, -2.6, 2.3), (1.0, -1.0, 2.0), ss(u)), lerp((-0.5, 4.0, 1.0), (0.8, 5.5, 1.2), u))
        cam.data.lens = 26
    finish(frame, NF, cam)

elif SHOT == 'casper':
    # 'Casper', 4,290 m off Necker Island (2016): small ghost-white finless octopus; seafloor with manganese nodules and sponge stalks (s11-s13)
    NF = 48
    g, h = seafloor(20, 120, 0.2, seed=6, cols=((0.08, 0.075, 0.066), (0.2, 0.19, 0.17)), bumps=0.15)
    nod = plain_mat('nodx', (0.012, 0.011, 0.01), 0.55); nod.name = 'nod'
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0); src = bpy.context.object; src.data.materials.append(nod); src.hide_render = True; bpy.ops.object.shade_smooth()
    rng = np.random.default_rng(9)
    for k in range(380):
        x, y = rng.uniform(-6, 6), rng.uniform(-2, 10); s_ = rng.uniform(0.05, 0.14)
        o_ = bpy.data.objects.new('n', src.data); S.collection.objects.link(o_); o_.location = (x, y, h(x, y) + s_ * 0.2); o_.scale = (s_, s_ * rng.uniform(0.7, 1), s_ * 0.55)
    spg = plain_mat('spgx', (0.75, 0.72, 0.62), 0.6); spg.name = 'spg'
    stalks = [(0.55, 0.7), (-0.8, 1.6), (1.6, 2.6), (-1.9, 3.8)]
    for (x, y) in stalks:
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.012, depth=0.7); st = bpy.context.object; st.location = (x, y, h(x, y) + 0.35); st.rotation_euler = (0.12, -0.1, 0); st.data.materials.append(spg)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.12); bs = bpy.context.object; bs.location = (x, y, h(x, y) + 0.02); bs.scale = (1, 1, 0.5); bs.data.materials.append(nod)
    eggs((0.55 + 0.04, 0.7, h(0.55, 0.7) + 0.45), n=14, spread=(0.03, 0.03, 0.2), size=0.035, seed=2)
    o = Octopus('casp', 0.42, (0.92, 0.9, 0.86), web=0.2, trans=0.35, mantle=(0.3, 0.27, 0.36), arm_r=0.09)
    o.root.location = (0.0, 0.2, h(0, 0.2) + 0.13); o.root.rotation_euler = (0, 0, math.radians(110))
    l1 = spot((-1.5, -3.5, 2.8), (0.2, 0.6, 0), 1600, 0.55, (1.0, 0.97, 0.92)); l2 = spot((1.5, -3.0, 2.8), (0.4, 1.2, 0), 900, 0.6, (1.0, 0.97, 0.92))
    snow(500, ((-5, 5), (-4, 8), (-0.5, 4)), glow=0.03)
    def frame(f):
        t = f / FPS; u = f / NF
        o.pose(t, spread=1.25, curl=1.4, wave=0.3, freq=0.3, lens=0.95)
        look(cam, lerp((-1.0, -2.3, 1.15), (-0.3, -1.6, 0.8), ss(u)), lerp((0.1, 0.4, 0.1), (0.3, 0.6, 0.2), u)); cam.data.lens = 30
    finish(frame, NF, cam)

elif SHOT in ('dumbo', 'trench', 'thumb'):
    # Grimpoteuthis (dumbo octopus): ear-like fins, webbed arms with cirri. 'trench' = lander-camera view at 6,957 m (s01, s15)
    NF = 56 if SHOT != 'dumbo' else 48
    g, h = seafloor(26, 130, 0.25, seed=21, cols=((0.07, 0.068, 0.062), (0.17, 0.165, 0.15)), bumps=0.25)
    o = Octopus('dum', 0.9, (0.86, 0.6, 0.52), cirrate=True, web=0.78, trans=0.3, mantle=(0.3, 0.27, 0.32), arm_r=0.055)
    if SHOT == 'trench':
        # baited lander frame in the corner of view + its lights
        frame_m = plain_mat('lander', (0.6, 0.6, 0.62), 0.35, 0.8)
        bpy.ops.mesh.primitive_cube_add(size=1.0); bt = bpy.context.object; bt.scale = (0.18, 0.18, 0.1); bt.location = (-0.9, 0.9, h(-0.9, 0.9) + 0.1); bt.data.materials.append(plain_mat('bait', (0.3, 0.28, 0.22), 0.7))
        spot((-1.4, -1.6, 2.2), (0.2, 1.8, 0), 1400, 0.95, (0.95, 0.97, 1.0))
    else:
        spot((-1.5, -3.0, 2.0), (0, 0, 0.6), 700, 0.5, (1.0, 0.97, 0.92)); spot((1.8, -2.4, 1.0), (0, 0, 0.6), 250, 0.5, (1.0, 0.97, 0.92))
    area((0, 2, 8), (0, 2, 0), 40, 10, (0.3, 0.45, 0.6))
    snow(600, ((-6, 6), (-5, 8), (-0.5, 5)), glow=0.03)
    def frame(f):
        t = f / FPS; u = f / NF
        stroke = 0.5 + 0.5 * math.sin(2 * math.pi * 0.35 * t)
        o.pose(t, spread=0.7 + 0.4 * stroke, curl=-0.4 + 1.0 * stroke, wave=0.12, freq=0.35, flap=0.45, lens=0.95)
        if SHOT == 'trench':
            x = lerp((2.2, 2.6, 0), (0.15, 0.7, 0), ss(u * 1.2))[0]; y = lerp((2.2, 2.6, 0), (0.15, 0.7, 0), ss(u * 1.2))[1]
            o.root.location = (x, y, h(x, y) + 0.55 + 0.06 * math.sin(t * 2)); o.root.rotation_euler = (0, math.radians(-20), math.radians(200 - 30 * u))
            look(cam, (-0.4, -1.9, 1.0), (0.3, 1.0, 0.45)); cam.data.lens = 22
        elif SHOT == 'thumb':
            o.pose(1.0, spread=1.25, curl=0.95, wave=0.0, flap=0.0)
            o.root.location = (0.2, 0.6, h(0.2, 0.6) + 0.75); o.root.rotation_euler = (0, math.radians(-12), math.radians(160))
            look(cam, (-0.6, -1.9, 1.0), (0.2, 0.6, 0.85)); cam.data.lens = 34
        else:
            o.root.location = (0.15 * u, 0, h(0, 0) + 0.95 + 0.12 * math.sin(t * 1.4)); o.root.rotation_euler = (0, math.radians(-15), math.radians(150 + 25 * u))
            look(cam, lerp((-2.0, -3.2, 1.5), (-1.4, -2.6, 1.25), ss(u)), (0.1, 0, 0.8)); cam.data.lens = 32
    finish(frame, NF, cam)
