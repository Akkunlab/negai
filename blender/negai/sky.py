import math

import numpy as np

import kit
from city import City, m_facade
from kit import bsdf, material


def m_hull(name="hull", lit=0.0):
    m, t, out = material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]})
    a, r = uv.outputs[0], uv.outputs[1]
    seg = t.math("FRACT", t.math("MULTIPLY", a, 72.0))
    seg2 = t.math("FRACT", t.math("MULTIPLY", a, 720.0))
    ring = t.math("FRACT", t.math("MULTIPLY", r, 26.0))
    rib = t.math("MAXIMUM", t.smap(t.math("ABSOLUTE", t.math("SUBTRACT", seg, 0.5)), 0.44, 0.5), t.smap(t.math("ABSOLUTE", t.math("SUBTRACT", ring, 0.5)), 0.42, 0.5))
    cell = t.n("ShaderNodeCombineXYZ", {"X": t.math("FLOOR", t.math("MULTIPLY", a, 720.0)), "Y": t.math("FLOOR", t.math("MULTIPLY", r, 130.0)), "Z": 0.0})
    wn = t.n("ShaderNodeTexWhiteNoise", {"Vector": cell.outputs[0]})
    pan = t.smap(wn.outputs[0], 0, 1, 0.55, 1.35, False)
    col = t.hsv(t.mix(rib, (0.30, 0.31, 0.32), (0.55, 0.55, 0.54)), 0.5, 1.0, pan)
    dots = t.math("MULTIPLY", t.math("GREATER_THAN", wn.outputs[0], 0.965), t.math("LESS_THAN", t.math("ABSOLUTE", t.math("SUBTRACT", seg2, 0.5)), 0.22))
    line = t.math("MULTIPLY", t.smap(t.math("ABSOLUTE", t.math("SUBTRACT", ring, 0.5)), 0.47, 0.49), t.math("GREATER_THAN", t.n("ShaderNodeTexWhiteNoise", {"Vector": t.n("ShaderNodeCombineXYZ", {"X": t.math("FLOOR", t.math("MULTIPLY", r, 26.0)), "Y": 1.0, "Z": 2.0}).outputs[0]}).outputs[0], 0.62))
    e = t.math("MULTIPLY", t.math("ADD", t.math("MULTIPLY", dots, 1.6), t.math("MULTIPLY", line, 0.8)), lit)
    ec = t.mix(line, (1.0, 0.78, 0.50), (0.62, 0.86, 1.0))
    bsdf(t, out, color=col, rough=0.42, metal=0.55, emit=ec, emits=e)
    return m


def m_park():
    m, t, out = material("park")
    if not t:
        return m
    pos = t.n("ShaderNodeNewGeometry").outputs["Position"]
    n = t.noise(pos, 1 / 60.0, 6, 0.65)
    bsdf(t, out, color=t.ramp(n, [(0.35, (0.02, 0.045, 0.015)), (0.55, (0.06, 0.10, 0.03)), (0.66, (0.35, 0.34, 0.31))]), rough=0.9)
    return m


def plate(C, cx, cy, z, R, th, bid, lit, seed, name):
    k = 180
    t = np.arange(k + 1) / k * 2 * np.pi
    wob = lambda a: 1 + 0.07 * np.sin(a * 2 + seed) + 0.05 * np.sin(a * 3 + 2.1 * seed) + 0.03 * np.sin(a * 5 + 3.3 * seed)
    ring = lambda q: np.stack([np.cos(t[:-1]) * q * R * wob(t[:-1]), np.sin(t[:-1]) * q * R * wob(t[:-1])], -1)
    C.loft(cx, cy, z, [(ring(0.975), -th), (ring(1.0), -0.72 * th), (ring(1.0), 0.0), (ring(0.985), 0.10 * th)], bid, cap=False)
    T, Q = np.meshgrid(t, [0.985, 0.0])
    kit.grid_mesh(name + "_top", cx + np.cos(T) * Q * R * wob(T), cy + np.sin(T) * Q * R * wob(T), np.full(T.shape, z + 0.09 * th), None, m_park(), smooth=False)
    rr = np.linspace(0.975, 0.004, 30)
    zz = -th - R * 0.050 * (1 - rr) ** 0.8
    A, Rr = np.meshgrid(t[::-1], rr)
    grid_uv(name + "_hull", cx + np.cos(A) * Rr * R * wob(A), cy + np.sin(A) * Rr * R * wob(A), z + np.repeat(zz[:, None], k + 1, 1), A / (2 * np.pi), Rr, m_hull(lit=lit))
    return lambda q: z - th - R * 0.050 * (1 - q) ** 0.8


