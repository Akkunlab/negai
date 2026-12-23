import math

import numpy as np

import kit
from kit import Mesh, bsdf, bump, material, pbr, pbr_nodes, simple
from land import Noise

NZ = Noise(5)


def m_thatch(name="thatch", moss=0.35, age=0.5, snow=0.0):
    m, t, out = material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeTexCoord").outputs["UV"]
    ob = t.n("ShaderNodeTexCoord").outputs["Object"]
    p = pbr_nodes(t, "thatch_roof_angled", uv, 2.4, box=False)
    sep = t.n("ShaderNodeSeparateXYZ", {"Vector": uv})
    st = t.n("ShaderNodeCombineXYZ", {"X": t.math("MULTIPLY", sep.outputs[0], 60.0), "Y": t.math("MULTIPLY", sep.outputs[1], 2.2), "Z": 0.0})
    straw = t.noise(st, 1.0, 5, 0.7)
    big = t.noise(ob, 0.45, 5, 0.6)
    fl = lambda a, b, z: t.n("ShaderNodeCombineXYZ", {"X": t.math("MULTIPLY", sep.outputs[0], a), "Y": t.math("MULTIPLY", sep.outputs[1], b), "Z": z})
    run1, run2 = t.noise(fl(7.0, 0.75, 3.0), 1.0, 5, 0.68), t.noise(fl(1.9, 0.22, 9.0), 1.0, 5, 0.62)
    lay = t.math("FRACT", t.math("ADD", t.math("DIVIDE", sep.outputs[1], 0.52), t.math("MULTIPLY", t.noise(fl(0.35, 0.5, 5.0), 1.0, 3, 0.5), 0.9)))
    lay = t.smap(t.math("ABSOLUTE", t.math("SUBTRACT", lay, 0.5)), 0.30, 0.48)
    col = t.hsv(p["diff"], 0.5, 0.55, 0.85)
    col = t.mix(t.smap(straw, 0.3, 0.75), t.mix(0.55, col, (0.030, 0.025, 0.020)), col)
    col = t.hsv(col, 0.5, t.smap(run2, 0.35, 0.65, 1.45, 1.0), t.math("MULTIPLY", t.math("MULTIPLY", t.smap(run1, 0.30, 0.70, 0.52, 1.42), t.smap(run2, 0.32, 0.68, 0.62, 1.30)), t.smap(lay, 0, 1, 1.03, 0.86)))
    col = t.mix(t.smap(big, 0.35, 0.7, 0, age), col, (0.060, 0.052, 0.042))
    geo = t.n("ShaderNodeNewGeometry")
    nz = t.n("ShaderNodeSeparateXYZ", {"Vector": geo.outputs["Normal"]}).outputs[2]
    ms = t.smap(t.noise(ob, 1.1, 8, 0.68), 0.52 - 0.12 * moss, 0.66, 0, moss)
    col = t.mix(ms, col, t.ramp(t.noise(ob, 14, 3), [(0.3, (0.018, 0.032, 0.008)), (0.7, (0.060, 0.085, 0.022))]))
    eave = t.smap(sep.outputs[1], 0.02, -0.12)
    cut = t.noise(fl(9.0, 26.0, 1.0), 1.0, 4, 0.7)
    col = t.mix(eave, col, t.mix(t.smap(cut, 0.32, 0.68), (0.050, 0.038, 0.024), (0.240, 0.185, 0.110)))
    h = t.math("ADD", t.math("MULTIPLY", straw, 0.6), t.math("MULTIPLY", p["disp"], 0.8))
    h = t.math("ADD", h, t.math("SUBTRACT", t.math("MULTIPLY", run1, 2.6), t.math("MULTIPLY", lay, 0.30)))
    rough = 0.92
    n = bump(t, h, 0.9, 0.05)
    if snow:
        sn = t.math("MULTIPLY", t.smap(nz, 0.15, 0.35), snow)
        col = t.mix(sn, col, (0.86, 0.89, 0.93))
    bsdf(t, out, color=col, rough=rough, normal=n, spec=0.25, sheen=0.2)
    return m


