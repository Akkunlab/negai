import glob
import math
import os

import bpy
import numpy as np

import kit
from kit import Mesh, Tree, material

BL = os.path.join(kit.SRC, "blend")


def load(aid, names):
    f = [p for p in glob.glob(os.path.join(BL, aid, "*.blend"))]
    if not f:
        return []
    with bpy.data.libraries.load(f[0], link=False) as (s, d):
        d.objects = [n for n in s.objects if n in names]
    out = [bpy.data.objects.get(n) for n in names if bpy.data.objects.get(n)]
    for o in out:
        o.parent = None
        o.location = (0, 0, 0)
        o.rotation_euler = (0, 0, 0)
        o.scale = (1, 1, 1)
    return out


def source(name, objs):
    c = kit.coll(name)
    for o in objs:
        for k in list(o.users_collection):
            k.objects.unlink(o)
        c.objects.link(o)
    c.hide_render = False
    lc = kit.find_lc(bpy.context.view_layer.layer_collection, name)
    if lc:
        lc.exclude = True
    return c


def restyle(objs, hue=0.5, sat=1.0, val=1.0, tint=None, snow=0.0, vary=0.18, trans=0.35, sway=0.6, only=None, suffix=""):
    seen = {}
    for o in objs:
        for i, m in enumerate(o.data.materials):
            if not m or not m.use_nodes or (only and only not in m.name.lower()):
                continue
            key = m.name + suffix
            if key in seen:
                o.data.materials[i] = seen[key]
                continue
            q = m.copy()
            q.name = key
            seen[key] = q
            o.data.materials[i] = q
            t = Tree(q.node_tree)
            for b in [n for n in q.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]:
                s = b.inputs["Base Color"]
                col = s.links[0].from_socket if s.is_linked else tuple(s.default_value)
                leaf = any(k in m.name.lower() for k in ("leaf", "leaves", "twig", "flower", "grass", "fern", "shrub", "branches")) or b.inputs["Alpha"].is_linked
                at = t.attr("tint", "INSTANCER").outputs["Fac"]
                if leaf:
                    v = t.smap(at, 0, 1, val * (1 - vary), val * (1 + vary), False)
                    h = t.smap(at, 0, 1, hue - 0.018 * vary / 0.18, hue + 0.018 * vary / 0.18, False)
                    col = t.hsv(col, h, sat, v)
                    if tint:
                        col = t.mix(tint[3] if len(tint) > 3 else 1.0, col, tint[:3], "MULTIPLY" if len(tint) < 4 else "MIX")
                if snow:
                    geo = t.n("ShaderNodeNewGeometry")
                    nz = t.n("ShaderNodeSeparateXYZ", {"Vector": geo.outputs["True Normal"]}).outputs[2]
                    nzz = t.math("ABSOLUTE", nz) if leaf else nz
                    nn = t.noise(geo.outputs["Position"], 1.4, 5, 0.65)
                    f = t.math("MULTIPLY", t.smap(t.math("ADD", nzz, t.math("MULTIPLY", t.math("SUBTRACT", nn, 0.5), 1.1)), 0.30, 0.55), snow)
                    col = t.mix(f, col, (0.86, 0.89, 0.94))
                t.set(s, col)
                if leaf and trans:
                    b.inputs["Transmission Weight"].default_value = 0
                    tl = t.n("ShaderNodeBsdfTranslucent", {"Color": t.hsv(col, 0.49, 1.15, 1.5)})
                    mx = t.n("ShaderNodeMixShader", {"Fac": trans})
                    outs = [l.to_socket for l in b.outputs[0].links]
                    al = b.inputs["Alpha"]
                    for to in outs:
                        t.nt.links.new(mx.outputs[0], to)
                    t.nt.links.new(b.outputs[0], mx.inputs[1])
                    if al.is_linked:
                        tr = t.n("ShaderNodeBsdfTransparent")
                        m2 = t.n("ShaderNodeMixShader", {"Fac": al.links[0].from_socket})
                        t.nt.links.new(tr.outputs[0], m2.inputs[1])
                        t.nt.links.new(tl.outputs[0], m2.inputs[2])
                        t.nt.links.new(m2.outputs[0], mx.inputs[2])
                    else:
                        t.nt.links.new(tl.outputs[0], mx.inputs[2])
            kit.aov(t, "sway", sway)
    return objs