def disc(cx, cy, z, R, lit, seed=0, towers=130, hmax=620, name="disc"):
    rng = np.random.default_rng(seed * 17 + 3)
    C = City()
    th = 16 + 0.012 * R
    under = plate(C, cx, cy, z, R, th, 0.5, lit, seed, name)
    subs = [(0.0, 0.0, 0.0, 1.0, under)]
    for i in range(5):
        a = i / 5 * 2 * np.pi + rng.uniform(-0.35, 0.35)
        d = R * rng.uniform(0.92, 1.35)
        r = R * rng.uniform(0.20, 0.40)
        dz = R * rng.uniform(-0.13, 0.15)
        x, y = math.cos(a) * d, math.sin(a) * d * 0.9
        u = plate(C, cx + x, cy + y, z + dz, r, th * 0.7, rng.random(), lit, seed + i + 5, f"{name}s{i}")
        subs.append((x, y, dz, r / R, u))
        for s in (-1, 1):
            n = np.array([-math.sin(a), math.cos(a)]) * s * r * 0.25
            p0, p1 = np.array([math.cos(a) * R * 0.8, math.sin(a) * R * 0.8]) + n, np.array([x, y]) + n
            M = kit.Mesh()
            tt = np.linspace(0, 1, 12)[:, None]
            zc = z + dz * tt - 0.02 * R * np.sin(tt * np.pi)
            M.tube(np.concatenate([np.array([[cx, cy]]) + p0 * (1 - tt) + p1 * tt, zc], 1), 7.0, kit.simple("bridge", (0.5, 0.52, 0.54), 0.4, 0.5), 8)
            M.build(f"{name}b{i}{s}")
    for i in range(towers * 2):
        j = 0 if rng.random() < 0.72 else int(rng.integers(1, len(subs)))
        x, y, dz, k, u = subs[j]
        q = rng.uniform(0, 1) ** 0.8 * 0.92
        a = rng.uniform(0, 2 * np.pi)
        px, py = cx + x + math.cos(a) * q * R * k, cy + y + math.sin(a) * q * R * k
        fall = math.exp(-((q * (1.55 if j == 0 else 1.2)) ** 2)) * (1.0 if j == 0 else 0.45)
        up = i % 5 < 3
        h = hmax * (1.0 if up else 0.72) * fall * rng.uniform(0.30, 1.0) + 22
        w = rng.uniform(20, 44) * (1 + 0.8 * h / hmax)
        if up:
            C.tower(px, py, z + dz + 0.1 * th, w, h, a, rng.random(), int(rng.choice([1, 2, 2, 3, 0])), rng)
        else:
            zq = u(q) + 4
            T = np.linspace(0, 1, 9)
            e = rng.uniform(2.2, 4)
            C.loft(px, py, zq, [(City.sup(w * (1 - 0.9 * v**1.5) + 1.5, w * (1 - 0.9 * v**1.5) + 1.5, a, 16, e)[::-1], -v * h) for v in T], rng.random())
    T = np.linspace(0, 1, 40)
    for ox, oy, f in ((0, 0, 1.75), (0.11, 0.07, 1.25), (-0.13, 0.05, 1.1)):
        h = hmax * f
        C.loft(cx + ox * R, cy + oy * R, z, [(City.sup(110 * (1 - t) ** 1.9 + 14 * (1 - t) + 1.2, 110 * (1 - t) ** 1.9 + 14 * (1 - t) + 1.2, t * 1.2 + ox * 9, 20, 2.4), t * h) for t in T], 0.77 + ox)
    h = hmax * 1.25
    C.loft(cx, cy, z - th, [(City.sup(150 * (1 - t) ** 1.7 + 6 * (1 - t) + 1, 150 * (1 - t) ** 1.7 + 6 * (1 - t) + 1, -t, 20, 2.4)[::-1], -t * h) for t in T], 0.31)
    C.build(name + "_town", m_facade("facade_sky", lit=lit, future=1.0, base=(0.62, 0.64, 0.66), floor=4.2, bay=4.0, warm=0.45, frac=0.26), "prac")
    if lit:
        C.beacons(name + "_b", lit, 5.0, 190)
    return h + th