def m_tile(name="kawara", tone=(0.075, 0.082, 0.090), snow=0.0, moss=0.15):
    m, t, out = material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeTexCoord").outputs["UV"]
    ob = t.n("ShaderNodeTexCoord").outputs["Object"]
    fl = t.vmath("FLOOR", uv)
    wn = t.n("ShaderNodeTexWhiteNoise", {"Vector": fl})
    v = t.smap(wn.outputs[0], 0, 1, 0.62, 1.35, False)
    col = t.mix(1.0, tone, t.n("ShaderNodeCombineXYZ", {"X": v, "Y": v, "Z": v}).outputs[0], "MULTIPLY")
    dirt = t.noise(ob, 1.6, 7, 0.7)
    col = t.mix(t.smap(dirt, 0.45, 0.75, 0, 0.6), col, (0.11, 0.10, 0.085))
    col = t.mix(t.smap(t.noise(ob, 5, 6, 0.7), 0.6, 0.72, 0, moss), col, (0.05, 0.07, 0.025))
    n = bump(t, t.noise(ob, 60, 4), 0.25, 0.01)
    rough = t.smap(dirt, 0.3, 0.8, 0.34, 0.75)
    if snow:
        nz = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeNewGeometry").outputs["Normal"]}).outputs[2]
        sn = t.math("MULTIPLY", t.math("MULTIPLY", t.smap(nz, 0.35, 0.6), t.smap(t.noise(ob, 0.6, 6, 0.65), 0.25, 0.38)), snow)
        col = t.mix(sn, col, (0.86, 0.89, 0.93))
        rough = t.fmix(sn, rough, 0.6)
        n = bump(t, t.math("MULTIPLY", sn, t.noise(ob, 2.0, 4)), 0.8, 0.25, n)
    bsdf(t, out, color=col, rough=rough, normal=n, spec=0.55)
    return m


def m_shoji(name="shoji", glow=0.0, color=(1.0, 0.60, 0.27), torn=0.0):
    m, t, out = material(name)
    if not t:
        return m
    ob = t.n("ShaderNodeTexCoord").outputs["Object"]
    r = t.n("ShaderNodeNewGeometry").outputs["Random Per Island"]
    uneven = t.smap(t.noise(ob, 1.3, 3), 0.2, 0.8, 0.45, 1.25)
    on = t.smap(r, 0.18, 0.22, 0.12, 1.0)
    col = (0.72, 0.68, 0.60)
    if torn:
        uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.vmath("MULTIPLY", t.n("ShaderNodeTexCoord").outputs["UV"], (6, 7, 0))})
        cell = t.n("ShaderNodeCombineXYZ", {"X": t.math("FLOOR", uv.outputs[0]), "Y": t.math("FLOOR", uv.outputs[1]), "Z": t.math("MULTIPLY", r, 77.0)})
        w = t.n("ShaderNodeTexWhiteNoise", {"Vector": cell.outputs[0]}).outputs[0]
        rip = t.math("ADD", t.math("MULTIPLY", t.noise(ob, 13.0, 5, 0.62), 0.9), t.math("MULTIPLY", t.math("SUBTRACT", w, 0.5), 0.55))
        rip = t.math("ADD", rip, t.math("MULTIPLY", t.math("SUBTRACT", t.noise(ob, 0.85, 3), 0.5), 1.7))
        stain = t.smap(t.noise(t.vmath("MULTIPLY", ob, (1.6, 1.6, 0.5)), 1.4, 6, 0.68), 0.36, 0.66)
        col = t.mix(stain, (0.40, 0.355, 0.275), (0.155, 0.125, 0.085))
        col = t.mix(t.smap(rip, 0.645, 0.63), (0.006, 0.0055, 0.005), col)
    bsdf(t, out, color=col, rough=0.8, sss=0.0, emit=color, emits=t.math("MULTIPLY", t.math("MULTIPLY", uneven, on), glow))
    return m


def m_glass(name="winglass", glow=0.0, color=(1.0, 0.66, 0.36)):
    m, t, out = material(name)
    if not t:
        return m
    ob = t.n("ShaderNodeTexCoord").outputs["Object"]
    r = t.n("ShaderNodeNewGeometry").outputs["Random Per Island"]
    curt = t.smap(t.noise(ob, 2.2, 2), 0.35, 0.65, 0.35, 1.0)
    n = bump(t, t.noise(ob, 0.9, 2), 0.05, 0.1)
    bsdf(t, out, color=(0.012, 0.014, 0.016), rough=0.03, spec=0.9, normal=n, emit=color, emits=t.math("MULTIPLY", t.math("MULTIPLY", curt, t.smap(r, 0.4, 0.45, 0.0, 1.0)), glow))
    return m


