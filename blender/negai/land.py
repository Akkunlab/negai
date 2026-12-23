import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "assets", "src")
if sys.version_info[:2] == (3, 11):
    sys.path.append(os.path.join(ROOT, "assets", "build", "pylib"))


def sstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Noise:
    def __init__(self, seed=0, n=512):
        self.g = np.random.default_rng(seed).uniform(-1, 1, (n, n)).astype(np.float32)
        self.n = n

    def __call__(self, x, y):
        xi, yi = np.floor(x), np.floor(y)
        fx, fy = (x - xi).astype(np.float32), (y - yi).astype(np.float32)
        a, b = xi.astype(np.int64) % self.n, yi.astype(np.int64) % self.n
        a1, b1 = (a + 1) % self.n, (b + 1) % self.n
        fx = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
        fy = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
        g = self.g
        return (g[b, a] * (1 - fx) + g[b, a1] * fx) * (1 - fy) + (g[b1, a] * (1 - fx) + g[b1, a1] * fx) * fy

    def fbm(self, x, y, wl, octaves=4, gain=0.5, lac=2.03):
        v, a, s = 0.0, 1.0, 0.0
        for i in range(octaves):
            v = v + a * self(x / wl + 17.3 * i, y / wl - 9.1 * i)
            s += a
            a *= gain
            wl /= lac
        return v / s


def spline(pts, n=400):
    from scipy.interpolate import CubicSpline

    p = np.asarray(pts, float)
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
    return CubicSpline(d, p)(np.linspace(0, d[-1], n))


HOUSES = [
    ("thatch", -34, 196, -24, 1.0),
    ("tile", -62, 232, 14, 1.0),
    ("kura", -47, 224, 14, 1.0),
    ("thatch", -80, 276, -14, 0.95),
    ("thatch", 22, 262, 20, 0.95),
    ("tile", -26, 300, -22, 0.95),
    ("kura", -10, 292, -22, 1.0),
    ("tile", 58, 300, 24, 0.95),
    ("thatch", -58, 340, 16, 1.0),
    ("tile", 14, 356, -8, 0.95),
    ("shed", -8, 214, 34, 1.0),
    ("shed", -88, 318, -30, 1.0),
    ("tile", 96, 372, 28, 0.95),
    ("shed", 74, 316, -12, 1.0),
    ("thatch", -20, 416, -12, 0.95),
    ("tile", -92, 402, 20, 0.95),
    ("thatch", 58, 430, 10, 0.95),
    ("kura", 70, 446, 10, 1.0),
]
ROAD = [(150, 96), (112, 140), (66, 172), (22, 190), (-10, 226), (-18, 256), (-44, 262), (-52, 300), (-24, 326), (18, 322), (44, 346), (30, 388), (-36, 384), (-60, 430), (-30, 480), (40, 500), (80, 560), (70, 660), (110, 800), (90, 950)]


