import math

import bpy
import numpy as np

import kit
import land
from kit import bsdf, material

NZ = land.Noise(63)
CORE = (260.0, 4700.0)
GRID = 0.42
RIVER = [(-3600, 2500), (-2300, 3050), (-1250, 3260), (-300, 3560), (620, 3720), (1350, 4180), (1800, 5000), (2150, 6200), (2700, 7800), (3000, 9600)]
RAIL = [(-3200, 4150), (-1500, 3850), (300, 3920), (1600, 4420), (2700, 5900), (3500, 8200)]
CURVE = 2 * 6371000 * 1.15


def path(pts, n=1200):
    return land.spline(pts, n)


class Track:
    def __init__(self, pts):
        from scipy.spatial import cKDTree

        self.p = path(pts)
        self.t = cKDTree(self.p)

    def dist(self, x, y):
        return self.t.query(np.stack([np.ravel(x), np.ravel(y)], -1))[0].reshape(np.shape(x))


RV, RL = Track(RIVER), Track(RAIL)


def urban(x, y):
    dx, dy = (x - CORE[0]) / 1750, (y - CORE[1]) / 1150
    core = np.exp(-((dx * dx + dy * dy) ** 1.3))
    line = np.exp(-((RL.dist(x, y) / 420) ** 2))
    ham = land.sstep(NZ.fbm(x, y, 620, 3), 0.10, 0.34)
    u = 1.25 * core + 0.42 * line + 0.62 * ham * land.sstep(y, 2350, 2900) + 0.42 * NZ.fbm(x + 900, y, 330, 3) - 0.16
    return np.clip(u, 0, 1) * land.sstep(RV.dist(x, y), 62, 96)


def ramp_pick(t, f, stops):
    return t.ramp(f, stops, "CONSTANT")


def m_wall(name, lit=0.0):
    m, t, out = material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]})
    b = t.attr("bid").outputs["Fac"]
    wall = ramp_pick(t, b, [(0.0, (0.31, 0.29, 0.25)), (0.20, (0.25, 0.21, 0.155)), (0.36, (0.40, 0.385, 0.35)), (0.47, (0.15, 0.148, 0.145)), (0.62, (0.19, 0.135, 0.092)), (0.77, (0.090, 0.066, 0.050)), (0.90, (0.26, 0.255, 0.24))])
    u, v = t.math("DIVIDE", uv.outputs[0], 2.9), t.math("DIVIDE", uv.outputs[1], 2.9)
    fu, fv = t.math("FRACT", u), t.math("FRACT", v)
    r = t.n("ShaderNodeTexWhiteNoise", {"Vector": t.n("ShaderNodeCombineXYZ", {"X": t.math("FLOOR", u), "Y": t.math("FLOOR", v), "Z": t.math("MULTIPLY", b, 971.0)}).outputs[0]})
    box = t.math("MULTIPLY", t.math("MULTIPLY", t.math("GREATER_THAN", fu, 0.20), t.math("LESS_THAN", fu, 0.80)), t.math("MULTIPLY", t.math("GREATER_THAN", fv, 0.30), t.math("LESS_THAN", fv, 0.78)))
    win = t.math("MULTIPLY", box, t.math("GREATER_THAN", r.outputs[0], 0.42))
    col = t.mix(win, wall, (0.045, 0.055, 0.065))
    rs = t.n("ShaderNodeSeparateColor", {"Color": r.outputs["Color"]})
    e = t.math("MULTIPLY", t.math("MULTIPLY", win, t.math("GREATER_THAN", rs.outputs[1], 0.62)), t.math("MULTIPLY", t.smap(rs.outputs[2], 0, 1, 0.5, 2.6, False), lit))
    bsdf(t, out, color=col, rough=t.fmix(win, 0.8, 0.1), spec=0.4, emit=t.mix(rs.outputs[0], (1.0, 0.50, 0.20), (1.0, 0.76, 0.50)), emits=e)
    return m


