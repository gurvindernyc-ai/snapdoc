# Project key lon/lat points into each terrain shot's screen space (for on-screen markers). Run per map.
import os, sys, json
os.environ['NORENDER'] = '1'
mapname = sys.argv[sys.argv.index('--') + 1]
sys.argv = ['x', '--', mapname]
exec(open('/home/claude/snapdoc/pipeline/congo/terrain.py').read())
from bpy_extras.object_utils import world_to_camera_view
O = np.load('/home/claude/cg/ocean_height.npz'); route = O['route']
PTS = {
 'river': {'malebo': {'kinshasa': (15.31, -4.33, 290), 'brazzaville': (15.27, -4.26, 290), 'pool': (15.45, -4.2, 270)},
           'overview': {'malebo': (15.4, -4.25, 270), 'luozi': (14.13, -4.95, 150), 'matadi': (13.45, -5.82, 10), 'atlantic': (12.3, -6.05, 0)}},
 'gorge': {'gorge': {'deep': (14.086, -5.02, -150)}},
 'estuary': {'estuary': {'head': (12.481, -6.013, -30), 'mouth': (12.32, -6.05, 0)}},
 'ocean': {'wide': {'sat3': (9.416, -5.946, -3573), 'wacs': (8.303, -5.722, -4098), 'mouth': (12.3, -6.05, 0), 'lobes': (float(route[-1, 0]), float(route[-1, 1]), -4900)},
           'shelf': {'head': (12.5, -6.03, -100)}, 'canyon': {'walls': (11.15, -6.0, -1500)}},
}[mapname]
out = {}
for shot, pts in PTS.items():
    place(shot); bpy.context.view_layer.update(); out[shot] = {}
    for k, (lo, la, z) in pts.items():
        x, y = lonlat(lo, la); v = world_to_camera_view(sc, cam, mathutils.Vector((x, y, z * EX)))
        out[shot][k] = (round(v.x, 4), round(1 - v.y, 4), round(v.z, 2))
    if shot == 'wide':
        rr = []
        for lo, la in route[::6]:
            i = int(round((O['lats'][0] - la) / 0.01)); j = int(round((lo - O['lons'][0]) / 0.01))
            z = float(O['elev'][min(max(i, 0), O['elev'].shape[0] - 1), min(max(j, 0), O['elev'].shape[1] - 1)])
            x, y = lonlat(lo, la); v = world_to_camera_view(sc, cam, mathutils.Vector((x, y, z * EX))); rr.append((round(v.x, 4), round(1 - v.y, 4)))
        out[shot]['route'] = rr
P = '/home/claude/cg/proj.json'
allp = json.load(open(P)) if os.path.exists(P) else {}
allp.update(out); json.dump(allp, open(P, 'w'), indent=0); print('PROJ', mapname, list(out))
