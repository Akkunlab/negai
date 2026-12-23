import math

import bpy
import numpy as np

import festival
import kit
import plants
import town
import valley as VL
from festival import lantern

HX, HY, HR = -34.0, 196.0, math.radians(-24)


def loc(u, v):
    c, s = math.cos(HR), math.sin(HR)
    return HX + c * u - s * v, HY + s * u + c * v


def euler(R):
    y = -np.arcsin(np.clip(R[:, 2, 0], -1, 1))
    x = np.arctan2(R[:, 2, 1], R[:, 2, 2])
    z = np.arctan2(R[:, 1, 0], R[:, 0, 0])
    return np.stack([x, y, z], -1)


def surface(o, mat, n, seed=0):
    me = o.data
    k = [i for i, m in enumerate(me.materials) if m and m.name == mat]
    N = len(me.polygons)
    mi, a, c, nn = np.zeros(N, np.int32), np.zeros(N, np.float32), np.zeros(N * 3, np.float32), np.zeros(N * 3, np.float32)
    me.polygons.foreach_get("material_index", mi)
    me.polygons.foreach_get("area", a)
    me.polygons.foreach_get("center", c)
    me.polygons.foreach_get("normal", nn)
    c, nn = c.reshape(-1, 3), nn.reshape(-1, 3)
    s = np.isin(mi, k)
    rng = np.random.default_rng(seed)
    i = rng.choice(np.nonzero(s)[0], n, p=a[s] / a[s].sum())
    r = np.sqrt(a[i])[:, None]
    t = np.cross(nn[i], [0, 0, 1.0])
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-6
    dn = np.cross(t, nn[i])
    dn *= np.where(dn[:, 2:] > 0, -1, 1)
    p = c[i] + t * r * rng.uniform(-0.5, 0.5, (n, 1)) + dn * r * rng.uniform(-0.5, 0.5, (n, 1))
    return p, nn[i], t, dn, rng


def straw(o, mat="thatch", n=90000, seed=0):
    p, nn, t, dn, rng = surface(o, mat, n, seed)
    z = dn + nn * rng.uniform(0.02, 0.30, (n, 1)) + t * rng.normal(0, 0.14, (n, 1))
    z /= np.linalg.norm(z, axis=1, keepdims=True)
    x = np.cross(nn, z)
    x /= np.linalg.norm(x, axis=1, keepdims=True) + 1e-6
    y = np.cross(z, x)
    R = np.stack([x, y, z], -1)
    sm = plants.m_blade("strawm", [(0, (0.070, 0.058, 0.042)), (1, (0.19, 0.16, 0.115))], trans=0.1, vary=0.55, sway=0.0)
    objs = []
    for v in range(4):
        g = np.random.default_rng(70 + v)
        M = kit.Mesh()
        k = 12
        roots = np.concatenate([g.normal(0, 0.05, (k, 2)), g.uniform(-0.05, 0.02, (k, 1))], 1)
        plants.blades(M, sm, roots, g.uniform(0.10, 0.26, k), 0.0055, 0.10, 0.05, 1, g)
        objs.append(M.build(f"straw{v}"))
    src = plants.source("SRC_straw", objs)
    ob = kit.scatter("straw_" + o.name, p, src, scale=rng.uniform(0.8, 1.3, n), seed=seed)
    ob.data.attributes["rot"].data.foreach_set("vector", euler(R).astype(np.float32).ravel())
    ob.parent = o


def stone_lantern(M, x, y, z, mat, s=1.0):
    for r0, r1, z0, z1, k in ((0.30, 0.27, 0.0, 0.16, 6), (0.12, 0.11, 0.16, 0.85, 12), (0.24, 0.28, 0.85, 1.0, 6), (0.19, 0.19, 1.0, 1.30, 6), (0.44, 0.10, 1.30, 1.58, 6), (0.08, 0.02, 1.58, 1.80, 10)):
        M.tube([(x, y, z + z0 * s), (x, y, z + z1 * s)], [r0 * s, r1 * s], mat, k)
        a = np.arange(k) / k * 2 * np.pi
        for r, zz in ((r0, z0), (r1, z1)):
            v = np.stack([x + r * s * np.cos(a), y + r * s * np.sin(a), np.full(k, z + zz * s)], -1)
            v = np.concatenate([v, [[x, y, z + zz * s]]])
            j = np.arange(k)
            M.add(v, np.stack([j, (j + 1) % k, np.full(k, k)], -1), mat)


