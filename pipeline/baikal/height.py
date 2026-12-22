# Lake Baikal heightmap: REAL shoreline (GSHHS full-res via basemap-data-hires, incl. Olkhon island),
# SCHEMATIC lake-floor depths built from published basin maxima (INTAS/Limnological Institute):
# South basin 1,461 m, Central 1,642 m (53.25N 108.09E), North 904 m (54.35N 108.71E). Elevations are metres
# relative to the lake surface (455.5 m a.s.l.). Land relief is schematic (ranges rise ~2 km above the lake).
import numpy as np
from mpl_toolkits.basemap import Basemap
from matplotlib.path import Path
from scipy import ndimage
lon0, lon1, lat0, lat1, res = 103.4, 110.4, 51.2, 56.05, 0.008
lons = np.arange(lon0, lon1, res); lats = np.arange(lat1, lat0, -res)
LO, LA = np.meshgrid(lons, lats)
m = Basemap(projection='cyl', llcrnrlon=103.0, llcrnrlat=51.0, urcrnrlon=110.5, urcrnrlat=56.2, resolution='f')
pts = np.c_[LO.ravel(), LA.ravel()]
lake = np.zeros(LO.shape, bool); isl = np.zeros(LO.shape, bool)
for (x, y), t in zip(m.coastpolygons, m.coastpolygontypes):
    x = np.asarray(x); y = np.asarray(y)
    if t == 2 and len(x) > 2000:
        lake |= Path(np.c_[x, y]).contains_points(pts).reshape(LO.shape)
    if t == 3 and len(x) > 300:
        isl |= Path(np.c_[x, y]).contains_points(pts).reshape(LO.shape)
lake &= ~isl
kx = 111.32 * np.cos(np.radians(53.5)) * res; ky = 110.6 * res
dist = ndimage.distance_transform_edt(lake, sampling=(ky, kx))      # km from shore
# along-lake coordinate: project onto a polyline following the lake axis (SW -> NE)
axis = np.array([(103.9, 51.65), (105.2, 51.75), (106.2, 52.25), (107.2, 52.95), (108.2, 53.45), (108.75, 54.1), (109.2, 54.9), (109.6, 55.6)])
def axis_param(lo, la):
    best = np.full(lo.shape, 1e9); s_best = np.zeros(lo.shape); s0 = 0.0
    for (a, b) in zip(axis[:-1], axis[1:]):
        ax, ay = (a[0]) * kx / res, a[1] * ky / res; bx, by = b[0] * kx / res, b[1] * ky / res
        px, py = lo * kx / res, la * ky / res
        vx, vy = bx - ax, by - ay; L2 = vx * vx + vy * vy
        u = np.clip(((px - ax) * vx + (py - ay) * vy) / L2, 0, 1)
        d = np.hypot(px - ax - u * vx, py - ay - u * vy)
        upd = d < best; best = np.where(upd, d, best); s_best = np.where(upd, s0 + u * np.sqrt(L2), s_best); s0 += np.sqrt(L2)
    return s_best, s0
S, STOT = axis_param(LO, LA)
def s_of(lo, la):
    s, _ = axis_param(np.array([lo]), np.array([la])); return float(s[0])
