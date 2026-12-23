import math

import numpy as np

import kit
from kit import Mesh

TAU = 2 * math.pi


def smooth(p, n):
    p = np.asarray(p, float)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1) + 1e-6)])
    m = np.gradient(p, t, axis=0)
    x = np.linspace(0, t[-1], n)
    i = np.clip(np.searchsorted(t, x, "right") - 1, 0, len(t) - 2)
    h = (t[i + 1] - t[i])[:, None]
    s = ((x - t[i])[:, None]) / h
    return (2 * s**3 - 3 * s**2 + 1) * p[i] + (s**3 - 2 * s**2 + s) * h * m[i] + (3 * s**2 - 2 * s**3) * p[i + 1] + (s**3 - s**2) * h * m[i + 1]


def turn(x=0.0, y=0.0, z=0.0):
    a, b, c = (math.radians(k) for k in (x, y, z))
    X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Z @ Y @ X


def skin(M, R, mat, at=(0, 0, 0), rot=None, wrap=True):
    n, k = R.shape[:2]
    V = R.reshape(-1, 3)
    if rot is not None:
        V = V @ rot.T
    i, j = np.arange(n - 1)[:, None] * k, np.arange(k if wrap else k - 1)[None]
    M.add(V + np.asarray(at, float), np.stack([i + j, i + (j + 1) % k, i + k + (j + 1) % k, i + k + j], -1).reshape(-1, 4), mat)


def oval(p, k=72, e=1.0):
    a = np.arange(k) / k * TAU
    c, s = np.cos(a), np.sin(a)
    c, s = np.sign(c) * np.abs(c) ** e, np.sign(s) * np.abs(s) ** e
    return np.stack([p[:, 1:2] * c, p[:, 2:3] * s, np.repeat(p[:, :1], k, 1)], -1)


def spin(p, k=64):
    p = np.asarray(p, float)
    return oval(np.stack([p[:, 1], p[:, 0], p[:, 0]], -1), k)


def ball(M, c, r, mat, n=24, rot=None):
    a = np.linspace(np.pi, 0, n)
    skin(M, oval(np.stack([r[2] * np.cos(a), r[0] * np.sin(a), r[1] * np.sin(a)], -1), 2 * n), mat, c, rot)


def limb(M, a, b, r, mat, k=30, n=60):
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))
    cap = np.sqrt(np.clip(1 - np.clip((np.abs(t - 0.5) * 2 - 0.74) / 0.26, 0, 1) ** 3.0, 0, 1))
    M.tube(a + (b - a) * t[:, None], np.maximum((r[0] + (r[1] - r[0]) * t + 0.004 * np.sin(np.pi * t)) * cap, 0.004), mat, k)


def m_shell():
    m, t, out = kit.material("rb_shell")
    if t:
        ob = t.n("ShaderNodeTexCoord").outputs["Object"]
        z = t.n("ShaderNodeSeparateXYZ", {"Vector": ob}).outputs[2]
        n = t.noise(ob, 9.0, 6, 0.65)
        mud = t.math("MULTIPLY", t.smap(z, 0.34, 0.02), t.smap(n, 0.36, 0.68))
        dust = t.math("MULTIPLY", t.smap(t.noise(ob, 3.2, 5, 0.6), 0.45, 0.80), 0.16)
        c = t.mix(dust, (0.70, 0.69, 0.655), (0.42, 0.38, 0.30))
        c = t.mix(t.math("MULTIPLY", mud, 0.75), c, (0.13, 0.095, 0.06))
        kit.bsdf(t, out, color=c, rough=t.smap(t.noise(ob, 22, 4), 0.3, 0.8, 0.34, 0.52), coat=0.12, spec=0.45)
    return m