def m_blade(name, stops, trans=0.35, rough=0.5, sway=1.0, vary=0.25, plot=0.0):
    m, t, out = material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]})
    at = t.attr("tint", "INSTANCER").outputs["Fac"]
    col = t.ramp(uv.outputs[1], stops)
    v = t.smap(t.math("FRACT", t.math("ADD", at, t.math("MULTIPLY", uv.outputs[0], 7.31))), 0, 1, 1 - vary, 1 + vary, False)
    h = t.smap(at, 0, 1, 0.485 - 0.012 * (plot > 0), 0.515, False)
    if plot:
        v = t.math("MULTIPLY", v, t.smap(at, 0, 1, 1 + plot, 1 - plot, False))
    col = t.hsv(col, h, 1.0, v)
    b = t.n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": rough, "Specular IOR Level": 0.35})
    tl = t.n("ShaderNodeBsdfTranslucent", {"Color": t.hsv(col, 0.492, 1.0, 1.25)})
    mx = t.n("ShaderNodeMixShader", {"Fac": trans})
    t.nt.links.new(b.outputs[0], mx.inputs[1])
    t.nt.links.new(tl.outputs[0], mx.inputs[2])
    t.nt.links.new(mx.outputs[0], out.inputs[0])
    kit.aov(t, "sway", t.math("MULTIPLY", uv.outputs[1], sway))
    return m


def blades(M, mat, roots, h, w, lean, droop, seg=3, rng=None, twist=1.0):
    n = len(roots)
    rng = rng or np.random.default_rng(0)
    h = np.broadcast_to(h, (n,))
    a = rng.uniform(0, 2 * np.pi, n)
    d = np.stack([np.cos(a), np.sin(a)], -1)
    b = a + np.pi / 2 + rng.uniform(-0.6, 0.6, n) * twist
    s = np.stack([np.cos(b), np.sin(b)], -1)
    ln = lean * rng.uniform(0.3, 1.0, n)
    dr = droop * rng.uniform(0.5, 1.3, n)
    T = np.linspace(0, 1, seg + 1)
    V = np.zeros((n, seg + 1, 2, 3))
    for i, t in enumerate(T):
        r = ln * t * h + dr * h * t**2.6
        z = h * (t - 0.62 * dr * t**3)
        ww = w * (1 - t**1.7 * 0.92) * (0.75 + 0.5 * min(t * 3, 1)) / 2
        p = roots[:, :2] + d * r[:, None]
        V[:, i, 0, :2] = p - s * ww
        V[:, i, 1, :2] = p + s * ww
        V[:, i, :, 2] = (roots[:, 2] + z)[:, None]
    base = np.arange(n)[:, None] * (seg + 1) * 2 + np.arange(seg)[None] * 2
    f = np.stack([base, base + 1, base + 3, base + 2], -1).reshape(-1, 4)
    u = rng.uniform(0, 1, n)
    uv = np.zeros((n, seg, 4, 2))
    uv[..., 0] = u[:, None, None]
    uv[..., 0:2, 1] = T[:-1][None, :, None]
    uv[..., 2:4, 1] = T[1:][None, :, None]
    M.add(V.reshape(-1, 3), f, mat, uv.reshape(-1, 2))
    return V[:, -1].mean(1), d


RICE = {
    "seedling": dict(h=0.17, n=5, w=0.009, lean=0.35, droop=0.15, sp=0.018, stops=[(0, (0.07, 0.11, 0.03)), (1, (0.15, 0.23, 0.05))]),
    "young": dict(h=0.38, n=14, w=0.011, lean=0.40, droop=0.25, sp=0.03, stops=[(0, (0.05, 0.10, 0.02)), (1, (0.16, 0.33, 0.045))]),
    "summer": dict(h=0.72, n=26, w=0.013, lean=0.34, droop=0.32, sp=0.055, stops=[(0, (0.016, 0.034, 0.010)), (0.5, (0.048, 0.092, 0.022)), (1, (0.115, 0.180, 0.045))]),
    "gold": dict(h=0.80, n=24, w=0.012, lean=0.42, droop=0.75, sp=0.06, stops=[(0, (0.06, 0.07, 0.02)), (0.45, (0.26, 0.21, 0.05)), (1, (0.56, 0.42, 0.13))]),
    "stubble": dict(h=0.10, n=14, w=0.007, lean=0.12, droop=0.0, sp=0.03, stops=[(0, (0.10, 0.075, 0.035)), (1, (0.36, 0.28, 0.14))]),
}


