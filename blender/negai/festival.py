import math
import os

import numpy as np

import kit

LAB = os.path.join(kit.BUILD, "label")


def picture(t, name, uv):
    return t.n("ShaderNodeTexImage", {"Vector": uv}, image=kit.img(os.path.join(LAB, name + ".png")), extension="EXTEND").outputs[0]


def m_paper(name, strength, mark=None, band=False):
    m, t, out = kit.material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeTexCoord").outputs["UV"]
    v = t.n("ShaderNodeSeparateXYZ", {"Vector": uv}).outputs[1]
    core = t.smap(t.math("ABSOLUTE", t.math("SUBTRACT", v, 0.44)), 0.52, 0.04)
    face = t.smap(t.n("ShaderNodeLayerWeight", {"Blend": 0.5}).outputs["Facing"], 0.0, 1.0, 1.0, 0.40)
    rib = t.smap(t.math("COSINE", t.math("MULTIPLY", v, 22 * math.pi)), -0.5, -1.0, 1.0, 0.62)
    col = t.mix(core, (1.0, 0.27, 0.062), (1.0, 0.54, 0.21))
    e = t.math("MULTIPLY", t.math("MULTIPLY", t.smap(core, 0, 1, 0.28, 1.15, False), face), rib)
    if band:
        b = t.math("MAXIMUM", t.math("GREATER_THAN", v, 0.82), t.math("LESS_THAN", v, 0.16))
        col = t.mix(b, col, (0.90, 0.034, 0.010))
        e = t.math("MULTIPLY", e, t.fmix(b, 1.0, 0.7))
    if mark:
        e = t.math("MULTIPLY", e, t.smap(picture(t, mark, uv), 0.1, 0.9, 0.035, 1.0))
    kit.bsdf(t, out, color=(0.42, 0.35, 0.27), rough=0.8, spec=0.2, emit=col, emits=t.math("MULTIPLY", e, strength))
    return m


def lantern(M, E, x, y, z, s, mats, ph=0.0):
    k, n = 24, 23
    a = np.linspace(-1, 1, n)
    r = 0.13 * s * np.sqrt(np.clip(1 - (a * 0.92) ** 2, 0.05, 1)) * (1 + 0.022 * np.cos(np.arange(n) * np.pi))
    th = np.arange(k + 1) / k * 2 * np.pi + ph
    V = np.stack([x + r[:, None] * np.cos(th), y + r[:, None] * np.sin(th), np.repeat((z + a * 0.17 * s)[:, None], k + 1, 1)], -1)
    G = np.stack(np.meshgrid(np.arange(k + 1) / k, (a + 1) / 2), -1).reshape(-1, 2)
    i, j = np.arange(n - 1)[:, None] * (k + 1), np.arange(k)[None]
    f = np.stack([i + j, i + j + 1, i + k + 2 + j, i + k + 1 + j], -1).reshape(-1, 4)
    E.add(V, f, mats[0], G[f])
    for sg in (-1, 1):
        M.tube([(x, y, z + sg * 0.165 * s), (x, y, z + sg * 0.20 * s)], 0.055 * s, mats[1], 12)


def m_stripe(name, a, b, n, glow=0.0):
    m, t, out = kit.material(name)
    if not t:
        return m
    u = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]}).outputs[0]
    col = t.mix(t.math("GREATER_THAN", t.math("FRACT", t.math("MULTIPLY", u, n / 2)), 0.5), a, b)
    kit.bsdf(t, out, color=col, rough=0.85, spec=0.15, sheen=0.3, emit=col, emits=glow)
    return m


def m_print(name, glow):
    m, t, out = kit.material(name)
    if not t:
        return m
    col = picture(t, name, t.n("ShaderNodeTexCoord").outputs["UV"])
    kit.bsdf(t, out, color=t.hsv(col, 0.5, 1.0, 0.75), rough=0.85, spec=0.15, emit=col, emits=glow)
    return m