def m_apron():
    m, t, out = kit.material("rb_apron")
    if t:
        ob = t.n("ShaderNodeTexCoord").outputs["Object"]
        p = kit.pbr_nodes(t, "rough_linen", ob, 0.22)
        u, v = t.attr("u").outputs["Fac"], t.attr("v").outputs["Fac"]
        w = t.math("MULTIPLY", t.smap(t.noise(ob, 7, 5, 0.6), 0.35, 0.75), 0.55)
        c = t.mix(w, (0.017, 0.028, 0.068), (0.056, 0.080, 0.150))
        c = t.mix(0.55, c, t.mix(1.0, c, t.hsv(p["diff"], 0.5, 0.0, 1.9), "MULTIPLY"))
        dash = t.math("GREATER_THAN", t.math("FRACT", t.math("MULTIPLY", u, 58.0)), 0.36)
        st = None
        for k in (0.046, 0.064, 0.082):
            line = t.math("MULTIPLY", t.smap(t.math("ABSOLUTE", t.math("SUBTRACT", v, k)), 0.0042, 0.0022), dash)
            st = line if st is None else t.math("MAXIMUM", st, line)
        c = t.mix(t.math("MULTIPLY", st, 0.85), c, (0.62, 0.62, 0.58))
        nrm = t.n("ShaderNodeNormalMap", {"Color": p["nor"], "Strength": 0.9}).outputs[0]
        kit.bsdf(t, out, color=c, rough=0.86, normal=nrm, spec=0.2)
    return m


def m_straw():
    m, t, out = kit.material("rb_straw")
    if t:
        s, a = t.attr("s").outputs["Fac"], t.attr("a").outputs["Fac"]
        r = t.math("DIVIDE", s, 0.0075)
        f = t.math("ABSOLUTE", t.math("SINE", t.math("MULTIPLY", r, math.pi)))
        k = t.math("FLOOR", r)
        b = t.math("ABSOLUTE", t.math("SINE", t.math("ADD", t.math("MULTIPLY", a, 74.0), t.math("MULTIPLY", t.math("FRACT", r), 2.2))))
        n = t.noise(t.n("ShaderNodeCombineXYZ", {"X": t.math("MULTIPLY", a, 16.0), "Y": t.math("MULTIPLY", k, 3.7), "Z": 0.0}).outputs[0], 1.6, 4, 0.6)
        h = t.math("ADD", t.math("MULTIPLY", f, 0.7), t.math("MULTIPLY", b, 0.4))
        c = t.mix(t.smap(n, 0.3, 0.75), (0.44, 0.29, 0.115), (0.66, 0.50, 0.255))
        c = t.mix(t.smap(h, 0.55, 0.12), c, (0.20, 0.115, 0.04))
        nd = kit.bump(t, h, 0.8, 0.0022)
        p = t.n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": 0.55, "Normal": nd})
        tl = t.n("ShaderNodeBsdfTranslucent", {"Color": c, "Normal": nd})
        mx = t.n("ShaderNodeMixShader", {"Fac": 0.30})
        t.nt.links.new(p.outputs[0], mx.inputs[1])
        t.nt.links.new(tl.outputs[0], mx.inputs[2])
        t.nt.links.new(mx.outputs[0], out.inputs[0])
    return m


def m_veg(name, lo, hi, rough, scale=(1, 1, 1), bump=0.0):
    m, t, out = kit.material(name)
    if t:
        ob = t.n("ShaderNodeTexCoord").outputs["Object"]
        n = t.noise(t.vmath("MULTIPLY", ob, scale), 26, 4, 0.55)
        c = t.mix(t.smap(n, 0.32, 0.70), lo, hi)
        kit.bsdf(t, out, color=c, rough=rough, coat=0.35, spec=0.5, normal=kit.bump(t, t.noise(ob, 210, 2), bump, 0.002) if bump else None)
    return m


BODY = smooth([(0.300, 0.096, 0.088), (0.335, 0.112, 0.100), (0.40, 0.124, 0.108), (0.50, 0.134, 0.114), (0.60, 0.150, 0.120), (0.70, 0.170, 0.126), (0.775, 0.176, 0.126), (0.835, 0.158, 0.116), (0.880, 0.112, 0.092), (0.902, 0.062, 0.060)], 90)