def rice(kind, size=1.2, variants=4):
    k = RICE[kind]
    mat = m_blade("rice_" + kind, k["stops"], trans=0.4, vary=0.14, plot=0.34)
    objs = []
    for v in range(variants):
        rng = np.random.default_rng(100 + v)
        M = Mesh()
        gx = np.arange(-size / 2 + 0.15, size / 2, 0.30)
        gy = np.arange(-size / 2 + 0.09, size / 2, 0.18)
        c = np.array([(x, y) for x in gx for y in gy]) + rng.normal(0, 0.012, (len(gx) * len(gy), 2))
        r = np.repeat(c, k["n"], 0) + rng.normal(0, k["sp"] / 2, (len(c) * k["n"], 2))
        roots = np.concatenate([r, np.zeros((len(r), 1))], 1)
        h = k["h"] * rng.uniform(0.72, 1.12, len(r)) * np.repeat(rng.uniform(0.9, 1.08, len(c)), k["n"])
        tips, d = blades(M, mat, roots, h, k["w"], k["lean"], k["droop"], 4 if kind == "gold" else 3, rng)
        if kind == "gold":
            ear = kit.simple("ear", (0.66, 0.42, 0.12), 0.6)
            sel = rng.random(len(tips)) < 0.42
            p0 = roots[sel] * [1, 1, 0] + np.concatenate([d[sel] * 0.13, np.full((sel.sum(), 1), 0.0)], 1)
            p0[:, 2] = h[sel] * 0.84
            dd = np.concatenate([d[sel], np.zeros((sel.sum(), 1))], 1)
            q = [p0, p0 + dd * 0.07 + [0, 0, 0.015], p0 + dd * 0.13 - [0, 0, 0.05], p0 + dd * 0.155 - [0, 0, 0.13]]
            sd = np.stack([-d[sel][:, 1], d[sel][:, 0], np.zeros(sel.sum())], -1)
            for a, b, w0, w1 in ((q[0], q[1], 0.006, 0.013), (q[1], q[2], 0.013, 0.016), (q[2], q[3], 0.016, 0.006)):
                V = np.stack([a - sd * w0, a + sd * w0, b + sd * w1, b - sd * w1], 1).reshape(-1, 3)
                M.add(V, np.arange(len(V)).reshape(-1, 4), ear)
        objs.append(M.build(f"rice_{kind}_{v}"))
    return source("SRC_rice_" + kind, objs)


def m_ear():
    m, t, out = material("ricear")
    if not t:
        return m
    r = t.n("ShaderNodeNewGeometry").outputs["Random Per Island"]
    at = t.attr("tint", "INSTANCER").outputs["Fac"]
    col = t.hsv(t.mix(r, (0.70, 0.48, 0.13), (0.86, 0.67, 0.28)), 0.5, 1.0, t.smap(at, 0, 1, 1.12, 0.82, False))
    b = t.n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": 0.45, "Specular IOR Level": 0.4})
    tl = t.n("ShaderNodeBsdfTranslucent", {"Color": t.hsv(col, 0.495, 1.05, 1.3)})
    mx = t.n("ShaderNodeMixShader", {"Fac": 0.32})
    t.nt.links.new(b.outputs[0], mx.inputs[1])
    t.nt.links.new(tl.outputs[0], mx.inputs[2])
    t.nt.links.new(mx.outputs[0], out.inputs[0])
    kit.aov(t, "sway", 0.9)
    return m


