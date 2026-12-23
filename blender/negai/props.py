import math

import bpy
import numpy as np

import kit
from kit import Mesh
from robot import skin, smooth, spin, turn

TAU = 2 * math.pi


def canvas(name, rgb, a):
    h, w = a.shape
    im = bpy.data.images.new(name, w, h, alpha=True)
    im.pixels.foreach_set(np.concatenate([rgb, a[..., None]], -1).astype(np.float32).ravel())
    im.pack()
    return im


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fish(x, y, s, rot, e=0.02):
    c, d = math.cos(rot), math.sin(rot)
    p, q = (x * c + y * d) / s, (y * c - x * d) / s
    q = q - 0.08 * np.sin(p * 2.6)
    body = ease(1 - (p / 0.50) ** 2 - (q / (0.33 - 0.12 * p)) ** 2, 0, 0.12)
    t = -0.34 - p
    w = 0.07 + 0.62 * np.clip(t, 0, 1) ** 0.62
    tail = ease(t, 0, e) * ease(0.66 - 0.10 * np.cos(q * 10) - t, 0, 0.06) * ease(w - np.abs(q), 0, 0.04)
    fin = ease(0.20 - np.hypot((p + 0.02) * 0.8, np.abs(q) - 0.33), 0, 0.05) * 0.8
    m = np.clip(np.maximum(body, np.maximum(tail * 0.78, fin)), 0, 1)
    eye = ease(0.05 - np.hypot(p - 0.34, np.abs(q) - 0.13), 0, 0.015)
    k = ease(np.sin(p * 9 + 1.2) * 0.5 + np.sin(q * 11) * 0.4, 0.35, 0.6) * body
    rgb = np.array([0.66, 0.035, 0.010])[None, None] * (1 - k[..., None]) + np.array([0.86, 0.62, 0.50]) * k[..., None]
    return rgb * (1 - eye[..., None]) + 0.01 * eye[..., None], m


def pond(w, h, span, fishes, base=None):
    x = (np.arange(w) + 0.5) / w * span[0]
    y = (np.arange(h) + 0.5) / h * span[1]
    X, Y = np.meshgrid(x, y)
    rgb = np.zeros((h, w, 3)) + (0.12, 0.30, 0.55)
    wave = np.sin(X / span[0] * TAU * 6 + 0.8 * np.sin(Y * 90)) * 0.0025
    lines = sum(ease(0.0009 - np.abs(Y + wave * (1 + i * 0.3) - span[1] * (0.10 + 0.085 * i)), 0, 0.0007) * (0.8 - 0.18 * i) for i in range(3))
    a = np.clip(lines, 0, 1) * 0.75
    if base is not None:
        g = ease(Y / span[1], 0.62, 0.0)[..., None]
        rgb = np.array(base) * (1 - g) + np.array([0.24, 0.50, 0.72]) * g
        rgb = rgb * (1 - a[..., None]) + np.array([0.75, 0.86, 0.92]) * a[..., None]
        a = np.ones_like(a)
    for fx, fy, s, r in fishes:
        for o in (-span[0], 0, span[0]) if base is None else (0,):
            c, m = fish(X - fx - o, Y - fy, s, r)
            rgb = rgb * (1 - m[..., None]) + c * m[..., None]
            a = np.maximum(a, m)
    return rgb, a


