import bpy, math
from mathutils import Vector, Euler
S = bpy.context.scene
M = bpy.data.materials
M_HULL, M_STRIPE, M_GLASS, M_LAMP = M['hull'], M['stripe'], M['dark'], M['lamp']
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

def aim(cam, loc, target, lens=28, focus=None, fstop=2.8, roll=0):
    cam.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    q = d.to_track_quat('-Z', 'Y'); e = q.to_euler(); e.rotate_axis('Z', math.radians(roll)); cam.rotation_euler = e
    cam.data.lens = lens
    if focus:
        cam.data.dof.use_dof = True; cam.data.dof.focus_distance = focus; cam.data.dof.aperture_fstop = fstop
    else:
        cam.data.dof.use_dof = False

