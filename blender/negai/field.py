import math

import bpy
import numpy as np
from mathutils import Matrix

import kit
import mirror
import plants
import valley as VL
from festival import lantern, m_paper


def andon(M, E, x, y, z, mats, s=1.0):
    E.box((x, y, z + 0.33 * s), (0.15 * s, 0.15 * s, 0.24 * s), mats[0])
    for sx in (-1, 1):
        for sy in (-1, 1):
            M.box((x + sx * 0.082 * s, y + sy * 0.082 * s, z + 0.22 * s), (0.013 * s, 0.013 * s, 0.50 * s), mats[1])
    M.box((x, y, z + 0.475 * s), (0.215 * s, 0.215 * s, 0.022 * s), mats[1])
    M.box((x, y, z + 0.205 * s), (0.18 * s, 0.18 * s, 0.014 * s), mats[1])


def flowers(name, P, cols, seed, size=0.016):
    rng = np.random.default_rng(seed)
    objs = []
    for i, c in enumerate(cols):
        m = kit.simple(f"wild{i}", c, 0.6)
        st = kit.simple("wildstem", (0.05, 0.10, 0.02), 0.6)
        M = kit.Mesh()
        for _ in range(5):
            x, y = rng.normal(0, 0.06, 2)
            h = rng.uniform(0.16, 0.34)
            M.tube([(x * 0.5, y * 0.5, 0), (x, y, h)], 0.0014, st, 4)
            for k in range(4 if i == 0 else 7):
                a = k / (4 if i == 0 else 7) * 2 * np.pi
                q = np.array([math.cos(a), math.sin(a), 0.35]) * size
                t = np.array([-math.sin(a), math.cos(a), 0]) * size * 0.45
                b = np.array([x, y, h])
                M.add([b - t * 0.3, b + t * 0.3, b + q + t, b + q - t], [[0, 1, 2, 3]], m)
        objs.append(M.build(f"wild{seed}{i}"))
    kit.scatter(name, P, plants.source("SRC_" + name, objs), scale=rng.uniform(0.8, 1.4, len(P)), seed=seed)