class Mats:
    def __init__(self, glow=0.0, snow=0.0, age=0.5, moss=0.35, tag="", torn=0.0):
        s = tag
        self.thatch = m_thatch("thatch" + s, moss, age, snow)
        self.tile = m_tile("kawara" + s, snow=snow)
        self.shoji = m_shoji("shoji" + s, glow, torn=torn)
        self.glass = m_glass("winglass" + s, glow)
        self.post = pbr("post" + s, "weathered_brown_planks", 1.6, tint=(0.42, 0.36, 0.32), sat=1 - 0.5 * torn, val=0.8, dirt=0.4 + 0.3 * torn)
        self.board = pbr("board" + s, "japanese_wooden_wall", 2.2, tint=(0.55, 0.50, 0.46), val=0.75, dirt=0.5)
        self.planks = pbr("planks" + s, "japanese_cedar_planks", 2.4, tint=(0.60, 0.54, 0.47), sat=0.55 - 0.25 * torn, val=0.7, dirt=0.5 + 0.3 * torn)
        self.floor = pbr("engawa" + s, "wood_floor_worn", 2.2, tint=(0.72, 0.62, 0.52), sat=0.65 - 0.4 * torn, val=0.65 - 0.15 * torn)
        self.plaster = pbr("plaster" + s, "clay_plaster", 2.5, tint=(1.0, 0.97, 0.92), sat=0.18, val=1.75 - 0.75 * torn, dirt=0.25 + 0.55 * torn)
        self.clay = pbr("clay" + s, "clay_plaster", 2.0, tint=(0.62, 0.52, 0.40), sat=1 - 0.6 * torn, val=1 - 0.4 * torn, dirt=0.5)
        self.stone = pbr("stone" + s, "japanese_stone_wall", 1.8, dirt=0.3)
        self.dark = simple("dark" + s, (0.010, 0.009, 0.008), 0.9)
        self.bamboo = simple("bamboo" + s, tuple(a * (1 - torn) + b * torn for a, b in zip((0.30, 0.24, 0.13), (0.085, 0.078, 0.060))), 0.45 + 0.3 * torn)
        self.alu = simple("alu" + s, (0.35, 0.33, 0.30), 0.35, 0.8)
        self.snow = m_snow()


def m_snow(name="snow"):
    m, t, out = material(name)
    if not t:
        return m
    ob = t.n("ShaderNodeTexCoord").outputs["Object"]
    n = bump(t, t.noise(ob, 3.0, 8, 0.6), 0.35, 0.06)
    b = bsdf(t, out, color=(0.88, 0.91, 0.95), rough=0.55, normal=n, spec=0.35, sss=0.35)
    b.inputs["Subsurface Radius"].default_value = (0.5, 0.7, 1.0)
    b.inputs["Subsurface Scale"].default_value = 0.04
    return m


def rrect(a, b, r, n):
    r = min(r, a * 0.98, b * 0.98)
    L = np.array([2 * (a - r), math.pi / 2 * r, 2 * (b - r), math.pi / 2 * r] * 2)
    s = np.linspace(0, L.sum(), n, endpoint=False)
    c = np.concatenate([[0], np.cumsum(L)])
    k = np.clip(np.searchsorted(c, s, "right") - 1, 0, 7)
    u = s - c[k]
    P = np.zeros((n, 2))
    N = np.zeros((n, 2))
    corners = [(a - r, -(b - r)), (a - r, b - r), (-(a - r), b - r), (-(a - r), -(b - r))]
    for i in range(n):
        q, w = k[i], u[i]
        if q == 0:
            P[i], N[i] = (-(a - r) + w, -b), (0, -1)
        elif q == 2:
            P[i], N[i] = (a, -(b - r) + w), (1, 0)
        elif q == 4:
            P[i], N[i] = ((a - r) - w, b), (0, 1)
        elif q == 6:
            P[i], N[i] = (-a, (b - r) - w), (-1, 0)
        else:
            j = (q - 1) // 2
            th = -math.pi / 2 + j * math.pi / 2 + w / r
            cx, cy = corners[j]
            N[i] = (math.cos(th), math.sin(th))
            P[i] = (cx + r * N[i][0], cy + r * N[i][1])
    return P, N, s


