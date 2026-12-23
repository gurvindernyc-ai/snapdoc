# Lower Congo heightmap: REAL river course (WDBII rivers + GSHHS Malebo Pool/coast via basemap-data-hires),
# SCHEMATIC riverbed and valley relief anchored to published numbers:
#  - Malebo Pool to Matadi: 32 rapids, total drop ~260 m over ~354 km (Britannica, Livingstone Falls)
#  - cataracts followed by pools ~100 m deep; >200 m (often ~220 m) somewhere 130-200 km below Kinshasa
#    (Oberg et al. 2009 USGS; Alsdorf et al. 2016 Rev. Geophys.)
#  - submarine canyon head 28 km inland up the estuary, 21 m deep (Britannica, Congo Canyon)
# Stored: elev  = absolute elevation (m) for geometry; rel = elevation relative to the LOCAL river surface
# (used for draining: the river level drops uniformly relative to its own surface).
import numpy as np
from mpl_toolkits.basemap import Basemap
from matplotlib.path import Path
from scipy import ndimage
from skimage.graph import route_through_array
import os
WIN = [float(v) for v in os.environ.get('WIN', '12.15,15.75,-6.45,-3.95,0.004').split(',')]
OUTN = os.environ.get('OUTN', 'river')
m = Basemap(projection='cyl', llcrnrlon=11.5, llcrnrlat=-7.0, urcrnrlon=16.2, urcrnrlat=-3.5, resolution='f')
# --- 1. main-stem centre line, routed once along WDBII rivers on a coarse grid, then smoothed (lon/lat polyline)
c0, c1, d0, d1, cr_ = 12.15, 15.75, -6.45, -3.95, 0.004
clons = np.arange(c0, c1, cr_); clats = np.arange(d1, d0, -cr_)
cny, cnx = len(clats), len(clons)
segs, _ = m._readboundarydata('rivers')
riv = np.zeros((cny, cnx), bool)
def cij(lo, la): return int(round((d1 - la) / cr_)), int(round((lo - c0) / cr_))
for sg in segs:
    sg = np.asarray(sg)
    for (a, b), (c, d) in zip(sg[:-1], sg[1:]):
        n = int(max(abs(c - a), abs(d - b)) / cr_ * 2) + 2
        for u in np.linspace(0, 1, n):
            i, j = cij(a + (c - a) * u, b + (d - b) * u)
            if 0 <= i < cny and 0 <= j < cnx: riv[i, j] = True
cpath, _ = route_through_array(np.where(riv, 1.0, 60.0), cij(15.24, -4.33), cij(13.2, -5.86), fully_connected=True, geometric=True)
cpath = np.array(cpath)
PL = np.c_[clons[cpath[:, 1]], clats[cpath[:, 0]]]
PL = np.c_[ndimage.gaussian_filter1d(PL[:, 0], 2.5, mode='nearest'), ndimage.gaussian_filter1d(PL[:, 1], 2.5, mode='nearest')]
n_river = len(PL)
est = [(13.2, -5.86), (13.05, -5.86), (12.85, -5.92), (12.62, -5.98), (12.45, -6.02), (12.3, -6.05), (12.15, -6.08), (11.9, -6.12)]
ep = []
for (a, b), (c, d) in zip(est[:-1], est[1:]):
    for u in np.linspace(0, 1, 60, endpoint=False): ep.append((a + (c - a) * u, b + (d - b) * u))