def cloth(M, a, b, z0, z1, mat, seed=0, pin=0.7, deep=1.0):
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b[:2] - a[:2]))
    d = (b[:2] - a[:2]) / L
    S, T = np.meshgrid(np.linspace(0, L, int(L / 0.016)), np.linspace(0, 1, 13))
    g = np.random.default_rng(seed)
    p, q, w = g.uniform(0, 6, 3)
    c = np.abs(np.sin(np.pi * S / (L / max(1, round(L / pin)))))
    fold = 0.030 * np.sin(2 * np.pi * S / 0.27 + 1.4 * np.sin(S * 2.1 + p)) + 0.014 * np.sin(2 * np.pi * S / 0.12 + 2 * np.sin(S * 3.1 + q))
    o = deep * (fold * (0.25 + 0.75 * (1 - T)) + 0.045 * np.sin(S * 1.3 + w) * (1 - T))
    X, Y = a[0] + d[0] * S + d[1] * o, a[1] + d[1] * S - d[0] * o
    Z = z0 + (z1 - z0) * T - 0.045 * c * T - 0.018 * c * (1 - T)
    r, k = S.shape
    G = np.stack([S / L, T], -1).reshape(-1, 2)
    i, j = np.arange(r - 1)[:, None] * k, np.arange(k - 1)[None]
    f = np.stack([i + j, i + j + 1, i + k + 1 + j, i + k + j], -1).reshape(-1, 4)
    M.add(np.stack([X, Y, Z], -1), f, mat, G[f])


def disc(M, c, axis, r, mat, k=28):
    axis = np.asarray(axis, float)
    s = np.cross(axis, [0, 0, 1.0])
    s /= np.linalg.norm(s)
    u = np.cross(s, axis)
    a = np.arange(k) / k * 2 * np.pi
    v = np.asarray(c) + r * (np.cos(a)[:, None] * s + np.sin(a)[:, None] * u)
    j = np.arange(k)
    M.add(np.concatenate([v, [c]]), np.stack([j, (j + 1) % k, np.full(k, k)], -1), mat)


def m_keyaki():
    m, t, out = kit.material("keyaki")
    if not t:
        return m
    uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]})
    v = t.n("ShaderNodeCombineXYZ", {"X": t.math("MULTIPLY", uv.outputs[0], 46.0), "Y": t.math("MULTIPLY", uv.outputs[1], 2.2)}).outputs[0]
    g = t.noise(v, 1.0, 5, 0.6)
    col = t.mix(t.smap(g, 0.32, 0.68), (0.070, 0.022, 0.009), (0.235, 0.088, 0.034))
    kit.bsdf(t, out, color=col, rough=0.34, coat=0.45, normal=kit.bump(t, g, 0.12, 0.002))
    return m


def drum(c, ax, iron, r0=0.36, bulge=0.09, half=0.42):
    D = kit.Mesh()
    ax = ax / np.linalg.norm(ax)
    s = np.cross(ax, [0, 0, 1.0])
    s /= np.linalg.norm(s)
    u = np.cross(s, ax)
    rad = lambda a: r0 + bulge * (1 - a**2)
    at = lambda a, th, lift=0.0: c + a[..., None] * half * ax + (rad(a) + lift)[..., None] * (np.cos(th)[..., None] * s + np.sin(th)[..., None] * u)
    k = 96

    def shell(a, lift, mat):
        n = len(a)
        A, T = np.meshgrid(a, np.arange(k + 1) / k * 2 * np.pi - 0.5 * np.pi, indexing="ij")
        G = np.stack([T / (2 * np.pi) + 0.25, (A + 1) / 2], -1).reshape(-1, 2)
        i, j = np.arange(n - 1)[:, None] * (k + 1), np.arange(k)[None]
        f = np.stack([i + j, i + j + 1, i + k + 2 + j, i + k + 1 + j], -1).reshape(-1, 4)
        D.add(at(A, T, lift), f, mat, G[f])

    hide = kit.simple("skin", (0.56, 0.47, 0.35), 0.62)
    shell(np.linspace(-0.98, 0.98, 25), 0.0, m_keyaki())
    p, q = np.meshgrid(np.linspace(0, 0.5 * np.pi, 4), np.arange(8) / 8 * 2 * np.pi, indexing="ij")
    dome = np.stack([np.cos(p) * np.cos(q), np.cos(p) * np.sin(q), np.sin(p)], -1).reshape(-1, 3) * 0.0125
    i, j = np.arange(3)[:, None] * 8, np.arange(8)[None]
    df = np.stack([i + j, i + (j + 1) % 8, i + 8 + (j + 1) % 8, i + 8 + j], -1).reshape(-1, 4)
    for sg in (-1, 1):
        shell(sg * np.array([1.0, 0.985, 0.90, 0.80]), 0.006, hide)
        disc(D, c + sg * (half + 0.001) * ax, ax, r0 + 0.004, hide, k)
        for row, a in enumerate((0.93, 0.84)):
            for w in (np.arange(52) + 0.5 * row) / 52 * 2 * np.pi:
                o = np.cos(w) * s + np.sin(w) * u
                b = np.cross(o, ax)
                D.add(at(np.array(sg * a), np.array(w), 0.005) + dome @ np.stack([ax, b, o]), df, iron)
    for w in (0.25 * np.pi, 0.75 * np.pi):
        o = np.cos(w) * s + np.sin(w) * u
        b = np.cross(o, ax)
        e = c + (rad(np.array(0.0)) + 0.012) * o
        t = np.linspace(0, 2 * np.pi, 25)
        D.tube(e + 0.062 * (np.cos(t)[:, None] * ax + np.sin(t)[:, None] * b), 0.007, iron, 8)
    return D.build("drum", smooth=True)


