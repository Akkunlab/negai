import math

import bpy
import numpy as np

import kit
import land
import plants
import props
import robot
import town
import valley as VL
import village
from kit import Mesh


def lathe(M, prof, x, y, z, mat, k=40):
    r = np.array([p[0] for p in prof])
    h = np.array([p[1] for p in prof])
    a = np.arange(k) / k * 2 * np.pi
    n = len(prof)
    V = np.stack([x + r[:, None] * np.cos(a), y + r[:, None] * np.sin(a), np.repeat(z + h[:, None], k, 1)], -1).reshape(-1, 3)
    i = np.arange(n - 1)[:, None] * k
    j = np.arange(k)[None]
    M.add(V, np.stack([i + j, i + (j + 1) % k, i + k + (j + 1) % k, i + k + j], -1).reshape(-1, 4), mat)


YUNOMI = [(0.0, 0.004), (0.022, 0.004), (0.024, 0.0), (0.027, 0.0), (0.028, 0.006), (0.034, 0.012), (0.037, 0.03), (0.038, 0.06), (0.0385, 0.078), (0.0372, 0.080), (0.0358, 0.078), (0.035, 0.06), (0.034, 0.03), (0.030, 0.014), (0.0, 0.010)]


def m_glaze(name, base, rim):
    m, t, out = kit.material(name)
    if t:
        ob = t.n("ShaderNodeTexCoord").outputs["Object"]
        n = t.noise(ob, 34, 5, 0.6)
        c = t.mix(t.smap(n, 0.35, 0.7), base, rim)
        kit.bsdf(t, out, color=c, rough=0.22, spec=0.6, normal=kit.bump(t, t.noise(ob, 90, 3), 0.15, 0.002))
    return m