class Land:
    def __init__(self, az=137.0, e0=-1500.0, n0=-300.0, calm=False):
        self.calm = calm
        d = np.load(os.path.join(SRC, "dem", "uonuma.npz"))
        self.e1, self.n1g, self.h1, self.e2, self.n2g, self.h2 = (d[k] for k in ("e1", "n1", "h1", "e2", "n2", "h2"))
        a = math.radians(az)
        self.f = (math.sin(a), math.cos(a))
        self.r = (math.cos(a), -math.sin(a))
        self.e0, self.n0 = e0, n0
        self.n1, self.n2, self.n3, self.n4 = (Noise(s) for s in (3, 11, 29, 47))
        self.z0 = 165.0
        self.top = 268.0
        self.road = spline(ROAD, 900)
        self.pads = [(x, y, float(self.shape(np.array([x], float), np.array([y], float))[0]) + (0.45 if calm else -0.2), 11.0 if k in ("thatch", "tile") else 6.5) for k, x, y, _, _ in HOUSES]
        rz = self.shape(self.road[:, 0], self.road[:, 1])
        from scipy.ndimage import gaussian_filter1d

        self.road_z = gaussian_filter1d(rz, 9) - 0.1
        from scipy.spatial import cKDTree

        self.road_t = cKDTree(self.road[:, :2])

    def dem(self, x, y):
        from scipy.ndimage import map_coordinates

        e = self.e0 + self.r[0] * x + self.f[0] * y
        n = self.n0 + self.r[1] * x + self.f[1] * y
        a = map_coordinates(self.h1, [(n - self.n1g[0]) / 10, (e - self.e1[0]) / 10], order=1, mode="nearest")
        b = map_coordinates(self.h2, [(n - self.n2g[0]) / 60, (e - self.e2[0]) / 60], order=1, mode="nearest")
        edge = np.minimum(np.minimum(e - self.e1[0], self.e1[-1] - e), np.minimum(n - self.n1g[0], self.n1g[-1] - n))
        w = 1 - sstep(edge, 50, 900)
        return a * (1 - w) + b * w - self.z0

    PY = np.array([-400, -120, 0, 40, 100, 160, 250, 350, 450, 560, 700, 900, 1200, 1600, 2100, 9000], float)
    PZ = np.array([40, 14, 0, -7, -19, -25.5, -31, -36.5, -42.5, -52, -72, -116, -188, -240, -266, -266], float)

    def spurs(self, x, y):
        l = sstep(-x, 46 + 0.10 * y + 22 * self.n1(y / 95, x * 0 + 3.3), 290 + 0.26 * y)
        r = sstep(x, 70 + 0.11 * y + 24 * self.n1(y / 105, x * 0 + 8.1), 320 + 0.28 * y)
        return l, r

    def shape(self, x, y):
        from scipy.interpolate import PchipInterpolator

        p = PchipInterpolator(self.PY, self.PZ)(np.clip(y, -400, 9000))
        l, r = self.spurs(x, y)
        s = self.top + p + l * 118 + r * 92
        s = s + 5.5 * self.n2.fbm(x, y, 170, 3) + 1.6 * self.n2.fbm(x + 300, y, 46, 2)
        c = (x - 20) / 210
        s = s + 7.0 * np.clip(c * c, 0, 1.6)
        return s

    def base(self, x, y):
        s = self.shape(x, y)
        d = self.dem(x, y)
        w = np.maximum(sstep(y, 760, 1500), sstep(np.abs(x), 520 + 0.1 * np.abs(y), 980 + 0.1 * np.abs(y)))
        w = np.maximum(w, sstep(-y, 250, 700))
        s = s * (1 - w) + d * w
        rough = sstep(np.abs(x) - 0.2 * y, 200, 420) * (1 - w)
        return s + rough * 9 * self.n3.fbm(x, y, 95, 4), w

    def height(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        sh = x.shape
        x, y = x.ravel(), y.ravel()
        S, w = self.base(x, y)
        S = S.astype(np.float64)
        H = S.copy()
        far = w > 0.02
        l, r = self.spurs(x, y)
        el = 0.30 + 0.13 * self.n4(x / 70, y / 70)
        er = 0.27 + 0.13 * self.n4(x / 70 + 9, y / 70)
        flat = 1 - np.maximum(sstep(l, el, el + 0.07), sstep(r, er, er + 0.07))
        zone = flat * sstep(y, 26, 44) * (1 - sstep(y, 560, 680)) * (1 - np.clip(w * 40, 0, 1))
        zone = zone * sstep(self.n4.fbm(x, y, 130, 2) + 0.62, 0.0, 0.12)
        paddy = np.zeros_like(H)
        bank = np.zeros_like(H)
        cell = np.zeros_like(H)
        road = np.zeros_like(H)
        yard = np.zeros_like(H)
        lev = np.full_like(H, -1e4)
        m = np.nonzero((zone > 0.01) & ~far)[0]
        if len(m):
            X, Y = x[m], y[m]
            e = 1.0
            gx = (self.shape(X + e, Y) - self.shape(X - e, Y)) / (2 * e)
            gy = (self.shape(X, Y + e) - self.shape(X, Y - e)) / (2 * e)
            g = np.clip(np.hypot(gx, gy), 0.03, 0.6)
            s = S[m] + (np.clip(g / 0.20, 0.10, 0.7) if self.calm else 1.0) * (0.55 * self.n3(X / 17, Y / 17) + 0.18 * self.n3(X / 5.1, Y / 5.1))
            step = 1.7
            t = s / step
            k = np.floor(t)
            f = t - k
            run = step / g
            b = np.clip(1.5 / run, 0.06, 0.6)
            d = np.clip(0.75 / run, 0.03, 0.25)
            up = sstep(f, 1 - b, 1)
            h = k * step + step * up
            ridge = 0.26 * sstep(f, 0, d * 0.35) * (1 - sstep(f, d * 0.65, d))
            q = X * 0.92 + Y * 0.30 + 9 * self.n2(X / 60 + 5, Y / 60) + 137.7 * k
            L = 34 + 16 * self.n4(k * 0.731, k * 0 + 0.5)
            u = q / L
            ci = np.floor(u)
            fu = (u - ci) * L
            cross = 0.24 * (1 - sstep(np.minimum(fu, L - fu), 0.25, 0.75))
            h = h + np.maximum(ridge, cross * (1 - up))
            inner = sstep(f, d, d * 1.25) * (1 - sstep(f, 1 - b * 1.12, 1 - b)) * sstep(np.minimum(fu, L - fu), 0.65, 0.95)
            z = zone[m]
            H[m] = H[m] * (1 - z) + h * z
            paddy[m] = inner * sstep(z, 0.6, 0.95)
            bank[m] = np.clip(1 - inner, 0, 1) * z
            lev[m] = np.where((inner > 0.02) & (z > 0.9), k * step, -1e4)
            cell[m] = np.modf(np.abs(np.sin(k * 12.9898 + ci * 78.233) * 43758.5453))[0]
        for px, py, pz, pr in self.pads:
            dd = np.hypot(x - px, y - py)
            j = np.nonzero(dd < pr * 2.4)[0]
            if len(j):
                q = 1 - sstep(dd[j] + 1.5 * self.n3(x[j] / 6, y[j] / 6), pr, pr * 1.75)
                H[j] = H[j] * (1 - q) + pz * q
                paddy[j] *= 1 - sstep(q, 0.02, 0.2)
                yard[j] = np.maximum(yard[j], q)
                if self.calm:
                    lev[j] = np.where(q > 0.45, -1e4, lev[j])
        near = np.nonzero((np.abs(x) < 260) & (y > 0) & (y < 900))[0]
        if len(near):
            dist, i = self.road_t.query(np.stack([x[near], y[near]], -1), distance_upper_bound=9)
            ok = np.isfinite(dist)
            j, dist, i = near[ok], dist[ok], i[ok]
            q = 1 - sstep(dist, 1.9, 4.6)
            H[j] = H[j] * (1 - q) + self.road_z[i] * q
            road[j] = 1 - sstep(dist, 1.55, 1.85)
            paddy[j] *= 1 - sstep(q, 0.02, 0.2)
        forest = np.maximum(sstep(l, el + 0.02, el + 0.12), sstep(r, er + 0.02, er + 0.12)) * (1 - w)
        dz = np.abs(self.dem(x + 12, y) - self.dem(x - 12, y)) + np.abs(self.dem(x, y + 12) - self.dem(x, y - 12))
        forest = np.maximum(forest, w * sstep(dz / 24, 0.10, 0.22))
        wild = (1 - zone) * (1 - yard) * (1 - road)
        H = H + wild * (1 - w) * 0.35 * self.n3.fbm(x, y, 7, 3)
        out = dict(h=H, paddy=paddy, bank=bank, cell=cell, road=road, yard=yard, forest=forest, far=w, lev=lev)
        return {k: v.reshape(sh).astype(np.float32) for k, v in out.items()}


def polar(cx, cy, az, half, r0, r1, na, near=0.12, kr=0.0016, mid=620.0, kf=0.004):
    rs = [r0]
    while rs[-1] < r1:
        r = rs[-1]
        rs.append(r + (max(near, r * kr) if r < mid else r * kf))
    rs = np.array(rs)
    a = np.radians(az) + np.radians(np.linspace(-half, half, na))
    R, A = np.meshgrid(rs, a, indexing="ij")
    return cx + np.sin(A) * R, cy + np.cos(A) * R, R, A