def yagura(M, E, wood, x, y, z, mats, w=1.75, h=2.9):
    red, wht = (0.44, 0.014, 0.010), (0.78, 0.755, 0.71)
    mk = m_stripe("maku", red, wht, 14)
    for sx in (-1, 1):
        for sy in (-1, 1):
            M.beam((x + sx * w * 1.12, y + sy * w * 1.12, z - 0.1), (x + sx * w, y + sy * w, z + h), 0.13, 0.13, wood.post)
            M.beam((x + sx * w, y + sy * w, z + h), (x + sx * w, y + sy * w, z + h + 2.35), 0.10, 0.10, wood.post)
    for zz, k in ((1.1, 1.08), (h - 0.05, 1.0), (h + 0.86, 1.0), (h + 2.3, 1.0)):
        for s in (-1, 1):
            M.beam((x - w * k - 0.12, y + s * w * k, z + zz), (x + w * k + 0.12, y + s * w * k, z + zz), 0.09, 0.12, wood.post)
            M.beam((x + s * w * k, y - w * k - 0.12, z + zz), (x + s * w * k, y + w * k + 0.12, z + zz), 0.09, 0.12, wood.post)
    for i in range(12):
        v = -w + (i + 0.5) * 2 * w / 12
        M.box((x, y + v, z + h + 0.035), (2 * w + 0.3, 2 * w / 12 - 0.012, 0.04), wood.planks)
    e = w + 0.09
    cs = [(-e, -e), (e, -e), (e, e), (-e, e)]
    for i in range(4):
        a, b = cs[i], cs[(i + 1) % 4]
        for j, (z0, z1) in enumerate(((h - 0.92, h - 0.02), (h + 0.10, h + 0.86))):
            cloth(M, (x + a[0], y + a[1]), (x + b[0], y + b[1]), z + z0, z + z1, mk, seed=i * 2 + j)
    for i in range(4):
        a, b = np.array(cs[i]), np.array(cs[(i + 1) % 4])
        for q in np.linspace(0.12, 0.88, 5):
            p = a + (b - a) * q
            lantern(M, E, x + p[0], y + p[1], z + h + 2.0, 1.12, mats, ph=q * 9)
    top = z + h + 4.3
    M.tube([(x, y, z + h), (x, y, top)], 0.05, wood.post, 10)
    c = np.array([x + 0.15, y - 0.75, z + h + 0.98])
    ax = np.array([0.94, -0.34, 0.0])
    drum(c, ax, mats[1])
    for s in (-0.3, 0.3):
        M.beam(tuple(c + s * ax + [0.0, 0.0, -0.40]), (c[0] + s * ax[0], c[1] + s * ax[1], z + h + 0.05), 0.07, 0.6, wood.post)
    return x, y, top