def thatch_roof(M, mats, a, b, z, H, ridge, over=1.35, thick=0.62, gable=0.62, seed=0, res=0.16):
    A, B = a + over, b + over
    n = int(4 * (A + B) / res)
    rows = int(math.hypot(B, H) / res)
    T = np.linspace(0, 1, rows)
    V, UV = [], []
    slope = math.hypot(B, H)
    for t in T:
        k = min(t / gable, 1.0)
        aa = A * (1 - k) + ridge * k
        bb = B * (1 - t) + 0.32 * t
        P, N, s = rrect(aa, bb, 1.5 * (1 - t) + 0.12, n)
        x, y = P[:, 0], P[:, 1]
        zz = z + thick + H * (t ** 0.94)
        sag = 0.040 * NZ(x / 3.1 + seed * 7, y / 3.1 + t * 3) + 0.010 * NZ(x / 0.7 + seed, y / 0.7 + t * 9)
        end = np.abs(N[:, 0]) * (t > gable)
        d = sag + 0.05 * math.sin(t * math.pi)
        V.append(np.stack([x + N[:, 0] * d * (1 - end), y + N[:, 1] * d, np.full(n, zz) + sag * 0.4 - 0.12 * (1 - t) * np.cos(np.pi * x / A) * (np.abs(N[:, 1]) > 0.5)], -1))
        UV.append(np.stack([s, np.full(n, t * slope)], -1))
    P, N, s = rrect(A - 0.10, B - 0.10, 1.4, n)
    lip = np.stack([P[:, 0], P[:, 1], z + 0.10 + 0.05 * NZ(P[:, 0] / 0.5, P[:, 1] / 0.5)], -1)
    P2, _, _ = rrect(a - 0.1, b - 0.1, 0.3, n)
    under = np.stack([P2[:, 0], P2[:, 1], np.full(n, z + 0.35)], -1)
    rowsv = [under, lip] + V
    uvs = [np.stack([s, np.full(n, -1.6)], -1), np.stack([s, np.full(n, -0.6)], -1)] + UV
    X = np.concatenate(rowsv)
    U = np.concatenate(uvs)
    R = len(rowsv)
    i = np.arange(R - 1)[:, None] * n
    j = np.arange(n)[None]
    j2 = (j + 1) % n
    f = np.stack([i + j, i + j2, i + n + j2, i + n + j], -1).reshape(-1, 4)
    uv = U[f].copy()
    w = np.nonzero(f[:, 1] % n == 0)[0]
    tot = 4 * (A + B)
    uv[w, 1, 0] += tot
    uv[w, 2, 0] += tot
    M.add(X, f, mats.thatch, uv)
    zt = z + thick + H
    M.box((0, 0, zt + 0.08), (2 * ridge + 0.5, 0.75, 0.34), mats.thatch, taper=0.3)
    M.tube([(-ridge - 0.45, 0, zt + 0.34), (ridge + 0.45, 0, zt + 0.34)], 0.13, mats.bamboo)
    for sx in np.linspace(-ridge + 0.25, ridge - 0.25, 7):
        for sg in (-1, 1):
            M.beam((sx, sg * 0.95, zt - 0.62), (sx, -sg * 0.16, zt + 0.62), 0.16, 0.13, mats.post)
    for sg in (-1, 1):
        M.quad((sg * (ridge + 0.03), -0.8, zt - 1.2), (sg * (ridge + 0.03), 0.8, zt - 1.2), (sg * (ridge + 0.03), 0.10, zt - 0.05), (sg * (ridge + 0.03), -0.10, zt - 0.05), mats.dark)


