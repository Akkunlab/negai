
import numpy as np

import land
from land import sstep

CAM = (36.0, 214.0)
TREE = (8.6, 25.5)
HOUSES = [
    ("thatch", -27, 70, -26, 1.0),
    ("kura", -44, 74, 12, 1.0),
    ("tile", -62, 98, 18, 1.0),
    ("thatch", -4, 122, 8, 0.95),
    ("tile", 40, 112, -20, 0.95),
    ("thatch", 72, 134, 22, 0.95),
    ("shed", -15, 84, 34, 1.0),
    ("tile", -92, 134, 22, 0.95),
]
PATHS = [
    (0.44, [(8.6, -4), (8.4, 6.0), (9.2, 13.0), (10.2, 19.0), (8.6, 25.5)]),
    (0.40, [(8.6, 25.5), (15, 28.5), (26, 27.5), (40, 31), (70, 30)]),
    (0.40, [(8.6, 25.5), (5.5, 33), (-4, 41), (-20, 46), (-44, 50), (-80, 52)]),
    (0.34, [(26, 27.5), (29, 42), (24, 60), (30, 80), (28, 110)]),
    (0.34, [(-80, 74), (-40, 66), (-8, 62), (24, 60), (58, 56), (90, 60)]),
    (0.34, [(-20, 46), (-16, 64), (-22, 90), (-18, 130)]),
    (0.34, [(-90, 104), (-48, 90), (-10, 86), (30, 84), (64, 80), (95, 84)]),
    (0.34, [(-90, 128), (-40, 112), (0, 106), (28, 110), (60, 104), (95, 108)]),
    (0.34, [(40, 31), (52, 56), (56, 80), (52, 120)]),
]


class Mirror(land.Land):
    def __init__(self):
        land.HOUSES[:] = [(k, x + CAM[0], y + CAM[1], r, s) for k, x, y, r, s in HOUSES]
        super().__init__()
        from scipy.spatial import cKDTree

        P, W = [], []
        for w, q in PATHS:
            s = land.spline(q, 1600)
            P.append(s)
            W.append(np.full(len(s), w))
        self.pp, self.pw = np.concatenate(P), np.concatenate(W)
        self.pt = cKDTree(self.pp)
        self.w0 = 0.0
        self.w0 = float(super().shape(np.array([CAM[0]]), np.array([CAM[1] + 20.0]))[0])
        self.road = self.road * 0 + [-4000.0, -4000.0]
        self.road_t = cKDTree(self.road[:, :2])
        z = []
        for x, y, pz, pr in self.pads:
            f = float(self.flat(np.array([x]), np.array([y]))[0])
            z.append((x, y, pz * (1 - f) + (self.w0 + 0.42) * f, pr * 0.92))
        self.pads = z

    def flat(self, x, y):
        X, Y = np.abs(x - CAM[0]), y - CAM[1]
        return (1 - sstep(X, 74, 120)) * (1 - sstep(Y, 118, 170)) * sstep(Y, -40, -12)

    def height(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        D = super().height(x, y)
        f = self.flat(x, y)
        m = np.nonzero(f > 1e-3)
        if not len(m[0]):
            return D
        X, Y, F = x[m], y[m], f[m]
        d, i = self.pt.query(np.stack([X - CAM[0], Y - CAM[1]], -1))
        w = self.pw[i] * (1 + 0.16 * self.n3(X / 1.9, Y / 1.9))
        top = 0.27 + 0.05 * self.n3(X / 3.1 + 4, Y / 3.1)
        h = self.w0 - 0.16 + (top + 0.16) * (1 - sstep(d, w * 0.72, w * 1.75))
        td = np.hypot(X - CAM[0] - TREE[0], (Y - CAM[1] - TREE[1]) * 1.08)
        td = td + 0.5 * self.n3(X / 2.6, Y / 2.6 + 7)
        kn = (1 - sstep(td, 0.8, 5.2)) * 0.95 + (1 - sstep(td, 3.4, 5.2)) * 0.10
        h = np.maximum(h, self.w0 - 0.16 + (kn + 0.16) * (1 - sstep(td, 4.4, 5.4)))
        wet = (d > w * 1.25) & (td > 5.0)
        yd = np.zeros_like(h)
        for px, py, pz, pr in self.pads:
            dd = np.hypot(X - px, Y - py) + 1.2 * self.n3(X / 5, Y / 5)
            q = 1 - sstep(dd, pr, pr * 1.35)
            h = h * (1 - q) + pz * q
            yd = np.maximum(yd, q)
            wet &= q < 0.05
        wet = wet.astype(np.float32)
        for k, v in dict(h=h, paddy=wet, bank=1 - wet, cell=np.full_like(h, 0.4), road=h * 0, yard=yd, lev=np.where(q < 2, self.w0 - 0.09, 0)).items():
            if k == "lev":
                D[k][m] = np.where(F > 0.5, v, D[k][m])
            else:
                D[k][m] = D[k][m] * (1 - F) + v * F
        return D
