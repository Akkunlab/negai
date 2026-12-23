import math

import numpy as np

import city
import kit
import plants
from kit import Mesh

ROAD, LINE = 12.6, 23.5


def octaves(x, seed, spans):
    rng = np.random.default_rng(seed)
    out = np.zeros_like(x)
    for s, a in spans:
        g = np.arange(x.min() - s, x.max() + 2 * s, s)
        out += a * np.interp(x, g, rng.uniform(-1, 1, len(g)))
    return out


def ridge(name, y, h, seed, col):
    x = np.linspace(-1.1 * y, 1.1 * y, 700)
    top = h * (1 + octaves(x, seed, ((y * 0.32, 0.42), (y * 0.11, 0.24), (y * 0.035, 0.10), (y * 0.011, 0.04), (y * 0.003, 0.018))))
    t = np.linspace(0, 1, 40)[:, None]
    X = np.repeat(x[None], 40, 0)
    Y = y + t * y * 0.16 + 60 * np.sin(x / 210)[None] * t
    Z = top[None] * np.sin(t * np.pi / 2) ** 1.2 * (1 + 0.05 * octaves(X.ravel() + 900 * np.repeat(t, 700), seed + 1, ((130, 1.0),)).reshape(X.shape)) - 4
    kit.grid_mesh(name, X, Y, Z, mat=kit.simple(name, col, 1.0))


def shaft(C, M, x, y, w, d, z0, h, bid, rng, kit_m):
    R, U = city.City.rect, city.City.sup
    form = rng.random()
    if form < 0.42:
        z1 = h * rng.uniform(0.62, 0.86)
        k = rng.uniform(0.66, 0.84)
        C.loft(x, y, z0, [(R(w, d), 0), (R(w, d), z1 - z0)], bid)
        C.loft(x, y, z1, [(R(w * k, d * k), 0), (R(w * k, d * k), h - z1)], bid)
        tw, td = w * k, d * k
    elif form < 0.70:
        T = np.linspace(0, 1, 10)
        C.loft(x, y, z0, [(U(w * (1 - 0.22 * t**2), d * (1 - 0.22 * t**2), 0, 32, 6.0), (h - z0) * t) for t in T], bid)
        tw, td = w * 0.7, d * 0.7
    else:
        C.loft(x, y, z0, [(R(w, d), 0), (R(w, d), h - z0)], bid)
        tw, td = w, d
    for _ in range(5):
        M.box((x + rng.uniform(-0.3, 0.3) * tw, y + rng.uniform(-0.3, 0.3) * td, h + 1.4), (rng.uniform(3, 8), rng.uniform(3, 8), rng.uniform(2, 5)), kit_m)
    return tw, td


def terraces(C, M, x, y, w, d, z0, h, bid, rng, slab, green):
    C.loft(x, y, z0, [(city.City.rect(w - 3.4, d - 3.4), 0), (city.City.rect(w - 3.4, d - 3.4), h - z0)], bid)
    for z in np.arange(z0, h + 0.1, 3.9):
        a, b = w + rng.uniform(-1.2, 1.2), d + rng.uniform(-1.2, 1.2)
        M.box((x, y, z), (a, b, 0.34), slab)
        n = int((a + b) * 1.5)
        t = rng.uniform(0, 2 * (a + b), n)
        e = 0.55
        px = np.where(t < a, t - a / 2, np.where(t < a + b, a / 2 - e, np.where(t < 2 * a + b, a / 2 - (t - a - b), -a / 2 + e)))
        py = np.where(t < a, -b / 2 + e, np.where(t < a + b, t - a - b / 2, np.where(t < 2 * a + b, b / 2 - e, b / 2 - (t - 2 * a - b))))
        green.append(np.stack([x + px, y + py, np.full(n, z + 0.2)], -1)[rng.random(n) < 0.72])