def rice_near(size=1.2, variants=4, stems=13, grains=64):
    leaf = m_blade("ricenear", [(0, (0.10, 0.10, 0.025)), (0.4, (0.36, 0.30, 0.065)), (1, (0.66, 0.53, 0.19))], trans=0.45, vary=0.24)
    ear = m_ear()
    unit = lambda a: a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-9)
    objs = []
    for v in range(variants):
        rng = np.random.default_rng(300 + v)
        M = Mesh()
        c = np.array([(x, y) for x in np.arange(-size / 2 + 0.15, size / 2, 0.30) for y in np.arange(-size / 2 + 0.09, size / 2, 0.18)])
        c = c + rng.normal(0, 0.014, c.shape)
        r = np.repeat(c, 15, 0) + rng.normal(0, 0.022, (len(c) * 15, 2))
        blades(M, leaf, np.concatenate([r, np.zeros((len(r), 1))], 1), rng.uniform(0.58, 0.88, len(r)), 0.0085, 0.34, 0.55, 7, rng)
        n = len(c) * stems
        r = np.repeat(c, stems, 0) + rng.normal(0, 0.020, (n, 2))
        a = rng.normal(0.5, 1.25, n)
        d = np.stack([np.cos(a), np.sin(a), np.zeros(n)], -1)
        side = np.stack([-d[:, 1], d[:, 0], np.zeros(n)], -1)
        H, lean, L = 0.79 * rng.uniform(0.88, 1.10, n), rng.uniform(0.03, 0.13, n), 0.19 * rng.uniform(0.82, 1.18, n)
        T = np.linspace(0, 1, 11)
        th = 0.30 + (rng.uniform(2.1, 2.75, n)[:, None] - 0.30) * T[None] ** 0.75
        step = L[:, None] / 10
        x = lean[:, None] + np.concatenate([np.zeros((n, 1)), np.cumsum(np.sin(th[:, 1:]) * step, 1)], 1)
        z = H[:, None] + np.concatenate([np.zeros((n, 1)), np.cumsum(np.cos(th[:, 1:]) * step, 1)], 1)
        base = np.concatenate([r, np.zeros((n, 1))], 1)
        path = base[:, None] + d[:, None] * x[..., None] + np.array([0, 0, 1.0]) * z[..., None]
        path = np.concatenate([base[:, None], base[:, None] + d[:, None] * (lean * 0.35)[:, None, None] + np.array([0, 0, 1.0]) * (H * 0.6)[:, None, None], path], 1)
        k = path.shape[1]
        V = np.stack([path - side[:, None] * 0.0016, path + side[:, None] * 0.0016], 2)
        b = np.arange(n)[:, None] * k * 2 + np.arange(k - 1)[None] * 2
        M.add(V.reshape(-1, 3), np.stack([b, b + 1, b + 3, b + 2], -1).reshape(-1, 4), leaf, np.full((n * (k - 1) * 4, 2), 0.7))
        g = n * grains
        i = np.repeat(np.arange(n), grains)
        t = rng.uniform(0.10, 1.0, g) * 10
        j = np.minimum(t.astype(int), 9)
        f = (t - j)[:, None]
        q0, q1 = path[i, j + 2], path[i, j + 3]
        tan = unit(q1 - q0)
        off = unit(rng.normal(0, 1, (g, 3))) * (0.013 * np.sqrt(rng.uniform(0, 1, (g, 1))) * np.sin(np.pi * np.clip(t / 10, 0.12, 0.92))[:, None])
        P = q0 * (1 - f) + q1 * f + off - [0, 0, 0.004]
        D = unit(tan * 0.8 + [0, 0, -0.45] + rng.normal(0, 0.22, (g, 3)))
        e1 = unit(np.cross(D, rng.normal(0, 1, (g, 3))))
        e2 = np.cross(D, e1)
        GL, GW = 0.0092 * rng.uniform(0.85, 1.15, (g, 1)), 0.0021
        mid = P + D * GL * 0.42
        W = np.stack([P] + [mid + (e1 * math.cos(q) + e2 * math.sin(q)) * GW for q in (0, 2.094, 4.189)] + [P + D * GL], 1)
        o = np.arange(g)[:, None] * 5
        F = np.stack([o + [[0, 1 + q, 1 + (q + 1) % 3]] for q in range(3)] + [o + [[4, 1 + (q + 1) % 3, 1 + q]] for q in range(3)], 1)
        M.add(W.reshape(-1, 3), F.reshape(-1, 3), ear)
        objs.append(M.build(f"ricenear_{v}"))
    return source("SRC_rice_near", objs)