def build(c, q):
    u, v = c.get("cam_uv", (4.5, -31.0))
    cam = loc(u, v)
    A = VL.Valley(c["season"], cam=cam, snow=c.get("snow", 0), q=q, hc=c.get("hc", 1.7), az=c.get("az", 12.0), fov=c["fov"], pitch=c["pitch"], glow=c.get("glow", 0), paddy=c.get("paddy"), flooded=c.get("flooded", False), neo=c.get("neo", 0), abandoned=c.get("abandoned", 0), sakura=c.get("sakura", 0))
    L = A.L
    A.ground(1900)
    if c.get("paddy") != "none" and not c.get("abandoned"):
        A.fields(near=c.get("near", 0))
    A.banks(260, 0.36)
    A.forest()
    A.yard_trees()
    only = c.get("only")
    A.houses(only)
    if not c.get("abandoned") and not c.get("neo") and only is None and c.get("poles", 1):
        A.poles()
    for u, v, s in c.get("kaki", ()):
        x, y = loc(u, v)
        kit.scatter(f"kaki{u}", np.array([[x, y, float(L.height(np.array([x]), np.array([y]))["h"][0]) - 0.1]]), plants.kaki(), scale=np.array([s]), rz=np.array([u]), seed=2)
    h0 = bpy.data.objects.get("thatch0")
    straw(h0, n=int(170000 * min(q, 1)))
    pz = L.pads[0][2]
    M, E = kit.Mesh(), kit.Mesh()
    rng = np.random.default_rng(5)
    st = kit.pbr("garden_stone", "mossy_stone_wall", 1.4, val=0.8)
    for i in range(15):
        x, y = loc(-2.0 + 0.5 * math.sin(i * 0.9), -5.6 - i * 0.78)
        z = float(L.height(np.array([x]), np.array([y]))["h"][0])
        a = np.arange(11) / 11 * 2 * np.pi
        r = rng.uniform(0.24, 0.36, 11)
        w = np.stack([x + np.cos(a) * r * 1.15, y + np.sin(a) * r, np.full(11, z + 0.045)], -1)
        w2 = w * [1, 1, 0] + [0, 0, z - 0.08]
        j = np.arange(11)
        M.add(np.concatenate([w2, w, [[x, y, z + 0.055]]]), np.stack([j, (j + 1) % 11, 11 + (j + 1) % 11, 11 + j], -1), st)
        M.add(np.concatenate([w, [[x, y, z + 0.055]]]), np.stack([j, (j + 1) % 11, np.full(11, 11)], -1), st)
    x, y = loc(5.2, -8.4)
    stone_lantern(M, x, y, pz, st, 1.0)
    paper = festival.m_paper("lpaper", 2.6 * c.get("lamps", 0) + 0.02)
    blk = kit.simple("lblk", (0.02, 0.018, 0.016), 0.5)
    lm = (paper, blk)
    if c.get("inn"):
        for u in (-3.3, -0.7):
            x, y = loc(u, -5.75)
            lantern(M, E, x, y, pz + 2.35, 1.7, lm)
        for u in (3.5, 5.5):
            x, y = loc(u, -5.7)
            lantern(M, E, x, y, pz + 2.4, 1.2, lm)
        kit.lamp((*loc(-2.0, -6.6), pz + 2.2), 55 * c["lamps"], (1.0, 0.58, 0.28), 0.2)
    if c.get("festival"):
        festival.build(M, E, A.m, loc, L, c["lamps"], rng)
    if M.v:
        M.build("garden")
    if E.v:
        E.build("garden_e", lightgroup="prac")
    if c.get("abandoned"):
        overgrow(A, h0)
    if c.get("mega"):
        import city

        g = np.random.default_rng(8)
        az, gap = c.get("az", 12), c.get("gap", 6.0)
        Cs = [city.City(), city.City()]
        for i in range(c["mega"]):
            a, d = g.uniform(-62, 62), g.uniform(150, 1500)
            ww, hh = g.uniform(26, 52), g.uniform(120, 420) * (0.5 + d / 900)
            if abs(a - gap) < 3.6 + math.degrees(1.25 * ww / d) or (abs(a) < 9 and d < 420):
                continue
            x, y = cam[0] + math.sin(math.radians(a + az)) * d, cam[1] + math.cos(math.radians(a + az)) * d
            z = float(L.height(np.array([x]), np.array([y]))["h"][0])
            Cs[int(g.random() < 0.36)].tower(x, y, z - 30, ww, hh, g.uniform(0, 3), g.random(), int(g.choice([0, 1, 1, 2, 3])), g)
        n = c.get("lit", 0)
        for k, C in enumerate(Cs):
            m = city.m_glass("mega_glass", n, 1.55, 3.9, 0.40) if k == 0 else city.m_glass("mega_stone", n, 2.7, 3.6, 0.44, 0.36, 0.66, 0.4, (0.36, 0.345, 0.325))
            C.build(f"mega{k}", m, "prac")
    c["cam"] = [A.cam[0], A.cam[1], A.z]
    if c.get("dof"):
        cd = A.camobj.data
        cd.dof.use_dof = True
        cd.dof.focus_distance, cd.dof.aperture_fstop = c["dof"]
    lay = []
    if c.get("city"):
        import city
        import sky

        for var, lv in zip("fr", c["city"]):
            if lv is None:
                continue

            def add(var=var, lv=lv):
                C = city.layout(L, lv, carpet=False)
                C.build("city", city.m_facade("facade_" + var, lit=c.get("lit", 0), future=C.k["fut"], frac=c.get("frac", 0.24), curtain=0.62), "prac")
                town.Town(L, lv).build("town", c.get("lit", 0))
                if c["year"] >= 2036:
                    sky.layer(c["year"], var, c.get("lit", 0))

            lay.append((var, add))
    return lay