def tile_slope(M, mats, e0, e1, r0, r1, pitch=0.29, course=0.25, mat=None):
    e0, e1, r0, r1 = (np.asarray(p, float) for p in (e0, e1, r0, r1))
    w = np.linalg.norm(e1 - e0)
    s = np.linalg.norm((r0 + r1) / 2 - (e0 + e1) / 2)
    nw, nc = max(2, round(w / pitch)), max(2, round(s / course))
    nrm = np.cross(e1 - e0, r0 - e0)
    nrm /= np.linalg.norm(nrm)
    if nrm[2] < 0:
        nrm = -nrm
    q = 7
    u = np.linspace(0, nw, nw * q + 1)
    fr = u - np.floor(u)
    prof = 0.030 * np.cos(2 * np.pi * (fr ** 0.8)) + 0.012 * (fr < 0.12)
    V, F, UV = [], [], []
    base = 0
    for c in range(nc):
        for t, lift in ((c / nc, 0.052), ((c + 1.12) / nc, 0.004)):
            t = min(t, 1.0)
            L = e0 + (r0 - e0) * t
            R = e1 + (r1 - e1) * t
            P = L[None] + (R - L)[None] * (u / nw)[:, None] + nrm[None] * (prof + lift)[:, None]
            V.append(P)
        L = e0 + (r0 - e0) * (c / nc)
        R = e1 + (r1 - e1) * (c / nc)
        V.append(L[None] + (R - L)[None] * (u / nw)[:, None] + nrm[None] * (prof - 0.004)[:, None])
        n = len(u)
        i = np.arange(n - 1)
        a, b, d = base, base + n, base + 2 * n
        F.append(np.stack([a + i, a + i + 1, b + i + 1, b + i], -1))
        F.append(np.stack([d + i, d + i + 1, a + i + 1, a + i], -1))
        um = np.minimum(u, nw - 1e-3)
        for vv0, vv1 in ((c + 0.05, c + 0.95), (c + 0.02, c + 0.05)):
            x0, x1 = um[i] + 1e-4, np.maximum(um[i + 1] - 1e-4, um[i])
            UV.append(np.stack([np.stack([x0, np.full(n - 1, vv0)], -1), np.stack([x1, np.full(n - 1, vv0)], -1), np.stack([x1, np.full(n - 1, vv1)], -1), np.stack([x0, np.full(n - 1, vv1)], -1)], 1))
        base += 3 * n
    M.add(np.concatenate(V), np.concatenate(F), mat or mats.tile, np.concatenate(UV))


def gable_roof(M, mats, a, b, z, H, ox=0.7, oy=0.85):
    k = H / b
    ze = z - oy * k
    zt = z + H
    for sg in (-1, 1):
        tile_slope(M, mats, (-a - ox, sg * (b + oy), ze), (a + ox, sg * (b + oy), ze), (-a - ox, sg * 0.05, zt), (a + ox, sg * 0.05, zt))
        for sx in (-1, 1):
            M.beam((sx * (a + ox - 0.05), sg * (b + oy), ze - 0.14), (sx * (a + ox - 0.05), 0, zt - 0.14), 0.05, 0.24, mats.post)
            M.beam((sx * (a + ox - 0.03), sg * (b + oy), ze + 0.06), (sx * (a + ox - 0.03), 0, zt + 0.06), 0.16, 0.10, mats.tile)
        M.quad((-a - ox, sg * (b + oy), ze - 0.05), (a + ox, sg * (b + oy), ze - 0.05), (a + ox, 0, zt - 0.05), (-a - ox, 0, zt - 0.05), mats.planks)
        M.beam((-a - ox, sg * (b + oy - 0.03), ze - 0.06), (a + ox, sg * (b + oy - 0.03), ze - 0.06), 0.04, 0.12, mats.post)
        for x in np.arange(-a - ox + 0.2, a + ox, 0.45):
            M.beam((x, sg * (b + oy - 0.05), ze - 0.09), (x, sg * b, z - 0.09), 0.05, 0.08, mats.post)
        M.tube([(-a - ox, sg * (b + oy + 0.08), ze - 0.03), (a + ox, sg * (b + oy + 0.08), ze - 0.05)], 0.05, mats.alu)
    M.box((0, 0, zt + 0.10), (2 * (a + ox), 0.26, 0.22), mats.tile)
    M.box((0, 0, zt + 0.22), (2 * (a + ox) + 0.06, 0.34, 0.03), mats.tile)
    M.tube([(-a - ox - 0.03, 0, zt + 0.27), (a + ox + 0.03, 0, zt + 0.27)], 0.095, mats.tile)
    for sx in (-1, 1):
        M.box((sx * (a + ox + 0.05), 0, zt + 0.16), (0.10, 0.42, 0.52), mats.tile, taper=0.35)


