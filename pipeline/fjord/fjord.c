// Fjord terrain ray-marcher: heightmap terrain, ice sheet, water with reflections, mountain shadows, height fog, sky.
// usage: fjord W H cams.txt [only_frame]   -> raw RGB24 frames on stdout
// cams.txt lines: px py pz tx ty tz fov_deg ice_level water_level time
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <stdint.h>
#include <string.h>

typedef struct { float x, y, z; } v3;
static inline v3 V(float x, float y, float z) { v3 r = {x, y, z}; return r; }
static inline v3 add(v3 a, v3 b) { return V(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline v3 sub(v3 a, v3 b) { return V(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline v3 mul(v3 a, float s) { return V(a.x * s, a.y * s, a.z * s); }
static inline v3 vm(v3 a, v3 b) { return V(a.x * b.x, a.y * b.y, a.z * b.z); }
static inline float dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline v3 cross(v3 a, v3 b) { return V(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static inline v3 nrm(v3 a) { return mul(a, 1.0f / sqrtf(dot(a, a))); }
static inline v3 mixv(v3 a, v3 b, float t) { return add(mul(a, 1 - t), mul(b, t)); }
static inline float clampf(float x, float a, float b) { return x < a ? a : (x > b ? b : x); }
static inline float sm(float a, float b, float x) { float t = clampf((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }
static inline uint32_t hash2(int x, int y) { uint32_t h = (uint32_t)x * 374761393u + (uint32_t)y * 668265263u; h = (h ^ (h >> 13)) * 1274126177u; return h ^ (h >> 16); }
static inline float h01(int x, int y) { return (hash2(x, y) & 0xffffff) / 16777216.0f; }
static float vnoise(float x, float y) {
    int ix = (int)floorf(x), iy = (int)floorf(y); float fx = x - ix, fy = y - iy;
    float ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
    float a = h01(ix, iy), b = h01(ix + 1, iy), c = h01(ix, iy + 1), d = h01(ix + 1, iy + 1);
    return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy;
}
static float fbm(float x, float y, int o) { float s = 0, a = 0.5f; for (int i = 0; i < o; i++) { s += a * vnoise(x, y); x = x * 2.01f + 31.7f; y = y * 2.01f - 11.3f; a *= 0.5f; } return s; }
static float ridged(float x, float y, int o) {
    float s = 0, a = 0.5f, w = 1;
    for (int i = 0; i < o; i++) { float n = 1 - fabsf(vnoise(x, y) * 2 - 1); n *= n; s += n * a * w; w = clampf(n * 1.6f, 0, 1); x = x * 2.03f + 7.1f; y = y * 2.03f + 3.3f; a *= 0.5f; }
    return s;
}
// ---- world ----
#define X0 -2600.f
#define Z0 -2200.f
#define CELL 2.0f
#define NX 2600
#define NZ 5800
static float *HM;
float cx(float z) { return 220.f * sinf(z * 0.0011f) + 90.f * sinf(z * 0.0027f + 1.f); }
static float height_raw(float x, float z) {
    float d = fabsf(x - cx(z));
    float wall = 1 - expf(-powf(fmaxf(d - 160.f, 0) / 520.f, 1.9f));
    float base = -340.f + 1250.f * wall;
    float r = ridged(x * 0.0016f, z * 0.0016f, 7);
    float hills = r * (360.f + 460.f * sm(300.f, 1000.f, d)) * sm(120.f, 380.f, d);
    float small = (fbm(x * 0.01f, z * 0.01f, 4) - 0.5f) * 40.f;
    float h = base + hills + small * sm(150.f, 300.f, d);
    // fjord floor detail + sill near the mouth (z < 0 is the sea side)
    if (d < 250.f) h += (fbm(x * 0.004f, z * 0.004f, 3) - 0.5f) * 60.f;
    return h;
}
static void build_hm(const char *cache) {
    HM = malloc(sizeof(float) * NX * NZ);
    FILE *f = fopen(cache, "rb");
    if (f && fread(HM, sizeof(float), NX * NZ, f) == NX * NZ) { fclose(f); return; }
    #pragma omp parallel for schedule(dynamic, 16)
    for (int j = 0; j < NZ; j++) for (int i = 0; i < NX; i++) HM[j * NX + i] = height_raw(X0 + i * CELL, Z0 + j * CELL);
    f = fopen(cache, "wb"); fwrite(HM, sizeof(float), NX * NZ, f); fclose(f);
}
static inline float H(float x, float z) {
    float gx = (x - X0) / CELL, gz = (z - Z0) / CELL;
    gx = clampf(gx, 0, NX - 1.001f); gz = clampf(gz, 0, NZ - 1.001f);   // extend the edges outward
    int ix = (int)gx, iz = (int)gz; float fx = gx - ix, fz = gz - iz;
    const float *p = HM + iz * NX + ix;
    return (p[0] * (1 - fx) + p[1] * fx) * (1 - fz) + (p[NX] * (1 - fx) + p[NX + 1] * fx) * fz;
}
static inline v3 Nrm(float x, float z, float e) {
    return nrm(V(H(x - e, z) - H(x + e, z), 2 * e, H(x, z - e) - H(x, z + e)));
}
static v3 SUN; static float ICE, WL, T;

static v3 skycol(v3 d) {
    float el = d.y;
    v3 hor = V(1.15f, 0.66f, 0.34f), mid = V(0.45f, 0.52f, 0.72f), top = V(0.09f, 0.16f, 0.38f);
    v3 c = mixv(mixv(hor, mid, sm(-0.02f, 0.16f, el)), top, sm(0.12f, 0.7f, el));
    float s = fmaxf(0, dot(d, SUN));
    c = add(c, mul(V(1.3f, 0.75f, 0.42f), powf(s, 10.f) * 0.55f + powf(s, 120.f) * 1.2f));
    c = add(c, mul(V(7.f, 5.6f, 4.2f), sm(0.99955f, 0.9997f, s)));
    if (el > 0.0f) {   // clouds
        float k = 1.0f / (el + 0.06f); float u = d.x * k * 0.9f + T * 0.02f, v = d.z * k * 0.9f;
        float n = fbm(u, v * 0.6f, 6);
        float den = sm(0.47f, 0.75f, n) * sm(0.0f, 0.08f, el);
        v3 cc = add(V(0.55f, 0.55f, 0.66f), mul(V(1.4f, 0.8f, 0.5f), powf(s, 4.f) * 0.9f));
        cc = mul(cc, 0.75f + 0.35f * (1 - n));
        c = mixv(c, cc, den * 0.8f);
    }
    return c;
}
static v3 fogcol(v3 d) {
    float s = fmaxf(0, dot(d, SUN));
    return add(V(0.50f, 0.58f, 0.74f), mul(V(0.85f, 0.50f, 0.22f), powf(s, 6.f)));
}
static float shadow(v3 p) {
    float res = 1, t = 6;
    for (int i = 0; i < 40 && t < 6000; i++) {
        v3 q = add(p, mul(SUN, t)); float h = q.y - H(q.x, q.z);
        if (h < 0) return 0.05f;
        res = fminf(res, 12.f * h / t); t += fmaxf(h * 0.5f, 8.f + t * 0.03f);
        if (q.y > 1700.f) break;
    }
    return clampf(res, 0.05f, 1);
}
// march terrain; returns t or -1
static float march(v3 o, v3 d, float tmax, int steps) {
    float t = 1, lt = 0, lh = 0;
    for (int i = 0; i < steps && t < tmax; i++) {
        v3 p = add(o, mul(d, t)); float h = p.y - H(p.x, p.z);
        if (h < 0) {   // refine
            float a = lt, b = t;
            for (int k = 0; k < 6; k++) { float m = (a + b) * 0.5f; v3 q = add(o, mul(d, m)); if (q.y - H(q.x, q.z) < 0) b = m; else a = m; }
            return (a + b) * 0.5f;
        }
        lt = t; lh = h; t += fmaxf(h * 0.45f, 0.6f + t * 0.0025f);
    }
    (void)lh; return -1;
}
static v3 shade_terrain(v3 p, v3 d, float t, int cheap) {
    float e = fmaxf(CELL, t * 0.0012f);
    v3 n = Nrm(p.x, p.z, e);
    if (!cheap && t < 2500.f) {   // rocky strata bump on steep faces
        float k = (1 - n.y) * (1 - sm(800.f, 2500.f, t));
        v3 bp = V(fbm(p.y * 0.035f, p.z * 0.02f, 4) - 0.5f, (fbm(p.x * 0.05f, p.z * 0.05f, 3) - 0.5f) * 0.4f, fbm(p.x * 0.02f, p.y * 0.035f, 4) - 0.5f);
        n = nrm(add(n, mul(bp, 1.4f * k)));
    }
    float nz = fbm(p.x * 0.05f, p.z * 0.05f, cheap ? 2 : 3);
    v3 rock = mixv(V(0.20f, 0.20f, 0.22f), V(0.34f, 0.32f, 0.31f), nz);
    float snowline = 520.f + 180.f * fbm(p.x * 0.004f, p.z * 0.004f, 3);
    float snow = sm(snowline - 40, snowline + 60, p.y) * sm(0.45f, 0.7f, n.y);
    snow = fmaxf(snow, sm(0.80f, 0.9f, n.y) * sm(260.f, 420.f, p.y));
    float veg = (1 - sm(200.f, 360.f, p.y)) * sm(0.55f, 0.75f, n.y) * sm(2.f, 10.f, p.y - WL);
    float trees = cheap ? 0.5f : sm(0.4f, 0.75f, vnoise(p.x * 0.35f, p.z * 0.35f));
    v3 green = mixv(V(0.05f, 0.08f, 0.055f), V(0.10f, 0.14f, 0.08f), trees);
    v3 alb = mixv(rock, green, veg);
    alb = mixv(alb, V(0.92f, 0.94f, 0.98f), snow);
    float dif = fmaxf(0, dot(n, SUN));
    float sh = (dif > 0 && !cheap) ? shadow(add(p, mul(n, 2.f))) : (cheap ? 0.8f : 0);
    v3 lit = mul(V(1.75f, 1.3f, 0.9f), dif * sh * 1.5f);
    lit = add(lit, mul(V(0.30f, 0.38f, 0.52f), 0.45f + 0.55f * n.y));            // sky ambient
    lit = add(lit, mul(V(0.25f, 0.18f, 0.12f), fmaxf(0, -n.y * 0.5f + 0.2f) * 0.4f)); // bounce
    return vm(alb, lit);
}
static v3 apply_fog(v3 c, v3 o, v3 d, float t) {
    // height fog (analytic) + low mist band
    float a = 0.00016f, b = 0.0040f;
    float x = b * d.y * t;
    float g = fabsf(x) > 1e-3f ? -expm1f(-x) / x : 1 - 0.5f * x;
    float fogA = a * expf(-b * (o.y - WL)) * t * g;
    float f = 1 - expf(-fogA);
    v3 p = add(o, mul(d, t));
    float mist = 0;
    if (p.y - WL < 120.f) {
        float m = fbm(p.x * 0.006f + T * 0.05f, p.z * 0.003f, 4);
        mist = sm(0.45f, 0.78f, m) * (1 - sm(0.f, 90.f, p.y - WL)) * sm(80.f, 600.f, t) * 0.55f;
    }
    f = 1 - (1 - f) * (1 - mist) * (1 - sm(3500.f, 9000.f, t) * 0.85f);
    return mixv(c, fogcol(d), clampf(f, 0, 1));
}
static v3 render(v3 o, v3 d) {
    float tmax = 14000.f;
    float th = march(o, d, tmax, 220);
    // ice or water surface
    float lvl = fmaxf(ICE, WL); int ice = ICE > WL;
    float tp = (d.y < 0 && o.y > lvl) ? (lvl - o.y) / d.y : -1;
    if (tp > 0 && (th < 0 || tp < th)) {
        v3 p = add(o, mul(d, tp));
        if (ice) {
            float cr = fbm(p.x * 0.012f, p.z * 0.004f, 5);
            float crev = sm(0.62f, 0.66f, ridged(p.x * 0.006f, p.z * 0.0025f, 3));
            v3 n = nrm(V((cr - 0.5f) * 0.25f, 1, (fbm(p.x * 0.012f + 9, p.z * 0.004f, 4) - 0.5f) * 0.25f));
            v3 alb = mixv(V(0.86f, 0.9f, 0.96f), V(0.55f, 0.70f, 0.82f), crev * 0.7f + (1 - cr) * 0.15f);
            float dif = fmaxf(0, dot(n, SUN)) * shadow(add(p, V(0, 3, 0)));
            v3 c = vm(alb, add(mul(V(1.6f, 1.25f, 0.95f), dif * 1.3f), mul(V(0.32f, 0.40f, 0.55f), 0.9f)));
            float sp = powf(fmaxf(0, dot(add(d, mul(n, -2 * dot(d, n))), SUN)), 40.f) * 0.6f;
            c = add(c, mul(V(1.2f, 0.9f, 0.7f), sp));
            return apply_fog(c, o, d, tp);
        }
        // water
        float wx = 0, wz = 0;
        static const float WV[8][4] = {{1, 0.3f, 0.05f, 0.25f}, {0.6f, 0.8f, 0.09f, 0.12f}, {-0.4f, 1, 0.17f, 0.06f}, {0.9f, -0.5f, 0.31f, 0.03f},
                                       {0.2f, 1, 0.6f, 0.012f}, {-0.8f, 0.6f, 1.1f, 0.006f}, {0.5f, -0.9f, 2.0f, 0.003f}, {0.9f, 0.4f, 3.7f, 0.0016f}};
        for (int i = 0; i < 8; i++) {
            float lx = WV[i][0], lz = WV[i][1], il = 1 / sqrtf(lx * lx + lz * lz); lx *= il; lz *= il;
            float f = WV[i][2], a = WV[i][3] * expf(-tp * f * 0.02f);
            float ph = (lx * p.x + lz * p.z) * f + T * sqrtf(9.8f * f) * 0.8f;
            float c = a * f * cosf(ph); wx += c * lx; wz += c * lz;
        }
        v3 n = nrm(V(-wx, 1, -wz));
        v3 r = add(d, mul(n, -2 * dot(d, n))); if (r.y < 0.003f) r.y = 0.003f; r = nrm(r);
        float fr = 0.02f + 0.98f * powf(1 - clampf(-dot(d, n), 0, 1), 5);
        v3 refl;
        float tr = march(add(p, V(0, 0.5f, 0)), r, 9000.f, 110);
        if (tr > 0) { v3 q = add(p, mul(r, tr)); refl = apply_fog(shade_terrain(q, r, tr, 1), p, r, tr); }
        else refl = skycol(r);
        v3 deep = V(0.005f, 0.03f, 0.045f);
        v3 c = mixv(deep, refl, clampf(fr * 1.0f + 0.25f, 0, 1));
        float sp = powf(fmaxf(0, dot(r, SUN)), 260.f) * 3.0f + powf(fmaxf(0, dot(r, SUN)), 2000.f) * 6.f;
        c = add(c, mul(V(1.4f, 1.0f, 0.65f), sp));
        // shoreline foam where terrain is just below the surface
        float depth = WL - H(p.x, p.z);
        c = mixv(c, V(0.75f, 0.8f, 0.85f), (1 - sm(0.f, 6.f, depth)) * 0.5f * (depth > -1));
        return apply_fog(c, o, d, tp);
    }
    if (th > 0) { v3 p = add(o, mul(d, th)); return apply_fog(shade_terrain(p, d, th, 0), o, d, th); }
    return skycol(d);
}
static inline v3 aces(v3 c) { float *p = &c.x; for (int i = 0; i < 3; i++) { float x = p[i]; p[i] = clampf((x * (2.51f * x + 0.03f)) / (x * (2.43f * x + 0.59f) + 0.14f), 0, 1); } return c; }

int main(int argc, char **argv) {
    int W = atoi(argv[1]), Hh = atoi(argv[2]); int only = argc > 4 ? atoi(argv[4]) : -1;
    build_hm("/home/claude/fjord/hm.bin");
    SUN = nrm(V(-0.30f, 0.11f, 1.0f));
    FILE *cf = fopen(argv[3], "r"); float c[10]; int f = 0;
    unsigned char *buf = malloc((size_t)W * Hh * 3); float aspect = (float)W / Hh;
    while (fscanf(cf, "%f %f %f %f %f %f %f %f %f %f", &c[0], &c[1], &c[2], &c[3], &c[4], &c[5], &c[6], &c[7], &c[8], &c[9]) == 10) {
        if (only >= 0 && f != only) { f++; continue; }
        v3 o = V(c[0], c[1], c[2]), tg = V(c[3], c[4], c[5]); float fl = 1.0f / tanf(c[6] * 0.5f * 3.14159265f / 180.f);
        ICE = c[7]; WL = c[8]; T = c[9];
        v3 fw = nrm(sub(tg, o)), rt = nrm(cross(V(0, 1, 0), fw)), up = cross(fw, rt);
        #pragma omp parallel for schedule(dynamic, 4)
        for (int j = 0; j < Hh; j++) for (int i = 0; i < W; i++) {
            v3 acc = V(0, 0, 0);
            for (int s = 0; s < 1; s++) {
                float ox = 0.5f, oy = 0.5f;
                float sx = ((i + ox) / W * 2 - 1) * aspect, sy = 1 - (j + oy) / Hh * 2;
                v3 d = nrm(add(add(mul(fw, fl), mul(rt, sx)), mul(up, sy)));
                acc = add(acc, render(o, d));
            }
            v3 col = aces(mul(acc, 0.95f));
            unsigned char *p = buf + ((size_t)j * W + i) * 3;
            p[0] = (unsigned char)(powf(col.x, 1 / 2.2f) * 255.f + 0.5f); p[1] = (unsigned char)(powf(col.y, 1 / 2.2f) * 255.f + 0.5f); p[2] = (unsigned char)(powf(col.z, 1 / 2.2f) * 255.f + 0.5f);
        }
        fwrite(buf, 1, (size_t)W * Hh * 3, stdout); fflush(stdout);
        f++; if (only >= 0) break;
    }
    return 0;
}