def m_roof(name, snow=0.0):
    m, t, out = material(name)
    if not t:
        return m
    b = t.n("ShaderNodeTexWhiteNoise", {"Vector": t.n("ShaderNodeCombineXYZ", {"X": t.attr("bid").outputs["Fac"], "Y": 0.31, "Z": 0.7}).outputs[0]})
    c = ramp_pick(t, b.outputs[0], [(0.0, (0.090, 0.100, 0.115)), (0.30, (0.050, 0.054, 0.060)), (0.46, (0.125, 0.082, 0.060)), (0.62, (0.170, 0.175, 0.180)), (0.76, (0.190, 0.080, 0.050)), (0.82, (0.075, 0.130, 0.140)), (0.88, (0.340, 0.345, 0.350)), (0.95, (0.100, 0.150, 0.230))])
    v = t.n("ShaderNodeSeparateColor", {"Color": b.outputs["Color"]}).outputs[1]
    pos = t.n("ShaderNodeNewGeometry").outputs["Position"]
    c = t.hsv(c, 0.5, 0.9, t.math("MULTIPLY", t.smap(v, 0, 1, 0.75, 1.35, False), t.smap(t.noise(pos, 0.22, 3), 0.3, 0.7, 0.85, 1.12)))
    rough = 0.46
    if snow:
        c = t.mix(0.94 * snow, c, (0.84, 0.88, 0.93))
        rough = 0.6
    bsdf(t, out, color=c, rough=rough, spec=0.5)
    return m


def m_flat(name, col, rough=0.8, snow=0.0):
    return kit.simple(name, tuple(np.array(col) * (1 - snow) + np.array((0.84, 0.88, 0.93)) * snow), rough)


class Lots:
    def __init__(self):
        self.v, self.q, self.t, self.uvq, self.uvt, self.mq, self.mt, self.b, self.n = [], [], [], [], [], [], [], [], 0

    def put(self, V, Q, T, UQ, UT, MQ, MT, bid):
        n, k = V.shape[:2]
        o = self.n + np.arange(n)[:, None, None] * k
        self.v.append(V.reshape(-1, 3))
        self.q.append((np.asarray(Q)[None] + o).reshape(-1, 4))
        self.uvq.append(UQ.reshape(-1, 2))
        self.mq.append(np.tile(MQ, n))
        if T is not None:
            self.t.append((np.asarray(T)[None] + o).reshape(-1, 3))
            self.uvt.append(UT.reshape(-1, 2))
            self.mt.append(np.tile(MT, n))
        self.b.append(np.repeat(bid, k))
        self.n += n * k

    @staticmethod
    def turn(V, P, a):
        c, s = np.cos(a)[:, None], np.sin(a)[:, None]
        return np.stack([V[..., 0] * c - V[..., 1] * s + P[:, None, 0], V[..., 0] * s + V[..., 1] * c + P[:, None, 1], V[..., 2] + P[:, None, 2]], -1)

    @staticmethod
    def wall_uv(w, d, h, base):
        n = len(w)
        U = np.zeros((n, 4, 4, 2))
        s = np.stack([np.zeros(n), w, w + d, 2 * w + d], -1)
        L = np.stack([w, d, w, d], -1)
        U[:, :, 0, 0] = U[:, :, 3, 0] = s
        U[:, :, 1, 0] = U[:, :, 2, 0] = s + L
        U[:, :, :2, 1] = -base
        U[:, :, 2:, 1] = h[:, None, None]
        return U

    def houses(self, P, w, d, h, rh, a, hip, bid, ov=0.6, base=3.0):
        n = len(P)
        z = np.zeros(n)
        X, Y = w / 2, d / 2
        B = [(-X, -Y, z - base), (X, -Y, z - base), (X, Y, z - base), (-X, Y, z - base), (-X, -Y, h), (X, -Y, h), (X, Y, h), (-X, Y, h)]
        ze = h - ov * rh / Y
        rx = np.where(hip, np.maximum(X - Y * 0.85, 0.6), X + ov)
        g = np.where(hip, rx, X)
        E = [(-X - ov, -Y - ov, ze), (X + ov, -Y - ov, ze), (X + ov, Y + ov, ze), (-X - ov, Y + ov, ze), (-rx, z, h + rh), (rx, z, h + rh), (-g, z, h + rh - 0.12), (g, z, h + rh - 0.12)]
        V = np.stack([np.stack(p, -1) for p in B + E], 1)
        V = self.turn(V, P, a)
        Q = [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [8, 9, 13, 12], [10, 11, 12, 13]]
        T = [[9, 10, 13], [11, 8, 12], [5, 6, 15], [7, 4, 14]]
        UQ = np.zeros((n, 6, 4, 2))
        UQ[:, :4] = self.wall_uv(w, d, h, base)
        self.put(V, Q, T, UQ, np.zeros((n, 4, 3, 2)), [0, 0, 0, 0, 1, 1], [1, 1, 0, 0], bid)

    def blocks(self, P, w, d, h, a, bid, mats=(2, 3), base=3.0, z0=0.0):
        n = len(P)
        z = np.zeros(n)
        X, Y = w / 2, d / 2
        V = np.stack([np.stack(p, -1) for p in [(-X, -Y, z + z0 - base), (X, -Y, z + z0 - base), (X, Y, z + z0 - base), (-X, Y, z + z0 - base), (-X, -Y, h), (X, -Y, h), (X, Y, h), (-X, Y, h)]], 1)
        UQ = np.zeros((n, 5, 4, 2))
        UQ[:, :4] = self.wall_uv(w, d, h, base)
        self.put(self.turn(V, P, a), [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]], None, UQ, None, [mats[0]] * 4 + [mats[1]], None, bid)

    def build(self, name, mats, group=None):
        v = np.concatenate(self.v).astype(np.float32)
        q = np.concatenate(self.q)
        t = np.concatenate(self.t) if self.t else np.zeros((0, 3), int)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.ravel())
        me.loops.add(q.size + t.size)
        me.loops.foreach_set("vertex_index", np.concatenate([q.ravel(), t.ravel()]).astype(np.int32))
        me.polygons.add(len(q) + len(t))
        me.polygons.foreach_set("loop_start", np.concatenate([np.arange(len(q)) * 4, q.size + np.arange(len(t)) * 3]).astype(np.int32))
        me.polygons.foreach_set("material_index", np.concatenate(self.mq + self.mt).astype(np.int32))
        uv = np.concatenate([np.concatenate(self.uvq)] + ([np.concatenate(self.uvt)] if self.uvt else []))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
        me.attributes.new("bid", "FLOAT", "POINT").data.foreach_set("value", np.concatenate(self.b).astype(np.float32))
        for m in mats:
            me.materials.append(m)
        me.update(calc_edges=True)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        if group:
            o.lightgroup = group
        return o