def bays(M, W, mats, x0, x1, y, z0, z1, side, kinds, bay=0.91, axis="x", glassy=False):
    n = max(1, round(abs(x1 - x0) / bay))
    xs = np.linspace(x0, x1, n + 1)

    def P(u, d, z):
        return (u, y + side * d, z) if axis == "x" else (y + side * d, u, z)

    def bx(u, d, z, su, sd, sz, mat):
        c = P(u, d, z)
        M.box(c, (su, sd, sz) if axis == "x" else (sd, su, sz), mat)

    for x in xs:
        bx(x, 0.0, (z0 + z1) / 2, 0.12, 0.13, z1 - z0, mats.post)
    bx((x0 + x1) / 2, 0.0, z1 - 0.08, abs(x1 - x0), 0.14, 0.18, mats.post)
    bx((x0 + x1) / 2, 0.0, z0 + 0.05, abs(x1 - x0), 0.14, 0.12, mats.post)
    if z1 - z0 > 2.3:
        bx((x0 + x1) / 2, 0.0, z0 + 1.86, abs(x1 - x0), 0.12, 0.09, mats.post)
    for i in range(n):
        k = kinds[i % len(kinds)]
        c, w = (xs[i] + xs[i + 1]) / 2, abs(xs[i + 1] - xs[i]) - 0.12
        zo = z0 + 0.11
        zh = min(z0 + 1.82, z1 - 0.17)
        if z1 - z0 > 2.3:
            bx(c, -0.03, (z0 + 1.90 + z1 - 0.17) / 2, w, 0.05, z1 - 0.17 - z0 - 1.90, mats.plaster if k != "b" else mats.board)
        if k == "w":
            bx(c, -0.03, (zo + zh) / 2, w, 0.05, zh - zo, mats.plaster)
        elif k == "c":
            bx(c, -0.03, (zo + zh) / 2, w, 0.05, zh - zo, mats.clay)
        elif k == "b":
            bx(c, -0.02, (zo + zh) / 2, w, 0.05, zh - zo, mats.board)
        elif k in ("s", "g", "h"):
            lo = zo + (0.36 if k == "s" else 0.05 if k == "g" else 0.85)
            if k == "s":
                bx(c, -0.03, (zo + lo) / 2, w, 0.04, lo - zo, mats.planks)
            if k == "h":
                bx(c, -0.03, (zo + lo) / 2, w, 0.05, lo - zo, mats.board)
            q = [P(c - w / 2, -0.05, lo), P(c + w / 2, -0.05, lo), P(c + w / 2, -0.05, zh), P(c - w / 2, -0.05, zh)]
            if (side > 0) == (axis == "x"):
                q = q[::-1]
            W.quad(*q, mats.shoji if k == "s" else mats.glass)
            fr = mats.post if k == "s" else (mats.alu if glassy else mats.post)
            for z in (lo + 0.02, zh - 0.02):
                bx(c, -0.02, z, w, 0.04, 0.045, fr)
            for u in (c - w / 2 + 0.02, c + w / 2 - 0.02, c):
                bx(u, -0.02, (lo + zh) / 2, 0.04, 0.04, zh - lo, fr)
            if k == "s":
                for u in np.linspace(c - w / 2, c + w / 2, 7)[1:-1]:
                    bx(u, -0.035, (lo + zh) / 2, 0.012, 0.018, zh - lo, fr)
                for z in np.linspace(lo, zh, 8)[1:-1]:
                    bx(c, -0.035, z, w, 0.018, 0.012, fr)