def overgrow(A, h0):
    L = A.L
    rng = np.random.default_rng(17)
    p, nn, _, _, g = surface(h0, "thatch", 5200, 3)
    keep = (nn[:, 2] > 0.25) & (g.random(len(p)) < 0.75)
    c, s = math.cos(HR), math.sin(HR)
    pz = L.pads[0][2]
    P = p[keep]
    W = np.stack([HX + c * P[:, 0] - s * P[:, 1], HY + s * P[:, 0] + c * P[:, 1], P[:, 2] + pz + 0.02], -1)
    gr = plants.grass("summer")
    kit.scatter("roofgrass", W, gr, scale=g.uniform(0.35, 1.25, len(W)), seed=4)
    fern = plants.restyle(plants.load("fern_02", [f"fern_02_{k}" for k in "abcd"]), sat=0.9, val=0.8, vary=0.3)
    fs = plants.source("SRC_fern", fern)
    j = g.random(len(W)) < 0.10
    kit.scatter("rooffern", W[j], fs, scale=g.uniform(0.6, 1.5, int(j.sum())), seed=5)
    sh = plants.restyle(plants.load("shrub_02", [f"shrub_02_{k}_LOD0" for k in "abcd"]), sat=0.9, val=0.7, vary=0.3, suffix="_o")
    ss = plants.source("SRC_shrubO", sh)
    n = 1500
    a, r = rng.uniform(0, 2 * np.pi, n), 34 * np.sqrt(rng.uniform(0, 1, n))
    X = np.stack([HX + np.cos(a) * r, HY - 6 + np.sin(a) * r], -1)
    u = (X[:, 0] - HX) * c + (X[:, 1] - HY) * s
    v = -(X[:, 0] - HX) * s + (X[:, 1] - HY) * c
    out = (np.abs(u) > 8.6) | (np.abs(v) > 5.0)
    lane = (np.abs(u + 1.0) < 1.3) & (v < 0) & (v > -20)
    X = X[out & ~lane]
    D = L.height(X[:, 0], X[:, 1])
    Q = np.concatenate([X, D["h"][:, None] - 0.05], 1)
    kit.scatter("ovshrub", Q[:700], ss, scale=rng.uniform(0.7, 1.9, min(700, len(Q))), seed=7)
    kit.scatter("ovfern", Q[700:], fs, scale=rng.uniform(0.9, 2.0, len(Q) - 700), seed=8)
    n = 9000
    a, r = rng.uniform(0, 2 * np.pi, n), 40 * np.sqrt(rng.uniform(0, 1, n))
    X = np.stack([HX + np.cos(a) * r, HY - 8 + np.sin(a) * r], -1)
    u = (X[:, 0] - HX) * c + (X[:, 1] - HY) * s
    v = -(X[:, 0] - HX) * s + (X[:, 1] - HY) * c
    X = X[(np.abs(u) > 8.2) | (np.abs(v) > 4.6)]
    D = L.height(X[:, 0], X[:, 1])
    kit.scatter("ovgrass", np.concatenate([X, D["h"][:, None]], 1), gr, scale=rng.uniform(0.9, 2.3, len(X)), seed=9)
    tr = [(-10.5, 3.0, 2.4), (9.8, 5.5, 2.9), (-7.5, 7.5, 3.1), (3.5, 8.2, 2.7), (12.5, -3.5, 2.2), (-14.5, -4.0, 2.6), (17, 9, 3.3), (-19, 8, 3.3), (1, 13, 3.4)]
    P = np.array([(*loc(a, b), 0) for a, b, _ in tr])
    P[:, 2] = L.height(P[:, 0], P[:, 1])["h"] - 0.3
    kit.scatter("ovtree", P, bpy.data.collections["SRC_broad"], scale=np.array([k for _, _, k in tr]) * 1.15, seed=12)