def furin(x, y, z, top):
    R = 0.047
    a = np.linspace(0.05, 0.775, 40) * np.pi
    p = np.stack([R * np.sin(a) * 1.04, R * np.cos(a) * 0.96], -1)
    ang = TAU * 0.98 * R
    rgb, al = pond(1024, 384, (ang, 0.110), [(0.045, 0.052, 0.026, 0.35), (0.135, 0.062, 0.023, 2.7), (0.225, 0.048, 0.025, -0.2)])
    im = canvas("furin_paint", rgb, al)
    gl, t, out = kit.material("furin_glass")
    if t:
        kit.bsdf(t, out, color=(0.93, 0.98, 1.0), rough=0.01, trans=1.0, ior=1.46)
    pt, t, out = kit.material("furin_paint")
    if t:
        tx = t.n("ShaderNodeTexImage", image=im)
        g = t.n("ShaderNodeBsdfPrincipled", {"Base Color": (0.93, 0.98, 1.0), "Roughness": 0.01, "Transmission Weight": 1.0, "IOR": 1.46})
        d = t.n("ShaderNodeBsdfPrincipled", {"Base Color": tx.outputs[0], "Roughness": 0.12})
        l = t.n("ShaderNodeBsdfTranslucent", {"Color": tx.outputs[0]})
        m1 = t.n("ShaderNodeMixShader", {"Fac": 0.45})
        m2 = t.n("ShaderNodeMixShader", {"Fac": tx.outputs[1]})
        for s, i, n in ((d, 1, m1), (l, 2, m1), (g, 1, m2), (m1, 2, m2)):
            t.nt.links.new(s.outputs[0], n.inputs[i])
        t.nt.links.new(m2.outputs[0], out.inputs[0])
    F, k = Mesh(), 96
    n = len(p)
    i, j = np.arange(n - 1)[:, None], np.arange(k)[None]
    V = spin(p[::-1], k)
    v = (V[:, 0, 2] - V[0, 0, 2]) / 0.110
    q = lambda jj, ii: np.stack([np.broadcast_to(jj / k, (n - 1, k)), np.broadcast_to(v[ii], (n - 1, k))], -1)
    uv = np.stack([q(j, i), q(j + 1, i), q(j + 1, i + 1), q(j, i + 1)], 2)
    F.add(V.reshape(-1, 3) + (x, y, z), np.stack([i * k + j, i * k + (j + 1) % k, i * k + k + (j + 1) % k, i * k + k + j], -1).reshape(-1, 4), pt, uv)
    skin(F, spin(p * 0.955, k), gl, (x, y, z))
    rim = np.concatenate([spin([p[-1] * 0.955], k), spin([p[-1]], k)])
    skin(F, rim, gl, (x, y, z))
    F.build("furin", smooth=True)
    M = Mesh()
    st = kit.simple("furin_string", (0.52, 0.10, 0.07), 0.8)
    w = 0.26
    zt = z - 0.105
    M.tube([(x, y, top), (x, y, z + 0.052)], 0.0013, st, 6)
    M.tube(smooth([(0, 0.045), (0.001, -0.03), (0.006, -0.105)], 12) @ np.array([[1.0, 0, 0], [0, 0, 1.0]]) + (x, y, z), 0.0011, st, 6)
    bead = kit.simple("furin_bead", (0.60, 0.72, 0.80), 0.1, trans=0.5)
    skin(M, spin([(0.0, -0.045), (0.0065, -0.042), (0.0085, -0.034), (0.0065, -0.026), (0.0, -0.023)], 24), bead, (x, y, z))
    M.build("furin", smooth=True)
    rgb, al = pond(256, 1024, (0.058, w), [(0.032, 0.155, 0.028, 0.5), (0.027, 0.093, 0.023, 2.8)], base=(0.84, 0.82, 0.76))
    im = canvas("furin_paper", rgb, al)
    pm, t, out = kit.material("furin_paper")
    if t:
        tx = t.n("ShaderNodeTexImage", image=im)
        d = t.n("ShaderNodeBsdfDiffuse", {"Color": tx.outputs[0]})
        l = t.n("ShaderNodeBsdfTranslucent", {"Color": tx.outputs[0]})
        mx = t.n("ShaderNodeMixShader", {"Fac": 0.55})
        t.nt.links.new(d.outputs[0], mx.inputs[1])
        t.nt.links.new(l.outputs[0], mx.inputs[2])
        t.nt.links.new(mx.outputs[0], out.inputs[0])
    P, n = Mesh(), 40
    s = np.linspace(1, 0, n)
    u = np.array([-0.5, -0.25, 0.0, 0.25, 0.5])
    tw = np.radians(8 + 26 * s)[:, None]
    ox, oy = 0.006 + 0.030 * s**1.5 + 0.004 * np.sin(s * 5), 0.012 * np.sin(s * 4.0)
    Q = np.stack([x + ox[:, None] + u * 0.058 * np.cos(tw), y + oy[:, None] + u * 0.058 * np.sin(tw), np.repeat((zt - w * s)[:, None], 5, 1)], -1)
    i, j = np.arange(n - 1)[:, None], np.arange(4)[None]
    q = lambda jj, ii: np.stack([np.broadcast_to(jj / 4, (n - 1, 4)), np.broadcast_to(1 - s[ii], (n - 1, 4))], -1)
    P.add(Q.reshape(-1, 3), np.stack([i * 5 + j, i * 5 + j + 1, i * 5 + j + 6, i * 5 + j + 5], -1).reshape(-1, 4), pm, np.stack([q(j, i), q(j + 1, i), q(j + 1, i + 1), q(j, i + 1)], 2))
    P.build("furin", smooth=True)