def build(c, q):
    H = c.get("height", 44.0)
    kit.camera((c.get("cx", -5.0), 0, H), c.get("az", 0.0), c["pitch"], c["fov"], near=0.5, far=9e4)
    rng = np.random.default_rng(c.get("seed", 3))
    lit = c.get("lit", 1)
    A, B, D, P = (city.City() for _ in range(4))
    M, E = Mesh(), Mesh()
    roofs, slab = kit.simple("roofkit", (0.23, 0.23, 0.235), 0.7), kit.simple("dslab", (0.46, 0.45, 0.43), 0.6)
    green = []
    for s in (-1, 1):
        y, i = (-14.0 if s < 0 else 6.0), 0
        while y < 3100:
            d, w = rng.uniform(30, 52), rng.uniform(30, 46)
            h = rng.uniform(66, 150) if y < 420 else rng.uniform(80, 210) + min(y, 1500) * 0.07 * rng.random()
            low = y > 60 and rng.random() < 0.20
            if low:
                h = rng.uniform(24, 36)
            x, bid, ph = s * (LINE + w / 2), rng.random(), rng.uniform(8.5, 13.5)
            P.loft(x - s * 0.8, y + d / 2, -1, [(city.City.rect(w + 1.6, d), 0), (city.City.rect(w + 1.6, d), ph + 1)], bid)
            M.box((x - s * 1.4, y + d / 2, ph + 0.25), (w + 3.6, d + 0.6, 0.5), slab)
            if y < 700 and (i % 4 == 2 or low):
                terraces(D, M, x, y + d / 2, w, d - 3, ph + 0.5, h, bid, rng, slab, green)
            else:
                shaft((A, B, D)[int(rng.choice(3, p=[0.48, 0.30, 0.22]))], M, x, y + d / 2, w, d - 1.5, ph, h, bid, rng, roofs)
            y += d + (rng.uniform(13, 17) if rng.random() < 0.28 else rng.uniform(1.0, 3.0))
            i += 1
        for off, top in ((78, 250), (140, 330), (215, 380), (320, 300), (450, 240), (640, 200)):
            y = 90.0 + off * 0.9
            while y < 4200:
                d, w = rng.uniform(34, 60), rng.uniform(34, 54)
                h = rng.uniform(0.28, 1.0) * top * (0.75 + 0.25 * math.exp(-(((y - 1500) / 900) ** 2)))
                shaft((A, B, D)[int(rng.choice(3, p=[0.5, 0.3, 0.2]))], M, s * (LINE + off + rng.uniform(-8, 8)), y, w, d, 0, h, rng.random(), rng, roofs)
                y += d + rng.uniform(8, 60)
    for y, z in ((352.0, 57.0), (905.0, 88.0)):
        A.loft(0, y, z, [(city.City.rect(2 * LINE + 4, 8), 0), (city.City.rect(2 * LINE + 4, 8), 4.6)], 0.31)
        for k in (-0.2, 4.8):
            M.box((0, y, z + k), (2 * LINE + 4, 9.4, 0.45), slab)
    A.build("dt_a", city.m_glass("dt_glass", 0.42 * lit, 1.5, 3.9, 0.64, 0.055, 0.95, 0.62, (0.07, 0.072, 0.078)), "prac")
    B.build("dt_b", city.m_glass("dt_stone", 0.42 * lit, 2.6, 3.6, 0.55, 0.34, 0.66, 0.35, (0.34, 0.315, 0.285)), "prac")
    D.build("dt_c", city.m_glass("dt_clear", 0.50 * lit, 2.0, 3.9, 0.70, 0.04, 0.93, 0.50, (0.12, 0.115, 0.11)), "prac")
    P.build("dt_p", city.m_glass("dt_shop", 1.05 * lit, 2.4, 4.6, 0.94, 0.06, 0.90, 0.30, (0.06, 0.058, 0.055)), "prac")
    for C, k in ((A, "a"), (B, "b")):
        C.beacons("dt_beacon_" + k, 0.5 * lit, 1.5, 150)
    G = np.concatenate(green)
    kit.scatter("dt_green", G, plants.shrub("spring"), scale=rng.uniform(0.6, 1.5, len(G)), tint=np.clip(rng.normal(0.45, 0.25, len(G)), 0, 1), seed=5)

    asp = kit.pbr("asph", "asphalt_02", 5.0, val=0.50, rmul=0.42)
    side = kit.pbr("dwalk", "grey_stone_path", 3.0, val=0.62, sat=0.5, rmul=0.7)
    base = kit.simple("dbase", (0.10, 0.10, 0.10), 0.8)
    white = kit.simple("dline", (0.60, 0.60, 0.58), 0.5)
    M.quad((-9000, -300, -0.05), (9000, -300, -0.05), (9000, 9000, -0.05), (-9000, 9000, -0.05), base)
    M.quad((-ROAD, -300, 0), (ROAD, -300, 0), (ROAD, 4200, 0), (-ROAD, 4200, 0), asp)
    for s in (-1, 1):
        M.box((s * (ROAD + (LINE - ROAD) / 2 + 0.4), 1950, 0.03), (LINE - ROAD + 0.8, 4500, 0.26), side)
        M.quad((s * 12.1 - 0.08, -100, 0.008), (s * 12.1 + 0.08, -100, 0.008), (s * 12.1 + 0.08, 2000, 0.008), (s * 12.1 - 0.08, 2000, 0.008), white)
        for x in (4.1, 8.1):
            for y in np.arange(-20, 1500, 13.0):
                M.quad((s * x - 0.08, y, 0.008), (s * x + 0.08, y, 0.008), (s * x + 0.08, y + 5, 0.008), (s * x - 0.08, y + 5, 0.008), white)
    for x in (-0.16, 0.16):
        M.quad((x - 0.07, -100, 0.008), (x + 0.07, -100, 0.008), (x + 0.07, 2000, 0.008), (x - 0.07, 2000, 0.008), white)
    for y in (96.0, 268.0, 455.0, 690.0, 980.0):
        for x in np.arange(-12.0, 12.2, 0.96):
            M.quad((x - 0.24, y, 0.012), (x + 0.24, y, 0.012), (x + 0.24, y + 4.4, 0.012), (x - 0.24, y + 4.4, 0.012), white)
    pole = kit.simple("dpole", (0.06, 0.06, 0.065), 0.4, 0.6)
    head = kit.emission("dhead", (1.0, 0.80, 0.56), 30 * lit)
    for y in np.arange(16, 1500, 31.0):
        for s in (-1, 1):
            x = s * (ROAD + 0.9)
            M.tube([(x, y, 0), (x, y, 8.2)], 0.075, pole, 8)
            M.tube([(x, y, 8.2), (x - s * 2.2, y, 8.7)], 0.05, pole, 6)
            k = max(1.0, y / 420)
            E.box((x - s * 2.0, y, 8.62), (0.8 * k, 0.24 * k, 0.07 * k), head)
            if y < 700:
                kit.lamp((x - s * 2.0, y, 8.45), 190 * lit, (1.0, 0.78, 0.54), 0.2)
    red, wht = kit.emission("dtail", (1.0, 0.045, 0.02), 15 * lit), kit.emission("dhl", (1.0, 0.86, 0.66), 19 * lit)
    for s, m in ((-1, red), (1, wht)):
        for x in (2.1, 6.1, 10.1):
            y = rng.uniform(20, 50)
            while y < 2600:
                n = rng.uniform(5, 13)
                yy = np.linspace(y, y + n, 6)
                sw = 0.25 * np.sin(yy / 37 + x)
                r = np.maximum(0.05, yy * 0.00020)
                z = 0.72 if s > 0 else 0.86
                for e in (-0.68, 0.68):
                    E.tube(np.stack([s * x + sw + e, yy, np.full(6, z)], -1), r, m, 6)
                y += n + rng.uniform(9, 46) * (1 + y / 1800)
    P2 = []
    for s in (-1, 1):
        for y in np.arange(22, 1300, 8.6):
            if min(abs(y - k) for k in (98, 270, 457, 692, 982)) < 7:
                continue
            P2.append((s * (ROAD + 3.4), y + rng.uniform(-0.8, 0.8), 0.1))
            if y < 640:
                kit.lamp((s * (ROAD + 2.2), y + 1.2, 0.5), 260 * lit, (1.0, 0.84, 0.56), 0.12)
    P2 = np.array(P2)
    kit.scatter("dt_trees", P2, plants.leafy("ginkgo"), scale=rng.uniform(1.05, 1.4, len(P2)), tint=np.clip(rng.normal(0.5, 0.2, len(P2)), 0, 1), tilt=rng.normal(0, 0.03, (len(P2), 2)), seed=6)
    M.build("dt_ground")
    E.build("dt_lights", lightgroup="prac")
    ridge("dt_r1", 7200.0, 330.0, 4, (0.055, 0.060, 0.045))
    ridge("dt_r2", 10800.0, 760.0, 9, (0.060, 0.062, 0.058))
    c["cam"] = [c.get("cx", -5.0), 0, H]
    return []