class Town:
    def __init__(self, L, level, seed=12):
        self.L, self.level = L, level
        self.rng = np.random.default_rng(seed)
        r = self.rng
        n = 90
        self.seeds = np.stack([r.uniform(-3600, 4200, n), r.uniform(2200, 9800, n)], -1)
        near = np.hypot(self.seeds[:, 0] - CORE[0], self.seeds[:, 1] - CORE[1])
        self.ang = np.where(near < 1000, GRID, GRID + r.normal(0, 0.30, n))

    def ground(self, x, y):
        return self.L.dem(x, y) - np.hypot(x, y) ** 2 / CURVE

    def slope(self, x, y):
        return np.abs(self.L.dem(x + 30, y) - self.L.dem(x - 30, y)) + np.abs(self.L.dem(x, y + 30) - self.L.dem(x, y - 30))

    def lots(self, sx, sy, street=4, avenue=26, frame=True):
        from scipy.spatial import cKDTree

        tree = cKDTree(self.seeds)
        out = []
        for i, (c, a) in enumerate(zip(self.seeds, self.ang)):
            R = 900
            u, v = np.meshgrid(np.arange(-R, R, sx), np.arange(-R, R, sy))
            iu, iv = np.meshgrid(np.arange(u.shape[1]), np.arange(u.shape[0]))
            ok = (iv % street != 0) & (iu % avenue != 0)
            u, v = u[ok], v[ok]
            x, y = c[0] + u * math.cos(a) - v * math.sin(a), c[1] + u * math.sin(a) + v * math.cos(a)
            k = tree.query(np.stack([x, y], -1))[1] == i
            out.append(np.stack([x[k], y[k], np.full(k.sum(), a)], -1))
        p = np.concatenate(out)
        if frame:
            t = np.degrees(np.arctan2(p[:, 0], p[:, 1]))
            p = p[(np.abs(t) < 29) & (p[:, 1] > 2280)]
        return p

    def place(self, p, prob):
        r = self.rng
        k = r.random(len(p)) < prob
        p = p[k]
        k = (self.slope(p[:, 0], p[:, 1]) < 7) & (RL.dist(p[:, 0], p[:, 1]) > 14)
        p = p[k]
        return np.stack([p[:, 0], p[:, 1], self.ground(p[:, 0], p[:, 1])], -1), p[:, 2]

    def build(self, name, lit=0.0, snow=0.0):
        r = self.rng
        M = Lots()
        p = self.lots(13.5, 13.0)
        p[:, :2] += r.normal(0, 0.9, (len(p), 2))
        u = urban(p[:, 0], p[:, 1])
        P, a = self.place(p, np.clip(u * 1.35, 0, 0.93))
        n = len(P)
        one = r.random(n) < 0.24
        a = a + (r.random(n) < 0.35) * math.pi / 2 + r.normal(0, 0.03, n)
        self.n = n
        M.houses(P, r.uniform(8.4, 12.8, n), r.uniform(6.6, 9.0, n), np.where(one, 3.3, r.uniform(5.4, 6.2, n)), r.uniform(1.5, 2.4, n), a, r.random(n) < 0.45, r.random(n))
        q = self.lots(34, 31, 5, 9)
        uq = urban(q[:, 0], q[:, 1])
        dc = np.hypot(q[:, 0] - CORE[0], q[:, 1] - CORE[1])
        near = np.exp(-((dc / 900) ** 2))
        B, b = self.place(q, np.clip((0.05 + 0.62 * near) * land.sstep(uq, 0.35, 0.8), 0, 0.8))
        n = len(B)
        dn = np.exp(-((np.hypot(B[:, 0] - CORE[0], B[:, 1] - CORE[1]) / 800) ** 2))
        fl = np.round(r.gamma(3.0, 1.25, n) * (0.75 + 0.9 * dn) + 2.2)
        h = fl * 3.2 + 0.8
        w, d = r.uniform(16, 38, n), r.uniform(10.5, 17, n)
        bid = r.random(n)
        b = b + (r.random(n) < 0.3) * math.pi / 2
        M.blocks(B, w, d, h, b, bid)
        ca, sa = np.cos(b), np.sin(b)
        ox = r.uniform(-0.28, 0.28, n) * w
        M.blocks(np.stack([B[:, 0] + ox * ca, B[:, 1] + ox * sa, B[:, 2] + h], -1), r.uniform(3.5, 6.5, n), r.uniform(3, 5, n), np.full(n, 3.0), b, bid, (4, 3), 0.0)
        s = self.lots(150, 120, 99, 99)
        us = urban(s[:, 0], s[:, 1])
        F, f = self.place(s, 0.11 * land.sstep(us, 0.12, 0.45) * (1 - land.sstep(us, 0.75, 0.95)))
        n = len(F)
        M.blocks(F, r.uniform(45, 105, n), r.uniform(28, 58, n), r.uniform(8, 13, n), f, r.random(n), (4, 5))
        mats = [m_wall("town_wall", lit), m_roof("town_roof", snow), self.slab("town_slab", lit), m_flat("town_top", (0.20, 0.20, 0.195), snow=snow), m_flat("town_shed", (0.32, 0.325, 0.33), 0.6), m_flat("town_metal", (0.22, 0.25, 0.28), 0.45, snow=snow)]
        o = M.build(name, mats, "prac")
        self.track(name + "_rail")
        self.trees(name + "_tree", snow)
        print("town", self.n, len(B), len(F), flush=True)
        return o

    @staticmethod
    def slab(name, lit):
        m, t, out = material(name)
        if not t:
            return m
        uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]})
        b = t.attr("bid").outputs["Fac"]
        wall = ramp_pick(t, b, [(0.0, (0.33, 0.315, 0.285)), (0.22, (0.27, 0.225, 0.170)), (0.40, (0.42, 0.41, 0.385)), (0.52, (0.20, 0.205, 0.215)), (0.68, (0.185, 0.105, 0.070)), (0.82, (0.30, 0.265, 0.215)), (0.93, (0.13, 0.135, 0.145))])
        u, v = t.math("DIVIDE", uv.outputs[0], t.smap(b, 0, 1, 2.4, 5.6, False)), t.math("DIVIDE", uv.outputs[1], 3.2)
        fu, fv = t.math("FRACT", u), t.math("FRACT", v)
        band = t.math("MULTIPLY", t.math("GREATER_THAN", fv, 0.36), t.math("LESS_THAN", fv, 0.90))
        win = t.math("MULTIPLY", band, t.math("GREATER_THAN", fu, 0.10))
        r = t.n("ShaderNodeTexWhiteNoise", {"Vector": t.n("ShaderNodeCombineXYZ", {"X": t.math("FLOOR", u), "Y": t.math("FLOOR", v), "Z": t.math("MULTIPLY", b, 71.0)}).outputs[0]})
        rs = t.n("ShaderNodeSeparateColor", {"Color": r.outputs["Color"]})
        gl = t.mix(rs.outputs[0], (0.035, 0.045, 0.055), (0.12, 0.13, 0.13))
        e = t.math("MULTIPLY", t.math("MULTIPLY", win, t.math("GREATER_THAN", rs.outputs[1], 0.60)), t.math("MULTIPLY", t.smap(rs.outputs[2], 0, 1, 0.3, 2.2, False), lit))
        bsdf(t, out, color=t.mix(win, wall, gl), rough=t.fmix(win, 0.75, 0.12), spec=0.5, emit=t.mix(rs.outputs[0], (1.0, 0.56, 0.26), (0.92, 0.95, 1.0)), emits=e)
        return m

    def track(self, name):
        M = kit.Mesh()
        c = kit.simple("viaduct", (0.44, 0.43, 0.41), 0.8)
        p = RL.p[::4]
        z = self.ground(p[:, 0], p[:, 1])
        from scipy.ndimage import gaussian_filter1d

        z = gaussian_filter1d(z, 12) + 10.5
        d = np.gradient(p, axis=0)
        nrm = np.stack([-d[:, 1], d[:, 0]], -1) / np.linalg.norm(d, axis=1)[:, None]
        n = len(p)
        ring = [(-5.8, 1.4), (5.8, 1.4), (5.8, 0.0), (2.6, -1.8), (-2.6, -1.8), (-5.8, 0.0)]
        V = np.stack([np.concatenate([p + nrm * o, (z + h)[:, None]], 1) for o, h in ring], 1)
        k = len(ring)
        i, j = np.arange(n - 1)[:, None] * k, np.arange(k)[None]
        F = np.stack([i + j, i + (j + 1) % k, i + k + (j + 1) % k, i + k + j], -1).reshape(-1, 4)
        M.add(V.reshape(-1, 3), F, c)
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        for s in np.arange(0, L[-1], 34):
            x, y = np.interp(s, L, p[:, 0]), np.interp(s, L, p[:, 1])
            h = np.interp(s, L, z) - 1.8
            g = float(self.ground(np.array([x]), np.array([y]))[0])
            M.box((x, y, (h + g) / 2 - 2), (2.4, 2.4, h - g + 4), c)
        M.build(name)

    def trees(self, name, snow=0.0):
        r = self.rng
        p = np.stack([r.uniform(-3600, 4200, 260000), r.uniform(2280, 9500, 260000)], -1)
        p = p[np.abs(np.degrees(np.arctan2(p[:, 0], p[:, 1]))) < 28]
        x, y = p.T
        rv = RV.dist(x, y)
        gro = land.sstep(NZ.fbm(x + 77, y - 40, 210, 4), 0.26, 0.36)
        k = r.random(len(p)) < 0.10 + 0.75 * gro + 0.55 * np.exp(-(((rv - 84) / 16) ** 2)) - 0.9 * (rv < 66)
        k &= (self.slope(x, y) < 8)
        p = p[k]
        P = np.stack([p[:, 0], p[:, 1], self.ground(p[:, 0], p[:, 1]) - 0.5], -1)
        kit.scatter(name, P, crowns(snow)[1], scale=r.uniform(3.4, 7.5, len(P)), tint=np.clip(r.normal(0.62, 0.16, len(P)), 0, 1), seed=15)