def build(c, q):
    cx, cy = mirror.CAM
    L = mirror.Mirror()
    A = VL.Valley(c["season"], L=L, cam=(cx, cy), snow=0, q=q, hc=0, az=c.get("az", 0), fov=c["fov"], pitch=c["pitch"], glow=c.get("glow", 0), paddy="none", flooded=True, sakura=1, zcam=L.w0 + c.get("hc", 1.55))
    tx, ty = cx + mirror.TREE[0], cy + mirror.TREE[1]
    tz = float(L.height(np.array([tx]), np.array([ty]))["h"][0])
    A.ground(2100)
    A.banks(230, 0.27)
    A.forest()
    A.yard_trees()
    A.houses()
    b, tr, pts, mat = plants.sakura(clusters=int(190000 * c.get("bloom", 1.0)), far=False, q=0.58, seed=2)
    S = c.get("tscale", 0.80)
    T = Matrix.Translation((tx, ty, tz - 0.08)) @ Matrix.Rotation(math.radians(c.get("trot", 40)), 4, "Z") @ Matrix.Scale(S, 4)
    for o in (b, tr):
        if not o.users_collection:
            bpy.context.scene.collection.objects.link(o)
        o.matrix_world = T
    src = plants.source("SRC_bl", [plants.blossom(np.random.default_rng(i), 9, 0.024, 0.065, mat).build(f"bl{i}") for i in range(7)])
    rng = np.random.default_rng(0)
    n = len(pts)
    P = np.asarray(pts) @ np.array(T.to_3x3()).T + np.array(T.translation)
    print("tree top", P[:, 2].max() - tz, "spread", np.ptp(P[:, 0]))
    kit.scatter("bl", P + rng.normal(0, 0.034, (n, 3)), src, scale=rng.uniform(0.75, 1.35, n), tilt=rng.uniform(-3, 3, (n, 2)), seed=5)
    pet = kit.Mesh()
    pet.add([(-0.008, 0, 0), (0.008, 0, 0), (0.007, 0.015, 0.002), (-0.007, 0.015, 0.002)], [[0, 1, 2, 3]], mat)
    ps = plants.source("SRC_petal", [pet.build("petal1")])
    n = 96000
    a, r = rng.uniform(0, 2 * np.pi, n), 8.5 * np.sqrt(rng.uniform(0, 1, n)) * rng.uniform(0.5, 1.7, n)
    p = np.stack([tx + np.cos(a) * r - 1.0, ty + np.sin(a) * r - 1.5], -1)
    D = L.height(p[:, 0], p[:, 1])
    wet = D["paddy"] > 0.5
    drift = L.n3.fbm(p[:, 0], p[:, 1] * 0.7, 3.2, 3) > -0.05
    z = np.where(wet, L.w0 + 0.003, D["h"] + 0.03 + 0.17 * rng.random(n) ** 1.4)
    k = np.where(wet, drift & (rng.random(n) < 0.34), rng.random(n) < np.clip(1.25 - r / 11.0, 0.12, 1))
    kit.scatter("petals", np.concatenate([p, z[:, None]], 1)[k], ps, scale=rng.uniform(0.8, 1.5, int(k.sum())), tilt=rng.normal(0, 0.22, (int(k.sum()), 2)) * np.where(wet[k], 0.12, 1)[:, None], seed=6)
    n = int(5200 * q)
    w = L.pp[rng.integers(0, len(L.pp), n)] + rng.normal(0, 0.26, (n, 2)) + [cx, cy]
    w = w[np.hypot(w[:, 0] - cx, w[:, 1] - cy) < 60]
    D = L.height(w[:, 0], w[:, 1])
    k = D["paddy"] < 0.05
    flowers("wild", np.concatenate([w, D["h"][:, None]], 1)[k], [(0.82, 0.62, 0.03), (0.80, 0.80, 0.78)], 11)
    if c.get("lamps"):
        M, E = kit.Mesh(), kit.Mesh()
        paper = m_paper("lpaper", 3.2 * c["lamps"])
        box = kit.emission("andon", (1.0, 0.50, 0.19), 3.0 * c["lamps"])
        blk = kit.simple("lblk", (0.02, 0.018, 0.016), 0.5)
        rng = np.random.default_rng(4)
        for i in range(c.get("nlamp", 11)):
            a = i / c.get("nlamp", 11) * 2 * np.pi + rng.uniform(-0.2, 0.2)
            r = rng.uniform(1.7, 4.4)
            x, y = tx + math.cos(a) * r, ty + math.sin(a) * r * 0.85
            z = tz + rng.uniform(2.5, 4.4)
            lantern(M, E, x, y, z, rng.uniform(1.0, 1.4), (paper, blk))
            M.tube([(x, y, z + 0.2), (x, y, z + rng.uniform(0.9, 1.9))], 0.004, blk, 4)
        w, path = mirror.PATHS[0]
        s = mirror.land.spline(path, 400)
        for i, u in enumerate(np.linspace(0.40, 0.86, 6)):
            x, y = s[int(u * 399)] + [0.42 if i % 2 else -0.42, 0] + [cx, cy]
            z = float(L.height(np.array([x]), np.array([y]))["h"][0])
            andon(M, E, x, y, z - 0.02, (box, blk), 0.95)
            kit.lamp((x, y, z + 0.62), 1.5 * c["lamps"], (1.0, 0.56, 0.26), 0.05)
        M.build("lamps_m")
        E.build("lamps_e", lightgroup="prac")
        for dx, dy, h, p in ((-3.0, -3.1, 0.5, 330), (3.2, -2.5, 0.5, 330), (0.4, 3.0, 0.5, 220), (-0.8, -1.0, 3.3, 210), (1.9, 0.2, 3.5, 210)):
            kit.lamp((tx + dx, ty + dy, tz + h), p * c["lamps"], (1.0, 0.76, 0.60), 0.16).visible_glossy = False
    c["cam"] = [cx, cy, A.z]
    if c.get("dof"):
        cd = A.camobj.data
        cd.dof.use_dof = True
        cd.dof.focus_distance, cd.dof.aperture_fstop = c["dof"]
    c["tree_at"] = [tx, ty, tz]
    c["water"] = L.w0
    if c.get("discs"):
        import sky

        for i, (x, y, z, R, n, h) in enumerate(c["discs"]):
            sky.disc(x, y, z, R, c.get("lit", 0), seed=i + 1, towers=n, hmax=h, name=f"disc{i}")
    lay = []
    if c.get("city"):
        import city
        import sky
        import town

        for var, lv in zip("fr", c["city"]):
            if lv is None:
                continue

            def add(var=var, lv=lv):
                C = city.layout(L, lv, carpet=False)
                C.build("city", city.m_facade("facade_" + var, lit=c.get("lit", 0), future=C.k["fut"], frac=c.get("frac", 0.24), curtain=0.62), "prac")
                town.Town(L, lv).build("town", c.get("lit", 0))
                if c["year"] >= 2036 and not c.get("discs"):
                    sky.layer(c["year"], var, c.get("lit", 0))

            lay.append((var, add))
    return lay