def kaki(scale=0.34, fruits=260, leaves=170, seed=11):
    b, tr = branchset()
    pts, _ = twigs(b, 5000, 0.5, seed)
    bark = kit.pbr("kakibark", "sakura_bark", 1.4, val=0.42, tint=(0.74, 0.70, 0.66))
    for o in (b, tr):
        for i in range(len(o.data.materials)):
            o.data.materials[i] = bark
    rng = np.random.default_rng(seed)
    M = Mesh()
    fruit = kit.simple("kakifruit", (0.68, 0.150, 0.010), 0.32)
    r = 0.056 / scale
    la, lo = np.meshgrid(np.linspace(0, np.pi, 8), np.arange(12) / 12 * 2 * np.pi, indexing="ij")
    S = np.stack([np.sin(la) * np.cos(lo), np.sin(la) * np.sin(lo), np.cos(la) * 0.80], -1).reshape(-1, 3) * r
    i, j = np.meshgrid(np.arange(7), np.arange(12), indexing="ij")
    F = np.stack([i * 12 + j, (i + 1) * 12 + j, (i + 1) * 12 + (j + 1) % 12, i * 12 + (j + 1) % 12], -1).reshape(-1, 4)
    for p in pts[rng.choice(len(pts), fruits, replace=False)]:
        M.add(S * rng.uniform(0.85, 1.12) + p - [0, 0, r * 1.5], F, fruit)
    k = rng.choice(len(pts), leaves)
    P = pts[k] + rng.normal(0, 0.12, (leaves, 3))
    leaflets(M, m_leaf("autumn"), P, P - pts.mean(0) + [0, 0, -1.0], 0.13 / scale, rng)
    objs = [M.build("kaki_f", smooth=True), b, tr]
    bpy.ops.object.select_all(action="DESELECT")
    for x in objs:
        if not x.users_collection:
            bpy.context.scene.collection.objects.link(x)
        x.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    objs[0].data.transform(__import__("mathutils").Matrix.Scale(scale, 4))
    print("kaki", [round(x, 2) for x in objs[0].dimensions])
    return source("SRC_kaki", [objs[0]])


GRASS = {
    "spring": dict(h=0.28, n=150, w=0.008, r=0.32, lean=0.7, droop=0.4, stops=[(0, (0.032, 0.046, 0.014)), (0.6, (0.072, 0.112, 0.028)), (1, (0.135, 0.190, 0.050))]),
    "summer": dict(h=0.46, n=170, w=0.009, r=0.36, lean=0.7, droop=0.5, stops=[(0, (0.014, 0.026, 0.007)), (0.6, (0.036, 0.072, 0.014)), (1, (0.090, 0.145, 0.030))]),
    "autumn": dict(h=0.42, n=150, w=0.008, r=0.36, lean=0.8, droop=0.55, stops=[(0, (0.05, 0.045, 0.018)), (0.6, (0.17, 0.13, 0.045)), (1, (0.34, 0.25, 0.09))]),
    "winter": dict(h=0.26, n=90, w=0.007, r=0.34, lean=1.0, droop=0.6, stops=[(0, (0.07, 0.055, 0.03)), (1, (0.26, 0.20, 0.11))]),
    "susuki": dict(h=1.55, n=70, w=0.013, r=0.22, lean=0.42, droop=0.45, stops=[(0, (0.08, 0.075, 0.03)), (0.6, (0.24, 0.19, 0.075)), (1, (0.42, 0.33, 0.15))]),
}


def grass(kind, variants=4, far=False):
    k = GRASS[kind]
    mat = m_blade("grass_" + kind, k["stops"], vary=0.45 if far else 0.3)
    if far:
        k = {**k, "n": 44, "w": 0.030, "r": k["r"] * 1.15}
    objs = []
    for v in range(variants):
        rng = np.random.default_rng(300 + v)
        M = Mesh()
        n = k["n"]
        a, r = rng.uniform(0, 2 * np.pi, n), k["r"] * np.sqrt(rng.uniform(0, 1, n))
        roots = np.stack([np.cos(a) * r, np.sin(a) * r, np.full(n, -0.03)], -1)
        _, d = blades(M, mat, roots, k["h"] * rng.uniform(0.35, 1.15, n), k["w"], k["lean"], k["droop"], 3, rng)
        if kind == "susuki":
            pl = kit.simple("plume", (0.62, 0.55, 0.44), 0.8)
            for i in range(9):
                p = roots[i] + [0, 0, 0]
                dx = np.array([*d[i], 0]) * 0.35
                top = p + dx + [0, 0, k["h"] * rng.uniform(1.15, 1.45)]
                M.tube([p, (p + top) / 2 + [0, 0, 0.08], top], 0.004, mat, 4)
                for _ in range(26):
                    q = top + np.array([*rng.normal(0, 0.02, 2), 0]) - [0, 0, rng.uniform(-0.05, 0.22)]
                    e = q + np.array([*(d[i] * rng.uniform(0.03, 0.14)), rng.uniform(-0.10, 0.10)])
                    s = np.array([-d[i][1], d[i][0], 0]) * 0.006
                    M.add([q - s, q + s, e + s * 0.4, e - s * 0.4], [[0, 1, 2, 3]], pl)
        objs.append(M.build(f"grass{'far' if far else ''}_{kind}_{v}"))
    return source("SRC_grass" + ("far_" if far else "_") + kind, objs)


