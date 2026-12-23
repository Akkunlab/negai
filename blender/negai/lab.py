import math

import bpy
import numpy as np

import city
import kit
import plants
from kit import Mesh


def screen_mat(name, strength, seed=0.0):
    m, t, out = kit.material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]})
    u, v = uv.outputs[0], uv.outputs[1]
    rows = t.math("MULTIPLY", v, 38.0)
    r = t.math("FLOOR", rows)
    fr = t.math("FRACT", rows)
    wn = lambda a, b, c: t.n("ShaderNodeTexWhiteNoise", {"Vector": t.n("ShaderNodeCombineXYZ", {"X": a, "Y": b, "Z": c}).outputs[0]})
    ind = t.math("MULTIPLY", t.math("FLOOR", t.math("MULTIPLY", wn(r, seed, 1.0).outputs[0], 4.0)), 0.035)
    ln = t.math("ADD", ind, t.math("MULTIPLY", wn(r, seed, 2.0).outputs[0], 0.55))
    word = t.math("FLOOR", t.math("MULTIPLY", u, 46.0))
    wv = wn(word, r, seed + 3.0)
    chars = wn(t.math("FLOOR", t.math("MULTIPLY", u, 230.0)), r, seed + 5.0).outputs[0]
    on = t.math("MULTIPLY", t.math("GREATER_THAN", u, t.math("ADD", ind, 0.22)), t.math("LESS_THAN", u, t.math("ADD", ln, 0.22)))
    on = t.math("MULTIPLY", on, t.math("GREATER_THAN", wv.outputs[0], 0.22))
    on = t.math("MULTIPLY", on, t.math("MULTIPLY", t.math("GREATER_THAN", fr, 0.28), t.math("LESS_THAN", fr, 0.76)))
    on = t.math("MULTIPLY", on, t.smap(chars, 0, 1, 0.45, 1.0, False))
    on = t.math("MULTIPLY", on, t.math("LESS_THAN", u, 0.985))
    col = t.ramp(wv.outputs[0], [(0.25, (0.62, 0.72, 0.85)), (0.55, (0.45, 0.72, 0.95)), (0.72, (0.95, 0.70, 0.42)), (0.88, (0.60, 0.85, 0.55))], "CONSTANT")
    side = t.math("LESS_THAN", u, 0.17)
    bg = t.mix(side, (0.010, 0.013, 0.020), (0.018, 0.022, 0.032))
    sd = t.math("MULTIPLY", side, t.math("MULTIPLY", t.math("LESS_THAN", u, t.math("ADD", 0.03, t.math("MULTIPLY", wn(r, seed, 7.0).outputs[0], 0.12))), t.math("MULTIPLY", t.math("GREATER_THAN", fr, 0.35), t.math("LESS_THAN", fr, 0.7))))
    c = t.mix(on, bg, col)
    c = t.mix(t.math("MULTIPLY", sd, 0.45), c, (0.5, 0.55, 0.62))
    e = t.n("ShaderNodeEmission", {"Color": c, "Strength": strength})
    t.nt.links.new(e.outputs[0], out.inputs[0])
    return m


def put(aid, names, at, rz=0.0, s=1.0):
    obs = plants.load(aid, names)
    for o in obs:
        for u in list(o.users_collection):
            u.objects.unlink(o)
        bpy.context.scene.collection.objects.link(o)
        o.location = at
        o.rotation_euler = (0, 0, math.radians(rz))
        o.scale = (s, s, s)
    return obs


def group(aid, at, rz=0.0, s=1.0):
    import glob
    import os
    from mathutils import Matrix, Vector

    f = glob.glob(os.path.join(plants.BL, aid, "*.blend"))[0]
    with bpy.data.libraries.load(f, link=False) as (a, b):
        b.objects = a.objects
    obs = [o for o in b.objects if o and o.type == "MESH" and "LOD" not in o.name.replace("LOD0", "")]
    allo = [o for o in b.objects if o]
    for o in allo:
        bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    pts = np.array([o.matrix_world @ Vector(c) for o in obs for c in o.bound_box])
    c0 = np.array([(pts[:, 0].min() + pts[:, 0].max()) / 2, (pts[:, 1].min() + pts[:, 1].max()) / 2, pts[:, 2].min()])
    T = Matrix.Translation(at) @ Matrix.Rotation(math.radians(rz), 4, "Z") @ Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(c0))
    for o in allo:
        if o.parent is None:
            o.matrix_world = T @ o.matrix_world
        if o.type != "MESH":
            o.hide_render = True
    return obs