def m_suika():
    m, t, out = kit.material("suika")
    if t:
        r = t.attr("r").outputs["Fac"]
        ob = t.n("ShaderNodeTexCoord").outputs["Object"]
        c = t.ramp(r, [(0.0, (0.60, 0.040, 0.028)), (0.70, (0.56, 0.036, 0.028)), (0.84, (0.62, 0.115, 0.080)), (0.895, (0.62, 0.52, 0.36)), (0.950, (0.56, 0.62, 0.40)), (0.965, (0.030, 0.090, 0.018)), (1.0, (0.012, 0.045, 0.010))])
        n = t.noise(ob, 120, 4, 0.6)
        c = t.mix(t.math("MULTIPLY", t.smap(n, 0.4, 0.75), t.smap(r, 0.86, 0.80)), c, (0.72, 0.13, 0.09))
        vo = t.n("ShaderNodeTexVoronoi", {"Vector": ob, "Scale": 52.0, "Randomness": 0.8})
        seed = t.math("MULTIPLY", t.smap(vo.outputs["Distance"], 0.24, 0.18), t.math("MULTIPLY", t.smap(r, 0.40, 0.46), t.smap(r, 0.80, 0.76)))
        pick = t.math("GREATER_THAN", t.n("ShaderNodeSeparateColor", {"Color": vo.outputs["Color"]}).outputs[0], 0.45)
        c = t.mix(t.math("MULTIPLY", seed, pick), c, (0.010, 0.006, 0.005))
        kit.bsdf(t, out, color=c, rough=t.smap(r, 0.80, 0.90, 0.22, 0.40), spec=0.5, normal=kit.bump(t, n, 0.5, 0.0015))
    return m