def icosphere(sub):
    import bmesh

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    v = np.array([q.co[:] for q in bm.verts])
    f = np.array([[q.index for q in g.verts] for g in bm.faces])
    bm.free()
    return v, f


def m_crown(name, stops, snow=0.0):
    m, t, out = material(name)
    if not t:
        return m
    tint = t.attr("tint", "INSTANCER").outputs["Fac"]
    c = t.ramp(tint, stops)
    c = t.hsv(c, 0.5, 1.0, t.attr("ao").outputs["Fac"])
    if snow:
        nz = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeNewGeometry").outputs["Normal"]}).outputs[2]
        c = t.mix(t.math("MULTIPLY", t.smap(nz, 0.35, 0.85), 0.72 * snow), c, (0.80, 0.85, 0.92))
    d = t.n("ShaderNodeBsdfDiffuse", {"Color": c})
    l = t.n("ShaderNodeBsdfTranslucent", {"Color": t.hsv(c, 0.49, 1.1, 1.3)})
    x = t.n("ShaderNodeMixShader", {"Fac": 0.22})
    t.nt.links.new(d.outputs[0], x.inputs[1])
    t.nt.links.new(l.outputs[0], x.inputs[2])
    t.nt.links.new(x.outputs[0], out.inputs[0])
    return m