def thatch_house(mats, a=8.2, b=4.6, seed=0, front="sssssggs"):
    M, W = Mesh(), Mesh()
    z0, z1 = 0.55, 3.35
    M.box((0, 0, 0.14), (2 * a + 0.5, 2 * b + 0.5, 0.5), mats.stone)
    M.box((0, 0, 0.45), (2 * a - 0.1, 2 * b - 0.1, 0.2), mats.dark)
    M.box((0, 0, 2.0), (2 * a - 0.35, 2 * b - 0.35, 2.7), mats.dark)
    bays(M, W, mats, -a, a, -b, z0, z1, -1, front + "sscbb" if len(front) < 12 else front)
    bays(M, W, mats, -a, a, b, z0, z1, 1, "bbcbhbcbb")
    bays(M, W, mats, -b, b, -a, z0, z1, -1, "cbhbc", axis="y")
    bays(M, W, mats, -b, b, a, z0, z1, 1, "bchbb", axis="y")
    x0, x1 = -a + 0.1, a - 4.2
    for k in range(4):
        M.box(((x0 + x1) / 2, -b - 0.18 - 0.27 * k, z0 - 0.03), (x1 - x0, 0.262, 0.05), mats.floor)
    M.box(((x0 + x1) / 2, -b - 1.10, z0 - 0.10), (x1 - x0, 0.06, 0.16), mats.post)
    for x in np.linspace(x0 + 0.06, x1 - 0.06, 7):
        M.box((x, -b - 1.06, (z1 + 0.2) / 2), (0.12, 0.12, z1 + 0.1), mats.post)
        M.box((x, -b - 1.06, 0.06), (0.3, 0.3, 0.16), mats.stone)
    M.beam((x0, -b - 1.06, z1 + 0.02), (x1, -b - 1.06, z1 + 0.02), 0.14, 0.16, mats.post)
    M.box((-2.0, -b - 1.65, 0.12), (1.5, 0.55, 0.30), mats.stone)
    thatch_roof(M, mats, a, b, z1 - 0.25, 5.4, a - 3.4, seed=seed)
    return M, W


def tile_house(mats, a=6.4, b=4.1, two=True):
    M, W = Mesh(), Mesh()
    z0, z1 = 0.45, 3.15
    M.box((0, 0, 0.12), (2 * a + 0.4, 2 * b + 0.4, 0.45), mats.stone)
    M.box((0, 0, 1.8), (2 * a - 0.35, 2 * b - 0.35, 2.7), mats.dark)
    bays(M, W, mats, -a, a, -b, z0, z1, -1, "gghgbwggg", glassy=True)
    bays(M, W, mats, -a, a, b, z0, z1, 1, "bhbbhbbw")
    bays(M, W, mats, -b, b, -a, z0, z1, -1, "bhbbh", axis="y")
    bays(M, W, mats, -b, b, a, z0, z1, 1, "bbhbw", axis="y")
    if two:
        k = 1.5
        z2 = 3.75
        z3 = 6.1
        for sg in (-1, 1):
            tile_slope(M, mats, (-a - 0.8, sg * (b + 0.95), z1 - 0.1), (a + 0.8, sg * (b + 0.95), z1 - 0.1), (-a - 0.1, sg * (b - k * 0.55), z2 + 0.1), (a + 0.1, sg * (b - k * 0.55), z2 + 0.1))
            M.quad((-a - 0.8, sg * (b + 0.95), z1 - 0.16), (a + 0.8, sg * (b + 0.95), z1 - 0.16), (a + 0.1, sg * (b - 0.8), z2), (-a - 0.1, sg * (b - 0.8), z2), mats.planks)
            M.beam((-a - 0.8, sg * (b + 0.93), z1 - 0.17), (a + 0.8, sg * (b + 0.93), z1 - 0.17), 0.05, 0.13, mats.post)
            tile_slope(M, mats, (sg * (a + 0.8), -b - 0.95, z1 - 0.1), (sg * (a + 0.8), b + 0.95, z1 - 0.1), (sg * (a - 0.4), -b + 0.5, z2 + 0.1), (sg * (a - 0.4), b - 0.5, z2 + 0.1))
        a2, b2 = a - 0.5, b - 0.75
        M.box((0, 0, (z2 + z3) / 2), (2 * a2 - 0.3, 2 * b2 - 0.3, z3 - z2), mats.dark)
        bays(M, W, mats, -a2, a2, -b2, z2, z3, -1, "whgghwgghw", glassy=True)
        bays(M, W, mats, -a2, a2, b2, z2, z3, 1, "wwhwwhww")
        bays(M, W, mats, -b2, b2, -a2, z2, z3, -1, "wwhww", axis="y")
        bays(M, W, mats, -b2, b2, a2, z2, z3, 1, "whwww", axis="y")
        gable_roof(M, mats, a2, b2, z3, 1.75)
        for sg in (-1, 1):
            M.add([(sg * a2, -b2, z3), (sg * a2, b2, z3), (sg * a2, 0, z3 + 1.72)], [[0, 1, 2]], mats.plaster)
    else:
        gable_roof(M, mats, a, b, z1, 2.2)
        for sg in (-1, 1):
            M.add([(sg * a, -b, z1), (sg * a, b, z1), (sg * a, 0, z1 + 2.15)], [[0, 1, 2]], mats.plaster)
    return M, W