def girth(z):
    return np.interp(z, BODY[:, 0], BODY[:, 1]), np.interp(z, BODY[:, 0], BODY[:, 2])


def apron(name, mat, loc, rz):
    v = np.linspace(0, 1, 120)
    z = 0.205 + 0.615 * v
    a = np.linspace(-1, 1, 260)
    half = np.radians(np.interp(z, [0.20, 0.55, 0.62, 0.70, 0.82], [112, 108, 92, 50, 38]))
    th = half[:, None] * a[None]
    rx, ry = girth(np.maximum(z, 0.47))
    drop = np.clip((0.585 - z) / 0.36, 0, 1)[:, None]
    fold = np.sin(th * 8.3 + 0.9 * np.sin(z * 9)[:, None] + 0.6) * 0.6 + np.sin(th * 15.1 + 2.2 + z[:, None] * 5) * 0.4
    r = 0.011 + 0.058 * drop**1.2 + fold * (0.0025 + 0.0165 * drop**0.8)
    cinch = np.exp(-(((z - 0.585) / 0.020) ** 2))[:, None]
    r = r * (1 - 0.6 * cinch)
    X = np.sin(th) * (rx[:, None] + r)
    Y = -np.cos(th) * (ry[:, None] + r)
    u = np.repeat((a[None] * 0.5 + 0.5), len(v), 0)
    o = kit.grid_mesh(name, X, Y, np.repeat(z[:, None], len(a), 1), {"u": u, "v": np.repeat(v[:, None], len(a), 1)}, mat)
    o.location, o.rotation_euler = loc, (0, 0, rz)


def hat(name, loc, rz):
    p = smooth([(0.0, 0.096), (0.040, 0.0965), (0.074, 0.090), (0.094, 0.070), (0.1015, 0.040), (0.105, 0.012), (0.114, 0.000), (0.150, -0.007), (0.195, -0.017), (0.232, -0.030)], 110)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    k = 260
    a = np.arange(k) / k * TAU
    b = np.clip((p[:, 0] - 0.108) / 0.124, 0, 1)[:, None]
    wave = b**1.6 * (0.013 * np.sin(2 * a + 0.7) + 0.007 * np.sin(5 * a + 2.0) + 0.004 * np.sin(9 * a))
    rr = p[:, :1] * (1 + 0.012 * b * np.sin(7 * a + 1))
    R = np.stack([rr * np.cos(a), rr * np.sin(a) * 1.04, p[:, 1:] + wave], -1)
    q = turn(-8, 3.5, 0)
    R = R @ q.T + [0.004, 0.006, 1.112]
    o = kit.grid_mesh(name, R[..., 0], R[..., 1], R[..., 2], {"s": np.repeat(s[:, None], k, 1), "a": np.repeat(a[None], len(p), 0)}, m_straw(), wrap=True)
    o.location, o.rotation_euler = loc, (0, 0, rz)
    M = Mesh()
    band = smooth([(0.1052, 0.006), (0.1056, 0.012), (0.1040, 0.026), (0.1032, 0.036), (0.1022, 0.037)], 12)
    skin(M, spin(band, 96) * [1, 1.04, 1], kit.simple("rb_ribbon", (0.030, 0.040, 0.085), 0.7), (0.004, 0.006, 1.112), q)
    M.build(name, smooth=True, loc=loc, rz=rz)


