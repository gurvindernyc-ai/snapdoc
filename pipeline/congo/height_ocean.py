# Congo Canyon + channel heightmap: REAL coastline (GSHHS full-res via basemap-data-hires);
# SCHEMATIC seafloor anchored to published numbers:
#  - canyon head 28 km inland up the estuary at 21 m; canyon 280 km long to the base of the slope at ~2,650 m;
#    walls highest (~1,100 m) where the axis is ~1,800 m deep; ~14 km rim to rim (Britannica, Congo Canyon)
#  - cable breaks: SAT-3 at 5.946S 9.416E, 3,573 m water depth; WACS at 5.722S 8.303E, 4,098 m
#    (Talling et al. 2022, Nature Communications, Supplementary Table 1) -> the channel passes these points
#  - terminal lobes ~5,000 m deep, ~750 km off the coast (Sen et al. 2017; Bessette et al. 2017)
#  - fan-valley relief falls from ~180 m to ~30 m down the fan (Britannica)
# The channel route between those anchor points and the lobe position are approximate (labelled on screen).
import numpy as np
from mpl_toolkits.basemap import Basemap
from matplotlib.path import Path
from scipy import ndimage
lon0, lon1, lat0, lat1, res = 5.0, 13.4, -8.3, -4.1, 0.01
lons = np.arange(lon0, lon1, res); lats = np.arange(lat1, lat0, -res)
LO, LA = np.meshgrid(lons, lats); ny, nx = LO.shape
kx = 111.32 * np.cos(np.radians(6.0)) * res; ky = 110.6 * res
m = Basemap(projection='cyl', llcrnrlon=4.5, llcrnrlat=-9.0, urcrnrlon=14.0, urcrnrlat=-3.5, resolution='f')
pts = np.c_[LO.ravel(), LA.ravel()]
land = np.zeros(LO.shape, bool)
for (x, y), t in zip(m.coastpolygons, m.coastpolygontypes):
    x = np.asarray(x); y = np.asarray(y)
    if t == 1 and len(x) > 20: land |= Path(np.c_[x, y]).contains_points(pts).reshape(LO.shape)