def monitor(M, S, x, y, z, w, h, rz, mat, blk, stand):
    ca, sa = math.cos(rz), math.sin(rz)
    R = lambda u, v, k: (x + ca * u - sa * v, y + sa * u + ca * v, z + k)
    for u, k, sw, sh in ((0, h / 2, w + 0.02, h + 0.024),):
        M.box(R(0, 0.016, h / 2 + 0.13), (sw, 0.022, sh), blk, rz)
    S.quad(R(-w / 2, 0.0035, 0.13), R(w / 2, 0.0035, 0.13), R(w / 2, 0.0035, 0.13 + h), R(-w / 2, 0.0035, 0.13 + h), mat)
    M.box(R(0, 0.06, 0.12), (0.045, 0.03, 0.24), stand, rz)
    M.box(R(0, 0.07, 0.006), (0.25, 0.19, 0.012), stand, rz)


def keyboard(M, x, y, z, rz, blk, key):
    ca, sa = math.cos(rz), math.sin(rz)
    M.box((x, y, z + 0.008), (0.36, 0.125, 0.014), blk, rz)
    for r in range(5):
        for k in range(15):
            u, v = -0.168 + k * 0.024 + (0.006 * r % 0.02), 0.046 - r * 0.0225
            M.box((x + ca * u - sa * v, y + sa * u + ca * v, z + 0.019), (0.0205, 0.019, 0.007), key, rz, 0.15)


def desk_lamp(at, rz, power, glow=None):
    obs = group("desk_lamp_arm_01", (*at, 0.72), rz, 0.82)
    head = next(o for o in obs if o.name.startswith("geo_lamp-head") and "button" not in o.name)
    slot = next(i for i, m in enumerate(head.data.materials) if "light" in m.name)
    bpy.context.view_layer.update()
    me = head.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    bulb = np.array([head.matrix_world @ p.center for p in me.polygons if p.material_index == slot])
    for o in obs:
        if slot < len(o.data.materials):
            o.data.materials[slot] = kit.emission("bulb", (1.0, 0.72, 0.44), 7.0)
    a = math.radians(rz + 235.4)
    mouth = bulb.mean(0) + 0.05 * np.array([0.883 * math.cos(a), 0.883 * math.sin(a), -0.47])
    o = kit.lamp(glow or mouth, power, (1.0, 0.70, 0.42), 0.035 if glow else 0.012)
    o.visible_camera = o.visible_glossy = False