def head(M, E):
    w, g, k = m_shell(), kit.simple("rb_dark", (0.055, 0.057, 0.060), 0.55), kit.simple("rb_visor", (0.004, 0.005, 0.007), 0.045, spec=0.8, coat=0.5)
    c, r, q = np.array([0, 0, 1.046]), np.array([0.119, 0.110, 0.099]), turn(4, -3, 0)
    ball(M, c, r, w, 48, q)

    def patch(T, az, el, da, de, lift, mat, e=0.62, n=16, k=96):
        f = np.arange(k) / k * TAU
        p = np.linspace(1, 0, n)[:, None]
        x = np.sign(np.cos(f)) * np.abs(np.cos(f)) ** e
        y = np.sign(np.sin(f)) * np.abs(np.sin(f)) ** e
        A, B = np.radians(az + da * p * x), np.radians(el + de * p * y)
        s = lift + 0.007 * (1 - p**8)
        skin(T, np.stack([np.sin(A) * np.cos(B) * r[0] * s, -np.cos(A) * np.cos(B) * r[1] * s, np.sin(B) * r[2] * s], -1), mat, c, q)

    patch(M, 0, 0, 66, 31, 1.000, g)
    patch(M, 0, 0, 63, 28, 1.006, k)
    eye = kit.emission("rb_eye", (0.66, 0.90, 1.0), 5.0)
    for s in (-1, 1):
        patch(E, s * 21, 1.5, 5.6, 8.2, 1.0145, eye, 1.0, 6, 40)
        skin(M, spin([(0.0, 0.017), (0.026, 0.017), (0.031, 0.013), (0.033, 0.0)], 40), g, c + q @ np.array([s * 0.1135, 0.010, 0]), q @ turn(0, s * 90, 0))
    neck = np.linspace(0, 1, 40)
    skin(M, spin(np.stack([0.043 + 0.003 * np.abs(np.sin(neck * math.pi * 5)), 0.880 + 0.095 * neck], -1), 40), g)


def arm(M, s, w, g):
    sh, el, wr = np.array([s * 0.205, 0.0, 0.785]), np.array([s * 0.268, -0.030, 0.566]), np.array([s * 0.212, -0.262, 0.612])
    ball(M, sh, (0.050, 0.050, 0.050), g, 20)
    limb(M, sh + [s * 0.012, -0.002, 0.024], el + [s * -0.004, 0.002, 0.030], (0.050, 0.041), w)
    ball(M, el, (0.036, 0.036, 0.036), g, 18)
    d = (wr - el) / np.linalg.norm(wr - el)
    limb(M, el + d * 0.014, wr - d * 0.018, (0.042, 0.033), w)
    M.tube([wr - d * 0.030, wr + d * 0.018], 0.0235, g, 24)
    ball(M, wr + [s * -0.004, -0.045, 0.004], (0.018, 0.044, 0.032), g, 18)
    for i in range(4):
        y = -0.292 - 0.0215 * i
        p = smooth([(s * 0.208, y, 0.600), (s * 0.206, y - 0.006, 0.580), (s * 0.184, y - 0.010, 0.571), (s * 0.150, y - 0.012, 0.562)], 14)
        M.tube(p, np.linspace(0.0098, 0.0082, 14), g, 12)
        ball(M, p[-1], (0.0084, 0.0084, 0.0084), g, 8)
    p = smooth([(s * 0.206, -0.285, 0.632), (s * 0.198, -0.306, 0.654), (s * 0.180, -0.326, 0.6655), (s * 0.158, -0.340, 0.662)], 14)
    M.tube(p, np.linspace(0.0115, 0.0088, 14), g, 12)
    ball(M, p[-1], (0.009, 0.009, 0.009), g, 8)