sea = ~land
dc = ndimage.distance_transform_edt(sea, sampling=(ky, kx))                 # km from coast
# regional seafloor vs distance from the coast (schematic, anchored to the cable-break depths)
anc_d = [0, 15, 70, 150, 250, 326, 450, 700, 950]
anc_z = [0, -40, -160, -1300, -2650, -3573, -4098, -4950, -5050]
floor = np.interp(dc, anc_d, anc_z)
rng = np.random.default_rng(5)
def sn(scale, amp):
    z = rng.normal(size=(ny // scale + 2, nx // scale + 2)); z = ndimage.zoom(z, scale, order=3)[:ny, :nx]; return z * amp
def nrm(z): z = z - z.mean(); return np.clip(z / (z.std() + 1e-9), -2.5, 2.5)
floor = floor + (nrm(ndimage.gaussian_filter(sn(20, 1), 3)) * 70 + nrm(sn(4, 1)) * 12) * np.clip(dc / 60, 0, 1)
# slope gullies
floor = floor + nrm(ndimage.gaussian_filter(sn(3, 1), 0.8)) * 45 * np.exp(-((dc - 190) / 70) ** 2)
# canyon / channel route (approximate between anchors; passes the two cable-break points)
route = [(12.62, -5.98), (12.42, -6.03), (12.25, -6.06), (11.95, -6.12), (11.6, -6.12), (11.2, -6.02), (10.75, -5.92),
         (10.25, -5.88), (9.85, -5.93), (9.416, -5.946), (9.0, -5.86), (8.65, -5.74), (8.303, -5.722), (7.9, -5.8),
         (7.45, -5.98), (7.0, -6.18), (6.55, -6.36), (6.1, -6.5)]
# densify with a smooth (Catmull-Rom) curve plus gentle meanders
P = np.array(route)
def cr(p0, p1, p2, p3, u):
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)
Pe = np.vstack([P[0], P, P[-1]]); C = []
for k in range(1, len(Pe) - 2):
    for u in np.linspace(0, 1, 120, endpoint=False): C.append(cr(Pe[k - 1], Pe[k], Pe[k + 1], Pe[k + 2], u))
C = np.array(C)
seg = np.r_[0, np.cumsum(np.hypot(np.diff(C[:, 0]) * 111.32 * np.cos(np.radians(6)), np.diff(C[:, 1]) * 110.6))]
# meanders on the fan (grow with distance)
tang = np.gradient(C, axis=0); nrmv = np.c_[-tang[:, 1], tang[:, 0]]; nrmv /= np.linalg.norm(nrmv, axis=1)[:, None]
mamp = np.clip((seg - 300) / 200, 0, 1) * 0.06
C = C + nrmv * (mamp * np.sin(seg / 9.0))[:, None]
seg = np.r_[0, np.cumsum(np.hypot(np.diff(C[:, 0]) * 111.32 * np.cos(np.radians(6)), np.diff(C[:, 1]) * 110.6))]
print('route length km ~', int(seg[-1]))
ij = np.c_[np.round((lat1 - C[:, 1]) / res).astype(int), np.round((C[:, 0] - lon0) / res).astype(int)]
ok = (ij[:, 0] >= 0) & (ij[:, 0] < ny) & (ij[:, 1] >= 0) & (ij[:, 1] < nx)
cl = np.zeros(LO.shape, bool); cl[ij[ok, 0], ij[ok, 1]] = True
dist, (ii, jj) = ndimage.distance_transform_edt(~cl, sampling=(ky, kx), return_indices=True)
sidx = np.full(LO.shape, -1.0); sidx[ij[ok, 0], ij[ok, 1]] = seg[ok]
S = sidx[ii, jj]
# canyon relief (m below the surrounding floor) and half-width (km) along the route
relief = np.interp(S, [0, 28, 60, 110, 170, 230, 280, 330, 600, 900, 1130], [5, 60, 400, 800, 1100, 900, 500, 180, 90, 40, 25])
halfw = np.interp(S, [0, 28, 85, 170, 280, 330, 1130], [0.8, 1.5, 4.0, 7.0, 5.0, 2.0, 1.2])
x = np.clip(dist / halfw, 0, 1.5)
vshape = np.clip(1 - x, 0, 1) ** 1.15
terr = np.clip(1 - x / 1.4, 0, 1) ** 2 * 0.15 * (S > 280)                       # levees/terraces on the fan
elev = floor - relief * vshape + relief * terr * 0.2
# keep the head of the canyon inside the estuary (route starts 28 km inland)
elev = np.where(land & (dist < halfw) & (S < 40), -21 - relief * vshape, elev)
# terminal lobes: broad, low sediment mounds at the end of the channel
endlo, endla = C[-1]
lob = np.exp(-(((LO - endlo + 0.15) / 0.55) ** 2 + ((LA - endla - 0.02) / 0.35) ** 2))
elev = elev + 70 * lob * (1 - 0.6 * np.clip(1 - dist / 4, 0, 1))
# land (schematic low coastal relief)
landd = ndimage.distance_transform_edt(land, sampling=(ky, kx))
landh = np.clip(landd * 4, 0, 350) * (0.8 + 0.25 * nrm(ndimage.gaussian_filter(sn(12, 1), 2))) + 5
inland_ch = land & (dist < halfw * 1.2) & (S < 40)
elev = np.where(land & ~inland_ch, landh, elev)
np.savez_compressed('/home/claude/cg/ocean_height.npz', elev=elev.astype(np.float32), lons=lons, lats=lats, sea=sea,
                    route=C, seg=seg, S=S.astype(np.float32), dist=dist.astype(np.float32))
print('grid', elev.shape, 'min', elev.min())
for name, lo, la in (('SAT-3', 9.416, -5.946), ('WACS', 8.303, -5.722)):
    i, j = int(round((lat1 - la) / res)), int(round((lo - lon0) / res)); print(name, 'elev', int(elev[i, j]), 'route km', int(S[i, j]))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(2, 1, figsize=(14, 11))
ax[0].imshow(elev, cmap='terrain', vmin=-5200, vmax=600)
ax[1].plot(seg, [elev[min(max(i, 0), ny - 1), min(max(j, 0), nx - 1)] for i, j in ij]); ax[1].set_title('axis depth')
plt.savefig('/home/claude/cg/ocean_preview.png', dpi=55)