FOLIAGE = {
    "spring": ([(0.0, (0.012, 0.026, 0.010)), (0.6, (0.022, 0.044, 0.014)), (1.0, (0.036, 0.060, 0.020))], [(0.0, (0.085, 0.070, 0.045)), (0.22, (0.085, 0.100, 0.034)), (0.5, (0.115, 0.165, 0.040)), (0.78, (0.060, 0.115, 0.024)), (0.90, (0.034, 0.062, 0.018)), (0.955, (0.040, 0.066, 0.020)), (0.965, (0.52, 0.40, 0.42))]),
    "summer": ([(0.0, (0.008, 0.019, 0.008)), (0.6, (0.014, 0.032, 0.011)), (1.0, (0.024, 0.044, 0.015))], [(0.0, (0.020, 0.044, 0.012)), (0.35, (0.032, 0.066, 0.016)), (0.65, (0.046, 0.086, 0.020)), (0.88, (0.070, 0.105, 0.026)), (1.0, (0.100, 0.125, 0.036))]),
    "autumn": ([(0.0, (0.010, 0.022, 0.009)), (0.6, (0.018, 0.034, 0.012)), (1.0, (0.034, 0.046, 0.016))], [(0.0, (0.055, 0.060, 0.018)), (0.22, (0.150, 0.100, 0.022)), (0.45, (0.230, 0.110, 0.022)), (0.66, (0.210, 0.062, 0.018)), (0.82, (0.250, 0.160, 0.034)), (1.0, (0.110, 0.045, 0.018))]),
    "winter": ([(0.0, (0.010, 0.018, 0.010)), (1.0, (0.024, 0.036, 0.018))], [(0.0, (0.050, 0.042, 0.034)), (0.6, (0.080, 0.068, 0.054)), (1.0, (0.060, 0.056, 0.046))]),
}
SEASON = {"now": "summer"}


