import math
import os

import bpy
import numpy as np

import kit
import land
from kit import Mesh


def vol3(shape, cells, seed):
    from scipy.ndimage import zoom

    rng = np.random.default_rng(seed)
    g = rng.uniform(-1, 1, cells).astype(np.float32)
    z = zoom(g, [(s + 0.0) / c for s, c in zip(shape, cells)], order=2, mode="grid-wrap", grid_mode=True)
    return z[: shape[0], : shape[1], : shape[2]]


def tops(nx, ny, vx, seed, amp=1.0):
    rng = np.random.default_rng(seed)
    N = land.Noise(seed + 9)
    X, Y = np.meshgrid(np.arange(nx) * vx, np.arange(ny) * vx, indexing="ij")
    base = 150 * N.fbm(X, Y, 3300, 3) + 60 * N.fbm(X + 4000, Y, 900, 2)
    h = base.astype(np.float32)
    dens = N.fbm(X + 900, Y + 500, 2100, 3)
    for r0, r1, n in ((190, 330, 520), (90, 180, 2600), (42, 88, 9000), (22, 42, 16000)):
        n = int(n * (nx * vx) * (ny * vx) / 1.0e8)
        for _ in range(n):
            i, j = rng.integers(0, nx), rng.integers(0, ny)
            if rng.random() > 0.35 + 0.9 * max(dens[i, j] + 0.25, 0):
                continue
            r = rng.uniform(r0, r1) * amp
            k = int(r / vx) + 1
            a0, a1, b0, b1 = max(i - k, 0), min(i + k + 1, nx), max(j - k, 0), min(j + k + 1, ny)
            dx = (np.arange(a0, a1) - i)[:, None] * vx
            dy = (np.arange(b0, b1) - j)[None] * vx
            q = r * r - dx * dx - dy * dy
            zc = min(h[i, j], 190) - 0.55 * r
            np.maximum(h[a0:a1, b0:b1], np.where(q > 0, zc + np.sqrt(np.maximum(q, 0)), -1e9), out=h[a0:a1, b0:b1])
    return h