def build(c, q):
    kit.camera((c.get("cx", -0.20), -1.62, 1.33), c.get("az", 3.0), c["pitch"], c["fov"], near=0.02, far=3e4, dof=c.get("dof", (1.62, 2.4)))
    M, S, G = Mesh(), Mesh(), Mesh()
    wall = kit.simple("lwall", (0.52, 0.51, 0.48), 0.85)
    flr = kit.simple("lfloor", (0.13, 0.13, 0.13), 0.35)
    alu = kit.simple("lalu", (0.33, 0.34, 0.35), 0.38, 0.85)
    blk = kit.simple("lblack", (0.012, 0.012, 0.014), 0.38)
    key = kit.simple("lkey", (0.030, 0.031, 0.034), 0.5)
    wood = kit.pbr("ldesk", "japanese_cedar_planks", 1.6, tint=(0.72, 0.62, 0.52), sat=0.55, val=0.62, rmul=0.55, rot=math.pi / 2, coat=0.15)
    yw = 0.92
    M.box((0, 0, -0.05), (9, 8, 0.1), flr)
    M.box((0, 0, 2.95), (9, 8, 0.1), wall)
    M.box((0, -4, 1.45), (9, 0.1, 3), wall)
    for s in (-1, 1):
        M.box((s * 4.4, 0, 1.45), (0.1, 8, 3), wall)
    M.box((0, yw + 0.08, 0.42), (9, 0.16, 0.94), wall)
    M.box((0, yw + 0.08, 2.72), (9, 0.16, 0.5), wall)
    M.box((0, yw - 0.03, 0.905), (9, 0.24, 0.035), alu)
    for x in (-3.3, -1.65, 0.0, 1.65, 3.3):
        M.box((x + 0.42, yw + 0.09, 1.70), (0.052, 0.07, 1.6), alu)
    for z in (0.94, 2.46):
        M.box((0, yw + 0.09, z), (9, 0.075, 0.05), alu)
    gm, t, out = kit.material("lglass")
    if t:
        gl = t.n("ShaderNodeBsdfGlossy", {"Color": (1, 1, 1), "Roughness": 0.0})
        tr = t.n("ShaderNodeBsdfTransparent", {"Color": (0.93, 0.96, 0.97)})
        mx = t.n("ShaderNodeMixShader", {"Fac": t.n("ShaderNodeFresnel", {"IOR": 1.45})})
        t.nt.links.new(tr.outputs[0], mx.inputs[1])
        t.nt.links.new(gl.outputs[0], mx.inputs[2])
        t.nt.links.new(mx.outputs[0], out.inputs[0])
    G.quad((-4.4, yw + 0.10, 0.95), (4.4, yw + 0.10, 0.95), (4.4, yw + 0.10, 2.46), (-4.4, yw + 0.10, 2.46), gm)
    G.build("lglass")
    slat = kit.simple("lslat", (0.62, 0.62, 0.60), 0.5)
    for i in range(c.get("slats", 9)):
        M.box((0, yw - 0.06, 2.42 - i * 0.022), (8.6, 0.026, 0.0022), slat)
    M.box((0, yw - 0.06, 2.455), (8.6, 0.035, 0.035), slat)
    for x0, w in ((-0.42, 1.60), (1.24, 1.60)):
        M.box((x0, 0.38, 0.705), (w, 0.78, 0.028), wood)
        for sx in (-1, 1):
            M.box((x0 + sx * (w / 2 - 0.05), 0.40, 0.35), (0.045, 0.62, 0.68), alu)
    on = c.get("screen", 1.0)
    s1 = screen_mat("scr1", 1.6 * on, 0.0)
    s2 = screen_mat("scr2", 1.2 * on, 9.0)
    off = kit.simple("scroff", (0.006, 0.006, 0.007), 0.12)
    page = c.get("page")
    monitor(M, S, -0.40, 0.52, 0.72, 0.60, 0.338, math.radians(4), s1 if on else off, blk, alu)
    keyboard(M, -0.40, 0.17, 0.72, math.radians(2), blk, key)
    M.box((-0.13, 0.17, 0.731), (0.058, 0.098, 0.024), blk, 0.1, 0.35)
    if not page:
        monitor(M, S, 1.18, 0.50, 0.72, 0.56, 0.315, math.radians(-13), s2 if on else off, blk, alu)
        keyboard(M, 1.10, 0.16, 0.72, math.radians(-8), blk, key)
    from engawa import lathe, m_glaze

    P = Mesh()
    mug = m_glaze("mug", (0.62, 0.60, 0.55), (0.70, 0.68, 0.64))
    prof = [(0, 0.004), (0.036, 0.0), (0.040, 0.004), (0.041, 0.09), (0.0405, 0.093), (0.038, 0.090), (0.037, 0.010), (0, 0.008)]
    mx, my = c.get("mug", (-0.86, 0.27))
    lathe(P, prof, mx, my, 0.72, mug)
    lathe(P, [(0.0375, 0.076), (0, 0.0762)], mx, my, 0.72, kit.simple("coffee", (0.018, 0.009, 0.005), 0.05))
    a = np.linspace(-1.2, 1.2, 14)
    P.tube(np.stack([mx - 0.040 - 0.026 * np.cos(a), np.full(14, my), 0.767 + 0.028 * np.sin(a)], -1), 0.0052, mug, 10)
    P.build("mug", smooth=True)
    pap = kit.simple("paper", (0.72, 0.71, 0.68), 0.85)
    rng = np.random.default_rng(2)
    for x, y, r in ((0.12, 0.30, 0.2), (0.14, 0.33, 0.05), *(() if page else ((0.62, 0.28, -0.25),))):
        M.box((x, y, 0.7205 + rng.uniform(0, 0.002)), (0.21, 0.297, 0.0008), pap, r)
    if page:
        x, y, r = page
        for i in range(5):
            M.box((x + rng.normal(0, 0.0015), y + rng.normal(0, 0.0015), 0.7205 + i * 0.0009), (0.21, 0.297, 0.0008), pap, r + rng.normal(0, 0.006))
        ca, sa = math.cos(r + 0.42), math.sin(r + 0.42)
        pen = lambda t, k: (x + 0.075 + ca * t, y - 0.01 + sa * t, 0.7305 + k)
        P = Mesh()
        P.tube(np.array([pen(t, 0) for t in (-0.060, 0.066)]), 0.0049, kit.simple("penbody", (0.010, 0.012, 0.020), 0.12), 18)
        P.tube(np.array([pen(t, 0) for t in (0.004, 0.009)]), 0.0053, kit.simple("pengold", (0.80, 0.55, 0.22), 0.2, 1.0), 18)
        P.tube(np.array([pen(-0.060, 0), pen(-0.081, -0.0025)]), np.array([0.0038, 0.0006]), kit.simple("pengold", (0.80, 0.55, 0.22), 0.2, 1.0), 14)
        P.build("pen", smooth=True)
    group("decorative_book_set_01", (-1.02, 0.60, 0.72), 8, 1.0)
    group("potted_plant_04", (c.get("pot", 0.45), 0.80, 0.925), 40, 1.0)
    if c.get("lamp", 1):
        desk_lamp(c.get("lamp_at", (-1.12, 0.36)), c.get("lamp_rz", 250), c.get("lampw", 2.4), c.get("lamp_glow", (-0.93, 0.32, 1.10)))
    if c.get("phone", 1):
        M.box((0.02, 0.10, 0.7245), (0.072, 0.150, 0.008), blk, -0.12)
        S.box((0.02, 0.10, 0.7290), (0.066, 0.142, 0.0006), kit.emission("phone", (0.75, 0.85, 1.0), 0.8 * c.get("phone_on", 1)), -0.12)
    M.build("lab")
    S.build("labscreen", lightgroup="prac")
    c["fg"] = [o.name.split(".")[0] for o in bpy.data.objects if o.type == "MESH"]
    outside(c)
    c["cam"] = [c.get("cx", -0.20), -1.62, 1.33]
    return []


