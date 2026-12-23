import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

import city
import kit
import land
import sky
import town
from cloudsea import vol3
from kit import Mesh


def cage(c, A):
    M = Mesh()
    m = kit.simple("cagebar", (0.86, 0.84, 0.80), 0.32, 0.35, coat=0.4)
    cx, cy, R, H = c.get("cage_at", (30, 620, 880, 1050))
    z0 = float(A.L.shape(np.array([0.0]), np.array([300.0]))[0]) - 60
    n = 44
    t = np.linspace(0, 1, 90)
    prof = lambda u: (np.where(u < 0.45, 1.0, np.sqrt(np.clip(1 - ((u - 0.45) / 0.55) ** 2, 0, 1))), u * H)
    for i in range(n):
        a = (i + 0.5) / n * 2 * np.pi
        r, z = prof(t)
        P = np.stack([cx + np.cos(a) * R * r, cy + np.sin(a) * R * r, z0 + z], -1)
        M.tube(P, 2.5, m, 12, side=(-np.sin(a), np.cos(a), 0))
    for u, w in ((0.10, 2.0), (0.30, 1.6), (0.45, 3.2), (0.66, 1.6), (0.84, 1.8), (0.955, 2.4)):
        r, z = prof(np.array([u]))
        b = np.linspace(0, 2 * np.pi, 220)
        M.tube(np.stack([cx + np.cos(b) * R * r[0], cy + np.sin(b) * R * r[0], np.full(220, z0 + z[0])], -1), w, m, 10)
    a = np.linspace(0, 2 * np.pi, 60)
    M.tube(np.stack([cx + np.cos(a) * 34, np.full(60, cy), z0 + H + 36 + np.sin(a) * 34], -1), 4.2, m, 12)
    M.build("cage", smooth=True)


def smoke(name, at, height, r0, r1, lean, seed, dens=0.02, color=(0.30, 0.27, 0.25), vx=None, q=1.0):
    import pyopenvdb as vdb

    vx = (vx or height / 190) / max(min(q, 1), 0.6)
    lx, ly = abs(lean[0]) * height + 3.0 * r1, abs(lean[1]) * height + 3.0 * r1
    nx, ny, nz = int(lx / vx), int(ly / vx), int(height * 1.08 / vx)
    d = os.path.join(kit.BUILD, "vdb")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{name}_{nx}x{ny}x{nz}.vdb")
    ox = -1.5 * r1 + min(lean[0], 0) * height
    oy = -1.5 * r1 + min(lean[1], 0) * height
    if not os.path.exists(p):
        X, Y, Z = np.meshgrid(ox + (np.arange(nx) + 0.5) * vx, oy + (np.arange(ny) + 0.5) * vx, (np.arange(nz) + 0.5) * vx, indexing="ij")
        X, Y, Z = (a.astype(np.float32) for a in (X, Y, Z))
        u = np.clip(Z / height, 0, 1)
        n = [vol3((nx, ny, nz), tuple(max(int(s * vx / (r1 * k)), 2) for s in (nx, ny, nz)), seed + i) for i, k in enumerate((1.5, 1.5, 0.62, 0.62, 0.26, 0.12))]
        w = u**0.6
        px = X - lean[0] * height * u**1.5 - r1 * w * (0.75 * n[0] + 0.32 * n[2])
        py = Y - lean[1] * height * u**1.5 - r1 * w * (0.75 * n[1] + 0.32 * n[3])
        r = r0 + (r1 - r0) * u**0.7
        e = 1 - np.sqrt(px**2 + py**2) / r + 0.55 * n[4] + 0.30 * n[5]
        a = np.clip(e / 0.42, 0, 1) * (1 - np.clip((u - 0.72) / 0.28, 0, 1) ** 2) * (1.0 - 0.62 * u)
        a[a < 0.012] = 0
        g = vdb.FloatGrid()
        g.copyFromArray(a.astype(np.float32))
        g.transform = vdb.createLinearTransform(vx)
        g.name = "density"
        g.saveFloatAsHalf = True
        vdb.write(p, grids=[g])
    v = bpy.data.volumes.new(name)
    v.filepath = p
    o = bpy.data.objects.new(name, v)
    o.location = (at[0] + ox, at[1] + oy, at[2])
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = kit.Tree(m.node_tree)
    out = t.n("ShaderNodeOutputMaterial")
    b = t.n("ShaderNodeVolumePrincipled", {"Color": color, "Density": dens, "Anisotropy": 0.35})
    t.nt.links.new(b.outputs[0], out.inputs["Volume"])
    v.materials.append(m)
    v.render.space = "WORLD"
    return o


def tilt(objs, c, ax, deg, drop):
    T = Matrix.Translation(Vector(c) - Vector((0, 0, drop))) @ Matrix.Rotation(math.radians(deg), 4, ax) @ Matrix.Translation(-Vector(c))
    for o in objs:
        o.matrix_world = T @ o.matrix_world


