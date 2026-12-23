import math

import bpy
import numpy as np

import kit
from kit import Mesh, bsdf, material


def m_facade(name="facade", lit=0.0, floor=3.4, bay=2.6, frac=0.45, warm=0.6, base=(0.42, 0.43, 0.44), future=0.0, curtain=0.0):
    m, t, out = material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]})
    b = t.attr("bid").outputs["Fac"]
    u = t.math("DIVIDE", uv.outputs[0], bay)
    v = t.math("DIVIDE", uv.outputs[1], floor)
    fu, fv = t.math("FRACT", u), t.math("FRACT", v)
    win = t.math("MULTIPLY", t.math("MULTIPLY", t.math("GREATER_THAN", fu, 0.16), t.math("LESS_THAN", fu, 0.84)), t.math("MULTIPLY", t.math("GREATER_THAN", fv, 0.25), t.math("LESS_THAN", fv, 0.80)))
    cell = t.n("ShaderNodeCombineXYZ", {"X": t.math("FLOOR", u), "Y": t.math("FLOOR", v), "Z": t.math("MULTIPLY", b, 91.7)})
    r = t.n("ShaderNodeTexWhiteNoise", {"Vector": cell.outputs[0]})
    fl = t.n("ShaderNodeCombineXYZ", {"X": 3.0, "Y": t.math("FLOOR", v), "Z": t.math("MULTIPLY", b, 57.1)})
    rf = t.n("ShaderNodeTexWhiteNoise", {"Vector": fl.outputs[0]})
    rb = t.n("ShaderNodeTexWhiteNoise", {"Vector": t.n("ShaderNodeCombineXYZ", {"X": b, "Y": b, "Z": 0.37}).outputs[0]})
    rc = t.n("ShaderNodeSeparateColor", {"Color": rb.outputs["Color"]})
    busy = t.math("MULTIPLY", t.math("POWER", rb.outputs[0], 1.5), 2.3)
    p = t.math("MULTIPLY", t.math("ADD", busy, 0.10), frac)
    p = t.math("MULTIPLY", p, t.smap(rf.outputs[0], 0.35, 0.80, 0.35, 2.3))
    on = t.math("LESS_THAN", r.outputs[0], p)
    rs = t.n("ShaderNodeSeparateColor", {"Color": r.outputs["Color"]})
    c = t.ramp(t.math("ADD", t.math("MULTIPLY", rs.outputs[0], 0.7), t.math("MULTIPLY", rb.outputs[0], 0.3)), [(0.0, (1.0, 0.50, 0.20)), (warm, (1.0, 0.72, 0.42)), (min(warm + 0.25, 0.98), (0.80, 0.90, 1.0)), (1.0, (0.62, 0.82, 1.0))])
    e = t.math("MULTIPLY", t.math("MULTIPLY", win, on), t.math("MULTIPLY", t.math("POWER", t.smap(rs.outputs[1], 0, 1, 0.30, 1.35, False), 2.6), lit))
    if future:
        su = t.math("FRACT", t.math("DIVIDE", uv.outputs[0], t.smap(rc.outputs[2], 0, 1, 17.0, 46.0, False)))
        strip = t.math("MULTIPLY", t.math("LESS_THAN", su, 0.030), t.math("GREATER_THAN", rc.outputs[2], 0.72))
        sk = t.math("MULTIPLY", t.math("MULTIPLY", strip, 0.55 * future), lit)
        c = t.mix(strip, c, (0.72, 0.88, 1.0))
        e = t.math("MAXIMUM", e, sk)
    wc = t.hsv(base, 0.5, 1.0, t.smap(rb.outputs[0], 0, 1, 0.34, 1.12, False))
    wc = t.mix(t.smap(rc.outputs[1], 0.55, 0.6), wc, t.hsv((0.40, 0.33, 0.26), 0.5, 1.0, t.smap(rb.outputs[0], 0, 1, 0.5, 1.3, False)))
    gl = t.mix(future, (0.035, 0.045, 0.055), (0.06, 0.09, 0.11))
    col = t.mix(win, wc, gl)
    rough, metal, nrm = t.fmix(win, 0.7, 0.08), t.math("MULTIPLY", win, 0.25 + 0.35 * future), None
    if curtain:
        g = t.math("LESS_THAN", rc.outputs[0], curtain)
        tone = t.ramp(rb.outputs[0], [(0.0, (0.30, 0.40, 0.47)), (0.35, (0.42, 0.50, 0.55)), (0.65, (0.24, 0.31, 0.36)), (1.0, (0.50, 0.47, 0.42))])
        pane = t.hsv(tone, 0.5, 1.0, t.smap(r.outputs[0], 0, 1, 0.72, 1.18, False))
        line = t.math("GREATER_THAN", fv, 0.78)
        col = t.mix(g, col, t.mix(line, pane, t.hsv(tone, 0.5, 0.6, 0.42)))
        rough, metal = t.fmix(g, rough, 0.10), t.fmix(g, metal, 0.88)
        j = t.vmath("SCALE", t.vmath("SUBTRACT", r.outputs["Color"], (0.5, 0.5, 0.5)), scale=0.035)
        nrm = t.vmath("NORMALIZE", t.vmath("ADD", t.n("ShaderNodeNewGeometry").outputs["Normal"], j))
    bsdf(t, out, color=col, rough=rough, spec=t.fmix(win, 0.3, 0.9), metal=metal, normal=nrm, emit=c, emits=e)
    return m


