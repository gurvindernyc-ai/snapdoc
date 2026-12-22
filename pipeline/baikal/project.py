# Project key lon/lat points into each terrain shot's screen space (for on-screen markers)
import json
src = open('/home/claude/snapdoc/pipeline/baikal/terrain.py').read()
exec(src[:src.index('for s in shots:')])
from bpy_extras.object_utils import world_to_camera_view
PTS = {'proval': (106.62, 52.42, 0), 'angara': (104.82, 51.87, 0), 'deepest': (108.09, 53.25, -1642),
       'south': (105.37, 51.78, -1461), 'north': (108.71, 54.35, -904), 'central': (108.09, 53.25, -1642), 'olkhon': (107.4, 53.15, 300)}
out = {}
for s in SHOTS:
    place(s); bpy.context.view_layer.update(); out[s] = {}
    for k, (lo, la, z) in PTS.items():
        x, y = lonlat(lo, la); v = world_to_camera_view(sc, cam, mathutils.Vector((x, y, z * EX)))
        out[s][k] = (round(v.x, 4), round(1 - v.y, 4), round(v.z, 2))
json.dump(out, open('/home/claude/bk/proj.json', 'w'), indent=1); print(json.dumps(out))