def ruin_sky(c, L, q):
    lit = c["lit"]
    C = city.layout(L, 1.0, carpet=False)
    C.build("city", city.m_facade("facade_f", lit=lit, future=1.0, frac=0.12, curtain=0.62), "prac")
    town.Town(L, 1.0).build("town", lit, 0)
    s0 = set(bpy.data.objects)
    sky.disc(-420, 7000, 1420, 1650, lit, seed=1, towers=210, hmax=740, name="disc0")
    tilt([o for o in bpy.data.objects if o not in s0], (-420, 7000, 1420), "Y", 13.0, 250)
    s0 = set(bpy.data.objects)
    sky.disc(3150, 10400, 1500, 1500, lit, seed=2, towers=140, hmax=640, name="disc1")
    tilt([o for o in bpy.data.objects if o not in s0], (3150, 10400, 1500), "Y", -24.0, 760)
    s0 = set(bpy.data.objects)
    sky.disc(-4300, 11800, 2150, 1400, lit, seed=3, towers=110, hmax=560, name="disc2")
    tilt([o for o in bpy.data.objects if o not in s0], (-4300, 11800, 2150), "Y", 3.0, 0)
    rng = np.random.default_rng(9)
    D = Mesh()
    dm = kit.simple("debris", (0.20, 0.19, 0.18), 0.8)
    for _ in range(420):
        t = rng.uniform(0, 1) ** 1.4
        x, y, z = 900 + rng.normal(0, 260) * (0.4 + t) + 260 * t, 6900 + rng.normal(0, 400), 880 - 980 * t + rng.normal(0, 90)
        s = rng.lognormal(2.2, 0.8)
        D.box((x, y, z), (s, s * rng.uniform(0.3, 1), s * rng.uniform(0.15, 0.7)), dm, rng.uniform(0, 3), rng.uniform(0, 0.4))
    D.build("debris")
    F = Mesh()
    fire = kit.emission("firem", (1.0, 0.30, 0.06), 30)
    spots = [(980, 6600, 760, 60), (560, 6500, 900, 46), (1500, 6700, 640, 40), (420, 4600, 60, 36), (980, 4700, 90, 40), (-60, 4800, 70, 30), (3300, 9900, 420, 70), (240, 4350, 40, 26), (700, 5000, 160, 30)]
    for x, y, z, s in spots:
        for _ in range(7):
            u, v, w = rng.normal(0, s * 0.7, 3)
            k = s * rng.uniform(0.12, 0.45)
            F.box((x + u, y + v, z + w * 0.5), (k, k, k * rng.uniform(0.6, 1.8)), fire, rng.uniform(0, 3), 0.5)
        kit.lamp((x, y - s, z + s), 2.2e6 * (s / 40) ** 2, (1.0, 0.38, 0.12), s * 0.6)
    F.build("fires", lightgroup="prac")
    smoke("plume_a", (1000, 6750, 700), 2700, 120, 620, (0.42, 0.05), 3, 0.0060, q=q)
    smoke("plume_b", (420, 4650, 20), 1500, 60, 330, (0.46, 0.06), 5, 0.0095, q=q)
    smoke("plume_c", (960, 4760, 60), 1250, 50, 260, (0.52, 0.04), 8, 0.0110, q=q)
    smoke("plume_d", (3300, 9900, 330), 2600, 160, 680, (0.36, 0.0), 11, 0.0050, q=q)
    smoke("plume_e", (-60, 4850, 10), 900, 40, 190, (0.50, 0.0), 14, 0.0120, q=q)


def build(c, q):
    import valley as VL

    A = VL.Valley(c["season"], L=land.Land(calm=True), snow=0, q=q, hc=c["hc"], fov=c["fov"], pitch=c["pitch"], glow=0, paddy="none", flooded=c.get("flooded", False), neo=c["neo"], sakura=c.get("sakura", 0))
    A.ground(1700)
    A.banks()
    A.forest()
    A.yard_trees()
    A.modern(c.get("nlit", 0) * 1.2)
    c["cam"] = [A.cam[0], A.cam[1], A.z]
    if c["kind"] == "cage":
        cage(c, A)

        def add():
            C = city.layout(A.L, 1.0, carpet=False)
            C.build("city", city.m_facade("facade_c", lit=c["lit"], future=1.0, base=(0.72, 0.72, 0.71), frac=0.2, curtain=0.62), "prac")
            town.Town(A.L, 1.0).build("town", c["lit"], 0)
            sky.layer(2100, "f", c["lit"])

        return [("f", add)]
    bpy.context.scene.cycles.volume_max_steps = 512
    c["_vol"] = 1
    return [("f", lambda: ruin_sky(c, A.L, q))]