def m_petal(name="petal", col=(0.90, 0.845, 0.862), deep=(0.76, 0.54, 0.60)):
    m, t, out = material(name)
    if not t:
        return m
    uv = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeTexCoord").outputs["UV"]})
    r = t.n("ShaderNodeTexWhiteNoise", {"Vector": t.vmath("FLOOR", t.vmath("SCALE", t.n("ShaderNodeNewGeometry").outputs["Position"], scale=6.0))}).outputs[0]
    c = t.mix(t.smap(uv.outputs[1], 0.0, 0.42, 0.60, 0.0), col, deep)
    c = t.mix(t.smap(r, 0.0, 1.0, 0.0, 0.35, False), c, (0.90, 0.86, 0.87))
    b = t.n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": 0.6, "Specular IOR Level": 0.2})
    tl = t.n("ShaderNodeBsdfTranslucent", {"Color": t.hsv(c, 0.5, 1.0, 1.0)})
    mx = t.n("ShaderNodeMixShader", {"Fac": 0.45})
    t.nt.links.new(b.outputs[0], mx.inputs[1])
    t.nt.links.new(tl.outputs[0], mx.inputs[2])
    t.nt.links.new(mx.outputs[0], out.inputs[0])
    kit.aov(t, "sway", 0.8)
    return m


def blossom(rng, flowers=8, size=0.017, spread=0.045, mat=None, seg=2):
    M = Mesh()
    for _ in range(flowers):
        c = rng.normal(0, spread, 3) * [1, 1, 0.8]
        n = c / (np.linalg.norm(c) + 1e-6) + rng.normal(0, 0.45, 3)
        n /= np.linalg.norm(n)
        u = np.cross(n, [0.3, 0.9, 0.2])
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        a0 = rng.uniform(0, 6.28)
        op = rng.uniform(0.25, 0.7)
        for k in range(5):
            a = a0 + k * 2 * np.pi / 5
            d = np.cos(a) * u + np.sin(a) * v
            s = -np.sin(a) * u + np.cos(a) * v
            if seg == 1:
                M.add([c - s * size * 0.15, c + s * size * 0.15, c + d * size + s * size * 0.45 + n * size * op, c + d * size - s * size * 0.45 + n * size * op], [[0, 1, 2, 3]], mat, [(0, 0), (1, 0), (1, 1), (0, 1)])
                continue
            P = [c - s * size * 0.08, c + s * size * 0.08, c + d * size * 0.6 + s * size * 0.42 + n * size * op * 0.45, c + d * size * 0.6 - s * size * 0.42 + n * size * op * 0.45, c + d * size * 1.05 + s * size * 0.24 + n * size * op, c + d * size * 1.05 - s * size * 0.24 + n * size * op]
            M.add(P, [[0, 1, 2, 3], [3, 2, 4, 5]], mat, [(0, 0), (1, 0), (1, 0.55), (0, 0.55), (0, 0.55), (1, 0.55), (1, 1), (0, 1)])
    return M


def branchset(aid="jacaranda_tree", name="jacaranda_tree_geometry_nodes", trunk="jacaranda_tree_trunk_LOD0"):
    b = load(aid, [name])[0]
    b.modifiers.clear()
    tr = load(aid, [trunk])[0]
    return b, tr