def interior(t, u, v, seed, W, H, D):
    g = t.n("ShaderNodeNewGeometry")
    nrm, eye = g.outputs["True Normal"], g.outputs["Incoming"]
    dx = t.math("MULTIPLY", t.vmath("DOT_PRODUCT", eye, t.vmath("CROSS_PRODUCT", (0, 0, 1), nrm)), -1.0)
    dy = t.math("MULTIPLY", t.vmath("DOT_PRODUCT", eye, (0, 0, 1)), -1.0)
    dz = t.math("MAXIMUM", t.vmath("DOT_PRODUCT", eye, nrm), 0.06)
    px, py = (t.math("MULTIPLY", t.math("FRACT", t.math("DIVIDE", a, L)), L) for a, L in ((u, W), (v, H)))

    def reach(p, d, L):
        up = t.math("GREATER_THAN", d, 0.0)
        return t.math("DIVIDE", t.math("SUBTRACT", t.math("MULTIPLY", up, L), p), t.math("ADD", d, t.math("MULTIPLY", t.math("SUBTRACT", up, 0.5), 2e-4)))

    tx, ty, tz = reach(px, dx, W), reach(py, dy, H), t.math("DIVIDE", D, dz)
    txy = t.math("MINIMUM", tx, ty)
    tm = t.math("MINIMUM", txy, tz)
    hx, hy, hz = t.math("MULTIPLY_ADD", tm, dx, px), t.math("MULTIPLY_ADD", tm, dy, py), t.math("MULTIPLY", tm, dz)
    back = t.math("LESS_THAN", tz, txy)
    flat = t.math("MULTIPLY", t.math("SUBTRACT", 1.0, back), t.math("LESS_THAN", ty, tx))
    top = t.math("MULTIPLY", flat, t.math("GREATER_THAN", dy, 0.0))
    base = t.math("SUBTRACT", flat, top)

    def cell(x, y, z):
        return t.n("ShaderNodeSeparateColor", {"Color": t.n("ShaderNodeTexWhiteNoise", {"Vector": t.n("ShaderNodeCombineXYZ", {"X": x, "Y": y, "Z": z}).outputs[0]}).outputs["Color"]})

    cu, cv = t.math("FLOOR", t.math("DIVIDE", u, W)), t.math("FLOOR", t.math("DIVIDE", v, H))
    room = cell(cu, cv, t.math("MULTIPLY", seed, 91.7))
    more = cell(cu, cv, t.math("MULTIPLY", seed, 57.3))
    lx = t.fmix(more.outputs[0], W * 0.3, W * 0.7)
    dist = t.math("ADD", t.math("ADD", t.math("POWER", t.math("SUBTRACT", hx, lx), 2.0), t.math("POWER", t.math("SUBTRACT", hy, H - 0.45), 2.0)), t.math("POWER", t.math("SUBTRACT", hz, D * 0.5), 2.0))
    lamp = t.math("DIVIDE", 5.2, t.math("ADD", dist, 1.7))
    wall = t.ramp(more.outputs[1], [(0.0, (0.62, 0.54, 0.42)), (0.30, (0.50, 0.49, 0.46)), (0.50, (0.44, 0.27, 0.15)), (0.68, (0.22, 0.30, 0.31)), (0.82, (0.66, 0.63, 0.58))], "CONSTANT")
    k = t.math("FLOOR", t.math("DIVIDE", hx, 1.15))
    item = cell(k, cv, t.math("ADD", t.math("MULTIPLY", cu, 3.7), t.math("MULTIPLY", seed, 17.0)))
    tall = t.math("MULTIPLY", t.math("GREATER_THAN", item.outputs[0], 0.42), t.smap(item.outputs[1], 0, 1, 0.7, 2.3, False))
    shelf = t.math("MULTIPLY", back, t.math("LESS_THAN", hy, tall))
    wall = t.mix(shelf, wall, t.hsv(t.mix(item.outputs[2], (0.10, 0.060, 0.035), (0.20, 0.19, 0.175)), 0.5, 1.0, t.smap(t.math("FRACT", t.math("MULTIPLY", hy, 2.4)), 0.0, 0.15, 0.4, 1.0)))
    col = t.mix(base, t.mix(top, wall, (0.74, 0.72, 0.68)), t.hsv((0.20, 0.125, 0.070), 0.5, 1.0, t.smap(t.math("FRACT", t.math("MULTIPLY", hx, 3.0)), 0.0, 0.1, 0.6, 1.0)))
    spot = t.math("MULTIPLY", top, t.smap(dist, 0.42, 0.20, 0.0, 1.0))
    return col, lamp, spot, room, more