def suika(x, y, z):
    M = Mesh()
    por = kit.simple("suika_plate", (0.66, 0.69, 0.70), 0.10, coat=0.6)
    blu = kit.simple("suika_rim", (0.035, 0.075, 0.26), 0.12, coat=0.6)
    skin(M, spin(smooth([(0.0, 0.010), (0.085, 0.010), (0.120, 0.015), (0.152, 0.027), (0.158, 0.030)], 40), 96), por, (x, y, z))
    skin(M, spin([(0.158, 0.030), (0.1605, 0.0295), (0.1600, 0.0275)], 96), blu, (x, y, z))
    skin(M, spin(smooth([(0.060, 0.0), (0.062, 0.008), (0.120, 0.012), (0.1600, 0.0275)], 30), 96), por, (x, y, z))
    M.build("suika", smooth=True)
    mt = m_suika()
    rad, half, th = 0.135, math.radians(36), 0.024
    for dx, dy, rz, lean, sc in ((-0.062, 0.030, 14, -20, 1.0), (0.004, 0.012, -6, -24, 0.96), (0.066, 0.026, -24, -20, 1.0), (0.030, -0.040, 18, -34, 0.90)):
        q = turn(0, 0, rz) @ turn(lean, 0, 0)
        r, a = np.linspace(0.02, 1, 40), np.linspace(-half, half, 34)
        G = np.stack([np.sin(a)[None] * r[:, None] * rad, np.zeros((40, 34)), (1 - np.cos(a)[None] * r[:, None]) * rad], -1) * sc
        rr = np.repeat(r[:, None], 34, 1)
        for s in (-1, 1):
            H = (G + [0, s * th / 2, 0]) @ q.T
            kit.grid_mesh("suika", x + dx + H[..., 0], y + dy + H[..., 1], z + 0.012 + H[..., 2], {"r": rr}, mt)
        edge = np.concatenate([G[:, 0], G[-1, 1:], G[::-1, -1][1:]])
        er = np.concatenate([rr[:, 0], rr[-1, 1:], rr[::-1, -1][1:]])
        H = np.stack([edge + [0, s * th / 2, 0] for s in (-1, 0, 1)]) @ q.T
        kit.grid_mesh("suika", x + dx + H[..., 0], y + dy + H[..., 1], z + 0.012 + H[..., 2], {"r": np.stack([er] * 3)}, mt)


def zabuton(x, y, z, rz, name, tint, side=0.56, h=0.046):
    mt = kit.pbr(name, "rough_linen", 0.34, tint=tint, val=1.5, sat=0.6, nstr=1.2)
    u = np.sin(np.linspace(-1, 1, 72) * np.pi / 2)
    X, Y = np.meshgrid(u, u)
    e = np.clip((1 - np.abs(X) ** 5) * (1 - np.abs(Y) ** 5), 0, 1) ** 0.42
    r2 = X**2 + Y**2
    d = 1 - 0.30 * np.exp(-r2 * 3.2) - 0.34 * np.exp(-r2 * 260)
    pull = 1 - 0.045 * (np.abs(X * Y) < 0.9) * (np.abs(X) ** 8 * (1 - Y**2) + np.abs(Y) ** 8 * (1 - X**2))
    c, s = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    P, Q = X * side / 2 * pull, Y * side / 2 * pull
    for g in (1, -1):
        w = 0.0022 * np.sin(X * 17 + 2 * np.sin(Y * 5)) * np.sin(Y * 13) * e
        kit.grid_mesh("zab", x + P * c - Q * s, y + P * s + Q * c, z + h + g * (h * e * (d if g > 0 else 1) + w), None, mt)
    M = Mesh()
    th = kit.simple("zab_thread", (0.55, 0.50, 0.40), 0.8)
    for a in (0.4, 2.0, 3.6, 5.2):
        M.tube(smooth([(0, 0, 0), (0.012 * math.cos(a), 0.012 * math.sin(a), 0.010), (0.030 * math.cos(a), 0.030 * math.sin(a), 0.006)], 8) + (x, y, z + h + h * 0.40), 0.0016, th, 5)
    for i, j in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        px, py = i * side / 2 * 0.985, j * side / 2 * 0.985
        q = np.array([x + px * c - py * s, y + px * s + py * c, z + h])
        o = np.array([i * c - j * s, i * s + j * c, 0]) / math.sqrt(2)
        for k in range(7):
            v = np.array([math.cos(k * 0.9), math.sin(k * 0.9), 0]) * 0.006
            M.tube(np.stack([q, q + o * 0.022 + v + [0, 0, -0.012], q + o * 0.042 + v * 1.8 + [0, 0, -h * 0.85]]), 0.0014, th, 4)
    M.build("zab", smooth=True)