def cloud_volume(name, size=(11000, 13000, 760), vx=14.0, seed=2, dens=0.020, origin=(-5500, 60, -560), amp=1.0, holes=0.0):
    import pyopenvdb as vdb

    d = os.path.join(kit.BUILD, "vdb")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{name}_{vx:.0f}.vdb")
    nx, ny, nz = (int(s / vx) for s in size)
    if not os.path.exists(p):
        h = tops(nx, ny, vx, seed, amp) + 560 - 210
        z = (np.arange(nz) + 0.5) * vx
        n1 = vol3((nx, ny, nz), (nx // 7, ny // 7, max(nz // 7, 2)), seed)
        n2 = vol3((nx, ny, nz), (nx // 3, ny // 3, max(nz // 3, 2)), seed + 1)
        e = (h[..., None] - z[None, None]) + 26 * n1 + 13 * n2
        a = np.clip(e / 34.0, 0, 1)
        a = a * a * (3 - 2 * a)
        if holes:
            N = land.Noise(seed + 40)
            X, Y = np.meshgrid(np.arange(nx) * vx, np.arange(ny) * vx, indexing="ij")
            m = land.sstep(N.fbm(X, Y, 2600, 3), holes, holes + 0.16)
            a = a * m[..., None]
        a[a < 0.01] = 0
        g = vdb.FloatGrid()
        g.copyFromArray(a.astype(np.float32))
        g.transform = vdb.createLinearTransform(vx)
        g.name = "density"
        g.saveFloatAsHalf = True
        vdb.write(p, grids=[g])
    v = bpy.data.volumes.new(name)
    v.filepath = p
    o = bpy.data.objects.new(name, v)
    o.location = origin
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new("cloudmat")
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = kit.Tree(m.node_tree)
    out = t.n("ShaderNodeOutputMaterial")
    b = t.n("ShaderNodeVolumePrincipled", {"Color": (0.995, 0.995, 0.997), "Density": dens, "Anisotropy": 0.62})
    b.inputs["Density Attribute"].default_value = "density"
    t.nt.links.new(b.outputs[0], out.inputs["Volume"])
    v.materials.append(m)
    v.render.space = "WORLD"
    v.render.step_size = 0
    return o


def room(c):
    M, G = Mesh(), Mesh()
    fl = kit.pbr("sfloor", "concrete_wall_008", 3.0, val=0.55, sat=0.4, rmul=0.32, coat=0.5)
    wl = kit.simple("swall", (0.36, 0.36, 0.37), 0.6)
    fr = kit.simple("sframe", (0.05, 0.052, 0.056), 0.35, 0.8)
    W, D, H = 7.4, 5.2, 3.9
    M.box((0, D / 2 - 1.5, -0.05), (2 * W, D + 5, 0.1), fl)
    M.box((0, D / 2 - 1.5, H + 0.05), (2 * W, D + 5, 0.1), wl)
    for s in (-1, 1):
        M.box((s * W, D / 2 - 1.5, H / 2), (0.1, D + 5, H), wl)
    M.box((0, -3.0, H / 2), (2 * W, 0.1, H), wl)
    y = D
    n = c.get("mull", 5)
    for i in range(n + 1):
        x = -W + 2 * W * i / n
        M.box((x, y, H / 2), (0.075, 0.16, H), fr)
    for z in (0.04, H - 0.05):
        M.box((0, y, z), (2 * W, 0.16, 0.10), fr)
    M.box((0, y + 0.55, -0.12), (2 * W, 1.0, 0.18), wl)
    gl, t, out = kit.material("sglass")
    if t:
        g = t.n("ShaderNodeBsdfGlossy", {"Color": (1, 1, 1), "Roughness": 0.0})
        tr = t.n("ShaderNodeBsdfTransparent", {"Color": (0.94, 0.97, 0.98)})
        f = t.n("ShaderNodeFresnel", {"IOR": 1.35})
        mx = t.n("ShaderNodeMixShader", {"Fac": f})
        t.nt.links.new(tr.outputs[0], mx.inputs[1])
        t.nt.links.new(g.outputs[0], mx.inputs[2])
        t.nt.links.new(mx.outputs[0], out.inputs[0])
    if c.get("glass", 1):
        G.quad((-W, y, 0), (W, y, 0), (W, y, H), (-W, y, H), gl)
        G.build("sglass")
    M.build("sroom")
    if c.get("chair", 1):
        import plants

        o = plants.load("modern_arm_chair_01", ["modern_arm_chair_01"])
        for k in o:
            for u in list(k.users_collection):
                u.objects.unlink(k)
            bpy.context.scene.collection.objects.link(k)
            k.location = c.get("chair_at", (1.7, 3.35, 0.0))
            k.rotation_euler = (0, 0, math.radians(c.get("chair_rz", 160)))
    T = Mesh()
    wood = kit.pbr("stable", "hinoki_planks", 0.8, tint=(0.5, 0.36, 0.26), val=0.6, rmul=0.5, coat=0.3)
    x, yy = c.get("table_at", (0.75, 3.75))
    a = np.arange(40) / 40 * 2 * np.pi
    for z0, z1, r in ((0.43, 0.46, 0.30),):
        T.tube([(x, yy, z0), (x, yy, z1)], r, wood, 40)
        v = np.concatenate([np.stack([x + r * np.cos(a), yy + r * np.sin(a), np.full(40, z1)], -1), [[x, yy, z1]]])
        j = np.arange(40)
        T.add(v, np.stack([j, (j + 1) % 40, np.full(40, 40)], -1), wood)
    T.tube([(x, yy, 0), (x, yy, 0.44)], 0.02, fr)
    T.tube([(x, yy, 0), (x, yy, 0.012)], 0.17, fr, 30)
    T.build("stable")
    from engawa import YUNOMI, lathe, m_glaze

    P = Mesh()
    lathe(P, YUNOMI, x - 0.08, yy + 0.02, 0.46, m_glaze("glz1", (0.30, 0.36, 0.33), (0.52, 0.56, 0.50)))
    if c.get("two", 1):
        lathe(P, YUNOMI, x + 0.09, yy - 0.03, 0.46, m_glaze("glz2", (0.17, 0.10, 0.065), (0.42, 0.33, 0.24)))
    P.build("cups2", smooth=True)


def build(c, q):
    import city
    import sky

    cam = c.get("at", (0.0, -0.9, 1.45))
    kit.camera(cam, 0, c["pitch"], c["fov"], far=2e5, dof=c.get("dof"))
    if c.get("room"):
        room(c)
    alt = c.get("alt", 420.0)
    vx = 14.0 if q >= 1 else 26.0
    cloud_volume(c.get("cloud", "sea"), vx=vx, seed=c.get("seed", 2), dens=c.get("dens", 0.018), origin=(-5500, 60 + c.get("cy", 0), -560 - alt + 210), amp=c.get("amp", 1.0), holes=c.get("holes", 0.0))
    lit = c.get("lit", 0)
    for i, (x, y, z, R, n, h) in enumerate(c.get("discs", ())):
        sky.disc(x, y, z, R, lit, seed=i + 1, towers=n, hmax=h, name=f"disc{i}")
    if c.get("spires"):
        C = city.City()
        rng = np.random.default_rng(6)
        for x, y, w, h in c["spires"]:
            C.tower(x, y, -alt - 200, w, h + alt + 200, rng.uniform(0, 3), rng.random(), int(rng.choice([1, 2, 2, 3])), rng)
        C.build("spires", city.m_facade("facade_sp", lit=lit, future=1.0, base=(0.62, 0.64, 0.66), floor=4.2, bay=3.0, warm=0.55, frac=0.3), "prac")
    for x, y, z, p, col, r in c.get("glows", ()):
        kit.lamp((x, y, z), p, col, r)
    if c.get("port"):
        port(c, lit)
    c["cam"] = list(cam)
    sc = bpy.context.scene
    sc.cycles.volume_step_rate = c.get("vstep", 1.0 if q >= 1 else 2.0)
    sc.cycles.volume_max_steps = 512
    c["_vol"] = 1
    return []


def port(c, lit):
    M, E = Mesh(), Mesh()
    hull = kit.simple("porthull", (0.42, 0.43, 0.45), 0.4, 0.5)
    em = kit.emission("portlight", (0.70, 0.88, 1.0), 9.0 * lit)
    wm = kit.emission("portwarm", (1.0, 0.66, 0.36), 7.0 * lit)
    x0, y0, z0 = c["port"]
    for k, (R, w) in enumerate(((620, 26), (560, 9))):
        a = np.linspace(0, 2 * np.pi, 181)
        P = np.stack([x0 + R * np.cos(a), np.full(181, y0) + 60 * k, z0 + R * np.sin(a)], -1)
        M.tube(P, w, hull, 14)
        for i in range(0, 180, 2):
            p = P[i]
            d = (p - [x0, y0, z0]) / R
            E.box(p - d * (w + 1.5), (7, 9, 7), em if i % 10 else wm)
    M.build("port", smooth=True)
    E.build("port_e", lightgroup="prac")