def outside(c):
    C = city.City()
    rng = np.random.default_rng(14)
    z0 = -17.0
    for _ in range(620):
        d = 45 + 1500 * rng.uniform(0, 1) ** 1.6
        a = math.radians(rng.uniform(-48, 48))
        x, y = math.sin(a) * d, math.cos(a) * d
        w = rng.uniform(11, 26)
        h = rng.uniform(7, 24) if rng.random() < 0.86 else rng.uniform(28, 74)
        if d < 170:
            h = min(h, 13)
        C.box(x, y, z0, w, w * rng.uniform(0.6, 1.0), h, rng.uniform(-0.2, 0.2), rng.random())
    C.build("campus", city.m_facade("facade_lab", lit=c.get("lit", 1.0), future=0.0, base=(0.42, 0.41, 0.39), floor=3.4, bay=2.2, warm=0.62, frac=0.34), "prac")
    sn = kit.simple("lsnow", (0.80, 0.84, 0.90), 0.6) if c.get("snow", 1) else kit.simple("lgr", (0.10, 0.10, 0.09), 0.9)
    M = Mesh()
    M.quad((-3000, 20, z0), (3000, 20, z0), (3000, 4000, z0), (-3000, 4000, z0), sn)
    M.build("lground")
    if c.get("street", 1):
        E = Mesh()
        for _ in range(260):
            d = 40 + 900 * rng.uniform(0, 1) ** 1.4
            a = math.radians(rng.uniform(-46, 46))
            x, y = math.sin(a) * d, math.cos(a) * d
            r = 0.16 + d * 0.0005
            col = rng.random()
            m = kit.emission("st1", (1.0, 0.62, 0.30), 90 * c.get("lit", 1)) if col < 0.6 else kit.emission("st2", (0.85, 0.92, 1.0), 80 * c.get("lit", 1)) if col < 0.92 else kit.emission("st3", (1.0, 0.12, 0.08), 60 * c.get("lit", 1))
            E.box((x, y, z0 + rng.uniform(5, 9)), (r, r, r), m)
        E.build("street", lightgroup="prac")