def hoshigaki(x, y, top, count, drop, seed):
    g = np.random.default_rng(seed)
    fr, t, out = kit.material("kaki_dry")
    if t:
        ob = t.n("ShaderNodeTexCoord").outputs["Object"]
        n = t.noise(ob, 22, 5, 0.6)
        c = t.mix(t.smap(n, 0.3, 0.72), (0.42, 0.085, 0.012), (0.66, 0.205, 0.028))
        c = t.mix(t.math("MULTIPLY", t.smap(t.noise(ob, 70, 3), 0.55, 0.8), 0.25), c, (0.62, 0.44, 0.30))
        nd = kit.bump(t, t.noise(ob, 48, 4, 0.6), 0.55, 0.003)
        p = t.n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": 0.36, "Normal": nd, "Subsurface Weight": 0.55, "Subsurface Radius": (0.022, 0.007, 0.002), "Subsurface Scale": 1.0})
        t.nt.links.new(p.outputs[0], out.inputs[0])
    st, hf = kit.simple("kaki_string", (0.40, 0.31, 0.18), 0.85), kit.simple("kaki_heta", (0.10, 0.070, 0.035), 0.8)
    F, M = Mesh(), Mesh()
    n, k = 26, 44
    z = top - drop
    M.tube([(x, y, top), (x, y, z - 0.088 * (count - 1) + 0.03)], 0.0022, st, 5)
    for i in range(count):
        r = g.uniform(0.027, 0.033)
        a, b = np.linspace(np.pi, 0, n), np.arange(k) / k * TAU
        sq = 1 + 0.045 * np.cos(4 * b + g.uniform(0, 6)) + 0.022 * np.cos(9 * b + g.uniform(0, 6))
        rr = np.sin(a)[:, None] ** 0.92 * sq * (1 + 0.10 * np.cos(a)[:, None])
        ax = np.cos(a)[:, None] * g.uniform(1.12, 1.34)
        R = np.stack([rr * np.cos(b), rr * np.sin(b), np.broadcast_to(ax, rr.shape)], -1) * r
        q = turn(g.uniform(-9, 9), g.uniform(-9, 9), g.uniform(0, 360))
        s = 1 if i % 2 else -1
        o = np.array([x + s * 0.016 + g.uniform(-0.005, 0.005), y + g.uniform(-0.014, 0.014), z - 0.088 * i])
        skin(F, R, fr, o, q)
        t0 = o + q @ np.array([0, 0, r * 1.18])
        M.tube(np.stack([t0 - [0, 0, 0.004], t0 + [0, 0, 0.010], [x, y, t0[2] + 0.026]]), (0.0032, 0.0028, 0.0018), st, 6)
        skin(M, spin([(0.0, 0.004), (0.010, 0.003), (0.016, -0.004)], 16) * [1, 0.9, 1], hf, t0 - [0, 0, 0.004], q)
        M.tube([t0 + [-0.010, 0, 0.008], t0 + [0.010, 0, 0.008]], 0.0028, hf, 6)
    F.build("hoshigaki", smooth=True)
    M.build("hoshigaki", smooth=True)


def cane(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    wd = kit.pbr("cane_wood", "hinoki_planks", 0.25, tint=(0.34, 0.19, 0.11), val=0.9, rmul=0.5, coat=0.5)
    rb = kit.simple("cane_tip", (0.02, 0.02, 0.02), 0.8)
    d = (b - a) / np.linalg.norm(b - a)
    s = np.array([-1.0, -0.25, 0.0])
    s = s - d * (s @ d)
    s /= np.linalg.norm(s)
    f = np.linspace(0, np.pi * 1.12, 26)
    R = 0.047
    hook = b + s * R * (1 - np.cos(f))[:, None] + d * R * 1.15 * np.sin(f)[:, None]
    M = Mesh()
    p = np.concatenate([a + (b - a) * np.linspace(0, 0.98, 30)[:, None], hook])
    M.tube(p, np.linspace(0.0085, 0.0115, len(p)), wd, 18)
    M.tube([a - d * 0.004, a + d * 0.030], 0.0125, rb, 16)
    M.tube(np.stack([p[-1], p[-1] + (p[-1] - p[-2]) * 0.6]), (0.0115, 0.006), wd, 18)
    M.build("cane", smooth=True)