def twigs(b, n, q=0.45, seed=0):
    me = b.data
    v = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    ls = np.zeros(len(me.polygons), np.int32)
    lt = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", ls)
    me.polygons.foreach_get("loop_total", lt)
    vi = np.zeros(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    k = lt == 4
    f = vi[ls[k][:, None] + np.arange(4)]
    p = v[f]
    e = np.linalg.norm(np.roll(p, -1, 1) - p, axis=2)
    w, L = np.minimum(e[:, 0] + e[:, 2], e[:, 1] + e[:, 3]) / 2, np.maximum(e[:, 0] + e[:, 2], e[:, 1] + e[:, 3]) / 2
    th = np.quantile(w, q)
    s = w <= th
    rng = np.random.default_rng(seed)
    P, Lw = p[s], L[s]
    i = rng.choice(len(P), n, p=Lw / Lw.sum())
    a, c = rng.uniform(0, 1, (2, n, 1))
    q = P[i]
    return (q[:, 0] * (1 - a) + q[:, 1] * a) * (1 - c) + (q[:, 3] * (1 - a) + q[:, 2] * a) * c, v


def sakura(name="SRC_sakura", clusters=26000, far=True, scale=0.55, q=0.5, seed=1, bark=True, size=None):
    b, tr = branchset()
    pts, _ = twigs(b, clusters, q, seed)
    rng = np.random.default_rng(seed)
    mat = m_petal()
    if bark:
        bk = kit.pbr("sakurabark", "sakura_bark", 1.4, val=0.55, tint=(0.75, 0.66, 0.62))
        for o in (b, tr):
            for i in range(len(o.data.materials)):
                o.data.materials[i] = bk
    if not far:
        return b, tr, pts, mat
    sz = size or 0.10
    K = [blossom(np.random.default_rng(50 + i), 5, sz * 0.55, sz * 0.75, mat, 1) for i in range(12)]
    M = Mesh()
    grp = rng.integers(0, 12, clusters)
    for i in range(12):
        kv, kf = np.concatenate(K[i].v), np.concatenate(K[i].f)
        kuv = np.concatenate(K[i].uv)
        S = pts[grp == i]
        a = rng.uniform(0, 6.28, len(S))
        c, s = np.cos(a), np.sin(a)
        R = np.stack([np.stack([c, -s, 0 * c], -1), np.stack([s, c, 0 * c], -1), np.stack([0 * c, 0 * c, 1 + 0 * c], -1)], 1)
        V = np.einsum("nij,kj->nki", R, kv) * rng.uniform(0.7, 1.35, (len(S), 1, 1)) + S[:, None] + rng.normal(0, 0.03, (len(S), 1, 3))
        F = kf[None] + np.arange(len(S))[:, None, None] * len(kv)
        M.add(V.reshape(-1, 3), F.reshape(-1, 4), mat, np.tile(kuv, (len(S), 1)))
    o = M.build(name + "_fl")
    bpy.ops.object.select_all(action="DESELECT")
    for x in (b, tr):
        if not x.users_collection:
            bpy.context.scene.collection.objects.link(x)
    for x in (o, b, tr):
        x.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.join()
    o.data.transform(__import__("mathutils").Matrix.Scale(scale, 4))
    return source(name, [o])


LEAVES = {
    "spring": [(0.0, (0.046, 0.090, 0.018)), (0.5, (0.080, 0.140, 0.028)), (1.0, (0.125, 0.175, 0.042))],
    "summer": [(0.0, (0.018, 0.042, 0.011)), (0.5, (0.032, 0.066, 0.015)), (1.0, (0.058, 0.094, 0.023))],
    "autumn": [(0.0, (0.066, 0.072, 0.019)), (0.20, (0.170, 0.108, 0.022)), (0.46, (0.270, 0.112, 0.020)), (0.70, (0.215, 0.050, 0.015)), (0.86, (0.290, 0.175, 0.034)), (1.0, (0.110, 0.038, 0.015))],
    "winter": [(0.0, (0.016, 0.030, 0.013)), (1.0, (0.032, 0.048, 0.021))],
    "ginkgo": [(0.0, (0.300, 0.190, 0.024)), (0.5, (0.460, 0.300, 0.038)), (1.0, (0.560, 0.400, 0.075))],
}


def m_leaf(season, snow=0.0):
    m, t, out = material("leaf_" + season)
    if not t:
        return m
    geo = t.n("ShaderNodeNewGeometry")
    r = t.n("ShaderNodeTexWhiteNoise", {"Vector": t.vmath("FLOOR", t.vmath("SCALE", geo.outputs["Position"], scale=5.0))}).outputs[0]
    at = t.math("ADD", t.attr("tint", "INSTANCER").outputs["Fac"], t.math("MULTIPLY", t.math("SUBTRACT", r, 0.5), 0.24))
    c = t.hsv(t.ramp(at, LEAVES[season]), 0.5, 1.0, t.smap(t.math("FRACT", t.math("MULTIPLY", r, 7.7)), 0, 1, 0.62, 1.38, False))
    if snow:
        nz = t.math("ABSOLUTE", t.n("ShaderNodeSeparateXYZ", {"Vector": geo.outputs["True Normal"]}).outputs[2])
        c = t.mix(t.math("MULTIPLY", t.smap(nz, 0.25, 0.6), snow), c, (0.84, 0.88, 0.94))
    b = t.n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": 0.5, "Specular IOR Level": 0.35})
    tl = t.n("ShaderNodeBsdfTranslucent", {"Color": t.hsv(c, 0.492, 1.1, 1.35)})
    mx = t.n("ShaderNodeMixShader", {"Fac": 0.38})
    t.nt.links.new(b.outputs[0], mx.inputs[1])
    t.nt.links.new(tl.outputs[0], mx.inputs[2])
    t.nt.links.new(mx.outputs[0], out.inputs[0])
    kit.aov(t, "sway", 0.6)
    return m


def leaflets(M, mat, pts, out, size, rng):
    n = len(pts)
    unit = lambda a: a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-6)
    u = unit(out + rng.normal(0, 0.75, (n, 3)))
    w = unit(np.cross(u, rng.normal(0, 1, (n, 3))))
    L = size * rng.uniform(0.65, 1.35, (n, 1))
    V = np.stack([pts - w * L * 0.10, pts + u * L * 0.5 - w * L * 0.30, pts + u * L, pts + u * L * 0.5 + w * L * 0.30], 1)
    M.add(V.reshape(-1, 3), np.arange(n * 4).reshape(-1, 4), mat, np.tile([(0.5, 0), (0, 0.5), (0.5, 1), (1, 0.5)], (n, 1)))


