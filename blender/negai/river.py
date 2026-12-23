import math

import numpy as np

import city
import kit
import land
import plants
from kit import Mesh


def build(c, q):
    kit.camera((-1.2, -6.0, 4.55), 1.5, c["pitch"], c["fov"], near=0.05, far=5e4, dof=c.get("dof"))
    M = Mesh()
    conc = kit.pbr("rwall", "japanese_stone_wall", 3.2, val=0.9, dirt=0.4)
    walk = kit.pbr("rwalk", "grey_stone_path", 2.6, val=0.85)
    rail = kit.simple("rrail", (0.10, 0.085, 0.075), 0.5, 0.3)
    W = 6.6
    for s in (-1, 1):
        q4 = [(s * W, -20, -0.9), (s * W, 420, -0.9), (s * (W + 0.55), 420, 3.05), (s * (W + 0.55), -20, 3.05)]
        M.quad(*(q4 if s < 0 else q4[::-1]), conc)
        M.box((s * (W + 0.62), 200, 3.14), (0.42, 440, 0.20), kit.simple("rcap", (0.36, 0.35, 0.33), 0.8))
        M.box((s * (W + 4.4), 200, 2.98), (7.4, 440, 0.16), walk)
        for y in np.arange(-12, 150, 1.6):
            M.box((s * (W + 0.62), y, 3.68), (0.055, 0.055, 0.95), rail)
        for z in (3.50, 3.82, 4.14):
            M.tube([(s * (W + 0.62), -14, z), (s * (W + 0.62), 300, z)], 0.026, rail, 8)
        M.box((s * (W + 14), 200, 2.6), (14, 440, 0.6), kit.simple("rroad", (0.11, 0.11, 0.11), 0.8))
    M.build("river")
    X, Y = np.meshgrid(np.linspace(-W - 0.2, W + 0.2, 8), np.linspace(-20, 420, 60))
    kit.grid_mesh("water", X, Y, X * 0 + 0.0, None, water())
    B = Mesh()
    B.quad((-W - 0.5, -20, -0.7), (W + 0.5, -20, -0.7), (W + 0.5, 420, -0.7), (-W - 0.5, 420, -0.7), kit.simple("rbed", (0.035, 0.040, 0.026), 0.9))
    B.build("bed")
    far = plants.sakura(clusters=int(62000 * min(1, 0.4 + 0.6 * q)), scale=0.52, q=0.56, size=0.095)
    rng = np.random.default_rng(5)
    P, S, T, R = [], [], [], []
    for s in (-1, 1):
        for y in np.arange(3.0, 330, 7.2):
            P.append((s * (W + 2.1) + rng.uniform(-0.25, 0.25), y + rng.uniform(-0.8, 0.8) + (3.1 if s > 0 else 0), 3.0))
            S.append(rng.uniform(0.86, 1.12))
            T.append((rng.normal(0, 0.03), -s * 0.0))
            R.append(rng.uniform(0, 6.28))
    kit.scatter("trees", np.array(P), far, scale=np.array(S), rz=np.array(R), seed=3)
    pet = Mesh()
    mat = plants.m_petal()
    pet.add([(-0.0075, 0, 0), (0.0075, 0, 0), (0.0065, 0.014, 0.001), (-0.0065, 0.014, 0.001)], [[0, 1, 2, 3]], mat)
    one = pet.build("petal1")
    raft = Mesh()
    g = np.random.default_rng(1)
    for _ in range(46):
        a = g.uniform(0, 6.28)
        x, y = g.normal(0, 0.06, 2)
        c0, s0 = math.cos(a), math.sin(a)
        v = np.array([(-0.0075, 0), (0.0075, 0), (0.0065, 0.014), (-0.0065, 0.014)]) @ np.array([[c0, s0], [-s0, c0]])
        raft.add(np.concatenate([v + [x, y], np.full((4, 1), g.uniform(0, 0.002))], 1), [[0, 1, 2, 3]], mat)
    ps = plants.source("SRC_petal", [one, raft.build("raft")])
    N = land.Noise(6)
    n = int(230000 * min(1, 0.35 + 0.65 * q))
    p = np.stack([rng.uniform(-W + 0.05, W - 0.05, n), 0.5 + 95 * rng.uniform(0, 1, n) ** 1.35], -1)
    d = N.fbm(p[:, 0], p[:, 1] * 0.32, 2.6, 4) + 0.35 * np.abs(p[:, 0] / W) ** 3
    k = d > 0.10 - 0.13 * rng.random(n)
    p, d = p[k], d[k]
    idx = (d > 0.12).astype(int)
    kit.scatter("float", np.concatenate([p, np.full((len(p), 1), 0.004)], 1), ps, idx=idx, scale=rng.uniform(0.9, 1.6, len(p)), seed=4)
    m = 30000
    g2 = np.stack([rng.choice([-1, 1], m) * rng.uniform(W + 0.9, W + 7.5, m), rng.uniform(-3, 70, m), np.full(m, 3.066)], -1)
    kit.scatter("ground_petals", g2, ps, idx=np.zeros(m, int), scale=rng.uniform(0.9, 1.6, m), seed=5)
    C = city.City()
    for s in (-1, 1):
        y = -10
        while y < 330:
            w = rng.uniform(9, 17)
            C.box(s * (W + 15.5 + rng.uniform(0, 2)), y + w / 2, 2.6, 11, w - 0.6, rng.choice([7, 9.5, 12.5, 16, 22]), 0, rng.random())
            y += w
    for _ in range(46):
        C.box(rng.normal(0, 90), rng.uniform(340, 900), 0, rng.uniform(16, 34), rng.uniform(16, 30), rng.uniform(24, 120), rng.uniform(-0.1, 0.1), rng.random())
    C.build("rcity", city.m_facade("facade_r", lit=0.0, future=0.0, base=(0.52, 0.50, 0.46), floor=3.1, bay=2.0, frac=0.4), "prac")
    bon = Mesh()
    pk = kit.simple("bonbori", (0.80, 0.52, 0.58), 0.7)
    for s in (-1, 1):
        for y in np.arange(4.5, 120, 7.2):
            x = s * (W + 0.62)
            bon.tube([(x, y, 4.1), (x, y, 5.0)], 0.02, rail, 6)
            bon.tube([(x, y, 5.0), (x, y, 5.42)], [0.12, 0.17], pk, 6)
            bon.tube([(x, y, 5.42), (x, y, 5.50)], [0.21, 0.03], rail, 6)
    bon.build("bonbori")
    c["cam"] = [-1.2, -6.0, 4.55]
    return []


def water():
    m, t, out = kit.material("rwater")
    if t:
        pos = t.n("ShaderNodeNewGeometry").outputs["Position"]
        st = t.n("ShaderNodeMapping", {"Vector": pos, "Scale": (1.0, 0.45, 1.0)}).outputs[0]
        w = t.math("ADD", t.math("MULTIPLY", t.noise(st, 3.2, 4, 0.55), 0.7), t.noise(st, 0.7, 2))
        n = kit.bump(t, w, 1.0, 0.006)
        tr = t.n("ShaderNodeBsdfTransparent", {"Color": (0.30, 0.38, 0.28)})
        gl = t.n("ShaderNodeBsdfGlossy", {"Color": (1, 1, 1), "Roughness": 0.02, "Normal": n})
        mx = t.n("ShaderNodeMixShader", {"Fac": t.n("ShaderNodeFresnel", {"IOR": 1.40, "Normal": n})})
        t.nt.links.new(tr.outputs[0], mx.inputs[1])
        t.nt.links.new(gl.outputs[0], mx.inputs[2])
        t.nt.links.new(mx.outputs[0], out.inputs[0])
        kit.aov(t, "water", 1.0)
    return m