def basket(M, c):
    bam, dk = m_veg("rb_bamboo", (0.36, 0.235, 0.105), (0.56, 0.40, 0.20), 0.5, (3, 3, 0.6)), kit.simple("rb_bamin", (0.10, 0.062, 0.028), 0.8)
    p = smooth([(0.0, 0.0), (0.075, 0.001), (0.118, 0.010), (0.152, 0.036), (0.176, 0.072), (0.186, 0.088)], 64)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    skin(M, spin(np.stack([p[:, 0] * 0.985, p[:, 1] + 0.002], -1), 80)[::-1], dk, c)
    skin(M, spin(np.stack([p[:, 0] * 0.992, p[:, 1]], -1), 80), dk, c)
    ribs = 44
    for i in range(ribs):
        a = i / ribs * TAU
        q = p[14:]
        M.tube(np.stack([q[:, 0] * math.cos(a) * 1.002, q[:, 0] * math.sin(a) * 1.002, q[:, 1]], -1) + c, 0.0026, bam, 5)
    a = np.linspace(0, TAU, 352)
    for j, x in enumerate(np.arange(0.062, s[-1] - 0.008, 0.0072)):
        r, z = np.interp(x, s, p[:, 0]), np.interp(x, s, p[:, 1])
        o = 0.0030 * np.cos(ribs / 2 * a + math.pi * j)
        M.tube(np.stack([(r + o) * np.cos(a), (r + o) * np.sin(a), np.full_like(a, z)], -1) + c, 0.0029, bam, 5)
    for k, (r, z) in enumerate(((0.187, 0.086), (0.189, 0.093), (0.184, 0.096))):
        M.tube(np.stack([r * np.cos(a), r * np.sin(a), z + 0.0012 * np.sin(a * 60 + k * 2)], -1) + c, 0.0052, bam, 8)


