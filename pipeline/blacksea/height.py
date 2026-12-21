# Black Sea heightmap: REAL coastline (global_land_mask), SCHEMATIC depth from published figures
import numpy as np
from global_land_mask import globe
from scipy import ndimage
lon0, lon1, lat0, lat1, res = 26.5, 42.5, 40.2, 47.6, 0.02
lons = np.arange(lon0, lon1, res); lats = np.arange(lat1, lat0, -res)
LO, LA = np.meshgrid(lons, lats)
land = globe.is_land(LA, LO)
sea = ~land
# keep only Black Sea + Azov connected component (seed in centre of Black Sea)
lab, n = ndimage.label(sea)
seed = lab[np.argmin(abs(lats-43.2)), np.argmin(abs(lons-34.0))]
bs = lab == seed
kx = 111.32*np.cos(np.radians(43.5))*res; ky = 110.6*res
dist = ndimage.distance_transform_edt(bs, sampling=(ky, kx))      # km from coast
azov = bs & (LA > 45.3) & (LO > 34.8)
# shelf width (km) schematic: wide in NW (published: shelf <100 m = ~25% of area, mostly NW)
nw = np.clip((44.6 - LA) * -1.0, 0, 1) * 0 + np.clip((LA - 43.0) / 1.6, 0, 1) * np.clip((32.6 - LO) / 3.5, 0, 1)
shelfw = 12 + 190 * nw
rng = np.random.default_rng(3)
def smooth_noise(scale, amp):
    z = rng.normal(size=(LA.shape[0]//scale+2, LA.shape[1]//scale+2))
    z = ndimage.zoom(z, scale, order=3)[:LA.shape[0], :LA.shape[1]]
    return z * amp
n1 = smooth_noise(12, 1.0); n2 = smooth_noise(4, 0.35)
depth = np.zeros_like(dist)
x = dist / shelfw
shelf = 120 * np.clip(x, 0, 1) ** 0.9
slope_x = np.clip((dist - shelfw) / 55.0, 0, 1)
slope = (2050 - 120) * (3 * slope_x**2 - 2 * slope_x**3)
# gentle abyssal bowl to 2,212 m (deepest point schematic, south-central basin)
bowl = 162 * np.exp(-(((LO - 34.3) / 3.2) ** 2 + ((LA - 42.6) / 0.9) ** 2))
depth = shelf + slope + bowl * slope_x
# canyons on the slope (schematic)
depth += (n1 * 90 + n2 * 40) * np.clip(slope_x * (1 - slope_x) * 4, 0, 1)
depth[azov] = np.minimum(depth[azov], 14 * np.clip(dist[azov] / 25, 0, 1))
depth = np.where(bs, depth, 0)
depth = np.where(bs, depth + 8*smooth_noise(3,1)*np.clip(depth/300,0,1), 0)
depth = np.clip(depth, 0, 2212)
# land relief (schematic): Caucasus, Pontic mts, Crimea mountains, low plains north
mt = 2400 * np.exp(-(((LO - 41.5) / 2.0) ** 2 + ((LA - 43.0) / 0.5) ** 2) / 1.0) * (LO > 37)
pon = 1400 * np.exp(-((LA - 40.85) / 0.45) ** 2) * (LO > 30.5)
cri = 900 * np.exp(-(((LO - 34.2) / 0.8) ** 2 + ((LA - 44.6) / 0.15) ** 2))
bal = 900 * np.exp(-(((LO - 26.8) / 1.0) ** 2 + ((LA - 42.6) / 0.5) ** 2))
landh = 30 + 25 * smooth_noise(25, 1) + (mt + pon + cri + bal) * (0.75 + 0.25 * smooth_noise(14, 1))
landh = ndimage.gaussian_filter(landh, 2)
landd = ndimage.distance_transform_edt(~bs, sampling=(ky, kx))
landh = np.maximum(landh, 12)
landh *= np.clip(landd / 8, 0, 1)
landh = np.maximum(landh, 0.5)
elev = np.where(bs, -depth, landh)
np.savez_compressed('bs_height.npz', elev=elev.astype(np.float32), lons=lons, lats=lats, bs=bs)
area = bs.sum() * kx * ky
sh = (bs & (depth < 100)).sum() / bs.sum()
print('grid', elev.shape, 'sea area km2 ~', int(area), 'shelf<100m frac', round(sh, 3), 'max depth', depth.max())
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.figure(figsize=(12, 6)); plt.imshow(elev, cmap='terrain', vmin=-2300, vmax=2400); plt.colorbar(); plt.savefig('height_preview.png', dpi=70)