def crowns(snow=0.0):
    con, bro = bpy.data.collections.get("SRC_fcon"), bpy.data.collections.get("SRC_fbro")
    if con and bro:
        return con, bro
    S = FOLIAGE[SEASON["now"]]
    mc, mb = m_crown("crown_con", S[0], snow), m_crown("crown_bro", S[1], snow)
    r = np.random.default_rng(6)
    con, bro = kit.coll("SRC_fcon"), kit.coll("SRC_fbro")

    def mesh(name, v, f, ao, mat, col):
        me = bpy.data.meshes.new(name)
        me.from_pydata(v.tolist(), [], f)
        me.attributes.new("ao", "FLOAT", "POINT").data.foreach_set("value", ao.astype(np.float32))
        me.materials.append(mat)
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        o = bpy.data.objects.new(name, me)
        col.objects.link(o)

    for i in range(3):
        k, T = 9, 7
        V, A = [], []
        for j in range(T):
            t0 = j / T
            rad = (1 - t0) ** 0.85 * 0.30 + 0.015
            for z, q, a in ((0.10 + 0.90 * t0, 1.0, 1.15), (0.10 + 0.90 * t0 + 0.09, 0.52, 0.42)):
                th = np.arange(k) / k * 2 * np.pi + j * 0.7
                rr = rad * q * r.uniform(0.72, 1.18, k)
                V.append(np.stack([np.cos(th) * rr, np.sin(th) * rr, z + r.normal(0, 0.012, k)], -1))
                A.append(np.full(k, a * (0.70 + 0.40 * t0)))
        n = len(V)
        V.append(np.array([[0, 0, 1.06]]))
        A.append(np.array([1.2]))
        a, b = np.arange(n - 1)[:, None] * k, np.arange(k)[None]
        q = np.stack([a + b, a + (b + 1) % k, a + k + (b + 1) % k, a + k + b], -1).reshape(-1, 4)
        f = q.tolist() + [[(n - 1) * k + z, (n - 1) * k + (z + 1) % k, n * k] for z in range(k)]
        mesh(f"fcon{i}", np.concatenate(V), f, np.concatenate(A), mc, con)
    v0, f0 = icosphere(3)
    for i in range(4):
        c = r.normal(0, 1, (11, 3)) * [0.46, 0.46, 0.30]
        rad = r.uniform(0.34, 0.60, 11)
        s = np.full(len(v0), 0.30)
        for q, w in zip(c, rad):
            b = v0 @ q
            disc = b * b - (q @ q - w * w)
            s = np.maximum(s, np.where(disc > 0, b + np.sqrt(np.maximum(disc, 0)), 0))
        v = v0 * s[:, None]
        v = v + r.normal(0, 0.018, v.shape)
        lo = v[:, 2].min()
        ao = np.clip(0.30 + 1.05 * (s - 0.30) / (s.max() - 0.30), 0.3, 1.3) * np.clip(0.55 + 0.55 * (v[:, 2] - lo) / (v[:, 2].max() - lo), 0, 1.15)
        v[:, 2] += -lo * 0.72
        mesh(f"fbro{i}", v, f0.tolist(), ao, mb, bro)
    for n in ("SRC_fcon", "SRC_fbro"):
        kit.find_lc(bpy.context.view_layer.layer_collection, n).exclude = True
    return con, bro


