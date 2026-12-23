import math

import bpy
import numpy as np

import kit
import land
import plants
import town
import village
from kit import Mesh, bsdf, bump, material, pbr_nodes

SEASON = {
    "spring": dict(ground="leafy_grass", gt=(0.95, 1.0, 0.75), gv=0.75, grass="spring", rice="seedling", canopy=[(0.25, (0.016, 0.030, 0.010)), (0.5, (0.045, 0.075, 0.018)), (0.75, (0.11, 0.15, 0.04))], field=[(0.0, (0.07, 0.11, 0.03)), (0.5, (0.13, 0.17, 0.05)), (1.0, (0.16, 0.13, 0.08))]),
    "summer": dict(ground="leafy_grass", gt=(0.8, 1.0, 0.6), gv=0.6, grass="summer", rice="summer", canopy=[(0.25, (0.010, 0.022, 0.007)), (0.5, (0.026, 0.055, 0.013)), (0.75, (0.055, 0.095, 0.022))], field=[(0.0, (0.05, 0.11, 0.02)), (0.6, (0.09, 0.17, 0.03)), (1.0, (0.12, 0.16, 0.05))]),
    "autumn": dict(ground="withered_grass", gt=(1.0, 0.95, 0.75), gv=0.7, grass="autumn", rice="gold", canopy=[(0.22, (0.016, 0.026, 0.009)), (0.45, (0.10, 0.075, 0.016)), (0.6, (0.22, 0.085, 0.018)), (0.8, (0.26, 0.15, 0.03))], field=[(0.0, (0.38, 0.27, 0.07)), (0.6, (0.30, 0.22, 0.07)), (1.0, (0.13, 0.13, 0.05))]),
    "winter": dict(ground="withered_grass", gt=(0.9, 0.88, 0.8), gv=0.6, grass="winter", rice="stubble", canopy=[(0.25, (0.014, 0.018, 0.012)), (0.5, (0.05, 0.045, 0.035)), (0.75, (0.09, 0.08, 0.065))], field=[(0.0, (0.16, 0.13, 0.08)), (1.0, (0.10, 0.09, 0.06))]),
}


TURF = {
    "leafy_grass": dict(dark=(0.018, 0.032, 0.009), mid=(0.046, 0.078, 0.019), lite=(0.105, 0.150, 0.040), dry=(0.170, 0.142, 0.074), soil=(0.074, 0.053, 0.034), kare=0.40),
    "withered_grass": dict(dark=(0.028, 0.032, 0.012), mid=(0.082, 0.080, 0.028), lite=(0.170, 0.140, 0.052), dry=(0.250, 0.190, 0.092), soil=(0.074, 0.055, 0.036), kare=0.62),
}


PAVED = 0.74
LAWN = {
    "spring": ((0.030, 0.060, 0.018), (0.055, 0.095, 0.028), (0.075, 0.100, 0.030)),
    "summer": ((0.018, 0.036, 0.010), (0.036, 0.060, 0.016), (0.062, 0.074, 0.024)),
    "autumn": ((0.070, 0.066, 0.022), (0.135, 0.098, 0.034), (0.048, 0.064, 0.020)),
    "winter": ((0.060, 0.056, 0.036), (0.090, 0.080, 0.050), (0.050, 0.050, 0.030)),
}