def harvest(M, c):
    red = m_veg("rb_tomato", (0.46, 0.012, 0.006), (0.62, 0.050, 0.012), 0.16)
    calyx = m_veg("rb_calyx", (0.045, 0.12, 0.018), (0.10, 0.20, 0.035), 0.6)
    aub = m_veg("rb_nasu", (0.010, 0.004, 0.018), (0.022, 0.008, 0.034), 0.12)
    cuc = m_veg("rb_kyuri", (0.018, 0.070, 0.012), (0.060, 0.170, 0.030), 0.42, (1, 1, 1), 0.9)
    corn, husk = m_veg("rb_corn", (0.62, 0.36, 0.030), (0.80, 0.56, 0.085), 0.32), m_veg("rb_husk", (0.16, 0.26, 0.055), (0.32, 0.42, 0.13), 0.6, (6, 6, 1))
    g = np.random.default_rng(4)

    def star(p, rot, r):
        for i in range(5):
            a = i / 5 * TAU + 0.3
            d = np.array([math.cos(a), math.sin(a), 0.0])
            q = np.stack([d * k * r + [0, 0, h * r] for k, h in ((0.05, 0.05), (0.45, 0.02), (0.85, -0.10), (1.15, 0.02))])
            M.tube(q @ rot.T + p, np.array([0.12, 0.11, 0.07, 0.012]) * r, calyx, 6)
        M.tube(np.array([[0, 0, 0], [0.02, 0.01, 0.55], [0.10, 0.03, 0.95]]) * r @ rot.T + p, 0.09 * r, calyx, 6)

    def tomato(x, y, z, r, tx, tz):
        q = turn(tx, 0, tz)
        n = 26
        a = np.linspace(np.pi, 0, n)
        k = np.arange(2 * n) / (2 * n) * TAU
        rr = np.sin(a)[:, None] * (1 + 0.035 * np.cos(5 * k) * np.sin(a)[:, None])
        dip = 0.16 * np.exp(-((a / 0.42) ** 2))[:, None]
        skin(M, np.stack([rr * np.cos(k), rr * np.sin(k), np.cos(a)[:, None] * 0.84 - dip + 0 * k], -1) * r, red, (c[0] + x, c[1] + y, c[2] + z), q)
        star(np.array([c[0] + x, c[1] + y, c[2] + z]) + q @ np.array([0, 0, 0.70 * r]), q, r * 0.52)

    def rod(pts, rad, mat, k=20):
        pts = np.asarray(pts, float) + c
        M.tube(pts, rad, mat, k)

    for x, y, z, r, tx, tz in ((-0.088, -0.070, 0.082, 0.040, 38, 10), (-0.008, -0.108, 0.080, 0.042, 52, 20), (0.082, -0.080, 0.080, 0.039, 40, -25), (-0.045, -0.030, 0.118, 0.041, 24, 60), (0.046, -0.040, 0.116, 0.040, 34, -40), (-0.112, 0.010, 0.080, 0.036, 20, 80)):
        tomato(x, y, z, r, tx, tz)
    t = np.linspace(0, 1, 34)
    for x0, y0, z0, x1, y1, z1, r in ((0.128, -0.050, 0.090, 0.020, 0.090, 0.140, 0.026), (0.140, 0.010, 0.092, 0.050, 0.110, 0.150, 0.025), (-0.020, 0.040, 0.128, 0.075, 0.010, 0.150, 0.025)):
        a, b = np.array([x0, y0, z0]), np.array([x1, y1, z1])
        rad = r * np.sqrt(np.clip(np.sin(np.pi * np.clip(t * 0.985 + 0.01, 0, 1)), 0, 1)) * (1.10 - 0.42 * t)
        p = a + (b - a) * t[:, None]
        p[:, 2] += 0.014 * np.sin(np.pi * t)
        rod(p, np.maximum(rad, 0.002), aub, 26)
        d = (b - a) / np.linalg.norm(b - a)
        rod(np.stack([p[-6], p[-3], b, b + d * 0.018]) - 0, np.array([r * 0.66, r * 0.60, r * 0.30, 0.0045]), calyx, 12)
    for x0, y0, z0, x1, y1, z1, bend in ((-0.150, 0.050, 0.105, 0.030, 0.115, 0.172, 0.018), (-0.175, 0.010, 0.112, -0.020, 0.120, 0.150, 0.014), (-0.120, 0.085, 0.100, 0.070, 0.130, 0.135, 0.020)):
        a, b = np.array([x0, y0, z0]), np.array([x1, y1, z1])
        p = a + (b - a) * t[:, None]
        p[:, 2] += bend * np.sin(np.pi * t)
        rad = 0.0165 * np.sqrt(np.clip(1 - (np.abs(t * 2 - 1)) ** 6, 0, 1)) * (1 + 0.04 * g.standard_normal(34))
        rod(p, np.maximum(rad, 0.003), cuc, 18)
    for x0, y0, z0, x1, y1, z1 in ((0.170, 0.055, 0.110, 0.030, 0.060, 0.176), (0.160, 0.095, 0.110, 0.010, 0.120, 0.196)):
        a, b = np.array([x0, y0, z0]), np.array([x1, y1, z1])
        d = (b - a) / np.linalg.norm(b - a)
        s = np.cross(d, [0, 0, 1.0])
        s /= np.linalg.norm(s)
        u = np.cross(s, d)
        L, n = np.linalg.norm(b - a) * 0.74, 60
        ts, k = np.linspace(0, 1, n), np.arange(112) / 112 * TAU
        rr = 0.0235 * np.sqrt(np.clip(1 - np.clip(1 - ts, 0, 1) ** 5, 0.02, 1))[:, None] * (1 + 0.075 * np.abs(np.sin(7 * k)) * np.abs(np.sin(ts * 27 * np.pi / 2))[:, None])
        R = a + d * (ts[:, None, None] * L) + rr[..., None] * (np.cos(k)[None, :, None] * s + np.sin(k)[None, :, None] * u)
        skin(M, R, corn, c)
        for i in range(6):
            h = i / 6 * TAU + 0.4
            o = math.cos(h) * s + math.sin(h) * u
            f = np.linspace(0, 1, 16)[:, None]
            mid = b - d * (0.085 * f) + o * (0.010 + 0.030 * f**1.2 + 0.018 * f**4)
            wd = 0.017 * np.sin(np.pi * np.clip(f * 0.9 + 0.1, 0, 1)) ** 0.6
            e = np.cross(o, d)
            skin(M, np.stack([mid - e * wd, mid + o * 0.004, mid + e * wd], 1), husk, c, wrap=False)
        rod(np.stack([b - d * 0.01, b + d * 0.03]), np.array([0.013, 0.009]), husk, 12)