PL = np.vstack([PL, np.array(ep)])
dd = np.r_[0, np.cumsum(np.hypot(np.diff(PL[:, 0]) * 111.32 * np.cos(np.radians(5)), np.diff(PL[:, 1]) * 110.6))]
S_MATADI = dd[n_river]
print('river km Malebo->Matadi ~', int(S_MATADI), ' total ->', int(dd[-1]))
# --- 2. target grid
lon0, lon1, lat0, lat1, res = WIN
lons = np.arange(lon0, lon1, res); lats = np.arange(lat1, lat0, -res)
LO, LA = np.meshgrid(lons, lats); ny, nx = LO.shape
kx = 111.32 * np.cos(np.radians(5.0)) * res; ky = 110.6 * res
SC = 0.004 / res
pts = np.c_[LO.ravel(), LA.ravel()]
land = np.zeros(LO.shape, bool); pool = np.zeros(LO.shape, bool); isl = np.zeros(LO.shape, bool)
for (x, y), t in zip(m.coastpolygons, m.coastpolygontypes):
    x = np.asarray(x); y = np.asarray(y)
    if x.max() < lon0 - 0.1 or x.min() > lon1 + 0.1 or y.max() < lat0 - 0.1 or y.min() > lat1 + 0.1: continue
    P = Path(np.c_[x, y])
    if t == 1 and len(x) > 1000: land |= P.contains_points(pts).reshape(LO.shape)
    if t == 2 and x.min() > 15.2 and x.max() < 15.6: pool |= P.contains_points(pts).reshape(LO.shape)
    if t == 3 and x.min() > 15.2 and x.max() < 15.6: isl |= P.contains_points(pts).reshape(LO.shape)
    if t == 1 and len(x) < 1000 and x.min() > 12.2 and x.max() < 13.3: isl |= P.contains_points(pts).reshape(LO.shape)
pool &= ~isl
sea = ~land
# dense rasterisation of the smoothed centre line
fine = []; fs = []
for k in range(len(PL) - 1):
    n = int(max(abs(PL[k + 1, 0] - PL[k, 0]), abs(PL[k + 1, 1] - PL[k, 1])) / res * 3) + 2
    for u in np.linspace(0, 1, n, endpoint=False):
        fine.append(PL[k] + (PL[k + 1] - PL[k]) * u); fs.append(dd[k] + (dd[k + 1] - dd[k]) * u)
fine = np.array(fine); fs = np.array(fs)
fi = np.round((lat1 - fine[:, 1]) / res).astype(int); fj = np.round((fine[:, 0] - lon0) / res).astype(int)
ok = (fi >= 0) & (fi < ny) & (fj >= 0) & (fj < nx)
path = np.c_[fi[ok], fj[ok]]
cl = np.zeros(LO.shape, bool); cl[path[:, 0], path[:, 1]] = True
dist, (ii, jj) = ndimage.distance_transform_edt(~cl, sampling=(ky, kx), return_indices=True)
sidx = np.full(LO.shape, -1.0); sidx[path[:, 0], path[:, 1]] = fs[ok]
S = sidx[ii, jj]                                  # along-channel km of nearest centre-line point
# channel half-width (km): ~0.6-1 km in the gorge, widening down the estuary (schematic)
hw = np.interp(S, [0, 20, 120, 150, 165, 180, 220, S_MATADI, S_MATADI + 40, S_MATADI + 110, dd[-1]], [1.4, 0.8, 0.6, 0.5, 0.42, 0.5, 0.6, 0.55, 1.6, 4.5, 6.5])
x = np.clip(dist / hw, 0, 1.6)
inch = x < 1.0
# river-surface elevation (m a.s.l.): 270 at Malebo (Britannica: ~900 ft) stepping down to ~0 at Matadi
steps_s = np.linspace(8, S_MATADI - 5, 32)
zs_ = np.interp(S, [0, S_MATADI], [270, 3])
stair = np.zeros(LO.shape)
for k, s0 in enumerate(steps_s):
    stair += (S > s0) * (260.0 / 32) - (S > s0) * 0  # cumulative drop per rapid
zsurf = np.clip(270 - stair * 1.0, 1, 270)
zsurf = np.where(S > S_MATADI, np.interp(S, [S_MATADI, dd[-1]], [2, 0]), zsurf)
zsurf = ndimage.gaussian_filter(zsurf, 1.0 * SC)
# bed depth along channel: pools ~100 m between rapids, the deep reach >200 m (~220) 130-200 km below Kinshasa
ph = np.zeros_like(S)
for s0 in steps_s:
    ph = np.maximum(ph, np.exp(-((S - s0 - 4.0) / 3.2) ** 2))       # pool just below each rapid