def forest(V, r0=1500.0, r1=15000.0, k=0.00135):
    r = np.random.default_rng(41)
    snow = V.snow
    half = math.radians(V.fov / 2 + 1.5)
    rows, R = [], r0
    while R < r1:
        s = max(6.2, R * k)
        n = int(2 * half * R / s)
        a = -half + (np.arange(n) + r.uniform(0, 1)) * s / R + r.normal(0, 0.30 * s / R, n)
        rows.append(np.stack([a, R + r.normal(0, 0.30 * s, n), np.full(n, s)], -1))
        R += s
    q = np.concatenate(rows)
    az = math.radians(V.az)
    x, y = V.cam[0] + np.sin(q[:, 0] + az) * q[:, 1], V.cam[1] + np.cos(q[:, 0] + az) * q[:, 1]
    D = V.L.height(x, y)
    m = D["forest"] * D["far"] > 0.45
    x, y, q = x[m], y[m], q[m]
    z = D["h"][m] + V.relief(x, y, q[:, 1], {a: b[m] for a, b in D.items()}) - q[:, 1] ** 2 / CURVE
    na, nr = 1400, 1100
    A, Rg = np.linspace(-half, half, na), np.geomspace(700, r1, nr)
    GA, GR = np.meshgrid(A, Rg)
    gx, gy = V.cam[0] + np.sin(GA + az) * GR, V.cam[1] + np.cos(GA + az) * GR
    G = V.L.height(gx, gy)
    gz = G["h"] + V.relief(gx, gy, GR, G) + 5 * G["forest"] - GR**2 / CURVE
    hor = np.maximum.accumulate((gz - V.z) / GR, 0)
    ia = np.clip(((q[:, 0] + half) / (2 * half) * (na - 1)).round().astype(int), 0, na - 1)
    ir = np.clip(np.searchsorted(Rg, q[:, 1] - 45) - 1, 0, nr - 1)
    see = (z + 17 - V.z) / q[:, 1] > hor[ir, ia] - 2e-4
    x, y, z, q = x[see], y[see], z[see], q[see]
    n = len(x)
    ced = NZ.fbm(x, y, 520, 3) + 0.35 * NZ.fbm(x + 50, y, 120, 2)
    con = ced + r.normal(0, 0.035, n) > 0.03
    P = np.stack([x, y, z - 0.8], -1)
    s = q[:, 2] / 6.2
    zone = np.clip(0.5 + 0.55 * NZ.fbm(x - 300, y + 200, 380, 4) + r.normal(0, 0.13, n), 0, 0.96)
    zone = np.where((r.random(n) < 0.022) & (V.season == "spring"), 1.0, zone)
    fc, fb = crowns(snow)
    h = r.uniform(13, 19, n)
    if con.any():
        kit.scatter("far_con", P[con], fc, scale=np.stack([h[con] * 0.80 * s[con]] * 2 + [h[con] * (0.7 + 0.3 * s[con])], -1), tint=np.clip(r.normal(0.5, 0.22, con.sum()), 0, 1), seed=16)
    b = ~con
    if b.any():
        w = r.uniform(3.9, 6.0, n)
        kit.scatter("far_bro", P[b], fb, scale=np.stack([w[b] * s[b]] * 2 + [w[b] * 1.25 * s[b]], -1), tint=zone[b], seed=17)
    print("forest", n, int(con.sum()), flush=True)
