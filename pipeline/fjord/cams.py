import math, json
FPS = 24; T_END = 52.5
def cx(z): return 220 * math.sin(z * 0.0011) + 90 * math.sin(z * 0.0027 + 1)
def ease(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)
def lerp(a, b, t): return [a[i] + (b[i] - a[i]) * t for i in range(len(a))]
def P(z, y, dx=0): return [cx(z) + dx, y, z]
# shots: (t0, t1, pos0, pos1, tgt0, tgt1, fov)
SHOTS = [
 (0.0, 8.1,  P(-300, 1500), P(400, 1420), P(3200, 500), P(3600, 450), 62),
 (8.1, 17.6, P(400, 1420),  P(1500, 650), P(3600, 450), P(4400, 120), 62),
 (17.6, 23.0, P(1500, 650), P(2350, 110), P(4400, 120), P(5600, 40), 60),
 (23.0, 32.9, P(2350, 110), P(3560, 26),  P(5600, 40),  P(6200, 30), 58),
 (32.9, 43.0, P(3700, 42, -110), P(3760, 38, -95), P(3900, 14, 25), P(3990, 14, 30), 50),
 (43.0, T_END, P(3560, 95, -60), P(3000, 820), P(4300, 0), P(5600, 0), 56),
]
def ice(t):
    if t < 8.6: return 900.0
    if t < 17.0: return 900 - 840 * ease((t - 8.6) / 8.4)
    if t < 19.0: return 60 - 500 * ease((t - 17.0) / 2.0)
    return -1000.0
def water(t):
    if t < 18.4: return -220.0
    if t < 21.8: return -220 + 220 * ease((t - 18.4) / 3.4)
    return 0.0
def cam(t):
    for (a, b, p0, p1, t0, t1, fov) in SHOTS:
        if a <= t < b or (b == T_END and t >= a):
            u = (t - a) / (b - a)
            # shots 1-3 are one continuous move (smooth start/end only at the ends)
            return lerp(p0, p1, u if a in (0.0, 8.1, 17.6) else ease(u) * 0.85 + u * 0.15), lerp(t0, t1, u), fov
def boat(t):
    z = 3700 + t * 4.0
    return [cx(z) + 30, 0.0, z]
if __name__ == '__main__':
    with open('cams.txt', 'w') as f:
        for k in range(int(T_END * FPS)):
            t = k / FPS; p, g, fov = cam(t)
            f.write(' '.join(f'{v:.3f}' for v in p + g + [fov, ice(t), water(t), t]) + '\n')
    print('frames', int(T_END * FPS))