def grid_uv(name, X, Y, Z, U, V, mat):
    
    r, c = X.shape
    o = kit.grid_mesh(name, X, Y, Z, None, mat)
    i = np.arange(r - 1)[:, None] * c
    j = np.arange(c - 1)[None]
    f = np.stack([i + j, i + j + 1, i + c + j + 1, i + c + j], -1).reshape(-1, 4)
    uv = np.stack([U.reshape(-1)[f], V.reshape(-1)[f]], -1)
    o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    o.lightgroup = "prac"
    return o


def tether(x0, y0, z0, x1, y1, z1, w=5.0, lit=0.0):
    M = kit.Mesh()
    t = np.linspace(0, 1, 24)[:, None]
    p = np.array([[x0, y0, z0]]) * (1 - t) + np.array([[x1, y1, z1]]) * t
    M.tube(p, w, kit.simple("tether", (0.4, 0.42, 0.44), 0.35, 0.7), 8)
    M.build("tether")
    if lit:
        E = kit.Mesh()
        for q in np.linspace(0, 1, 40):
            c = np.array([x0, y0, z0]) * (1 - q) + np.array([x1, y1, z1]) * q
            E.box(c, (w * 2.4, w * 2.4, w * 1.1), kit.emission("tetherlight", (0.7, 0.88, 1.0), lit * 2))
        E.build("tetherl", lightgroup="prac")


DISCS = {
    2036: dict(f=[(-520, 9800, 1560, 980, 60, 280)], r=[(-520, 11200, 1700, 860, 40, 240)]),
    2046: dict(f=[(-420, 8600, 1500, 1500, 130, 420), (2600, 11800, 1780, 1400, 90, 400), (-3900, 12600, 2050, 1300, 80, 360)], r=[(-620, 10200, 1640, 1150, 90, 340), (3200, 14200, 2100, 1100, 60, 300)]),
    2061: dict(f=[(-420, 8200, 1480, 1780, 170, 500), (2800, 11000, 1800, 1650, 110, 460), (-3900, 11900, 2120, 1550, 100, 420), (900, 16500, 3000, 1500, 60, 380)], r=[(-620, 9700, 1620, 1350, 110, 400), (3200, 13200, 2080, 1250, 70, 330)]),
    2100: dict(f=[(-380, 7900, 1470, 2000, 220, 600), (3000, 10400, 1830, 1850, 140, 540), (-3800, 11200, 2180, 1750, 130, 500), (800, 15800, 3150, 1800, 90, 480)], r=[(-620, 9300, 1600, 1480, 130, 440), (3300, 12600, 2080, 1350, 80, 360)]),
}


def layer(year, var, lit):
    y = max(k for k in DISCS if k <= year) if year >= 2036 else None
    if not y:
        return
    for i, (cx, cy, z, R, n, h) in enumerate(DISCS[y][var]):
        dn = disc(cx, cy, z, R * 0.86, lit, seed=i + 1, towers=n, hmax=h * 1.35, name=f"disc{i}")
        tether(cx, cy, z - dn * 0.97, cx * 0.35 + 260 * 0.65, 4700 + (cy - 4700) * 0.55, -10, 4.5 + 2 * (i == 0), lit)