def build(c, q):
    A = VL.Valley(c["season"], L=land.Land(calm=True), cam=(0, 0), snow=c.get("snow", 0), q=q, hc=1.72, az=0, fov=c["fov"], pitch=c["pitch"], glow=c.get("vglow", 0), paddy=c.get("paddy"), flooded=c.get("flooded"), neo=c.get("neo", 0), sakura=c.get("sakura", 0))
    L = A.L
    g0 = float(L.shape(np.array([0.0]), np.array([4.0]))[0])
    L.pads.append((0.0, 0.0, g0 - 0.1, 5.6))
    A.z = g0 + 0.62 + 1.12
    A.camobj.location = (0.0, -1.05, A.z)
    A.ground(1900)
    A.fields()
    A.banks(260, 0.40)
    A.forest()
    A.yard_trees()
    if c.get("neo"):
        A.modern(c.get("lit", 0) * 1.2)
        A.m = village.Mats(glow=0, snow=0)
    else:
        A.houses()
        A.poles()
    m = A.m
    f = g0 + 0.62
    M, W = Mesh(), Mesh()
    tat = kit.pbr("tatami", "tatami_mat", 1.82, val=c.get("tval", 0.95), sat=0.9)
    heri = kit.simple("heri", (0.018, 0.022, 0.016), 0.8)
    for ix in range(-3, 3):
        for iy in range(-3, 1):
            x, y = ix * 0.91 * 2 + 0.91 + (0.91 if iy % 2 else 0), iy * 0.91 + 2.35 - 0.455
            M.box((x, y, f - 0.03), (1.815, 0.905, 0.06), tat)
            for s in (-1, 1):
                M.box((x, y + s * 0.4375, f + 0.0012), (1.815, 0.030, 0.0024), heri)
    yo = 2.40
    dark = kit.pbr("oldwood", "weathered_brown_planks", 1.4, tint=(0.34, 0.27, 0.22), val=0.62, sat=0.7, rmul=0.7)
    boards = kit.pbr("eng_boards", "wood_floor_worn", 1.8, tint=(0.62, 0.50, 0.40), val=0.62, sat=0.75, rmul=0.55, rot=math.pi / 2, coat=0.25)
    M.box((0, yo, f - 0.01), (9, 0.12, 0.075), dark)
    M.box((0, yo, f + 1.80), (9, 0.12, 0.06), dark)
    M.box((0, yo, f + 1.93), (9, 0.13, 0.20), dark)
    M.box((0, yo + 0.01, f + 2.42), (9, 0.06, 0.80), m.plaster)
    for x in (-1.88, 1.88, -3.7, 3.7):
        M.box((x, yo, f + 1.2), (0.125, 0.135, 3.0), dark)
    for sx in (-1, 1):
        for k, (x0, dy) in enumerate(((sx * 2.18, -0.022), (sx * 2.10, 0.022))):
            w, h = 0.90, 1.77
            y = yo + dy
            for u in (-w / 2, w / 2):
                M.box((x0 + sx * 0.0 + u, y, f + 0.03 + h / 2), (0.034, 0.028, h), dark)
            for z in (0.03, 0.42, h - 0.01):
                M.box((x0, y, f + z + 0.02), (w, 0.028, 0.036), dark)
            M.box((x0, y, f + 0.24), (w, 0.010, 0.36), m.planks)
            W.quad((x0 - w / 2, y + 0.008, f + 0.45), (x0 + w / 2, y + 0.008, f + 0.45), (x0 + w / 2, y + 0.008, f + h), (x0 - w / 2, y + 0.008, f + h), shoji_paper())
            for u in np.linspace(-w / 2, w / 2, 5)[1:-1]:
                M.box((x0 + u, y - 0.004, f + 0.45 + (h - 0.45) / 2), (0.008, 0.014, h - 0.45), dark)
            for z in np.linspace(0.45, h, 8)[1:-1]:
                M.box((x0, y - 0.004, f + z), (w, 0.014, 0.008), dark)
    for i in range(11):
        M.box((0, yo + 0.13 + 0.112 * i, f - 0.035), (9, 0.109, 0.05), boards)
    ye = yo + 0.13 + 0.112 * 11
    M.box((0, ye, f - 0.10), (9, 0.05, 0.17), dark)
    for x in (-3.75, 3.75, -1.92, 1.92) if c.get("posts", 1) else ():
        M.box((x, ye - 0.05, f + 0.9), (0.115, 0.115, 3.3), dark)
    M.beam((-4.5, ye - 0.05, f + 2.26), (4.5, ye - 0.05, f + 2.26), 0.11, 0.17, dark)
    for x in np.arange(-4.4, 4.5, 0.455):
        M.beam((x, yo - 0.2, f + 2.92), (x, ye + 1.05, f + 2.06), 0.052, 0.075, dark)
    M.quad((-4.6, yo - 0.2, f + 2.97), (4.6, yo - 0.2, f + 2.97), (4.6, ye + 1.08, f + 2.11), (-4.6, ye + 1.08, f + 2.11), m.planks)
    M.beam((-4.6, ye + 1.08, f + 2.09), (4.6, ye + 1.08, f + 2.09), 0.03, 0.12, dark)
    for x in (-4.6, 4.6):
        M.box((x, 0.0, f + 1.3), (0.1, 6, 3.2), m.clay)
    M.box((0, -2.9, f + 1.3), (9.4, 0.1, 3.2), m.clay)
    M.box((0, 0.0, f + 2.72), (9.4, 6, 0.06), m.planks)
    tray = kit.pbr("tray", "hinoki_planks", 0.7, tint=(0.40, 0.26, 0.17), val=0.6, rmul=0.5, coat=0.3)
    cz = f - 0.01
    tx, ty = c.get("cups", (0.24, yo + 0.50))
    if c.get("tea", 1):
        M.box((tx, ty, cz + 0.006), (0.42, 0.27, 0.012), tray)
        for s in (-1, 1):
            M.box((tx, ty + s * 0.131, cz + 0.014), (0.42, 0.010, 0.026), tray)
            M.box((tx + s * 0.206, ty, cz + 0.014), (0.010, 0.27, 0.026), tray)
        g1 = m_glaze("glz1", (0.30, 0.36, 0.33), (0.52, 0.56, 0.50))
        g2 = m_glaze("glz2", (0.17, 0.10, 0.065), (0.42, 0.33, 0.24))
        tea = kit.simple("tea", (0.10, 0.13, 0.02), 0.03, spec=0.8)
        P = Mesh()
        for x, y, gg in ((tx - 0.085, ty - 0.02, g1), (tx + 0.075, ty + 0.03, g2)):
            lathe(P, YUNOMI, x, y, cz + 0.012, gg)
            lathe(P, [(0.0347, 0.062), (0.0, 0.0622)], x, y, cz + 0.012, tea)
        P.build("cups", smooth=True)
    if c.get("furin"):
        props.furin(c["furin"][0], ye - 0.02, f + c["furin"][1], f + 2.30)
    if c.get("suika"):
        props.suika(*c["suika"], cz)
    if c.get("pair"):
        x, y = c["pair"]
        props.zabuton(x - 0.60, y, cz, 4, "zab_ai", (0.12, 0.16, 0.27))
        props.zabuton(x + 0.60, y + 0.02, cz, -5, "zab_aka", (0.34, 0.12, 0.085))
    for i, (x, n, drop) in enumerate(c.get("kaki", ())):
        props.hoshigaki(x, ye + 0.42 + 0.03 * math.sin(i * 2.1), f + 2.18, n, drop, 40 + i)
    if c.get("cane"):
        props.cane((1.55, ye - 0.26, cz + 0.004), (1.843, ye - 0.082, f + 0.76))
    M.build("engawa")
    fl = c.get("inner", 1.0)
    if fl:
        lit = bpy.data.lights.new("inner", "AREA")
        lit.shape = "RECTANGLE"
        lit.size, lit.size_y, lit.energy, lit.color = 5.5, 1.7, 26 * fl, c.get("innerc", (0.86, 0.93, 1.0))
        lo = bpy.data.objects.new("inner", lit)
        lo.location = (-2.6, -2.2, f + 1.5)
        lo.rotation_euler = (math.radians(82), 0, math.radians(-32))
        bpy.context.scene.collection.objects.link(lo)
        lo.lightgroup = "fill"
        lo.visible_camera = lo.visible_glossy = False
    W.build("paper", lightgroup=None)
    if c.get("andon"):
        E = Mesh()
        x, y = c["andon"]
        E.box((x, y, f + 0.30), (0.21, 0.21, 0.42), kit.emission("andon", (1.0, 0.56, 0.25), c.get("alight", 1.0)))
        E.build("andon", lightgroup="prac")
        N = Mesh()
        for sx in (-1, 1):
            for sy in (-1, 1):
                N.box((x + sx * 0.112, y + sy * 0.112, f + 0.29), (0.016, 0.016, 0.58), dark)
        for z in (0.07, 0.52):
            N.box((x, y, f + z), (0.25, 0.25, 0.018), dark)
        N.build("andonf")
    S = Mesh()
    st = kit.pbr("garden_stone", "mossy_stone_wall", 1.4, val=0.8)
    S.box((0.0, ye + 0.42, g0 + 0.10), (1.25, 0.48, 0.34), st)
    S.build("kutsunugi")
    rng = np.random.default_rng(3)
    n = 5200
    p = np.stack([rng.uniform(-9, 9, n), rng.uniform(ye + 0.7, 13, n)], -1)
    p = p[(np.abs(p[:, 0]) > 0.9) | (p[:, 1] > ye + 2)]
    D = L.height(p[:, 0], p[:, 1])
    kit.scatter("gardengrass", np.concatenate([p, D["h"][:, None]], 1), plants.grass(A.S["grass"]), scale=rng.uniform(0.18, 0.42, len(p)) * (1 + 1.3 * np.clip((p[:, 1] - 7) / 5, 0, 1)), seed=8)
    if c.get("robot"):
        spot = [(c["robot"][0], c["robot"][1], 0.34), (1.95, 6.6, 0.20)]
        for i, (x, y, r) in enumerate(spot):
            a, k = rng.uniform(math.pi, 2 * math.pi, 34), rng.uniform(1.0, 1.45, 34) * r
            w = np.stack([x + np.cos(a) * k, y + np.sin(a) * k], -1)
            h = L.height(w[:, 0], w[:, 1])["h"]
            kit.scatter("tuft", np.concatenate([w, h[:, None]], 1), plants.grass(A.S["grass"]), scale=rng.uniform(0.16, 0.30, 34), seed=20 + i)
    B = [(-3.1, 6.2, 1.2), (-4.0, 7.2, 1.6), (3.3, 6.4, 1.2), (4.3, 7.4, 1.6), (-2.3, 8.0, 0.8), (2.7, 8.4, 0.85), (5.2, 6.4, 1.6), (-5.2, 6.2, 1.7), (1.5, 8.8, 0.6), (-1.2, 8.7, 0.55)]
    from house import stone_lantern

    G2, G3 = Mesh(), Mesh()
    stone_lantern(G3, 1.95, 6.6, g0 - 0.12, st, 0.62)
    G3.build("lantern")
    for i in range(6):
        x, y = 0.25 * math.sin(i * 1.3) - 0.1 * i, ye + 1.15 + i * 0.62
        a = np.arange(11) / 11 * 2 * np.pi
        r = 0.21 + 0.05 * np.sin(a * 2 + i)
        zz = float(L.height(np.array([x]), np.array([y]))["h"][0]) + 0.035
        w = np.stack([x + np.cos(a) * r * 1.2, y + np.sin(a) * r, np.full(11, zz)], -1)
        j = np.arange(11)
        G2.add(np.concatenate([w * [1, 1, 0] + [0, 0, zz - 0.2], w, [[x, y, zz + 0.006]]]), np.stack([j, (j + 1) % 11, 11 + (j + 1) % 11, 11 + j], -1), st)
        G2.add(np.concatenate([w, [[x, y, zz + 0.006]]]), np.stack([j, (j + 1) % 11, np.full(11, 11)], -1), st)
    G2.build("gardenstones")
    if c.get("robot"):
        x, y, rz = c["robot"]
        robot.build(x, y, float(L.height(np.array([x]), np.array([y]))["h"][0]) - 0.01, rz)
    hr = np.random.default_rng(12)
    for x in np.arange(-9.5, 9.6, 0.62):
        if abs(x + 0.55) > 0.75:
            B.append((x + hr.uniform(-0.12, 0.12), 10.4 + 0.35 * math.sin(x * 0.7) + hr.uniform(-0.15, 0.15), hr.uniform(0.62, 0.84)))
            B.append((x + hr.uniform(-0.2, 0.2), 11.3 + hr.uniform(-0.2, 0.2), hr.uniform(0.6, 0.85)))
    P = np.array([(x, y, 0) for x, y, _ in B], float)
    P[:, 2] = L.height(P[:, 0], P[:, 1])["h"] - 0.1
    from field import flowers

    if A.season in ("spring", "summer", "autumn"):
        n = 420
        w = np.stack([hr.uniform(-7, 7, n), hr.uniform(7.2, 10.2, n)], -1)
        w = w[L.n3.fbm(w[:, 0], w[:, 1], 2.4, 2) > 0.02]
        D = L.height(w[:, 0], w[:, 1])
        col = {"spring": [(0.82, 0.62, 0.03), (0.75, 0.42, 0.62)], "summer": [(0.80, 0.80, 0.78), (0.16, 0.20, 0.62)], "autumn": [(0.58, 0.10, 0.22), (0.80, 0.70, 0.74)]}[A.season]
        flowers("wild", np.concatenate([w, D["h"][:, None]], 1), col, 11, 0.022)
    if bpy.data.collections.get("SRC_bush"):
        kit.scatter("hedge", P, bpy.data.collections["SRC_bush"], scale=np.array([k for _, _, k in B]), seed=3)
    c["cam"] = [0.0, -1.05, A.z]
    if c.get("robot"):
        kit.split(lambda p: np.any([(p[:, 0] - x) ** 2 + (p[:, 1] - y) ** 2 < (r + 0.16) ** 2 for x, y, r in spot], axis=0), "tuft")
    cd = A.camobj.data
    if c.get("dof"):
        cd.dof.use_dof = True
        cd.dof.focus_distance, cd.dof.aperture_fstop = c["dof"]
    lay = []
    import city
    import sky

    for var, lv in zip("fr", c.get("city") or ()):
        if lv is None:
            continue

        def add(var=var, lv=lv):
            C = city.layout(L, lv, carpet=False)
            C.build("city", city.m_facade("facade_" + var, lit=c.get("lit", 0), future=C.k["fut"], frac=c.get("frac", 0.24), curtain=0.62), "prac")
            town.Town(L, lv).build("town", c.get("lit", 0), c.get("snow", 0))
            sky.layer(c["year"], var, c.get("lit", 0))

        lay.append((var, add))
    return lay


def shoji_paper():
    m, t, out = kit.material("shojipaper")
    if t:
        b = t.n("ShaderNodeBsdfDiffuse", {"Color": (0.78, 0.75, 0.68)})
        tl = t.n("ShaderNodeBsdfTranslucent", {"Color": (0.80, 0.76, 0.66)})
        mx = t.n("ShaderNodeMixShader", {"Fac": 0.5})
        t.nt.links.new(b.outputs[0], mx.inputs[1])
        t.nt.links.new(tl.outputs[0], mx.inputs[2])
        t.nt.links.new(mx.outputs[0], out.inputs[0])
    return m