def string(M, E, a, b, sag, step, mats, rng, s=1.0, skip=0.0):
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    f = lambda q: a + (b - a) * q - np.array([0, 0, sag * 4 * q * (1 - q)])
    M.tube(np.array([f(q) for q in np.linspace(0, 1, 24)]), 0.006, mats[1], 4)
    for q in np.arange(max(step * 0.5, skip), L - 0.3, step) / L:
        p = f(q)
        M.tube([p, p - [0, 0, 0.06 * s]], 0.004, mats[1], 4)
        lantern(M, E, p[0], p[1], p[2] - 0.26 * s, s * rng.uniform(0.96, 1.04), mats, ph=rng.uniform(0, 6.28))


def stall(M, E, x, y, z, rz, sign, stripes, lamps, seed):
    c, s = math.cos(rz), math.sin(rz)
    P = lambda u, v, w: (x + c * u - s * v, y + s * u + c * v, z + w)
    rng = np.random.default_rng(seed)
    pipe = kit.simple("pipe", (0.42, 0.42, 0.40), 0.35, 0.8)
    top = kit.simple("ctop", (0.56, 0.50, 0.42), 0.55)
    tarp = kit.simple("tarp", (0.50, 0.53, 0.55), 0.6)
    st = m_stripe("awning_" + sign, *stripes, 14, 0.10 * lamps * 7)
    bulb = kit.emission("bulb", (1.0, 0.70, 0.40), 26 * lamps)
    for u in (-1.3, 1.3):
        M.tube([P(u, -0.95, 0), P(u, -0.95, 2.42)], 0.017, pipe, 8)
        M.tube([P(u, 0.85, 0), P(u, 0.85, 2.12)], 0.017, pipe, 8)
        M.tube([P(u, -1.2, 2.44), P(u, 1.0, 2.10)], 0.017, pipe, 8)
    n = 26
    U = np.linspace(-1.42, 1.42, n)
    V = np.linspace(-1.22, 1.05, 9)
    A, B = np.meshgrid(U, V)
    H = 2.46 - 0.15 * (B + 1.22) - 0.05 * np.sin(np.pi * (B + 1.22) / 2.27) * (0.6 + 0.4 * np.cos(A * 2.4))
    W = np.stack([x + c * A - s * B, y + s * A + c * B, z + H], -1)
    G = np.stack([(A + 1.42) / 2.84, (B + 1.22) / 2.27], -1).reshape(-1, 2)
    i, j = np.arange(8)[:, None] * n, np.arange(n - 1)[None]
    f = np.stack([i + j, i + j + 1, i + n + 1 + j, i + n + j], -1).reshape(-1, 4)
    E.add(W, f, st, G[f])
    cloth(E, P(-1.42, -1.22, 0), P(1.42, -1.22, 0), z + 2.02, z + 2.46, m_print(sign, 0.16 * lamps * 7), seed, 0.5, 0.45)
    for u in (-1.42, 1.42):
        a, b = P(u, 1.05, 0), P(u, -1.22, 0)
        if u > 0:
            a, b = b, a
        cloth(E, a, b, z + 2.0, z + 2.24, st, seed + 1, 0.5, 0.45)
    cloth(M, P(-1.3, -0.95, 0), P(1.3, -0.95, 0), z + 0.06, z + 0.80, m_stripe("skirt_" + sign, stripes[0], stripes[0], 2), seed + 2, 0.4, 0.8)
    M.box(P(0, -0.62, 0.82), (2.66, 0.74, 0.04), top, rz)
    cloth(M, P(-1.32, 0.9, 0), P(1.32, 0.9, 0), z + 0.1, z + 2.1, tarp, seed + 3, 0.6, 1.0)
    pal = [(0.66, 0.045, 0.03), (0.78, 0.42, 0.03), (0.05, 0.22, 0.52), (0.05, 0.34, 0.12), (0.74, 0.72, 0.68), (0.62, 0.20, 0.32)]
    mt = [kit.simple(f"goods{i}", p, 0.35, coat=0.3) for i, p in enumerate(pal)]
    if sign == "st_kingyo":
        M.box(P(0, -0.64, 0.90), (2.42, 0.62, 0.13), kit.simple("tub", (0.07, 0.30, 0.60), 0.35), rz)
        M.box(P(0, -0.64, 0.945), (2.34, 0.54, 0.05), kit.simple("tubwater", (0.10, 0.36, 0.52), 0.04, spec=0.9), rz)
        for _ in range(46):
            q = np.array(P(rng.uniform(-1.12, 1.12), rng.uniform(-0.88, -0.40), 0.973))
            a = rng.uniform(0, 6.28)
            d = np.array([math.cos(a), math.sin(a), 0]) * rng.uniform(0.022, 0.034)
            M.tube([q - d, q - d * 0.3, q + d * 0.5, q + d], [0.002, 0.011, 0.012, 0.003], mt[0] if rng.random() < 0.8 else mt[1], 8)
    for u in np.arange(-1.18, 1.2, 0.115) if sign != "st_kingyo" else ():
        for v in (-0.84, -0.66, -0.48):
            if rng.random() < 0.22:
                continue
            r, h = rng.uniform(0.032, 0.048), rng.uniform(0.07, 0.21)
            q = P(u + rng.uniform(-0.02, 0.02), v, 0.84)
            M.tube([q, (q[0], q[1], q[2] + h * 0.8), (q[0], q[1], q[2] + h)], [r, r, r * 0.5], mt[int(rng.integers(0, 6))], 10)
    for u in (-0.85, 0.0, 0.85):
        q = np.array(P(u, -0.75, 2.03))
        a = np.linspace(-1, 1, 7)
        E.tube(q + a[:, None] * [0, 0, 0.05], 0.042 * np.sqrt(1 - 0.94 * a**2), bulb, 10)
    kit.lamp(P(0, -0.55, 1.86), 95 * lamps, (1.0, 0.66, 0.36), 0.12)
    kit.lamp(P(0, -1.7, 1.7), 26 * lamps, (1.0, 0.64, 0.34), 0.3)