def kura(mats):
    M, W = Mesh(), Mesh()
    a, b = 3.4, 2.5
    M.box((0, 0, 0.2), (2 * a + 0.3, 2 * b + 0.3, 0.6), mats.stone)
    M.box((0, 0, 2.7), (2 * a, 2 * b, 4.6), mats.plaster)
    M.box((0, 0, 1.15), (2 * a + 0.05, 2 * b + 0.05, 1.5), mats.board)
    M.box((0.2, -b - 0.02, 1.45), (1.5, 0.12, 2.0), mats.post)
    for sx in (-1, 1):
        M.box((sx * (a + 0.02), 0, 4.1), (0.16, 0.75, 0.85), mats.plaster)
        M.box((sx * (a + 0.09), 0, 4.1), (0.05, 0.5, 0.6), mats.dark)
        M.add([(sx * a, -b, 5.0), (sx * a, b, 5.0), (sx * a, 0, 6.35)], [[0, 1, 2]], mats.plaster)
    gable_roof(M, mats, a, b, 5.0, 1.45, 0.45, 0.6)
    return M, W


def shed(mats):
    M, W = Mesh(), Mesh()
    a, b = 3.2, 2.2
    M.box((0, 0, 1.3), (2 * a, 2 * b, 2.6), mats.board)
    M.box((-0.6, -b - 0.02, 1.0), (2.2, 0.06, 1.9), mats.dark)
    for x in np.linspace(-a, a, 5):
        for y in (-b, b):
            M.box((x, y, 1.3), (0.13, 0.13, 2.7), mats.post)
    rust = simple("rust", (0.10, 0.048, 0.030), 0.6, 0.3)
    n = 60
    xs = np.linspace(-a - 0.4, a + 0.4, n)
    prof = 0.018 * np.cos(np.arange(n) * np.pi)
    for sg in (-1, 1):
        v = np.concatenate([np.stack([xs, np.full(n, sg * (b + 0.5)), 2.45 + prof], -1), np.stack([xs, np.zeros(n), 3.45 + prof], -1)])
        i = np.arange(n - 1)
        M.add(v, np.stack([i, i + 1, n + i + 1, n + i], -1), rust)
    for sx in (-1, 1):
        M.add([(sx * a, -b, 2.6), (sx * a, b, 2.6), (sx * a, 0, 3.4)], [[0, 1, 2]], mats.board)
    return M, W


def pole(M, mats, x, y, z, h=9.5, rz=0.0, conc=None):
    ca, sa = math.cos(rz), math.sin(rz)
    M.tube([(x, y, z - 0.3), (x, y, z + h)], [0.15, 0.10], conc, 12)
    pts = []
    for dz, L in ((0.35, 0.9), (0.95, 0.75)):
        M.beam((x - ca * L, y - sa * L, z + h - dz), (x + ca * L, y + sa * L, z + h - dz), 0.08, 0.08, mats.alu)
        for s in (-0.85, -0.3, 0.85):
            px, py = x + ca * L * s, y + sa * L * s
            M.tube([(px, py, z + h - dz + 0.03), (px, py, z + h - dz + 0.22)], [0.05, 0.03], mats.plaster, 8)
            pts.append((px, py, z + h - dz + 0.22))
    M.tube([(x + 0.32 * ca, y + 0.32 * sa, z + h - 2.6), (x + 0.32 * ca, y + 0.32 * sa, z + h - 1.7)], 0.24, mats.alu, 14)
    pts.append((x, y, z + h - 3.1))
    return pts


def wire(M, a, b, mat, sag=0.35, r=0.013):
    t = np.linspace(0, 1, 14)
    a, b = np.asarray(a), np.asarray(b)
    p = a[None] + (b - a)[None] * t[:, None]
    p[:, 2] -= sag * 4 * t * (1 - t)
    M.tube(p, r, mat, 4)