# along-axis maximum depth profile (schematic, anchored to published maxima)
anchors = [
    (s_of(104.0, 51.7), 900), (s_of(105.37, 51.78), 1461), (s_of(105.9, 52.1), 1350),
    (s_of(106.35, 52.35), 450),   # saddle off the Selenga delta (schematic)
    (s_of(107.2, 52.95), 1450), (s_of(108.09, 53.25), 1642), (s_of(108.5, 53.6), 1250),
    (s_of(108.75, 54.0), 330),    # submarine ridge between Central and North basins (schematic)
    (s_of(108.71, 54.35), 904), (s_of(109.2, 54.9), 820), (s_of(109.55, 55.5), 250),
]
anchors.sort()
xs = [a[0] for a in anchors]; ys = [a[1] for a in anchors]
DMAX = np.interp(S, xs, ys)
rng = np.random.default_rng(4)
def smooth_noise(scale, amp):
    z = rng.normal(size=(LA.shape[0] // scale + 2, LA.shape[1] // scale + 2))
    z = ndimage.zoom(z, scale, order=3)[:LA.shape[0], :LA.shape[1]]
    return z * amp
# basin cross-section: steep west (Primorsky/Baikal ranges), gentler east; floor flat
wid = ndimage.maximum_filter(dist, size=61)            # local half-width proxy
x = np.clip(dist / np.maximum(wid * 0.55, 2.0), 0, 1)
prof = 3 * x ** 2 - 2 * x ** 3
depth = DMAX * prof ** 0.8
# Selenga delta shallows + Proval Bay (very shallow) + Maloe More (shallow strait west of Olkhon)
selenga = np.exp(-(((LO - 106.25) / 0.35) ** 2 + ((LA - 52.25) / 0.16) ** 2))
proval = np.exp(-(((LO - 106.62) / 0.12) ** 2 + ((LA - 52.42) / 0.07) ** 2))
malo = np.exp(-(((LO - 107.05) / 0.35) ** 2 + ((LA - 53.05) / 0.25) ** 2)) * (LO < 107.35)
depth = depth * (1 - 0.85 * selenga) * (1 - 0.99 * proval) * (1 - 0.8 * malo)
depth += (smooth_noise(10, 1.0) * 35 + smooth_noise(4, 1.0) * 12) * np.clip(prof, 0, 1)
depth = np.where(lake, np.clip(depth, 0, 1642), 0)
# make sure the published deepest point is the max
iy, ix = np.argmin(abs(lats - 53.25)), np.argmin(abs(lons - 108.09))
depth = np.where(lake, np.minimum(depth, 1641.0), 0); depth[iy, ix] = 1642.0
depth = np.where(lake, ndimage.gaussian_filter(depth, 1.2), 0); depth = depth * (1642.0 / depth.max())
# land relief (schematic): ranges rise ~1.5-2 km above the lake (Britannica: some > 2,000 m above the surface)
landd = ndimage.distance_transform_edt(~lake & ~isl, sampling=(ky, kx)) if False else ndimage.distance_transform_edt(~lake, sampling=(ky, kx))
ridge = (1550 * np.exp(-((landd - 16.0) / 13.0) ** 2) + 650 * (1 - np.exp(-landd / 25.0))) * (0.8 + 0.2 * ndimage.gaussian_filter(smooth_noise(20, 1.0), 6) * 3) + 90 * ndimage.gaussian_filter(smooth_noise(5, 1.0), 2) * np.clip(landd / 6, 0, 1)
delta_flat = np.exp(-(((LO - 106.4) / 0.6) ** 2 + ((LA - 52.05) / 0.35) ** 2))     # Selenga lowland
ridge = ridge * (1 - 0.85 * delta_flat)
landh = np.maximum(ndimage.gaussian_filter(ridge, 1.5), 3.0) * np.clip(landd / 1.2, 0, 1) + 1.0
olkhon = isl
landh = np.where(olkhon, 180 + 420 * np.clip(ndimage.distance_transform_edt(olkhon, sampling=(ky, kx)) / 4.0, 0, 1) * (LO > 107.2), landh)
elev = np.where(lake, -depth, landh).astype(np.float32)
np.savez_compressed('/home/claude/bk/bk_height.npz', elev=elev, lons=lons, lats=lats, lake=lake)
area = lake.sum() * kx * ky; vol = (depth * lake).sum() * kx * ky / 1000.0
print('grid', elev.shape, 'lake area km2 ~', int(area), 'volume km3 ~', int(vol), 'max', depth.max())
for L in (100, 375, 500, 1000, 1400):
    lab, n = ndimage.label(lake & (depth > L)); print('basins deeper than', L, 'm:', n, 'big:', sum(np.bincount(lab.ravel())[1:] > 400))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.figure(figsize=(10, 7)); plt.imshow(elev, cmap='terrain', vmin=-1700, vmax=2000); plt.colorbar(); plt.savefig('/home/claude/bk/height_preview.png', dpi=70)