pool_d = 18 + 82 * ph                                                # 18 m over rapids -> ~100 m in pools
deep = 220 * np.exp(-((S - 165) / 12.0) ** 2)                         # the deep reach (schematic position)
dmax = np.maximum(pool_d, deep)
# estuary: shallow (~20 m) banks, then the canyon head 28 km inland: floor falls away toward the mouth
head = dd[-1] - 28 - (dd[-1] - (S_MATADI + 110))                      # place head ~28 km before the coast line
mouth_s = S_MATADI + 110
can = np.clip((S - (mouth_s - 28)) / 28, 0, None)
dmax = np.where(S > S_MATADI, 22 + 25 * np.clip((S - S_MATADI) / 60, 0, 1), dmax)
dmax = np.where(S > mouth_s - 28, 21 + 180 * can ** 1.4, dmax)
prof = 1 - (3 * np.clip(x, 0, 1) ** 2 - 2 * np.clip(x, 0, 1) ** 3)
canyon_narrow = np.where(S > mouth_s - 28, np.clip(1 - dist / (0.55 + 0.4 * can), 0, 1), prof)
bed = -dmax * np.where(S > mouth_s - 28, np.maximum(canyon_narrow ** 0.7, 0.12 * prof), prof ** 0.55)
rng = np.random.default_rng(3)
def nrm(z): z = z - z.mean(); return np.clip(z / (z.std() + 1e-9), -2, 2)
SC = 0.004 / res
def sn(scale, amp):
    scale = max(1, int(round(scale * SC)))
    z = rng.normal(size=(ny // scale + 2, nx // scale + 2)); z = ndimage.zoom(z, scale, order=3)[:ny, :nx]; return z * amp
bed = bed + sn(3, 1.0) * 6 * prof + (nrm(sn(0.25, 1.0)) * 5 * prof if SC > 2 else 0)
# land relief above the local river surface (schematic Crystal Mountains / Mayombe: ~200-500 m above the river)
ldist = np.where(inch, 0, dist - hw)
valley = 260 * (1 - np.exp(-np.clip(ldist, 0, None) / 0.7)) + 140 * (1 - np.exp(-np.clip(ldist, 0, None) / 12))
h1 = nrm(ndimage.gaussian_filter(sn(18, 1.0), 3 * SC)); h2 = nrm(ndimage.gaussian_filter(sn(6, 1.0), 1.5 * SC))
h3 = nrm(ndimage.gaussian_filter(sn(0.6, 1.0), 1.0)) if SC > 2 else 0
fall = np.interp(S, [0, S_MATADI, mouth_s, dd[-1]], [1.0, 1.0, 0.3, 0.15])                   # lower relief near coast
landrel = np.maximum(8, (valley * (0.8 + 0.3 * h1) + 35 * h2 * np.clip(ldist / 3, 0, 1) + 3 * h3 + 25) * fall)
rel = np.where(inch, bed, landrel)
# Malebo Pool (real outline): broad and shallow (schematic ~5-15 m)
pd = ndimage.distance_transform_edt(pool, sampling=(ky, kx))
rel = np.where(pool, -np.clip(4 + pd * 2.0, 0, 15), rel)
rel = np.where(isl & ~sea, 6.0, rel)
# ocean side of this map: shallow shelf (detail lives in the ocean model)
rel = np.where(sea & ~pool & ~inch, -np.clip(12 + ndimage.distance_transform_edt(sea, sampling=(ky, kx)) * 2, 0, 120), rel)
zabs = np.where(sea & ~pool & ~inch, 0, np.where(pool, 270, zsurf)) + rel
wetmask = (inch | pool | sea)
np.savez_compressed(f'/home/claude/cg/{OUTN}_height.npz', PL=PL, PLdd=dd, elev=zabs.astype(np.float32), rel=rel.astype(np.float32), lons=lons, lats=lats,
                    wet=wetmask, S=S.astype(np.float32), path=path, dd=dd, smatadi=S_MATADI)
print('grid', zabs.shape, 'max depth', -rel[inch].min(), 'deep reach at S~165 km')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 2, figsize=(16, 6))
ax[0].imshow(rel, cmap='terrain', vmin=-230, vmax=500); ax[0].plot(path[:, 1], path[:, 0], 'r', lw=0.4)
ax[1].plot(fs[ok], -np.array([rel[i, j] for i, j in path])); ax[1].invert_yaxis(); ax[1].set_title('centre-line depth (m)')
plt.savefig(f'/home/claude/cg/{OUTN}_preview.png', dpi=60)