def build(M, E, wood, loc, L, lamps, rng):
    blk = kit.simple("lblk", (0.02, 0.018, 0.016), 0.5)
    mats = (m_paper("paper_m", 2.5 * lamps, "matsuri", True), blk)
    alt = (m_paper("paper_g", 2.5 * lamps, "gosairei", True), blk)
    h = lambda x, y: float(L.height(np.array([x]), np.array([y]))["h"][0])
    gx, gy = loc(1.2, -13.0)
    gz = h(gx, gy)
    top = yagura(M, E, wood, gx, gy, gz, alt)
    n = 11
    for i in range(n):
        a = i / n * 2 * np.pi + 0.2
        r = rng.uniform(13, 17)
        ex, ey = gx + math.cos(a) * r, gy + math.sin(a) * r
        ez = h(ex, ey)
        M.tube([(ex, ey, ez - 0.2), (ex, ey, ez + 3.9)], 0.05, wood.post, 8)
        string(M, E, top, (ex, ey, ez + 3.8), 1.15, 1.35, mats, rng, 1.15, 2.6)
    for i in range(6):
        a = i / 6 * 2 * np.pi
        kit.lamp((gx + math.cos(a) * 6.5, gy + math.sin(a) * 6.5, gz + 3.6), 105 * lamps, (1.0, 0.50, 0.21), 0.6)
    for a in (-0.6, 0.6, 2.6, -2.6):
        q = a - math.pi / 2
        kit.lamp((gx + math.cos(q) * 2.9, gy + math.sin(q) * 2.9, gz + 4.6), 34 * lamps, (1.0, 0.56, 0.26), 0.3)
    blue, red, yel, wht = (0.05, 0.16, 0.44), (0.50, 0.025, 0.018), (0.74, 0.46, 0.05), (0.76, 0.74, 0.70)
    for u, v, rz, sign, st in ((-5.9, -13.6, 0.42, "st_kingyo", (red, yel)), (6.9, -14.6, -0.52, "st_kori", (blue, wht)), (-10.6, -10.2, 0.62, "st_tako", (red, wht))):
        x, y = loc(u, v)
        stall(M, E, x, y, h(x, y), rz + HR(loc), sign, st, lamps, int(abs(u) * 10))


def HR(loc):
    (ax, ay), (bx, by) = loc(0, 0), loc(1, 0)
    return math.atan2(by - ay, bx - ax)