def m_glass(name, lit=0.0, bay=1.6, floor=3.7, frac=0.56, mull=0.05, sill=0.93, metal=0.55, frame=(0.10, 0.10, 0.105)):
    m, t, out = material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]})
    b = t.attr("bid").outputs["Fac"]
    u, v = t.math("DIVIDE", uv.outputs[0], bay), t.math("DIVIDE", uv.outputs[1], floor)
    fu, fv = t.math("FRACT", u), t.math("FRACT", v)
    inner, lamp, spot, room, more = interior(t, uv.outputs[0], uv.outputs[1], b, bay * 4, floor, 5.4)
    pane = t.n("ShaderNodeTexWhiteNoise", {"Vector": t.n("ShaderNodeCombineXYZ", {"X": t.math("FLOOR", u), "Y": t.math("FLOOR", v), "Z": t.math("MULTIPLY", b, 33.1)}).outputs[0]})
    bar = t.math("MAXIMUM", t.math("LESS_THAN", fu, mull), t.math("GREATER_THAN", fv, sill))
    on = t.math("LESS_THAN", room.outputs[0], frac)
    drawn = t.math("MULTIPLY", t.math("LESS_THAN", more.outputs[2], 0.30), t.math("GREATER_THAN", pane.outputs[0], 0.18))
    fold = t.math("MULTIPLY", t.smap(t.math("SINE", t.math("MULTIPLY", uv.outputs[0], 34.0)), -1, 1, 0.62, 1.0), t.smap(fv, 0.0, 0.95, 0.20, 0.42))
    warm = t.mix(room.outputs[2], (1.0, 0.52, 0.22), (1.0, 0.80, 0.58))
    glow = t.mix(drawn, t.vmath("SCALE", inner, scale=lamp), t.vmath("SCALE", (0.80, 0.72, 0.60), scale=fold))
    glow = t.vmath("ADD", glow, t.vmath("SCALE", (3.2, 3.2, 3.2), scale=t.math("MULTIPLY", spot, t.math("SUBTRACT", 1.0, drawn))))
    e = t.math("MULTIPLY", t.math("MULTIPLY", on, t.math("SUBTRACT", 1.0, bar)), t.math("MULTIPLY", t.smap(t.math("POWER", room.outputs[1], 1.6), 0, 1, 0.30, 1.75, False), lit))
    col = t.mix(bar, t.mix(drawn, (0.10, 0.13, 0.15), (0.36, 0.35, 0.33)), frame)
    j = t.vmath("SCALE", t.vmath("SUBTRACT", pane.outputs["Color"], (0.5, 0.5, 0.5)), scale=0.03)
    n = t.vmath("NORMALIZE", t.vmath("ADD", t.n("ShaderNodeNewGeometry").outputs["Normal"], j))
    bsdf(t, out, color=col, rough=t.math("MAXIMUM", t.fmix(drawn, 0.05, 0.22), t.math("MULTIPLY", bar, 0.45)), spec=0.8, metal=t.math("MULTIPLY", t.math("SUBTRACT", 1.0, t.math("MAXIMUM", drawn, bar)), metal), normal=n, emit=t.vmath("MULTIPLY", glow, warm), emits=e)
    return m