def m_ground(S, snow, flooded, rice=None, neo=0.0, fallow=0.0, season="spring"):
    m, t, out = material("ground")
    pos = t.n("ShaderNodeNewGeometry").outputs["Position"]
    nrm = t.n("ShaderNodeSeparateXYZ", {"Vector": t.n("ShaderNodeNewGeometry").outputs["Normal"]}).outputs[2]
    A = {k: t.attr(k).outputs["Fac"] for k in ("paddy", "bank", "cell", "road", "yard", "forest", "far", "dist", "urb", "riv")}
    g = pbr_nodes(t, S["ground"], pos, 2.6)
    n1 = t.noise(pos, 0.035, 6, 0.6)
    n2 = t.noise(pos, 0.9, 6, 0.65)
    col = t.hsv(g["diff"], 0.5, 0.95, S["gv"])
    col = t.mix(1.0, col, (*S["gt"], 1), "MULTIPLY")
    F = TURF[S["ground"]]
    lush = S["grass"] == "summer"
    vt = t.n("ShaderNodeTexVoronoi", {"Vector": t.vmath("ADD", pos, t.vmath("SCALE", t.n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 1.7, "Detail": 2.0}).outputs["Color"], scale=0.5)), "Scale": 1.9, "Randomness": 1.0}, feature="F1")
    tuf = t.smap(vt.outputs["Distance"], 0.10, 0.78, 1.0, 0.0)
    tp = t.n("ShaderNodeSeparateColor", {"Color": vt.outputs["Color"]})
    p3, p12 = t.noise(pos, 0.34, 6, 0.68), t.noise(pos, 0.075, 5, 0.62)
    turf = t.mix(t.smap(t.math("ADD", t.math("MULTIPLY", tp.outputs[0], 0.45), t.math("MULTIPLY", n2, 0.75)), 0.30, 0.85), F["mid"], F["lite"])
    turf = t.mix(t.smap(p12, 0.60, 0.44), turf, F["dark"])
    kare = F["kare"] * (0.35 if lush else 1.0)
    turf = t.mix(t.math("MULTIPLY", t.smap(t.math("ADD", t.math("MULTIPLY", p3, 0.8), t.math("MULTIPLY", tp.outputs[1], 0.2)), 0.66 - 0.28 * kare, 0.80 - 0.22 * kare), min(1.0, kare * 1.5)), turf, F["dry"])
    turf = t.mix(t.math("MULTIPLY", t.smap(nrm, 0.86, 0.60), t.smap(p3, 0.44, 0.62, 0.0, 0.75)), turf, F["soil"])
    turf = t.hsv(turf, t.smap(n1, 0.3, 0.7, 0.488, 0.512), 1.12 if lush else 0.95, t.math("MULTIPLY", t.smap(tuf, 0.0, 1.0, 0.34, 1.22, False), t.smap(n1, 0.3, 0.7, *((0.56, 0.86) if lush else (0.78, 1.15)))))
    col = t.mix(0.72, col, turf)
    rough = 0.9
    mud = pbr_nodes(t, "brown_mud_02", pos, 2.2)
    dry = t.mix(t.smap(n2, 0.35, 0.7), t.hsv(mud["diff"], 0.5, 0.75, 0.75), (0.13, 0.10, 0.06))
    pad = t.hsv(mud["diff"], 0.5, 0.8, 0.45) if flooded else dry
    if rice:
        r0, r1 = rice[1][len(rice[1]) // 2][1], rice[1][-1][1]
        k0 = rice[2]
        rc = t.mix(t.smap(t.noise(pos, 2.4, 6, 0.7), 0.3, 0.7), tuple(k0 * (0.75 * a + 0.25 * b) for a, b in zip(r0, r1)), tuple(k0 * b for b in r1))
        wave = t.noise(t.n("ShaderNodeMapping", {"Vector": pos, "Rotation": (0, 0, 0.6), "Scale": (0.05, 0.16, 0.1)}).outputs[0], 1.0, 5, 0.6)
        rc = t.hsv(rc, t.smap(A["cell"], 0, 1, 0.486, 0.508, False), t.smap(A["cell"], 0, 1, 1.12, 0.98, False), t.math("MULTIPLY", t.smap(t.math("FRACT", t.math("MULTIPLY", A["cell"], 7.13)), 0, 1, 0.58, 1.12, False), t.smap(wave, 0.32, 0.68, 0.78, 1.12)))
        k = rice[0] if flooded else 1.0
        pad = t.mix(t.math("MULTIPLY", t.smap(A["dist"], 0.25, 0.29), k), pad, rc)
    furrow = None
    if fallow:
        c, s = math.cos(0.32), math.sin(0.32)
        px = t.n("ShaderNodeSeparateXYZ", {"Vector": pos})
        u = t.math("ADD", t.math("ADD", t.math("MULTIPLY", px.outputs[0], s), t.math("MULTIPLY", px.outputs[1], c)), t.math("MULTIPLY", t.noise(pos, 0.12, 2), 1.6))
        furrow = t.smap(t.math("ABSOLUTE", t.math("SUBTRACT", t.math("FRACT", t.math("DIVIDE", u, 1.15)), 0.5)), 0.08, 0.42)
        till = t.hsv(t.mix(0.5, mud["diff"], (0.088, 0.062, 0.042)), 0.5, 0.95, t.math("MULTIPLY", t.smap(furrow, 0, 1, 0.42, 1.0, False), t.smap(n2, 0.3, 0.7, 0.72, 1.12)))
        bl = t.smap(t.math("ADD", t.math("MULTIPLY", t.noise(pos, 3.2, 4, 0.7), 0.6), t.math("MULTIPLY", p3, 0.55)), 0.50, 0.68)
        renge = t.mix(t.math("MULTIPLY", bl, 0.62), t.mix(t.smap(n2, 0.3, 0.7), F["dark"], F["mid"]), (0.42, 0.165, 0.330))
        dryc = t.mix(t.math("LESS_THAN", A["cell"], fallow * 0.40), till, renge)
        pad = t.mix(t.math("LESS_THAN", A["cell"], fallow), pad, dryc)
        furrow = t.math("MULTIPLY", t.math("MULTIPLY", furrow, A["paddy"]), t.math("MULTIPLY", t.math("LESS_THAN", A["cell"], fallow), t.math("GREATER_THAN", A["cell"], fallow * 0.40)))
    col = t.mix(A["paddy"], col, pad)
    wl = pbr_nodes(t, "japanese_stone_wall", pos, 2.6)
    wall = t.math("MULTIPLY", t.math("MULTIPLY", t.smap(nrm, 0.78, 0.62), t.smap(t.noise(pos, 1 / 38.0, 3), 0.47, 0.51)), t.math("MULTIPLY", t.smap(A["bank"], 0.4, 0.8), t.smap(p3, 0.70, 0.56)))
    col = t.mix(wall, col, t.mix(t.smap(n2, 0.46, 0.66), t.hsv(wl["diff"], 0.5, 0.65, 0.44), F["dark"]))
    lv = pbr_nodes(t, "brown_mud_leaves_01", pos, 3.0)
    ym = t.smap(t.math("ADD", A["yard"], t.math("ADD", t.math("MULTIPLY", t.math("SUBTRACT", n2, 0.5), 0.6), t.math("MULTIPLY", t.math("SUBTRACT", p3, 0.5), 1.9))), 0.46, 0.66)
    yd = t.mix(t.smap(t.noise(pos, 1.6, 7, 0.75), 0.38, 0.66), t.hsv(lv["diff"], 0.5, 0.72, 0.62), t.hsv(lv["diff"], 0.5, 0.62, 1.05))
    col = t.mix(ym, col, yd)
    ff = pbr_nodes(t, "forrest_ground_01", pos, 3.5)
    col = t.mix(t.math("MULTIPLY", A["forest"], t.math("SUBTRACT", 1.0, A["far"])), col, t.hsv(ff["diff"], 0.5, 0.9, 0.55))
    asp = pbr_nodes(t, "asphalt_02", pos, 2.5)
    col = t.mix(A["road"], col, t.hsv(asp["diff"], 0.5, 0.7, t.smap(n2, 0.2, 0.8, 0.8, 1.15)))
    vor = t.n("ShaderNodeTexVoronoi", {"Vector": pos, "Scale": 1 / 11.0, "Randomness": 1.0}, feature="F1")
    crown = t.math("SUBTRACT", 1.0, vor.outputs["Distance"])
    pick = t.n("ShaderNodeSeparateColor", {"Color": vor.outputs["Color"]}).outputs[0]
    zone = t.noise(pos, 1 / 420.0, 5, 0.6)
    pk = t.math("ADD", t.math("MULTIPLY", pick, 0.42), t.math("MULTIPLY", zone, 0.72))
    cano = t.ramp(pk, [(p + 0.05, c) for p, c in S["canopy"]])
    cano = t.hsv(cano, 0.5, 1.0, t.smap(crown, 0.25, 0.95, 0.25, 1.35))
    fv = t.n("ShaderNodeTexVoronoi", {"Vector": t.n("ShaderNodeMapping", {"Vector": pos, "Rotation": (0, 0, 0.42), "Scale": (1.0, 0.42, 1.0)}).outputs[0], "Scale": 1 / 46.0, "Randomness": 0.35}, distance="CHEBYCHEV")
    fp = t.n("ShaderNodeSeparateColor", {"Color": fv.outputs["Color"]}).outputs[1]
    fld = t.ramp(fp, S["field"])
    fld = t.hsv(fld, 0.5, 0.82, t.smap(fv.outputs["Distance"], 0.40, 0.5, 0.95, 0.7))
    blk = t.n("ShaderNodeTexVoronoi", {"Vector": t.n("ShaderNodeMapping", {"Vector": pos, "Rotation": (0, 0, 0.42)}).outputs[0], "Scale": 1 / 330.0, "Randomness": 0.55}, distance="CHEBYCHEV")
    fld = t.hsv(fld, 0.5, 1.0, t.smap(t.n("ShaderNodeSeparateColor", {"Color": blk.outputs["Color"]}).outputs[0], 0, 1, 0.72, 1.18, False))
    gro = t.smap(t.math("ADD", t.noise(pos, 1 / 240.0, 7, 0.68), t.math("MULTIPLY", t.noise(pos, 1 / 1400.0, 2), 0.35)), 0.76, 0.80)
    fld = t.mix(gro, fld, t.mix(t.noise(pos, 1 / 9.0, 3), (0.010, 0.018, 0.007), S["canopy"][1][1]))
    n3 = t.noise(pos, 1 / 14.0, 4, 0.65)
    urb = t.ramp(n3, [(0.34, (0.050, 0.070, 0.028)), (0.42, (0.150, 0.145, 0.135)), (0.55, (0.215, 0.210, 0.200)), (0.66, (0.120, 0.120, 0.122))])
    fld = t.mix(t.smap(A["urb"], 0.18, 0.55), fld, urb)
    rv = t.math("ADD", A["riv"], t.math("MULTIPLY", t.math("SUBTRACT", t.noise(pos, 1 / 70.0, 4), 0.5), 0.34))
    fld = t.mix(t.smap(rv, 0.80, 0.92), t.mix(t.smap(n3, 0.4, 0.6), (0.30, 0.285, 0.26), (0.10, 0.12, 0.05)), fld)
    wet = t.smap(rv, 0.55, 0.50) if not flooded else t.math("MAXIMUM", t.smap(rv, 0.55, 0.50), t.math("MULTIPLY", t.math("MULTIPLY", t.math("GREATER_THAN", fp, 0.46), t.smap(fv.outputs["Distance"], 0.46, 0.44)), t.math("MULTIPLY", t.smap(A["urb"], 0.25, 0.10), t.smap(gro, 0.3, 0.1))))
    wet = t.math("MULTIPLY", t.math("MULTIPLY", wet, A["far"]), t.smap(A["forest"], 0.12, 0.04))
    farc = t.mix(A["forest"], fld, t.hsv(cano, 0.5, 1.0, 0.55))
    col = t.mix(A["far"], col, farc)
    hb = t.math("MULTIPLY", t.math("MULTIPLY", A["far"], A["forest"]), crown)
    nm = t.n("ShaderNodeNormalMap", {"Color": g["nor"], "Strength": 0.7}).outputs[0]
    open_ = t.math("MULTIPLY", t.math("SUBTRACT", 1.0, t.math("MAXIMUM", A["paddy"], A["far"])), t.math("SUBTRACT", 1.0, t.math("MAXIMUM", A["road"], t.math("MAXIMUM", wall, ym))))
    hg = t.math("ADD", t.math("MULTIPLY", hb, 6.0), t.math("MULTIPLY", t.noise(pos, 4.0, 5, 0.6), 0.05))
    hg = t.math("ADD", hg, t.math("MULTIPLY", t.math("MULTIPLY", tuf, open_), 0.19 * (1 - 0.8 * snow)))
    if furrow is not None:
        hg = t.math("ADD", hg, t.math("MULTIPLY", furrow, 0.16))
    nn = bump(t, hg, 1.0, 1.0, nm)
    nn = t.vmath("NORMALIZE", t.mix(wall, nn, t.n("ShaderNodeNormalMap", {"Color": wl["nor"], "Strength": 1.0}).outputs[0]))
    if snow:
        lay = t.math("ADD", t.math("MULTIPLY", n2, 0.35), t.smap(nrm, 0.45, 0.8))
        cov = t.math("MULTIPLY", t.smap(lay, 0.55, 0.9), snow)
        trees = t.math("MULTIPLY", t.math("MULTIPLY", A["far"], A["forest"]), t.smap(crown, 0.35, 0.8, 0.75, 0.25))
        cov = t.math("MULTIPLY", cov, t.math("SUBTRACT", 1.0, trees))
        cov = t.math("MULTIPLY", cov, t.math("SUBTRACT", 1.0, t.math("MULTIPLY", A["road"], 0.35)))
        col = t.mix(cov, col, (0.84, 0.88, 0.93))
        nn = bump(t, t.noise(pos, 0.8, 7, 0.55), 0.35, 0.12, nn)
        rough = t.fmix(cov, 0.9, 0.5)
    em, es = None, None
    if neo:
        near = t.math("SUBTRACT", 1.0, A["far"])
        pv = t.n("ShaderNodeTexBrick", {"Vector": t.n("ShaderNodeMapping", {"Vector": pos, "Rotation": (0, 0, 0.35)}).outputs[0], "Color1": (0.155, 0.158, 0.162, 1), "Color2": (0.215, 0.215, 0.212, 1), "Mortar": (0.05, 0.05, 0.052, 1), "Scale": 1.0, "Mortar Size": 0.02, "Brick Width": 2.4, "Row Height": 1.2}).outputs[0]
        pav = t.hsv(pv, 0.5, 1.0, t.smap(t.noise(pos, 0.11, 5), 0.3, 0.7, 0.72, 1.18))
        l0, l1, l2 = LAWN[season]
        lawn = t.mix(t.smap(t.noise(pos, 0.16, 5, 0.65), 0.40, 0.62), t.mix(t.smap(n2, 0.3, 0.7), l0, l1), l2)
        lawn = t.hsv(lawn, 0.5, 1.0, t.smap(t.noise(pos, 2.2, 5, 0.7), 0.28, 0.72, 0.52, 1.35))
        pick2 = t.math("GREATER_THAN", A["cell"], PAVED)
        col = t.mix(A["paddy"], col, t.mix(pick2, lawn, pav)) if not snow else col
        edge = t.math("MULTIPLY", t.smap(A["bank"], 0.55, 0.95), t.smap(nrm, 0.93, 0.985))
        gate = t.math("MULTIPLY", t.smap(t.noise(pos, 1 / 58.0, 2), 0.50, 0.58), t.smap(A["dist"], 0.17, 0.24))
        e1 = t.math("MULTIPLY", t.math("MULTIPLY", edge, near), gate)
        kerb = t.math("MULTIPLY", t.math("MULTIPLY", A["road"], t.math("SUBTRACT", 1.0, A["road"])), 4.0)
        post = t.n("ShaderNodeTexVoronoi", {"Vector": pos, "Scale": 1 / 8.5, "Randomness": 0.35}, voronoi_dimensions="2D").outputs["Distance"]
        pool = t.math("MULTIPLY", A["road"], t.smap(post, 0.42, 0.02, 0.012, 0.17))
        em = t.mix(t.smap(A["road"], 0.0, 0.2), (0.62, 0.84, 1.0), (1.0, 0.76, 0.46))
        flow = t.smap(t.noise(pos, 1 / 26.0, 2), 0.35, 0.65, 0.25, 1.2)
        es = t.math("MULTIPLY", t.math("ADD", t.math("MULTIPLY", t.math("MULTIPLY", e1, flow), 0.085), t.math("ADD", t.math("MULTIPLY", kerb, 0.10), pool)), neo)
    b = bsdf(t, out, color=col, rough=rough, normal=nn, spec=0.3, emit=em, emits=es)
    w = t.n("ShaderNodeBsdfPrincipled", {"Base Color": (0.022, 0.026, 0.020, 1), "Roughness": 0.06, "IOR": 1.33})
    mx = t.n("ShaderNodeMixShader", {"Fac": wet})
    t.nt.links.new(b.outputs[0], mx.inputs[1])
    t.nt.links.new(w.outputs[0], mx.inputs[2])
    t.nt.links.new(mx.outputs[0], out.inputs[0])
    kit.aov(t, "sway", t.math("MULTIPLY", t.math("SUBTRACT", 1.0, A["far"]), 0.0))
    return m


def m_water(ripple=1.0):
    m, t, out = material("water")
    pos = t.n("ShaderNodeNewGeometry").outputs["Position"]
    big = t.smap(t.noise(pos, 1 / 38.0, 3), 0.42, 0.62)
    if ripple > 1.5:
        big = t.math("MULTIPLY", t.smap(t.noise(t.n("ShaderNodeMapping", {"Vector": pos, "Rotation": (0, 0, 0.5), "Scale": (1 / 60.0, 1 / 17.0, 1.0)}).outputs[0], 1.0, 5, 0.62), 0.40, 0.66), 2.3)
    w = t.math("ADD", t.math("MULTIPLY", t.noise(pos, 5.0, 3, 0.5), 0.6), t.math("MULTIPLY", t.noise(pos, 1.1, 2), 1.0))
    n = bump(t, w, 1.0, 0.0011 * ripple)
    tr = t.n("ShaderNodeBsdfTransparent", {"Color": (0.55, 0.60, 0.50)})
    gl = t.n("ShaderNodeBsdfGlossy", {"Color": (1, 1, 1), "Roughness": t.fmix(big, 0.012, 0.05), "Normal": n})
    fr = t.n("ShaderNodeFresnel", {"IOR": 1.333, "Normal": n})
    mx = t.n("ShaderNodeMixShader", {"Fac": fr})
    t.nt.links.new(tr.outputs[0], mx.inputs[1])
    t.nt.links.new(gl.outputs[0], mx.inputs[2])
    t.nt.links.new(mx.outputs[0], out.inputs[0])
    kit.aov(t, "water", 1.0)
    return m


def cull(p, cam, az, fov, rmax, pad=3.0):
    d = p[:, :2] - np.asarray(cam)[:2]
    r = np.hypot(d[:, 0], d[:, 1])
    a = np.degrees(np.arctan2(d[:, 0], d[:, 1])) - az
    a = (a + 180) % 360 - 180
    return (r < rmax) & ((np.abs(a) < fov / 2 + pad) | (r < 12))


def jgrid(x0, x1, y0, y1, s, rng, j=0.45):
    X, Y = np.meshgrid(np.arange(x0, x1, s), np.arange(y0, y1, s))
    p = np.stack([X.ravel(), Y.ravel()], -1)
    return p + rng.uniform(-j * s, j * s, p.shape)


class Valley:
    def __init__(self, season="spring", L=None, cam=(0, 0), hc=22.0, az=0.0, fov=54.0, pitch=-6.0, snow=0.0, flooded=None, paddy=None, glow=0.0, q=1.0, seed=1, abandoned=0.0, zcam=None, neo=0.0, sakura=0):
        self.S = SEASON[season]
        self.season, self.cam, self.az, self.fov, self.snow = season, cam, az, fov, snow
        self.flooded = season == "spring" if flooded is None else flooded
        self.paddy = paddy if paddy is not None else self.S["rice"]
        self.L = L or land.Land()
        self.rng = np.random.default_rng(seed)
        self.q = q
        self.ab = abandoned
        self.neo = neo
        self.nsak = sakura
        z = float(self.L.height(np.array([cam[0]], float), np.array([cam[1]], float))["h"][0]) + hc
        self.z = z if zcam is None else zcam
        self.glow = glow
        self.camobj = kit.camera((cam[0], cam[1], self.z), az, pitch, fov)

    def ground(self, na=1500):
        na = int(na * self.q)
        X, Y, R, _ = land.polar(self.cam[0], self.cam[1], self.az, self.fov / 2 + 4, 4, 42000, na, near=0.13 / self.q, kr=0.0017 / self.q, kf=0.0048 / self.q)
        D = self.L.height(X, Y)
        Z = D["h"] - R**2 / (2 * 6371000 * 1.15)
        if not self.flooded and not self.snow and self.paddy in ("summer", "gold"):
            Z = Z + D["paddy"] * land.sstep(R, 265, 300) * plants.RICE[self.paddy]["h"] * 0.8
        Z = Z + self.relief(X, Y, R, D)
        att = {k: D[k] for k in ("paddy", "bank", "cell", "road", "yard", "forest", "far")}
        att["dist"] = R / 1000
        near = Y < 2000
        att["urb"] = np.where(near, 0, town.urban(X, Y))
        att["riv"] = np.where(near, 9, np.minimum(town.RV.dist(X, Y) / 100, 9))
        plain = not hasattr(self.L, "w0")
        fallow = 0.36 if plain and self.flooded and self.paddy == "none" and not self.neo else 0.0
        self.lawn = bool(self.neo) and not self.snow and not self.flooded
        o = kit.grid_mesh("ground", X, Y, Z, att, m_ground(self.S, self.snow, self.flooded, None if self.snow or self.ab > 0.99 or self.paddy == "none" else (0.0, plants.RICE[self.paddy]["stops"], {"summer": 0.46, "gold": 0.56}.get(self.paddy, 0.8)), self.neo, fallow, self.season))
        self.gshape = X.shape
        if self.neo:
            o.lightgroup = "prac"
        if self.flooded:
            wz = np.where((D["lev"] > -1e3) & (D["cell"] >= fallow), D["lev"] + 0.09, D["h"] - 0.7)
            k = np.nonzero(R[:, 0] < 700)[0].max()
            kit.grid_mesh("water", X[:k], Y[:k], wz[:k].astype(np.float32), None, m_water(2.6 if plain else 1.0))
        return o

    def relief(self, x, y, r, D):
        nz = land.Noise(77)
        ridg = 1 - np.abs(nz.fbm(x, y, 420, 5, 0.55))
        return D["far"] * D["forest"] * ((ridg - 0.8) * 46 * land.sstep(r, 1500, 6000) + 5.0 * nz.fbm(x + 900, y, 60, 2) * land.sstep(r, 600, 1400))

    def at(self, p):
        return self.L.height(p[:, 0], p[:, 1])

    def fields(self, r0=280, near=0.0):
        rng = self.rng
        if self.ab < 0.99 and not self.neo and self.paddy != "none":
            p = jgrid(-240, 240, 24, 420, 1.18, rng, 0.02)
            p = p[cull(p, self.cam, self.az, self.fov, r0)]
            D = self.at(p)
            ok = (D["paddy"] > 0.9) & (D["lev"] > -1e3)
            p, lev = p[ok], D["lev"][ok]
            e = 2.0
            gx = self.L.shape(p[:, 0] + e, p[:, 1]) - self.L.shape(p[:, 0] - e, p[:, 1])
            gy = self.L.shape(p[:, 0], p[:, 1] + e) - self.L.shape(p[:, 0], p[:, 1] - e)
            rz = np.round(np.arctan2(gy, gx) / 0.2) * 0.2
            P = np.concatenate([p, lev[:, None] + 0.01], 1)
            if not self.snow:
                wv = self.L.n4.fbm(P[:, 0] * 0.55 + P[:, 1] * 1.6, P[:, 1] * 0.5 - P[:, 0] * 0.2, 26, 3)
                tn = 0.62 * ((D["cell"][ok] * 7.13) % 1.0) + 0.19 + 0.85 * wv + rng.normal(0, 0.05, len(P))
                sc, tn = rng.uniform(0.92, 1.08, len(P)) * (1 + 0.16 * wv), np.clip(tn, 0, 1)
                if near:
                    k = np.hypot(P[:, 0] - self.cam[0], P[:, 1] - self.cam[1]) < near
                    kit.scatter("ricen", P[k], plants.rice_near(), rz=rz[k], scale=sc[k], tint=tn[k], seed=5)
                    P, rz, sc, tn = P[~k], rz[~k], sc[~k], tn[~k]
                kit.scatter("rice", P, plants.rice(self.paddy), rz=rz, scale=sc, tint=tn, seed=3)
            print("rice", len(P))

    def turf(self, r0=110, r1=460, s=0.80):
        rng = np.random.default_rng(23)
        p = jgrid(-280, 280, 60, 470, s, rng)
        d = np.hypot(p[:, 0] - self.cam[0], p[:, 1] - self.cam[1])
        k = (d > r0) & (rng.random(len(p)) < np.clip(170 / np.maximum(d, 1), 0.2, 1) ** 1.5)
        p, d = p[k], d[k]
        k = cull(p, self.cam, self.az, self.fov, r1)
        p, d = p[k], d[k]
        D = self.at(p)
        ok = ((D["paddy"] < 0.03) | (self.lawn & (D["cell"] < PAVED))) & (D["road"] < 0.05) & (D["yard"] < 0.30) & (self.L.n3.fbm(p[:, 0], p[:, 1], 9.0, 3) + rng.normal(0, 0.22, len(p)) > -0.12)
        P = np.concatenate([p[ok], D["h"][ok][:, None] - 0.03], 1)
        n = len(P)
        hue = np.clip(0.5 + 0.9 * self.L.n4.fbm(P[:, 0], P[:, 1], 24, 3) + rng.normal(0, 0.16, n), 0, 1)
        kit.scatter("turf", P, plants.grass(self.S["grass"], far=True), scale=rng.uniform(0.75, 1.5, n) * np.clip(np.sqrt(d[ok] / 170), 1, 1.6), tint=hue, seed=15)
        print("turf", n)

    def banks(self, r0=170, s=0.62):
        rng = self.rng
        if not self.snow and not hasattr(self.L, "w0"):
            self.turf()
        p = jgrid(-230, 230, 4, 330, s, rng)
        d = np.hypot(p[:, 0] - self.cam[0], p[:, 1] - self.cam[1])
        keep = rng.random(len(p)) < np.clip(62 / np.maximum(d, 1), 0.10, 1)
        p, d = p[keep], d[keep]
        c = cull(p, self.cam, self.az, self.fov, r0)
        p, d = p[c], d[c]
        D = self.at(p)
        ok = (D["paddy"] < 0.05) & (D["road"] < 0.05) & (D["yard"] < 0.35)
        P = np.concatenate([p[ok], D["h"][ok][:, None]], 1)
        n = len(P)
        sc = rng.uniform(0.6, 1.25, n) * np.clip(np.sqrt(d[ok] / 62), 1, 2.0) * (0.55 if self.snow else 1.0)
        if self.snow:
            k = rng.random(n) < 0.25
            P, sc = P[k], sc[k]
        kit.scatter("bankgrass", P, plants.grass(self.S["grass"]), scale=sc, seed=5)
        q = jgrid(-230, 230, 60, 640, 4.2, rng)
        q = q[cull(q, self.cam, self.az, self.fov, 640)]
        E = self.at(q)
        ok2 = (E["paddy"] < 0.02) & (E["road"] < 0.05) & (E["yard"] < 0.2) & (rng.random(len(q)) < 0.34)
        Q = np.concatenate([q[ok2], E["h"][ok2][:, None] - 0.05], 1)
        bush = plants.restyle(plants.load("shrub_02", [f"shrub_02_{k}_LOD2" for k in "abcd"]), sat=0.9, val={"spring": 1.0, "summer": 0.75, "autumn": 0.85, "winter": 0.5}[self.season], tint={"autumn": (0.22, 0.12, 0.035, 0.5), "winter": (0.12, 0.09, 0.05, 0.6)}.get(self.season), snow=self.snow, vary=0.3)
        kit.scatter("bush", Q, plants.source("SRC_bush", bush), scale=rng.uniform(0.7, 1.9, len(Q)), seed=6)
        print("grass", len(P))

    def forest(self, rmax=1700):
        rng = self.rng
        win = self.season == "winter"
        con = plants.load("fir_sapling_medium", [f"fir_sapling_medium_{k}_LOD1" for k in "abc"])
        plants.restyle(con, sat=0.85, val=0.62, snow=self.snow * 0.9, vary=0.22, trans=0.2, sway=0.35)
        cs = plants.source("SRC_conifer", con)
        bro = plants.load("island_tree_01", ["island_tree_01_LOD1"]) + plants.load("island_tree_02", ["island_tree_02_LOD1"]) + plants.load("tree_small_02", ["tree_small_02_LOD1"])
        tint = {"autumn": (0.36, 0.13, 0.02, 0.62), "spring": None, "summer": None, "winter": None}[self.season]
        plants.restyle(bro, hue=0.5 if self.season != "spring" else 0.485, sat=0.95, val={"spring": 1.25, "summer": 0.85, "autumn": 1.0, "winter": 0.6}[self.season], tint=tint, snow=self.snow * 0.8, vary=0.3, trans=0.4, sway=0.5)
        bs = plants.source("SRC_broad", bro)
        for name, r0, r1, sp in (("f0", 0, 380, 4.6), ("f1", 380, 900, 7.0), ("f2", 900, rmax, 11.0)):
            p = jgrid(-900, 900, -60, rmax, sp, rng)
            d = np.hypot(p[:, 0] - self.cam[0], p[:, 1] - self.cam[1])
            p = p[(d >= max(r0, 14)) & (d < r1)]
            p = p[cull(p, self.cam, self.az, self.fov, r1)]
            D = self.at(p)
            z4 = self.L.n4.fbm(p[:, 0] + 51, p[:, 1], 150, 3)
            ok = rng.random(len(p)) < land.sstep(D["forest"], 0.25, 0.8) * (0.93 if name == "f0" else 1)
            conif = (z4 + rng.normal(0, 0.10, len(p))) > -0.05
            P = np.concatenate([p, D["h"][:, None] - 0.25], 1)
            for lab, sel, src, s0 in (("c", ok & conif, cs, 2.25), ("b", ok & ~conif, bs, 2.15)):
                if lab == "b" and win and not bro:
                    continue
                n = int(sel.sum())
                if n:
                    s = s0 * np.exp(rng.normal(0, 0.18, n)) * {"f0": 1, "f1": 1.12, "f2": 1.45}[name]
                    kit.scatter(name + lab, P[sel], src, scale=np.stack([s * (0.74 if lab == "c" else 1.0)] * 2 + [s * (1.25 if lab == "c" else 1.0)], -1), tilt=rng.normal(0, 0.03, (n, 2)), seed=9)
                    print(name + lab, n)
        town.SEASON["now"] = self.season
        town.forest(self)

    def yard_trees(self):
        rng = np.random.default_rng(21)
        P, K, S = [], [], []
        for (kind, x, y, _, _), (_, _, _, pr) in zip(land.HOUSES, self.L.pads):
            n = {"thatch": 9, "tile": 7, "kura": 3, "shed": 3}[kind]
            for _ in range(n):
                a = rng.uniform(-0.2, np.pi + 0.2) if rng.random() < 0.75 else rng.uniform(0, 2 * np.pi)
                r = pr * rng.uniform(1.15, 1.75)
                P.append((x + math.cos(a) * r, y + math.sin(a) * r))
                K.append(rng.random() < 0.22)
                S.append(rng.uniform(0.75, 1.3))
        for x, y in jgrid(-190, 210, 120, 620, 17, rng):
            if rng.random() < 0.30:
                P.append((x, y))
                K.append(rng.random() < 0.10)
                S.append(rng.uniform(0.45, 1.15))
        P = np.array(P)
        D = self.at(P)
        ok = (D["road"] < 0.05) & (D["paddy"] < 0.05) & (D["yard"] < 0.6)
        P = np.concatenate([P, D["h"][:, None] - 0.2], 1)[ok]
        K, S = np.array(K)[ok], np.array(S)[ok]
        if self.nsak:
            far = plants.sakura(clusters=30000)
            sk = ~K & (rng.random(len(K)) < 0.62)
            r = self.L.road
            i = np.arange(60, 520, 21)
            nx = np.gradient(r[:, 1]), -np.gradient(r[:, 0])
            q = np.stack([r[i, 0] + 4.6 * nx[0][i] / np.hypot(nx[0][i], nx[1][i]), r[i, 1] + 4.6 * nx[1][i] / np.hypot(nx[0][i], nx[1][i])], -1)
            E = self.at(q)
            g = E["yard"] < 0.7
            Q = np.concatenate([np.concatenate([q, E["h"][:, None] - 0.15], 1)[g], P[sk]])
            kit.scatter("sakura", Q, far, scale=rng.uniform(0.5, 0.95, len(Q)), seed=8)
            P, K, S = P[~sk], K[~sk], S[~sk]
        for sel, src, k in ((K, "SRC_conifer", 1.9), (~K, "SRC_broad", 1.55)):
            if sel.any() and bpy.data.collections.get(src):
                kit.scatter("yt" + src, P[sel], bpy.data.collections[src], scale=S[sel] * k, seed=4)

    def modern(self, lit):
        import city as CT

        G, B = CT.City(), CT.City()
        rng = np.random.default_rng(31)
        green, core = [], Mesh()
        dark = kit.simple("mcore", (0.10, 0.10, 0.105), 0.6)
        for i, (px, py, pz, _) in enumerate(self.L.pads):
            if i % 5 == 2 and py < 330 or py < 100:
                continue
            tall = py > 285
            w = rng.uniform(17, 23) if tall else rng.uniform(17, 25)
            d = w * rng.uniform(0.62, 0.86)
            n = int(rng.integers(8, 18)) if tall else int(rng.integers(2, 4))
            a, tw = rng.uniform(0, 3.1), rng.uniform(-0.7, 0.7) if tall else 0.0
            ph, lob, amp = rng.uniform(0, 6.3), int(rng.integers(2, 4)), rng.uniform(0.05, 0.12)
            bid = rng.random()
            th = np.arange(48) / 48 * 2 * np.pi - np.pi
            fh = 3.7

            def ring(u, inset, k=0.0):
                s = (0.86 + 0.24 * math.sin(math.pi * (0.12 + 0.80 * u))) * (1 - 0.30 * u**3) if tall else 1.0 - 0.10 * u
                o = CT.City.sup(w * s - 2 * inset, d * s - 2 * inset, a + tw * u, 48, 2.6)
                return o * (1 + amp * np.sin(lob * th + ph + k)[:, None])

            for f in range(n):
                u, z = f / n, f * fh
                gl, out, inn = ring(u, 2.0, 0.45 * f), ring(u, 0.0, 0.45 * f), ring(u, 2.6, 0.45 * f)
                G.loft(px, py, pz, [(gl, z + 0.2), (gl, z + fh)], bid, cap=False)
                B.loft(px, py, pz, [(inn, z - 0.12), (out, z - 0.05), (out, z + 0.26), (inn, z + 0.26)], bid, cap=False)
                B.loft(px, py, pz, [(out * 0.985, z + 1.20), (out * 0.985, z + 1.27)], bid, cap=False)
                m = np.sin(th * 5 + f * 2.1 + ph) + np.sin(th * 2 - f * 1.3) > 0.55
                for q in out[m & (rng.random(48) < 0.62)] * 0.93:
                    green.append((px + q[0], py + q[1], pz + z + 0.2, rng.uniform(0.45, 1.25)))
            z = n * fh
            out, inn = ring(1.0, -0.6), ring(1.0, 6.0)
            B.loft(px, py, pz, [(ring(1.0, 2.6), z - 0.12), (out, z), (out, z + 0.5), (out * 0.96, z + 0.55)], bid)
            core.box((px, py, pz + z + 1.7), (w * 0.24, d * 0.30, 3.0), dark, a + tw)
            for _ in range(26 if tall else 34):
                r, t = math.sqrt(rng.random()) * 0.40, rng.uniform(0, 6.3)
                green.append((px + math.cos(t) * r * w * 0.8, py + math.sin(t) * r * d * 0.8, pz + z + 0.4, rng.uniform(0.7, 2.0)))
        G.build("modern", CT.m_glass("glass_new", lit * 0.42), "prac")
        B.build("modern_slab", CT.m_slab("slab_new", lit * 0.42), "prac")
        core.build("modern_core")
        town.SEASON["now"] = self.season
        g = np.array(green)
        kit.scatter("modern_green", g[:, :3], plants.shrub(self.season, self.snow), scale=g[:, 3] * 0.95, tint=np.random.default_rng(3).uniform(0.05, 0.95, len(g)), seed=19)
        self.park()

    def park(self):
        rng = np.random.default_rng(57)
        r = self.L.road
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(r[:, :2], axis=0).T))])
        i = np.clip(np.searchsorted(d, np.arange(40, d[-1] - 5, 12.5)), 1, len(r) - 2)
        t = r[i + 1, :2] - r[i - 1, :2]
        nrm = np.stack([-t[:, 1], t[:, 0]], -1) / np.linalg.norm(t, axis=1, keepdims=True)
        P = [] if self.nsak else [r[i, :2] + nrm * 4.8, r[i, :2] - nrm * 4.8]
        if not self.flooded:
            q = jgrid(-240, 240, 95, 640, 8.6, rng)
            D = self.at(q)
            P.append(q[(D["paddy"] > 0.95) & (D["cell"] > 0.26) & (D["cell"] < 0.52) & (rng.random(len(q)) < 0.78)])
        if not P:
            return
        P = np.concatenate(P)
        P = P[cull(P, self.cam, self.az, self.fov, 700)]
        D = self.at(P)
        ok = (D["yard"] < 0.4) & (D["road"] < 0.05)
        P = np.concatenate([P, D["h"][:, None] - 0.12], 1)[ok]
        n = len(P)
        kit.scatter("park", P, plants.leafy(self.season, self.snow), scale=rng.uniform(0.55, 1.05, n), tint=np.clip(0.5 + 1.3 * self.L.n4.fbm(P[:, 0], P[:, 1], 70, 2) + rng.normal(0, 0.16, n), 0, 1), tilt=rng.normal(0, 0.03, (n, 2)), seed=27)
        print("park", n)

    def houses(self, only=None):
        T = village
        m = T.Mats(glow=self.glow, snow=self.snow, moss=0.35 + 0.5 * self.ab, age=0.5, torn=self.ab)
        self.m = m
        lib = {}
        for i, ((kind, x, y, rz, s), (_, _, pz, _)) in enumerate(zip(land.HOUSES, self.L.pads)):
            if only is not None and i not in only:
                continue
            key = (kind, i % 2)
            if key not in lib:
                f = {"thatch": T.thatch_house, "tile": T.tile_house, "kura": T.kura, "shed": T.shed}[kind]
                kw = {"thatch": dict(seed=i % 2, a=8.2 - 1.0 * (i % 2), b=4.6 - 0.3 * (i % 2)), "tile": dict(two=i % 2 == 1)}.get(kind, {})
                M, W = f(m, **kw)
                lib[key] = (M.build(f"{kind}{i%2}"), W.build(f"{kind}{i%2}_w", lightgroup="prac") if W.v else None)
                obs = [o for o in lib[key] if o]
            else:
                obs = []
                for o in lib[key]:
                    if o:
                        q = o.copy()
                        bpy.context.scene.collection.objects.link(q)
                        if o.lightgroup:
                            q.lightgroup = "prac"
                        obs.append(q)
            for o in obs:
                o.location = (x, y, pz + 0.05)
                o.rotation_euler = (0, 0, math.radians(rz))
                o.scale = (s, s, s)

    def poles(self):
        M = Mesh()
        conc = kit.simple("conc", (0.30, 0.29, 0.27), 0.85)
        blk = kit.simple("wire", (0.012, 0.012, 0.013), 0.5)
        r, z = self.L.road, self.L.road_z
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(r[:, :2], axis=0).T))])
        prev = None
        for s in np.arange(6, d[-1], 33):
            i = int(np.searchsorted(d, s))
            i = min(max(i, 1), len(r) - 2)
            tx, ty = r[i + 1, :2] - r[i - 1, :2]
            L = math.hypot(tx, ty)
            nx, ny = -ty / L, tx / L
            x, y = r[i, 0] + nx * 2.7, r[i, 1] + ny * 2.7
            pts = village.pole(M, self.m, x, y, float(z[i]) - 0.2, 9.4, math.atan2(ny, nx), conc)
            if prev:
                for a, b in zip(prev, pts):
                    village.wire(M, a, b, blk)
            prev = pts
        M.build("poles")