def base(M, w, g):
    rub = kit.simple("rb_rubber", (0.022, 0.022, 0.022), 0.75)
    gl = kit.simple("rb_slit", (0.006, 0.006, 0.008), 0.08, spec=0.8)
    skin(M, oval(smooth([(0.050, 0.215, 0.205), (0.062, 0.232, 0.220), (0.110, 0.238, 0.226), (0.136, 0.236, 0.224)], 24), 96, 0.86), w)
    skin(M, oval(np.array([[0.136, 0.236, 0.224], [0.137, 0.229, 0.217], [0.152, 0.227, 0.215], [0.153, 0.233, 0.221]]), 96, 0.86), gl)
    skin(M, oval(smooth([(0.153, 0.233, 0.221), (0.178, 0.226, 0.214), (0.200, 0.200, 0.188), (0.214, 0.150, 0.142), (0.219, 0.092, 0.090), (0.219, 0.0, 0.0)], 40), 96, 0.86), w)
    skin(M, oval(np.array([[0.030, 0.208, 0.198], [0.052, 0.214, 0.204]]), 72, 0.86), rub)
    k = np.linspace(0, 1, 30)
    skin(M, spin(np.stack([0.078 + 0.003 * np.abs(np.sin(k * math.pi * 4)), 0.215 + 0.10 * k], -1), 48), g)
    for s in (-1, 1):
        tyre = smooth([(0.030, -0.030), (0.086, -0.031), (0.101, -0.024), (0.105, 0.0), (0.101, 0.024), (0.086, 0.031), (0.030, 0.030)], 40)
        a = np.arange(120) / 120 * TAU
        R = spin(tyre, 120)
        out = np.clip((np.hypot(R[..., 0], R[..., 1]) - 0.092) / 0.012, 0, 1)
        tread = 1 + 0.030 * out * (np.sin(a * 30 + np.sign(R[..., 2]) * 1.2 + R[..., 2] * 90) > 0.1)
        R[..., :2] *= tread[..., None]
        skin(M, R, rub, (s * 0.240, 0.0, 0.100), turn(0, 90, 0))
        skin(M, spin([(0.0, 0.036), (0.030, 0.035), (0.052, 0.029), (0.062, 0.020)], 48), w, (s * 0.240, 0.0, 0.100), turn(0, s * 90, 0))


def build(x, y, z, rz):
    rz = math.radians(rz)
    w, g = m_shell(), kit.simple("rb_dark", (0.055, 0.057, 0.060), 0.55)
    M, E = Mesh(), Mesh()
    base(M, w, g)
    skin(M, oval(BODY), w)
    head(M, E)
    for s in (-1, 1):
        arm(M, s, w, g)
    c = np.array([0.0, -0.375, 0.570])
    basket(M, c)
    harvest(M, c)
    ap = m_apron()
    st = kit.simple("rb_tape", (0.030, 0.050, 0.125), 0.85)
    a = np.linspace(0, TAU, 90)
    rx, ry = girth(0.585)
    M.tube(np.stack([(rx + 0.012) * np.cos(a), (ry + 0.012) * np.sin(a), 0.585 + 0 * a], -1), 0.0058, st, 6)
    for s in (-1, 1):
        rx, ry = girth(0.80)
        t = math.radians(38)
        M.tube(smooth([(s * math.sin(t) * (rx + 0.010), -math.cos(t) * (ry + 0.012), 0.812), (s * 0.088, -0.085, 0.872), (s * 0.066, -0.030, 0.906), (s * 0.050, 0.030, 0.915), (0.0, 0.058, 0.915)], 30), 0.0062, st, 6)
    M.build("robot", smooth=True, loc=(x, y, z), rz=rz)
    E.build("robot_e", smooth=True, lightgroup="prac", loc=(x, y, z), rz=rz)
    apron("robot", ap, (x, y, z), rz)
    hat("robot", (x, y, z), rz)