def m_slab(name, lit=0.0):
    m, t, out = material(name)
    if not t:
        return m
    b = t.attr("bid").outputs["Fac"]
    ob = t.n("ShaderNodeNewGeometry").outputs["Position"]
    col = t.hsv(t.mix(t.math("GREATER_THAN", b, 0.72), (0.52, 0.51, 0.49), (0.40, 0.31, 0.22)), 0.5, 1.0, t.smap(t.noise(ob, 0.5, 6, 0.7), 0.3, 0.75, 1.05, 0.78))
    bsdf(t, out, color=col, rough=0.62, spec=0.35, emit=(0.80, 0.90, 1.0), emits=t.math("MULTIPLY", t.math("LESS_THAN", b, 0.30), 0.035 * lit))
    return m


class City:
    def __init__(self):
        self.v, self.f, self.uv, self.b, self.n = [], [], [], [], 0
        self.lights = []

    def loft(self, cx, cy, z0, rings, bid, cap=True):
        k = len(rings[0][0])
        V = np.stack([np.concatenate([r[0] + [cx, cy], np.full((k, 1), z0 + r[1])], 1) for r in rings])
        per = np.linalg.norm(np.roll(rings[0][0], -1, 0) - rings[0][0], axis=1)
        s = np.concatenate([[0], np.cumsum(per)])
        R = len(rings)
        i = np.arange(R - 1)[:, None] * k
        j = np.arange(k)[None]
        j2 = (j + 1) % k
        f = np.stack([i + j, i + j2, i + k + j2, i + k + j], -1).reshape(-1, 4)
        z = np.array([r[1] for r in rings])
        uv = np.zeros((R - 1, k, 4, 2), np.float32)
        uv[:, :, 0, 0] = uv[:, :, 3, 0] = s[:-1]
        uv[:, :, 1, 0] = uv[:, :, 2, 0] = s[1:]
        uv[:, :, 0:2, 1] = z[:-1, None, None]
        uv[:, :, 2:4, 1] = z[1:, None, None]
        self.v.append(V.reshape(-1, 3))
        self.f.append(f + self.n)
        self.uv.append(uv.reshape(-1, 2))
        self.b.append(np.full(R * k, bid, np.float32))
        self.n += R * k
        if cap:
            c = V[-1]
            q = np.stack([np.arange(0, k // 2 - 1), np.arange(1, k // 2), k - 2 - np.arange(0, k // 2 - 1), k - 1 - np.arange(0, k // 2 - 1)], -1)
            self.v.append(c)
            self.f.append(q + self.n)
            self.uv.append(np.zeros((len(q) * 4, 2), np.float32))
            self.b.append(np.full(k, bid, np.float32))
            self.n += k

    @staticmethod
    def rect(w, d, a=0.0):
        p = np.array([[-w, -d], [w, -d], [w, d], [-w, d]], float) / 2
        c, s = math.cos(a), math.sin(a)
        return p @ np.array([[c, s], [-s, c]])

    @staticmethod
    def sup(w, d, a=0.0, n=20, e=3.0):
        th = np.arange(n) / n * 2 * np.pi - np.pi
        x = np.sign(np.cos(th)) * np.abs(np.cos(th)) ** (2 / e) * w / 2
        y = np.sign(np.sin(th)) * np.abs(np.sin(th)) ** (2 / e) * d / 2
        c, s = math.cos(a), math.sin(a)
        return np.stack([x * c - y * s, x * s + y * c], -1)

    def box(self, x, y, z, w, d, h, a, bid):
        self.loft(x, y, z - 3, [(self.rect(w, d, a), 0), (self.rect(w, d, a), h + 3)], bid)

    def tower(self, x, y, z, w, h, a, bid, kind, rng):
        if kind == 0:
            z1 = 0
            ww, dd = w, w * rng.uniform(0.6, 1.0)
            for k in range(rng.integers(1, 4)):
                hh = h * (1 if k == 0 else rng.uniform(1.06, 1.2))
                self.loft(x, y, z - 3, [(self.rect(ww, dd, a), z1), (self.rect(ww, dd, a), hh)], bid)
                ww, dd, z1 = ww * 0.68, dd * 0.68, hh * 0.98
                h = hh
        elif kind == 1:
            tw = rng.uniform(0.2, 1.1)
            T = np.linspace(0, 1, 16)
            self.loft(x, y, z - 3, [(self.sup(w * (1 - 0.55 * t**1.4), w * 0.8 * (1 - 0.55 * t**1.4), a + tw * t), t * h) for t in T], bid)
        elif kind == 2:
            T = np.linspace(0, 1, 14)
            self.loft(x, y, z - 3, [(self.sup(w * (1 - 0.93 * t**1.15) + 2, w * (1 - 0.93 * t**1.15) + 2, a, 16, 2.2), t * h) for t in T], bid)
        else:
            T = np.linspace(0, 1, 12)
            o = w * 0.75
            for s in (-1, 1):
                self.loft(x + s * o * math.cos(a), y + s * o * math.sin(a), z - 3, [(self.sup(w * 0.75 * (1 - 0.3 * t), w * 0.95 * (1 - 0.3 * t), a, 16, 4), t * h * (1 if s > 0 else 0.86)) for t in T], bid)
            for q in (0.35, 0.62):
                self.loft(x, y, z + h * q, [(self.rect(2 * o, w * 0.4, a), 0), (self.rect(2 * o, w * 0.4, a), 9)], bid)

    def build(self, name, mat, group=None):
        v = np.concatenate(self.v).astype(np.float32)
        f = np.concatenate(self.f)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.ravel())
        me.loops.add(f.size)
        me.loops.foreach_set("vertex_index", f.ravel().astype(np.int32))
        me.polygons.add(len(f))
        me.polygons.foreach_set("loop_start", (np.arange(len(f)) * 4).astype(np.int32))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate(self.uv).ravel())
        me.attributes.new("bid", "FLOAT", "POINT").data.foreach_set("value", np.concatenate(self.b))
        me.materials.append(mat)
        me.update(calc_edges=True)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        if group:
            o.lightgroup = group
        return o

    def beacons(self, name, lit, size=2.2, hmin=120):
        M = kit.Mesh()
        r, w = kit.emission("beacon_r", (1.0, 0.06, 0.03), 26 * lit), kit.emission("beacon_w", (0.9, 0.95, 1.0), 20 * lit)
        n = 0
        for v in self.v:
            z = v[:, 2]
            if z.max() - z.min() < hmin:
                continue
            t = v[z > z.max() - 0.5].mean(0)
            M.box((t[0], t[1], z.max() + size), (size, size, size), r if n % 3 else w)
            n += 1
        if n:
            M.build(name, lightgroup="prac")


LEVEL = {
    0.15: dict(low=5200, mid=130, hi=7, hmax=95, fut=0.0),
    0.22: dict(low=5600, mid=170, hi=14, hmax=130, fut=0.1),
    0.30: dict(low=6000, mid=260, hi=34, hmax=190, fut=0.2),
    0.42: dict(low=6200, mid=320, hi=46, hmax=230, fut=0.35),
    0.50: dict(low=6200, mid=420, hi=80, hmax=330, fut=0.5),
    0.60: dict(low=5600, mid=520, hi=110, hmax=430, fut=0.65),
    0.70: dict(low=5000, mid=620, hi=150, hmax=560, fut=0.8),
    0.85: dict(low=4200, mid=760, hi=220, hmax=760, fut=1.0),
    1.00: dict(low=3000, mid=900, hi=300, hmax=980, fut=1.0),
}


def layout(L, level, seed=12, center=(260, 4700), carpet=True):
    k = LEVEL[min(LEVEL, key=lambda a: abs(a - level))]
    rng = np.random.default_rng(seed)
    C = City()
    cx, cy = center
    ax = 0.42
    ca, sa = math.cos(ax), math.sin(ax)

    def put(n, sx, sy, sp):
        g = rng.normal(0, 1, (n * 3, 2)) * [sx, sy]
        g = np.round(g / sp) * sp + rng.uniform(-0.18, 0.18, g.shape) * sp
        x = cx + g[:, 0] * ca - g[:, 1] * sa
        y = cy + g[:, 0] * sa + g[:, 1] * ca
        D = L.dem(x, y)
        s = np.abs(L.dem(x + 30, y) - L.dem(x - 30, y)) + np.abs(L.dem(x, y + 30) - L.dem(x, y - 30))
        ok = (s < 7) & (y > 2300)
        p = np.stack([x, y, D - np.hypot(x, y) ** 2 / (2 * 6371000 * 1.15)], -1)[ok]
        return p[:n]

    low = put(k["low"], 1500, 1150, 15)
    for p in low if carpet else ():
        w, d = rng.uniform(8, 15), rng.uniform(7, 11)
        C.box(*p, w, d, rng.choice([5.5, 7, 9]), ax + rng.choice([0, math.pi / 2]), rng.random())
    mid = put(k["mid"], 620, 480, 38)
    for p in mid[:: 1 if carpet else 5]:
        C.box(*p, rng.uniform(16, 34), rng.uniform(12, 24), rng.uniform(14, 48), ax, rng.random())
    hi = put(k["hi"], 420 + 260 * level, 330 + 220 * level, 70)
    for p in hi:
        r = math.hypot(p[0] - cx, p[1] - cy) / (420 + 260 * level)
        h = max(45, k["hmax"] * math.exp(-r * 0.9) * rng.uniform(0.45, 1.05))
        kind = rng.choice([1, 2, 3]) if rng.random() < k["fut"] * 0.75 else 0
        if kind == 2 and level < 0.6:
            kind = 3
        C.tower(*p, rng.uniform(26, 48) * (1 + 0.5 * h / 700), h, ax + rng.uniform(-0.1, 0.1), rng.random(), kind, rng)
    C.k = k
    C.center = center
    return C