def shrub(season, snow=0.0, variants=4, n=2600, size=0.19):
    name = "SRC_shrub_" + season
    if bpy.data.collections.get(name):
        return bpy.data.collections[name]
    mat, core = m_leaf(season, snow), kit.simple("shrubcore", (0.010, 0.013, 0.007), 1.0)
    objs = []
    for i in range(variants):
        rng = np.random.default_rng(700 + i)
        c = rng.normal(0, 1, (9, 3)) * [0.44, 0.44, 0.24]
        c[:, 2] = np.abs(c[:, 2]) + 0.22
        rad = rng.uniform(0.26, 0.48, 9)
        j = rng.choice(9, n * 2, p=rad**2 / (rad**2).sum())
        d = rng.normal(0, 1, (n * 2, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        p = c[j] + d * rad[j, None] * rng.uniform(0.72, 1.06, (n * 2, 1))
        k = (np.linalg.norm(p[:, None] - c[None], axis=2) > rad[None] * 0.70).all(1) & (p[:, 2] > 0.02)
        M = Mesh()
        leaflets(M, mat, p[k][:n], d[k][:n], size, rng)
        for q, r in zip(c, rad):
            M.box(tuple(q), (r * 1.05, r * 1.05, r * 1.05), core, rng.uniform(0, 1.5))
        objs.append(M.build(f"shrub_{season}_{i}"))
    return source(name, objs)


def leafy(season, snow=0.0, clusters=5200, scale=0.5, q=0.5, seed=4):
    name = "SRC_leafy_" + season
    if bpy.data.collections.get(name):
        return bpy.data.collections[name]
    b, tr = branchset()
    pts, _ = twigs(b, clusters, q, seed)
    bark = kit.pbr("leafybark", "sakura_bark", 1.4, val=0.62, tint=(0.80, 0.76, 0.70))
    for o in (b, tr):
        for i in range(len(o.data.materials)):
            o.data.materials[i] = bark
    objs = [b, tr]
    if season != "winter":
        rng = np.random.default_rng(seed)
        mid = pts.mean(0)
        P = np.repeat(pts, 7, 0) + rng.normal(0, 0.17, (clusters * 7, 3))
        out = P - mid
        M = Mesh()
        leaflets(M, m_leaf(season, snow), P, out / (np.linalg.norm(out, axis=1, keepdims=True) + 1e-6) + [0, 0, 0.35], 0.30, rng)
        objs.insert(0, M.build(name + "_lv"))
    bpy.ops.object.select_all(action="DESELECT")
    for x in objs:
        if not x.users_collection:
            bpy.context.scene.collection.objects.link(x)
        x.select_set(True)
    o = objs[0]
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.join()
    o.data.transform(__import__("mathutils").Matrix.Scale(scale, 4))
    return source(name, [o])
