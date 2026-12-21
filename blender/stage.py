"""下ノ里と天層の主舞台。

blender -b -P stage.py -- <params.json> <out.png> [key=value ...]

出力: <out>.png / <out>_depth.png / <out>_emit.png / <out>_sky.png
"""
import bpy
import bmesh
import glob
import json
import math
import os
import random
import struct
import sys
import tempfile
import time
import zlib

import numpy as np
from mathutils import Matrix, Vector

T0 = time.time()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "src")
TEXDIR = os.path.join(SRC, "tex")
HDRIDIR = os.path.join(SRC, "hdri")
MODELDIR = os.path.join(SRC, "models")

CAM_LOC = (2.0, -8.0, 61.8)
CAM_ROT_DEG = (87.3, 0.0, 0.0)
CAM_LENS = 32.0
CAM_FOCUS = 70.0
CAM_FSTOP = 8.0
MIST_DEPTH = 40000.0
DEPTH_NEAR = 3.0
DEPTH_FAR = 20000.0

DEFAULTS = {
    "year": 2026,
    "city_level": 0.3,
    "village_state": "lit",
    "time_of_day": "day",
    "season": "autumn",
    "weather": "clear",
    "extras": {"meteor": False, "flying_cars": 0, "glow_field": 0.0},
    "width": 1920,
    "height": 1080,
    "samples": 128,
    "device": "GPU",
    "exposure": 0.0,
    "texture_limit": "OFF",
    "seed": 7,
}


def log(*a):
    print(f"[stage {time.time() - T0:6.1f}s]", *a, flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    params = json.loads(json.dumps(DEFAULTS))
    out = os.path.join(ROOT, "assets", "bg", "test", "out.png")
    pos = []
    for a in argv:
        if "=" in a and not a.endswith(".json"):
            k, v = a.split("=", 1)
            try:
                v = json.loads(v)
            except json.JSONDecodeError:
                pass
            if k.startswith("extras."):
                params["extras"][k[7:]] = v
            else:
                params[k] = v
        else:
            pos.append(a)
    if pos and pos[0].endswith(".json"):
        with open(pos[0]) as f:
            user = json.load(f)
        ex = user.pop("extras", {})
        params.update(user)
        params["extras"].update(ex)
        pos = pos[1:]
    if pos:
        out = pos[0]
    for a in argv:
        if "=" in a and not a.endswith(".json"):
            k, v = a.split("=", 1)
            try:
                v = json.loads(v)
            except json.JSONDecodeError:
                pass
            if k.startswith("extras."):
                params["extras"][k[7:]] = v
            else:
                params[k] = v
    return params, os.path.abspath(os.path.expanduser(out))


P, OUT = parse_args()
EX = P["extras"]
TOD = P["time_of_day"]
SEASON = P["season"]
WEATHER = P["weather"]
STATE = P["village_state"]
LEVEL = float(P["city_level"])
SNOW = 1.0 if SEASON == "winter" else 0.0
WET = 1.0 if WEATHER == "rain" else 0.0
NIGHT = TOD == "night"
LIT = STATE == "lit"
WILD = {"lit": 0.0, "quiet": 0.25, "overgrown": 0.8, "ruined": 1.0, "lasthouse": 0.85}[STATE]
GLOW = float(P.get("glow_field", EX.get("glow_field", 0.0)) or 0.0)
FESTIVAL = bool(P.get("festival", EX.get("festival", False)))
COLLAPSE = P.get("city_state", "") == "collapse"
METEOR = bool(P.get("meteor", EX.get("meteor", False)))
SKY = bool(P.get("sky", True))


def house_state(i):
    if STATE == "lasthouse":
        return "lit" if i == 0 else "ruined"
    return STATE
log("params", json.dumps(P, ensure_ascii=False), "->", OUT)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def sstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Noise2:
    def __init__(self, seed, n=512):
        self.g = np.random.default_rng(seed).random((n, n)) * 2 - 1
        self.n = n

    def __call__(self, x, y):
        n = self.n
        xf = np.floor(x)
        yf = np.floor(y)
        fx = x - xf
        fy = y - yf
        xi = xf.astype(np.int64) % n
        yi = yf.astype(np.int64) % n
        x1 = (xi + 1) % n
        y1 = (yi + 1) % n
        sx = fx * fx * (3 - 2 * fx)
        sy = fy * fy * (3 - 2 * fy)
        g = self.g
        a = g[xi, yi]
        b = g[x1, yi]
        c = g[xi, y1]
        d = g[x1, y1]
        return (a * (1 - sx) + b * sx) * (1 - sy) + (c * (1 - sx) + d * sx) * sy

    def fbm(self, x, y, octaves=5, gain=0.5):
        s = 0.0
        a = 1.0
        f = 1.0
        norm = 0.0
        for i in range(octaves):
            s = s + a * self(x * f + i * 17.31, y * f - i * 9.17)
            norm += a
            a *= gain
            f *= 2.03
        return s / norm


NA = Noise2(101)
NB = Noise2(202)
NC = Noise2(303)

HOUSES = [
    dict(x=-16.5, y=27.0, w=13.0, d=8.5, rot=58.0, roof="thatch"),
    dict(x=14.5, y=36.0, w=10.5, d=7.5, rot=-62.0, roof="kawara"),
    dict(x=-3.5, y=55.0, w=5.0, d=4.2, rot=8.0, roof="kura"),
    dict(x=-31.0, y=78.0, w=12.0, d=8.0, rot=40.0, roof="thatch"),
    dict(x=26.0, y=92.0, w=10.0, d=7.0, rot=-35.0, roof="kawara"),
]
PATH = [(2.0, -20.0), (1.6, -2.0), (-0.5, 14.0), (-1.2, 30.0), (0.8, 44.0), (3.0, 62.0),
        (6.5, 82.0), (5.0, 104.0), (0.0, 130.0), (-5.0, 160.0), (-3.0, 195.0), (1.0, 235.0), (2.0, 290.0)]
PERSIMMON = (8.5, 9.0)
LAMPS = [(3.6, 21.0), (-2.6, 64.0), (8.8, 96.0)]


def river_y(x):
    return 405.0 + 28.0 * np.sin(x / 140.0) + 10.0 * NB(x / 60.0, 3.3)


RIVER_Z = 1.6


def base_height(x, y):
    yb = y + 36.0 * np.sin(x / 210.0) + 22.0 * NA.fbm(x / 320.0, y / 320.0, 3)
    s = np.clip(1.0 - yb / 300.0, 0.0, None)
    z = 4.0 + 58.0 * s ** 1.35
    z = z + 95.0 * smoothstep(470.0, 1300.0, yb) + 200.0 * smoothstep(2200.0, 6500.0, yb)
    ax = np.abs(x)
    z = z + 34.0 * smoothstep(95.0, 300.0, ax) * (1.0 - smoothstep(260.0, 520.0, yb))
    yr = river_y(x)
    rv = np.exp(-((yb - yr) / 16.0) ** 2)
    z = z - 4.5 * rv
    sc = 55.0 + 0.22 * np.clip(yb, 0, None)
    amp = 1.0 + 5.0 * smoothstep(160.0, 480.0, yb) + 55.0 * smoothstep(480.0, 1500.0, yb) + 170.0 * smoothstep(1900.0, 6000.0, yb)
    amp = amp * (1.0 - 0.85 * np.exp(-((yb - yr) / 45.0) ** 2))
    n = NB.fbm(x / sc, y / sc, 6)
    ridge = 1.0 - np.abs(NC.fbm(x / (sc * 1.6), y / (sc * 1.6), 5))
    z = z + amp * (0.6 * n + 0.5 * (ridge - 0.5) * smoothstep(900.0, 2500.0, yb))
    return z


def path_distance(x, y):
    d = np.full(x.shape, 1e9)
    tpar = np.zeros(x.shape)
    acc = 0.0
    for (x0, y0), (x1, y1) in zip(PATH[:-1], PATH[1:]):
        dx = x1 - x0
        dy = y1 - y0
        L2 = dx * dx + dy * dy
        t = np.clip(((x - x0) * dx + (y - y0) * dy) / L2, 0, 1)
        px = x0 + t * dx
        py = y0 + t * dy
        dd = np.hypot(x - px, y - py)
        m = dd < d
        d = np.where(m, dd, d)
        tpar = np.where(m, acc + t * math.sqrt(L2), tpar)
        acc += math.sqrt(L2)
    return d, tpar


def house_pads(x, y):
    wpad = np.zeros(x.shape)
    zpad = np.zeros(x.shape)
    for h in HOUSES:
        r = math.radians(h["rot"])
        lx = (x - h["x"]) * math.cos(r) + (y - h["y"]) * math.sin(r)
        ly = -(x - h["x"]) * math.sin(r) + (y - h["y"]) * math.cos(r)
        ex = np.abs(lx) - (h["w"] / 2 + 3.0)
        ey = np.abs(ly) - (h["d"] / 2 + 3.0)
        e = np.maximum(ex, ey)
        w = 1.0 - smoothstep(0.0, 2.5, e)
        hz = float(base_height(np.array([h["x"]]), np.array([h["y"]]))[0]) - 0.4
        h["z"] = hz
        m = w > wpad
        zpad = np.where(m, hz, zpad)
        wpad = np.maximum(wpad, w)
    return wpad, zpad


def terrain_height(x, y, attrs=False):
    z0 = base_height(x, y)
    ax = np.abs(x)
    mt = smoothstep(2.0, 12.0, y) * (1.0 - smoothstep(300.0, 345.0, y)) * (1.0 - smoothstep(190.0, 250.0, ax))
    pd, ptp = path_distance(x, y)
    wpad, zpad = house_pads(x, y)
    mt = mt * (1.0 - smoothstep(0.0, 1.0, wpad))
    vf = smoothstep(-14.0, -12.5, x) * (1 - smoothstep(-4.5, -3.0, x)) * smoothstep(0.5, 2.0, y) * (1 - smoothstep(14.0, 16.0, y))
    mt = mt * (1.0 - vf)
    edge_n = 60.0 * NA(x / 120.0 + 9.0, y / 120.0)
    mfar = smoothstep(455.0, 490.0, y) * (1.0 - smoothstep(760.0 + edge_n, 840.0 + edge_n, y)) * (1.0 - smoothstep(420.0 + edge_n, 560.0 + edge_n, np.abs(x + 40.0)))
    mt = np.maximum(mt, mfar)
    step = 1.45 + 0.5 * smoothstep(40.0, 140.0, y) + 0.3 * NA(x / 40.0 + 5.0, y / 40.0)
    step = np.where(y > 420.0, 2.6 + 0.5 * NA(x / 70.0, y / 70.0 + 3.0), step)
    q = z0 / step
    fl = np.floor(q)
    fr = q - fl
    zq = step * (fl + smoothstep(0.84, 1.0, fr))
    pw0 = 1.0 - smoothstep(1.0, 2.2, pd)
    edge = mt * (1.0 - smoothstep(0.02, 0.07, fr)) * (1.0 - pw0)
    z = z0 + (zq - z0) * mt + 0.22 * edge
    z = z + vf * 0.13 * np.sin(x * 2 * math.pi / 0.9) ** 2
    z = z + (zpad - z) * smoothstep(0.0, 1.0, wpad)
    pw = 1.0 - smoothstep(1.0, 2.2, pd)
    z = z + (z0 - z) * pw * smoothstep(-30.0, 10.0, y) * 0.85
    if not attrs:
        return z
    flat = mt * (1.0 - smoothstep(0.78, 0.86, fr)) * (1.0 - pw) * (1.0 - edge)
    riser = mt * smoothstep(0.80, 0.88, fr) * (1.0 - pw)
    tid = np.mod(np.sin(fl * 12.9898 + np.floor((x + 1000.0) / 38.0) * 78.233) * 43758.5453, 1.0)
    return z, dict(paddy=flat, riser=riser, path=pw, pad=wpad, mt=mt, z0=z0, ptp=ptp, edge=edge, tid=tid, veg=vf)


def urban_threshold(x, y):
    t = 1.05 - 1.12 * smoothstep(380.0, 3400.0, y)
    t = t + 0.22 * np.clip(np.abs(x + 150.0) / (0.55 * np.clip(y, 50, None) + 200.0), 0, 2.0) ** 1.5
    t = t + 0.08 * NA(x / 300.0 + 40.0, y / 300.0)
    t = np.where(y < 360.0, 9.0, t)
    return t


# ---------------------------------------------------------------- scene setup

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    return sc


SC = reset_scene()
SC["city_level"] = LEVEL


def link(nt, a, b):
    nt.links.new(a, b)


_imgcache = {}


def load_img(path, noncolor=False):
    key = (path, noncolor)
    if key in _imgcache:
        return _imgcache[key]
    im = bpy.data.images.load(path, check_existing=True)
    if noncolor:
        im.colorspace_settings.name = "Non-Color"
    _imgcache[key] = im
    return im


def tex_paths(tid):
    d = os.path.join(TEXDIR, tid)
    res = {}
    for k, pat in (("diff", "_diff_"), ("nor", "_nor_gl_"), ("rough", "_rough_"), ("disp", "_disp_")):
        fs = glob.glob(os.path.join(d, f"*{pat}*.jpg"))
        if fs:
            res[k] = fs[0]
    return res


def node(nt, typ, **kw):
    n = nt.nodes.new(typ)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def math_node(nt, op, a=None, b=None, clamp=False):
    n = node(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            link(nt, v, n.inputs[i])
    return n.outputs[0]


def mix_rgb(nt, fac, a, b, blend="MIX"):
    n = node(nt, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = v
        else:
            link(nt, v, sock)
    return n.outputs[2]


def mix_float(nt, fac, a, b):
    n = node(nt, "ShaderNodeMix", data_type="FLOAT")
    for sock, v in ((n.inputs[0], fac), (n.inputs[2], a), (n.inputs[3], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        else:
            link(nt, v, sock)
    return n.outputs[0]


def attr(nt, name):
    n = node(nt, "ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=name)
    return n.outputs["Fac"]


def tex_set(nt, tid, vec, box=True, tint=None, hsv=None):
    tp = tex_paths(tid)
    out = {}
    for k in ("diff", "rough", "nor", "disp"):
        if k not in tp:
            continue
        n = node(nt, "ShaderNodeTexImage")
        n.image = load_img(tp[k], noncolor=(k != "diff"))
        if box:
            n.projection = "BOX"
            n.projection_blend = 0.25
        link(nt, vec, n.inputs["Vector"])
        out[k] = n.outputs["Color"]
    if hsv and "diff" in out:
        h = node(nt, "ShaderNodeHueSaturation")
        h.inputs["Hue"].default_value = hsv[0]
        h.inputs["Saturation"].default_value = hsv[1]
        h.inputs["Value"].default_value = hsv[2]
        link(nt, out["diff"], h.inputs["Color"])
        out["diff"] = h.outputs["Color"]
    if tint and "diff" in out:
        out["diff"] = mix_rgb(nt, 1.0, out["diff"], tint + (1.0,), "MULTIPLY")
    return out


def coord_vec(nt, scale, kind="Object", rot=None):
    tc = node(nt, "ShaderNodeTexCoord")
    mp = node(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / scale, 1.0 / scale, 1.0 / scale)
    if rot:
        mp.inputs["Rotation"].default_value = rot
    link(nt, tc.outputs[kind], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def finish_surface(nt, base, rough, normal_color, nor_strength=1.0, bump_h=None, bump_dist=0.02,
                   snow_thresh=0.6, snow=SNOW, wet=WET, extra_bsdf=None, emission=None, alpha=None, translucent=None):
    bsdf = node(nt, "ShaderNodeBsdfPrincipled")
    nm = None
    if normal_color is not None:
        nm = node(nt, "ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nor_strength
        link(nt, normal_color, nm.inputs["Color"])
    nvec = nm.outputs["Normal"] if nm else None
    if bump_h is not None:
        bp = node(nt, "ShaderNodeBump")
        bp.inputs["Distance"].default_value = bump_dist
        link(nt, bump_h, bp.inputs["Height"])
        if nvec is not None:
            link(nt, nvec, bp.inputs["Normal"])
        nvec = bp.outputs["Normal"]
    if wet > 0 and base is not None:
        base = mix_rgb(nt, 1.0, base, (1 - 0.35 * wet,) * 3 + (1.0,), "MULTIPLY")
        if rough is not None:
            rough = math_node(nt, "MULTIPLY", rough, 1 - 0.55 * wet)
    if snow > 0:
        geo = node(nt, "ShaderNodeNewGeometry")
        sep = node(nt, "ShaderNodeSeparateXYZ")
        link(nt, geo.outputs["Normal"], sep.inputs[0])
        pos = node(nt, "ShaderNodeTexNoise")
        pos.inputs["Scale"].default_value = 0.6
        link(nt, geo.outputs["Position"], pos.inputs["Vector"])
        nz = math_node(nt, "ADD", sep.outputs[2], math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", pos.outputs["Fac"], 0.5), 0.5))
        sf = node(nt, "ShaderNodeMapRange")
        sf.inputs["From Min"].default_value = snow_thresh
        sf.inputs["From Max"].default_value = snow_thresh + 0.15
        link(nt, nz, sf.inputs["Value"])
        fac = math_node(nt, "MULTIPLY", sf.outputs["Result"], snow)
        base = mix_rgb(nt, fac, base if base is not None else (0.5, 0.5, 0.5, 1), (0.82, 0.85, 0.9, 1.0))
        rough = mix_float(nt, fac, rough if rough is not None else 0.6, 0.55)
        bsdf.inputs["Subsurface Weight"].default_value = 0.0
    if base is not None:
        if isinstance(base, tuple):
            bsdf.inputs["Base Color"].default_value = base
        else:
            link(nt, base, bsdf.inputs["Base Color"])
    if rough is not None:
        if isinstance(rough, (int, float)):
            bsdf.inputs["Roughness"].default_value = rough
        else:
            link(nt, rough, bsdf.inputs["Roughness"])
    if nvec is not None:
        link(nt, nvec, bsdf.inputs["Normal"])
    if emission is not None:
        col, strength = emission
        if isinstance(col, tuple):
            bsdf.inputs["Emission Color"].default_value = col
        else:
            link(nt, col, bsdf.inputs["Emission Color"])
        if isinstance(strength, (int, float)):
            bsdf.inputs["Emission Strength"].default_value = strength
        else:
            link(nt, strength, bsdf.inputs["Emission Strength"])
    if alpha is not None:
        link(nt, alpha, bsdf.inputs["Alpha"])
    if translucent is not None:
        bsdf.inputs["Subsurface Weight"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.4
    return bsdf


def new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial")
    return m, nt, out


def pbr(name, tid, scale=2.0, tint=None, hsv=None, rough_mul=1.0, nor=1.0, kind="Object", rot=None,
        snow_thresh=0.6, macro=0.25, emission=None):
    m, nt, out = new_material(name)
    vec = coord_vec(nt, scale, kind, rot)
    t = tex_set(nt, tid, vec, box=True, tint=tint, hsv=hsv)
    base = t.get("diff")
    if macro > 0:
        oi = node(nt, "ShaderNodeObjectInfo")
        nz = node(nt, "ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 0.15
        link(nt, coord_vec(nt, 1.0, kind), nz.inputs["Vector"])
        v = math_node(nt, "ADD", math_node(nt, "MULTIPLY", nz.outputs["Fac"], 0.6), math_node(nt, "MULTIPLY", oi.outputs["Random"], 0.6))
        v = math_node(nt, "ADD", math_node(nt, "MULTIPLY", v, macro), 1.0 - 0.6 * macro)
        cr = node(nt, "ShaderNodeCombineColor")
        for i in range(3):
            link(nt, v, cr.inputs[i])
        base = mix_rgb(nt, 1.0, base, cr.outputs[0], "MULTIPLY")
    rough = t.get("rough")
    if rough is not None and rough_mul != 1.0:
        rough = math_node(nt, "MULTIPLY", rough, rough_mul)
    bsdf = finish_surface(nt, base, rough, t.get("nor"), nor, snow_thresh=snow_thresh, emission=emission)
    link(nt, bsdf.outputs[0], out.inputs["Surface"])
    return m


def simple_mat(name, color, rough=0.6, metal=0.0, emission=None, emit_strength=0.0, alpha=1.0):
    m, nt, out = new_material(name)
    b = node(nt, "ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = color + (1.0,) if len(color) == 3 else color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emission:
        b.inputs["Emission Color"].default_value = emission + (1.0,)
        b.inputs["Emission Strength"].default_value = emit_strength
    b.inputs["Alpha"].default_value = alpha
    link(nt, b.outputs[0], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------- mesh helpers

def mesh_from_np(name, verts, faces, coll=None):
    me = bpy.data.meshes.new(name)
    nv = len(verts)
    nf = len(faces)
    me.vertices.add(nv)
    me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    k = faces.shape[1]
    me.loops.add(nf * k)
    me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", np.arange(0, nf * k, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.validate(verbose=False)
    ob = bpy.data.objects.new(name, me)
    (coll or SC.collection).objects.link(ob)
    return ob


def add_attr(me, name, values, domain="POINT"):
    a = me.attributes.new(name, "FLOAT", domain)
    a.data.foreach_set("value", values.astype(np.float32).ravel())


def get_coll(name, parent=None, exclude=False):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or SC.collection).children.link(c)
    if exclude:
        lc = find_layer_coll(bpy.context.view_layer.layer_collection, name)
        if lc:
            lc.exclude = True
    return c


def find_layer_coll(lc, name):
    if lc.name == name:
        return lc
    for ch in lc.children:
        r = find_layer_coll(ch, name)
        if r:
            return r
    return None


def bm_to_obj(bm, name, mat=None, coll=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    (coll or SC.collection).objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def box(name, size, loc, mat, coll=None, rot=0.0, bevel=0.01, parent=None, rot_xyz=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    ob = bm_to_obj(bm, name, mat, coll)
    ob.location = loc
    if rot_xyz:
        ob.rotation_euler = rot_xyz
    else:
        ob.rotation_euler = (0, 0, rot)
    if parent:
        ob.parent = parent
    if bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = 2
        md.limit_method = "ANGLE"
    return ob


# ---------------------------------------------------------------- terrain

def build_terrain():
    rows = np.concatenate([
        np.arange(-60.0, 16.0, 0.5),
        np.arange(16.0, 285.0, 0.33),
        np.arange(285.0, 950.0, 1.5),
        np.arange(950.0, 2000.0, 7.0),
        np.arange(2000.0, 7600.0, 30.0),
    ])
    nu = 800
    u = np.linspace(-1.0, 1.0, nu)
    u = 0.45 * u + 0.55 * u ** 3
    hw = 70.0 + 0.7 * np.clip(rows, 0, None)
    X = u[None, :] * hw[:, None]
    Y = np.repeat(rows[:, None], nu, axis=1)
    Y = Y + 0.0 * X
    Z, A = terrain_height(X, Y, attrs=True)
    verts = np.stack([X, Y, Z], axis=-1).reshape(-1, 3)
    nr = len(rows)
    idx = np.arange(nr * nu).reshape(nr, nu)
    faces = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], axis=-1).reshape(-1, 4)
    ob = mesh_from_np("terrain", verts, faces)
    me = ob.data
    me.shade_smooth()
    dx = np.gradient(Z, axis=1) / np.maximum(np.gradient(X, axis=1), 1e-3)
    dy = np.gradient(Z, axis=0) / np.gradient(Y, axis=0)
    slope = np.hypot(dx, dy)
    pad = A["pad"]
    paddy = A["paddy"]
    riser = A["riser"]
    path = A["path"]
    stonewall = smoothstep(0.7, 1.4, slope) * np.clip(pad * 3.0, 0, 1) * (1 - path)
    stonewall = np.maximum(stonewall, riser * (A["tid"] < 0.62))
    r = np.hypot(X - CAM_LOC[0], Y - CAM_LOC[1])
    urban = urban_threshold(X, Y)
    forest = np.clip(1.0 - A["mt"] * 1.2, 0, 1) * (1 - pad) * (1 - path)
    forest = forest * smoothstep(0.0, 0.15, NA(X / 90.0, Y / 90.0) + 0.25 + 0.4 * smoothstep(450.0, 900.0, Y))
    rivery = river_y(X)
    valley = smoothstep(260.0, 330.0, Y) * (1 - smoothstep(470.0, 620.0, Y))
    forest = forest * (1 - valley * (1 - 0.12 * np.exp(-((Y - rivery) / 30.0) ** 2)))
    clear = smoothstep(-0.05, 0.2, NA(X / 260.0 + 11.0, Y / 260.0) + 0.12) * smoothstep(0.25, 0.75, slope + 0.3 * smoothstep(1500.0, 3000.0, Y))
    forest = forest * np.where(Y > 470.0, 0.25 + 0.75 * clear, 1.0)
    forest = forest * (1 - smoothstep(20.0, 45.0, r) * 0 - (r < 26.0))
    vz = (1 - smoothstep(75.0, 120.0, np.abs(X))) * (1 - smoothstep(250.0, 300.0, Y)) * smoothstep(-40.0, -20.0, Y)
    forest = forest * (1 - vz)
    forest = np.clip(forest, 0, 1) * (1 - smoothstep(0.9, 1.4, slope) * 0.5)
    grass = np.clip((1 - paddy * 0.95) * (1 - path) * (1 - stonewall) * (1 - A["veg"]) * (1 - smoothstep(120.0, 220.0, r)), 0, 1)
    grass = grass * (1 - pad * 0.7)
    meadow = valley * (1 - forest)
    harvested = (A["tid"] > 0.5).astype(np.float64) if SEASON == "autumn" else 0.0 * X
    rice = paddy * (1 - harvested)
    for k, v in (("paddy", paddy), ("riser", riser), ("path", path), ("pad", pad), ("stonewall", stonewall),
                 ("forest", forest), ("grass", grass), ("urban_t", urban), ("meadow", meadow),
                 ("slope", slope), ("camdist", r), ("rice", rice),
                 ("edge", A["edge"]), ("tid", A["tid"]), ("veg", A["veg"]),
                 ("field", np.clip(np.maximum(np.maximum(grass, paddy), meadow) * (1 - pad), 0, 1))):
        add_attr(me, k, v)
    log("terrain verts", len(verts))
    return ob


def terrain_material():
    m, nt, out = new_material("terrain")
    vec = coord_vec(nt, 3.0, "Object")
    vec_s = coord_vec(nt, 2.2, "Object")
    ground_id = {"spring": "forrest_ground_01", "summer": "forrest_ground_01", "autumn": "withered_grass", "winter": "withered_grass"}[SEASON]
    g = tex_set(nt, ground_id, vec, hsv=(0.5, 0.8, 0.42) if SEASON != "summer" else (0.5, 1.0, 0.45))
    g2 = tex_set(nt, "forrest_ground_01", vec, hsv=(0.5, 0.85, 0.36))
    mud = tex_set(nt, "brown_mud_02", vec)
    leaves = tex_set(nt, "dry_decay_leaves", vec_s) if SEASON == "autumn" else None
    stone = tex_set(nt, "japanese_stone_wall", coord_vec(nt, 2.5, "Object"))
    snow = tex_set(nt, "snow_02", vec) if SNOW > 0 else None

    noise = node(nt, "ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.05
    noise.inputs["Detail"].default_value = 6
    link(nt, coord_vec(nt, 1.0, "Object"), noise.inputs["Vector"])
    nfac = math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", noise.outputs["Fac"], 0.35), 3.0, clamp=True)

    base = mix_rgb(nt, nfac, g["diff"], g2["diff"])
    rough = mix_float(nt, nfac, g["rough"], g2["rough"])
    nor = mix_rgb(nt, nfac, g["nor"], g2["nor"])
    if leaves:
        lf = math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", noise.outputs["Fac"], 0.55), 4.0, clamp=True)
        base = mix_rgb(nt, lf, base, leaves["diff"])

    tid = attr(nt, "tid")
    tco = coord_vec(nt, 1.0, "Object")
    wave = node(nt, "ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 2.6
    wave.inputs["Distortion"].default_value = 1.5
    link(nt, tco, wave.inputs["Vector"])
    rows = math_node(nt, "GREATER_THAN", wave.outputs["Fac"], 0.55)
    if SEASON == "autumn":
        stub = mix_rgb(nt, math_node(nt, "MULTIPLY", rows, 0.6), mix_rgb(nt, 1.0, mud["diff"], (0.75, 0.6, 0.45, 1), "MULTIPLY"), (0.3, 0.22, 0.1, 1))
        gold = (0.42, 0.3, 0.08, 1)
        pbase = mix_rgb(nt, math_node(nt, "GREATER_THAN", tid, 0.5), gold, stub)
    elif SEASON == "summer":
        pbase = mix_rgb(nt, 0.7, mud["diff"], (0.05, 0.12, 0.03, 1))
    elif SEASON == "spring":
        pbase = (0.012, 0.016, 0.02, 1)
    else:
        pbase = mix_rgb(nt, math_node(nt, "MULTIPLY", rows, 0.5), mix_rgb(nt, 1.0, mud["diff"], (0.6, 0.55, 0.5, 1), "MULTIPLY"), (0.25, 0.2, 0.12, 1))
    if WILD > 0.5:
        pbase = mix_rgb(nt, 0.8, pbase, g["diff"])
    fpad = attr(nt, "paddy")
    base = mix_rgb(nt, fpad, base, pbase)
    prough = 0.03 if (SEASON == "spring" and WILD < 0.5) else 0.85
    rough = mix_float(nt, fpad, rough, prough)
    nor = mix_rgb(nt, fpad, nor, (0.5, 0.5, 1.0, 1.0) if (SEASON == "spring" and WILD < 0.5) else mud["nor"])
    fedge = attr(nt, "edge")
    base = mix_rgb(nt, fedge, base, mix_rgb(nt, 1.0, g2["diff"], (0.8, 0.9, 0.7, 1), "MULTIPLY"))
    fveg = attr(nt, "veg")
    base = mix_rgb(nt, fveg, base, mix_rgb(nt, 1.0, mud["diff"], (0.55, 0.5, 0.45, 1), "MULTIPLY"))

    fpath = attr(nt, "path")
    fpadd = attr(nt, "pad")
    dirt = math_node(nt, "MAXIMUM", fpath, math_node(nt, "MULTIPLY", fpadd, 0.75 * (1 - WILD)))
    dirt = math_node(nt, "MULTIPLY", dirt, 1.0 - 0.7 * WILD)
    base = mix_rgb(nt, dirt, base, mix_rgb(nt, 1.0, mud["diff"], (0.9, 0.85, 0.8, 1.0), "MULTIPLY"))
    rough = mix_float(nt, dirt, rough, mud["rough"])
    nor = mix_rgb(nt, dirt, nor, mud["nor"])

    fst = attr(nt, "stonewall")
    fst = math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", fst, 0.3), 3.0, clamp=True)
    base = mix_rgb(nt, fst, base, stone["diff"])
    rough = mix_float(nt, fst, rough, stone["rough"])
    nor = mix_rgb(nt, fst, nor, stone["nor"])

    cd = attr(nt, "camdist")
    farf = node(nt, "ShaderNodeMapRange")
    farf.inputs["From Min"].default_value = 250.0
    farf.inputs["From Max"].default_value = 900.0
    link(nt, cd, farf.inputs["Value"])
    far_col = {"spring": (0.08, 0.1, 0.04, 1), "summer": (0.04, 0.08, 0.025, 1),
               "autumn": (0.13, 0.09, 0.045, 1), "winter": (0.16, 0.14, 0.12, 1)}[SEASON]
    fn = node(nt, "ShaderNodeTexNoise")
    fn.inputs["Scale"].default_value = 0.004
    fn.inputs["Detail"].default_value = 8
    link(nt, coord_vec(nt, 1.0, "Object"), fn.inputs["Vector"])
    farc = mix_rgb(nt, 1.0, far_col, mix_rgb(nt, 1.0, fn.outputs["Color"], (1.4, 1.4, 1.4, 1.0), "MULTIPLY"), "MULTIPLY")
    base = mix_rgb(nt, farf.outputs["Result"], base, farc)
    bsdf = finish_surface(nt, base, rough, nor, 1.0, snow_thresh=0.55)
    if SNOW > 0:
        pass
    link(nt, bsdf.outputs[0], out.inputs["Surface"])
    if SEASON == "spring" and WILD < 0.5:
        pass
    return m


# ---------------------------------------------------------------- houses

MATS = {}


def build_materials():
    hsv_thatch = (0.5, 0.75, 0.85) if WILD < 0.5 else (0.56, 0.9, 0.55)
    MATS["thatch"] = pbr("thatch", "thatch_roof_angled", scale=1.6, hsv=hsv_thatch, tint=(1.0, 0.86, 0.66), nor=1.6, snow_thresh=0.45, macro=0.35)
    MATS["thatch_lit"] = pbr("thatch_kept", "thatch_roof_angled", scale=1.6, hsv=(0.5, 0.75, 0.85), tint=(1.0, 0.86, 0.66), nor=1.6, snow_thresh=0.45, macro=0.35)
    MATS["kawara"] = pbr("kawara", "grey_roof_tiles", scale=1.4, hsv=(0.5, 0.2, 0.55), rough_mul=0.8, nor=1.4, snow_thresh=0.55)
    MATS["plaster"] = pbr("plaster", "white_rough_plaster", scale=2.0, hsv=(0.5, 0.5, 0.8 if WILD < 0.6 else 0.55), macro=0.3)
    soften_base(MATS["plaster"], (0.72, 0.71, 0.67, 1.0), 0.6 if WILD < 0.6 else 0.2)
    MATS["wood"] = pbr("wood", "weathered_brown_planks", scale=1.8, hsv=(0.5, 0.8, 0.55), macro=0.3)
    MATS["wood_dark"] = pbr("wood_dark", "weathered_brown_planks", scale=1.8, hsv=(0.5, 0.7, 0.3), macro=0.2, rot=(0, 0, math.pi / 2))
    MATS["stone"] = pbr("stone", "japanese_stone_wall", scale=2.0, hsv=(0.5, 0.8, 0.8))
    MATS["step"] = pbr("step", "grey_stone_path", scale=1.4, hsv=(0.5, 0.6, 0.75), macro=0.4, snow_thresh=0.7)
    MATS["ridge"] = simple_mat("ridge", (0.05, 0.045, 0.04), 0.7)
    MATS["shoji"] = shoji_material()
    MATS["lamp"] = simple_mat("lamp", (1.0, 0.8, 0.5), 0.4, emission=(1.0, 0.62, 0.3), emit_strength=lamp_strength())
    MATS["namako"] = namako_material()


def soften_base(m, col, fac):
    nt = m.node_tree
    b = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    src = b.inputs["Base Color"].links[0].from_socket
    out = mix_rgb(nt, fac, src, col)
    nt.links.new(out, b.inputs["Base Color"])


def window_strength(state=None):
    state = state or STATE
    if state == "lasthouse":
        state = "lit"
    if state == "quiet":
        return {"dawn": 0.6, "day": 0.0, "dusk": 0.9, "night": 1.4}[TOD]
    if state != "lit":
        return 0.0
    return {"dawn": 2.5, "day": 0.0, "dusk": 3.5, "night": 5.0}[TOD]


def lamp_strength():
    if FESTIVAL:
        return {"dawn": 10.0, "day": 0.0, "dusk": 14.0, "night": 22.0}[TOD]
    if STATE in ("overgrown", "ruined", "lasthouse"):
        return 0.0
    if STATE == "quiet":
        return {"dawn": 0, "day": 0, "dusk": 8.0, "night": 14.0}[TOD]
    return {"dawn": 10.0, "day": 0.0, "dusk": 14.0, "night": 22.0}[TOD]


def shoji_material():
    m, nt, out = new_material("shoji")
    tc = node(nt, "ShaderNodeTexCoord")
    sep = node(nt, "ShaderNodeSeparateXYZ")
    link(nt, tc.outputs["UV"], sep.inputs[0])
    gu = math_node(nt, "FRACT", math_node(nt, "MULTIPLY", sep.outputs[0], 3.0))
    gv = math_node(nt, "FRACT", math_node(nt, "MULTIPLY", sep.outputs[1], 6.0))
    lu = math_node(nt, "LESS_THAN", math_node(nt, "ABSOLUTE", math_node(nt, "SUBTRACT", gu, 0.5)), 0.46)
    lv = math_node(nt, "LESS_THAN", math_node(nt, "ABSOLUTE", math_node(nt, "SUBTRACT", gv, 0.5)), 0.44)
    paper = math_node(nt, "MULTIPLY", lu, lv)
    oi = node(nt, "ShaderNodeObjectInfo")
    on = math_node(nt, "GREATER_THAN", oi.outputs["Random"], 0.0)
    nz = node(nt, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 6.0
    link(nt, tc.outputs["UV"], nz.inputs["Vector"])
    stain = mix_rgb(nt, 0.35, (0.86, 0.82, 0.72, 1.0), nz.outputs["Color"], "MULTIPLY")
    col = mix_rgb(nt, paper, (0.06, 0.04, 0.03, 1.0), stain)
    strength = window_strength()
    es = math_node(nt, "MULTIPLY", paper, strength)
    es = math_node(nt, "MULTIPLY", es, math_node(nt, "ADD", math_node(nt, "MULTIPLY", oi.outputs["Random"], 0.6), 0.6))
    bsdf = finish_surface(nt, col, 0.8, None, emission=((1.0, 0.66, 0.36, 1.0), es), snow=0)
    bsdf.inputs["Subsurface Weight"].default_value = 0.0
    link(nt, bsdf.outputs[0], out.inputs["Surface"])
    return m


def namako_material():
    m, nt, out = new_material("namako")
    tc = node(nt, "ShaderNodeTexCoord")
    mp = node(nt, "ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, math.pi / 4, 0)
    mp.inputs["Scale"].default_value = (3.2, 3.2, 3.2)
    link(nt, tc.outputs["Object"], mp.inputs["Vector"])
    sep = node(nt, "ShaderNodeSeparateXYZ")
    link(nt, mp.outputs[0], sep.inputs[0])
    a = math_node(nt, "LESS_THAN", math_node(nt, "ABSOLUTE", math_node(nt, "SUBTRACT", math_node(nt, "FRACT", sep.outputs[0]), 0.5)), 0.42)
    b = math_node(nt, "LESS_THAN", math_node(nt, "ABSOLUTE", math_node(nt, "SUBTRACT", math_node(nt, "FRACT", sep.outputs[2]), 0.5)), 0.42)
    tile = math_node(nt, "MULTIPLY", a, b)
    col = mix_rgb(nt, tile, (0.75, 0.74, 0.7, 1), (0.05, 0.05, 0.055, 1))
    bsdf = finish_surface(nt, col, 0.45, None)
    link(nt, bsdf.outputs[0], out.inputs["Surface"])
    return m


def hip_roof(name, W, D, pitch_deg, thickness, mat, coll, parent, z, ruined=False, flare=0.0):
    hr = (D / 2) * math.tan(math.radians(pitch_deg))
    L = max(W - D, 0.4)
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in [(-W / 2, -D / 2, 0), (W / 2, -D / 2, 0), (W / 2, D / 2, 0), (-W / 2, D / 2, 0),
                                   (-L / 2, 0, hr), (L / 2, 0, hr)]]
    faces = [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)]
    for f in faces:
        bm.faces.new([v[i] for i in f])
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
    rng = random.Random(hash(name) & 0xFFFF)
    if ruined:
        cx = rng.uniform(-W / 4, W / 4)
        for vv in bm.verts:
            d = math.hypot(vv.co.x - cx, vv.co.y + D / 5)
            vv.co.z -= 1.6 * math.exp(-(d / (D / 3)) ** 2)
        kill = [f for f in bm.faces if math.hypot(f.calc_center_median().x - cx, f.calc_center_median().y + D / 5) < D / 5.5]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
    if flare:
        for vv in bm.verts:
            e = max(abs(vv.co.x) / (W / 2), abs(vv.co.y) / (D / 2))
            vv.co.z += flare * max(e - 0.75, 0) ** 2 * 16
    for vv in bm.verts:
        vv.co.z += rng.uniform(-0.03, 0.03)
    ob = bm_to_obj(bm, name, mat, coll)
    ob.parent = parent
    ob.location = (0, 0, z)
    so = ob.modifiers.new("solid", "SOLIDIFY")
    so.thickness = thickness
    so.offset = -1.0
    so.use_even_offset = True
    bv = ob.modifiers.new("bevel", "BEVEL")
    bv.width = min(thickness * 0.35, 0.25)
    bv.segments = 3
    bv.limit_method = "ANGLE"
    sm = ob.modifiers.new("ws", "WEIGHTED_NORMAL")
    ob.data.shade_smooth()
    return ob, hr, L


def gable_roof(name, W, D, pitch_deg, thickness, mat, coll, parent, z):
    hr = (D / 2) * math.tan(math.radians(pitch_deg))
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in [(-W / 2, -D / 2, 0), (W / 2, -D / 2, 0), (W / 2, 0, hr), (-W / 2, 0, hr),
                                   (W / 2, D / 2, 0), (-W / 2, D / 2, 0)]]
    bm.faces.new([v[0], v[1], v[2], v[3]])
    bm.faces.new([v[3], v[2], v[4], v[5]])
    ob = bm_to_obj(bm, name, mat, coll)
    ob.parent = parent
    ob.location = (0, 0, z)
    so = ob.modifiers.new("solid", "SOLIDIFY")
    so.thickness = thickness
    so.offset = -1.0
    bv = ob.modifiers.new("bevel", "BEVEL")
    bv.width = 0.03
    bv.segments = 2
    return ob, hr


def panel(name, W, H, loc, mat, coll, parent, thick=0.05, rot=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((W, thick, H)), verts=bm.verts)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co
            lp[uv].uv = (co.x / W + 0.5, co.z / H + 0.5)
    ob = bm_to_obj(bm, name, mat, coll)
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = (0, 0, rot)
    return ob


def build_house(i, h, coll):
    rng = random.Random(100 + i)
    root = bpy.data.objects.new(f"house{i}", None)
    coll.objects.link(root)
    root.location = (h["x"], h["y"], h["z"])
    root.rotation_euler = (0, 0, math.radians(h["rot"]))
    w, d = h["w"], h["d"]
    hs = house_state(i)
    ruined = hs == "ruined"
    kura = h["roof"] == "kura"
    floor_z = 0.55
    wall_h = 5.2 if kura else 2.75
    box(f"h{i}_base", (w + 0.5, d + 0.5, 0.9), (0, 0, 0.0), MATS["stone"], coll, parent=root, bevel=0.06)
    if kura:
        box(f"h{i}_namako", (w + 0.06, d + 0.06, 1.1), (0, 0, floor_z + 0.5), MATS["namako"], coll, parent=root, bevel=0.02)
        box(f"h{i}_wall", (w, d, wall_h), (0, 0, floor_z + wall_h / 2), MATS["plaster"], coll, parent=root, bevel=0.05)
        panel(f"h{i}_door", 1.2, 1.9, (0.6, -d / 2 - 0.03, floor_z + 0.95), MATS["wood_dark"], coll, root, 0.1)
        panel(f"h{i}_win", 0.7, 0.6, (-0.8, -d / 2 - 0.05, floor_z + 3.6), MATS["wood_dark"], coll, root, 0.1)
        r, hr = gable_roof(f"h{i}_roof", w + 1.2, d + 1.4, 26, 0.18, MATS["kawara"], coll, root, floor_z + wall_h)
        box(f"h{i}_ridge", (w + 1.4, 0.35, 0.35), (0, 0, floor_z + wall_h + hr + 0.05), MATS["ridge"], coll, parent=root, bevel=0.04)
        return root
    box(f"h{i}_floor", (w, d, 0.12), (0, 0, floor_z), MATS["wood"], coll, parent=root, bevel=0.01)
    box(f"h{i}_engawa", (w - 0.6, 1.0, 0.08), (0, -d / 2 - 0.5, floor_z - 0.05), MATS["wood"], coll, parent=root, bevel=0.01)
    nb = max(2, round(w / 1.82))
    bay = w / nb
    nd = max(2, round(d / 1.82))
    bayd = d / nd
    post = 0.16
    for side, (y0, n, bw, ax) in {"f": (-d / 2, nb, bay, "x"), "b": (d / 2, nb, bay, "x"),
                                  "l": (-w / 2, nd, bayd, "y"), "r": (w / 2, nd, bayd, "y")}.items():
        for k in range(n + 1):
            t = -0.5 * n * bw + k * bw
            pos = (t, y0, floor_z + wall_h / 2) if ax == "x" else (y0, t, floor_z + wall_h / 2)
            tilt = (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 0) if ruined else None
            box(f"h{i}_post{side}{k}", (post, post, wall_h), pos, MATS["wood_dark"], coll, parent=root, bevel=0.012, rot_xyz=tilt)
        for k in range(n):
            t = -0.5 * n * bw + (k + 0.5) * bw
            kind = "plaster"
            if side == "f":
                kind = "shoji" if rng.random() < 0.8 else "board"
            elif side in ("l", "r"):
                kind = "shoji" if (rng.random() < 0.35) else "board"
            if ruined and rng.random() < 0.35:
                continue
            low_h = 1.8
            up_h = wall_h - low_h
            if ax == "x":
                loc_low = (t, y0, floor_z + low_h / 2)
                loc_up = (t, y0, floor_z + low_h + up_h / 2)
                rot = 0.0
            else:
                loc_low = (y0, t, floor_z + low_h / 2)
                loc_up = (y0, t, floor_z + low_h + up_h / 2)
                rot = math.pi / 2
            panel(f"h{i}_up{side}{k}", bw - post, up_h, loc_up, MATS["plaster"], coll, root, 0.12, rot)
            if kind == "shoji" and not (hs in ("quiet",) and rng.random() < 0.5):
                sh = panel(f"h{i}_shoji{side}{k}", bw - post, low_h - 0.05, loc_low, MATS["shoji"], coll, root, 0.04, rot)
                sh.pass_index = 3
                if (hs == "quiet" and i != 3) or hs in ("ruined", "overgrown"):
                    if "shoji_off" not in MATS:
                        MATS["shoji_off"] = shoji_off()
                    sh.material_slots[0].link = "OBJECT"
                    sh.material_slots[0].material = MATS["shoji_off"]
            elif kind == "shoji":
                panel(f"h{i}_amado{side}{k}", bw - post, low_h - 0.05, loc_low, MATS["wood"], coll, root, 0.06, rot)
            else:
                lower = MATS["wood"] if side != "b" else MATS["plaster"]
                panel(f"h{i}_low{side}{k}", bw - post, low_h - 0.05, loc_low, lower, coll, root, 0.1, rot)
        if True:
            beam_len = w + 0.3 if ax == "x" else d + 0.3
            for bz in (floor_z + 1.8, floor_z + wall_h - 0.05):
                loc = (0, y0, bz) if ax == "x" else (y0, 0, bz)
                box(f"h{i}_beam{side}{bz:.1f}", (beam_len, 0.2, 0.14) if ax == "x" else (0.2, beam_len, 0.14), loc,
                    MATS["wood_dark"], coll, parent=root, bevel=0.01)
    box(f"h{i}_ceiling", (w, d, 0.1), (0, 0, floor_z + wall_h), MATS["wood_dark"], coll, parent=root, bevel=0)
    zroof = floor_z + wall_h - 0.1
    if h["roof"] == "thatch":
        over = 1.1
        r, hr, L = hip_roof(f"h{i}_roof", w + 2 * over, d + 2 * over, 48, 0.75, MATS["thatch_lit"] if (STATE == "lasthouse" and hs == "lit") else MATS["thatch"], coll, root, zroof + 0.25, ruined)
        box(f"h{i}_ridge", (L + 1.6, 1.0, 0.55), (0, 0, zroof + 0.25 + hr - 0.05), MATS["ridge"], coll, parent=root, bevel=0.12)
        for k in range(int(L + 1.6) + 1):
            xk = -(L + 1.6) / 2 + k
            box(f"h{i}_umanori{k}", (0.12, 1.25, 0.2), (xk, 0, zroof + 0.25 + hr + 0.22), MATS["wood_dark"], coll, parent=root,
                bevel=0.02, rot_xyz=(0, 0, 0))
    else:
        over = 0.9
        r, hr, L = hip_roof(f"h{i}_roof", w + 2 * over, d + 2 * over, 27, 0.2, MATS["kawara"], coll, root, zroof + 0.1, ruined, flare=0.04)
        box(f"h{i}_ridge", (L + 0.4, 0.4, 0.45), (0, 0, zroof + 0.1 + hr + 0.05), MATS["ridge"], coll, parent=root, bevel=0.05)
        for sx in (-1, 1):
            box(f"h{i}_oni{sx}", (0.25, 0.55, 0.6), (sx * (L / 2 + 0.25), 0, zroof + 0.1 + hr + 0.15), MATS["ridge"], coll, parent=root, bevel=0.06)
    if hs == "lit" and window_strength("lit") > 0:
        add_light(f"h{i}_spill", "AREA", (0, -d / 2 - 0.9, floor_z + 1.0), root, coll, power=window_strength("lit") * 60 * w / 10,
                  color=(1.0, 0.62, 0.32), size=(w * 0.9, 1.6), rot=(math.radians(-90), 0, 0))
    return root


def shoji_off():
    m = MATS["shoji"].copy()
    m.name = "shoji_off"
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            for l in list(n.inputs["Emission Strength"].links):
                m.node_tree.links.remove(l)
            n.inputs["Emission Strength"].default_value = 0.0
    return m


def add_light(name, kind, loc, parent, coll, power, color, size=0.2, rot=(0, 0, 0)):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = power
    ld.color = color
    if kind == "AREA":
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = size
    else:
        ld.shadow_soft_size = size
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    ob.visible_camera = False
    return ob


def build_river(coll):
    xs = np.linspace(-1600.0, 1600.0, 801)
    y0 = river_y(xs) - 36.0 * np.sin(xs / 210.0)
    yc = y0.copy()
    for _ in range(4):
        yc = river_y(xs) - 36.0 * np.sin(xs / 210.0) - 22.0 * NA.fbm(xs / 320.0, yc / 320.0, 3)
    verts = []
    for x, y in zip(xs, yc):
        verts.append((x, y - 45.0, RIVER_Z))
        verts.append((x, y + 45.0, RIVER_Z))
    verts = np.array(verts)
    n = len(xs)
    faces = np.array([(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)])
    ob = mesh_from_np("river", verts, faces, coll)
    m, nt, out = new_material("water")
    b = node(nt, "ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (0.01, 0.014, 0.016, 1)
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["IOR"].default_value = 1.33
    nz = node(nt, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.4
    bp = node(nt, "ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.08
    link(nt, nz.outputs["Fac"], bp.inputs["Height"])
    link(nt, bp.outputs["Normal"], b.inputs["Normal"])
    link(nt, b.outputs[0], out.inputs["Surface"])
    ob.data.materials.append(m)


def build_steps(coll):
    pts = []
    acc = 0.0
    seg = []
    for (x0, y0), (x1, y1) in zip(PATH[:-1], PATH[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        seg.append((x0, y0, x1, y1, acc, L))
        acc += L
    s = 4.0
    rng = random.Random(5)
    n = 0
    while s < 128.0:
        for x0, y0, x1, y1, a0, L in seg:
            if a0 <= s < a0 + L:
                t = (s - a0) / L
                x = x0 + t * (x1 - x0)
                y = y0 + t * (y1 - y0)
                ang = math.atan2(y1 - y0, x1 - x0) - math.pi / 2
                z = float(terrain_height(np.array([x]), np.array([y]))[0])
                b = box(f"step{n}", (1.35 + rng.uniform(-0.1, 0.1), 0.42, 0.3), (x, y, z + 0.02), MATS["step"], coll,
                        bevel=0.04, rot_xyz=(rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), ang + rng.uniform(-0.06, 0.06)))
                n += 1
                break
        s += 0.55
    log("steps", n)


def build_lamps(coll):
    pole = MATS["wood_dark"]
    for i, (x, y) in enumerate(LAMPS):
        z = float(terrain_height(np.array([x]), np.array([y]))[0])
        box(f"lamp_pole{i}", (0.18, 0.18, 5.5), (x, y, z + 2.7), pole, coll, bevel=0.02)
        box(f"lamp_arm{i}", (0.8, 0.08, 0.08), (x - 0.35, y, z + 5.0), pole, coll, bevel=0.0)
        bulb = box(f"lamp_bulb{i}", (0.3, 0.18, 0.08), (x - 0.65, y, z + 4.9), MATS["lamp"], coll, bevel=0.02)
        if lamp_strength() > 0:
            ld = bpy.data.lights.new(f"lampL{i}", "SPOT")
            ld.energy = lamp_strength() * 40
            ld.color = (1.0, 0.7, 0.42)
            ld.spot_size = math.radians(120)
            ld.spot_blend = 0.6
            ld.shadow_soft_size = 0.15
            ob = bpy.data.objects.new(f"lampL{i}", ld)
            coll.objects.link(ob)
            ob.location = (x - 0.65, y, z + 4.8)
            ob.visible_camera = False


# ---------------------------------------------------------------- vegetation prototypes

def canopy_material(name, kind):
    m, nt, out = new_material(name)
    oi = node(nt, "ShaderNodeObjectInfo")
    if kind == "cedar":
        pal = {"spring": [(0.035, 0.06, 0.03), (0.05, 0.075, 0.035)], "summer": [(0.025, 0.05, 0.022), (0.035, 0.06, 0.03)],
               "autumn": [(0.035, 0.05, 0.025), (0.05, 0.055, 0.03)], "winter": [(0.04, 0.05, 0.03), (0.05, 0.05, 0.035)]}[SEASON]
    else:
        pal = {"spring": [(0.16, 0.24, 0.07), (0.22, 0.3, 0.1), (0.25, 0.2, 0.22)],
               "summer": [(0.05, 0.11, 0.03), (0.08, 0.14, 0.04), (0.06, 0.1, 0.035)],
               "autumn": [(0.3, 0.09, 0.025), (0.34, 0.19, 0.035), (0.16, 0.13, 0.045), (0.07, 0.09, 0.03), (0.36, 0.11, 0.025), (0.1, 0.1, 0.035)],
               "winter": [(0.12, 0.1, 0.085), (0.1, 0.085, 0.075), (0.14, 0.12, 0.1)]}[SEASON]
    ramp = node(nt, "ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    els = ramp.color_ramp.elements
    while len(els) < len(pal):
        els.new(0.5)
    for i, c in enumerate(pal):
        els[i].position = i / len(pal)
        els[i].color = c + (1.0,)
    link(nt, oi.outputs["Random"], ramp.inputs["Fac"])
    nz = node(nt, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.9
    nz.inputs["Detail"].default_value = 6
    vor = node(nt, "ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 7.0
    tc = node(nt, "ShaderNodeTexCoord")
    link(nt, tc.outputs["Object"], nz.inputs["Vector"])
    link(nt, tc.outputs["Object"], vor.inputs["Vector"])
    shade = math_node(nt, "ADD", math_node(nt, "MULTIPLY", nz.outputs["Fac"], 0.8), 0.6)
    shade = math_node(nt, "MULTIPLY", shade, math_node(nt, "ADD", math_node(nt, "MULTIPLY", vor.outputs["Distance"], 0.9), 0.55))
    base = mix_rgb(nt, 1.0, ramp.outputs["Color"], mix_rgb(nt, 1.0, (1, 1, 1, 1), (1, 1, 1, 1)), "MULTIPLY")
    cr = node(nt, "ShaderNodeCombineColor")
    for i in range(3):
        link(nt, shade, cr.inputs[i])
    base = mix_rgb(nt, 1.0, base, cr.outputs[0], "MULTIPLY")
    bump_h = math_node(nt, "ADD", vor.outputs["Distance"], math_node(nt, "MULTIPLY", nz.outputs["Fac"], 0.5))
    bsdf = finish_surface(nt, base, 0.8, None, bump_h=bump_h, bump_dist=0.12, snow_thresh=0.45)
    bsdf.inputs["Subsurface Weight"].default_value = 0.0
    tr = node(nt, "ShaderNodeBsdfTranslucent")
    link(nt, base, tr.inputs["Color"])
    mx = node(nt, "ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.18
    link(nt, bsdf.outputs[0], mx.inputs[1])
    link(nt, tr.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs["Surface"])
    return m


def blob(bm, center, radii, seed, rough=0.35, subdiv=2):
    rng = random.Random(seed)
    res = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    vs = res["verts"]
    ox, oy, oz = rng.uniform(0, 100), rng.uniform(0, 100), rng.uniform(0, 100)
    for v in vs:
        n = v.co.normalized()
        f = 1.0 + rough * (math.sin(n.x * 3.1 + ox) * math.sin(n.y * 2.7 + oy) * math.sin(n.z * 3.3 + oz)
                           + 0.5 * math.sin(n.x * 7.3 + oy) * math.sin(n.z * 6.1 + ox))
        v.co = Vector((n.x * radii[0] * f + center[0], n.y * radii[1] * f + center[1], n.z * radii[2] * f + center[2]))


def tuft(bm, c, s, seed):
    blob(bm, c, (s * 1.25, s * 1.25, s * 0.75), seed, 0.22, 1)


def build_tree_protos(coll):
    bark = simple_mat("bark", (0.07, 0.05, 0.04), 0.9)
    protos = []
    leaf_c = canopy_material("cedar_leaf", "cedar")
    leaf_b = canopy_material("broad_leaf", "broad")
    for k in range(4):
        rng = random.Random(10 + k)
        bm = bmesh.new()
        H = rng.uniform(15, 24)
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.35, radius2=0.1, depth=H * 0.9,
                              matrix=Matrix.Translation((0, 0, H * 0.45)))
        bm.faces.ensure_lookup_table()
        nb = len(bm.faces)
        R = H * rng.uniform(0.13, 0.17)
        for j in range(55):
            t = 0.28 + 0.72 * (j / 54.0) ** 0.8
            env = R * (1.0 - t) ** 0.85 + 0.35
            a = rng.uniform(0, 6.283)
            d = env * rng.uniform(0.45, 1.0)
            sz = 0.45 + 0.75 * (1.0 - t) * rng.uniform(0.7, 1.2)
            tuft(bm, (math.cos(a) * d, math.sin(a) * d, H * t), sz, 1000 * k + j)
        blob(bm, (0, 0, H * 0.6), (R * 0.55, R * 0.55, H * 0.32), 77 + k, 0.1, 1)
        bm.faces.ensure_lookup_table()
        for idx in range(nb, len(bm.faces)):
            bm.faces[idx].material_index = 1
        ob = bm_to_obj(bm, f"cedar{k}", None, coll, smooth=True)
        ob.data.materials.append(bark)
        ob.data.materials.append(leaf_c)
        protos.append(ob)
    for k in range(4):
        rng = random.Random(20 + k)
        bm = bmesh.new()
        H = rng.uniform(8, 13)
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.3, radius2=0.12, depth=H * 0.7,
                              matrix=Matrix.Translation((0, 0, H * 0.35)))
        bm.faces.ensure_lookup_table()
        nb = len(bm.faces)
        cx, cz = 0.0, H * 0.62
        Rx = H * rng.uniform(0.3, 0.42)
        Rz = H * rng.uniform(0.25, 0.33)
        for j in range(48):
            while True:
                p = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
                if p.length <= 1.0:
                    break
            p = p.normalized() * (p.length ** 0.35)
            c = (p.x * Rx, p.y * Rx, cz + p.z * Rz)
            tuft(bm, c, rng.uniform(0.9, 1.6) * H / 11.0, 2000 * k + j)
        blob(bm, (0, 0, cz), (Rx * 0.8, Rx * 0.8, Rz * 0.8), 99 + k, 0.1, 1)
        bm.faces.ensure_lookup_table()
        for idx in range(nb, len(bm.faces)):
            bm.faces[idx].material_index = 1
        ob = bm_to_obj(bm, f"broad{k}", None, coll, smooth=True)
        ob.data.materials.append(bark)
        ob.data.materials.append(leaf_b)
        protos.append(ob)
    return protos


def gn_scatter(name, target, proto_coll, density, attr_name, seed, scale=(0.8, 1.25), city=True,
               max_dist=None, min_dist=None, align=False, coll=None, scale_attr=None):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    lv = ng.interface.new_socket("Level", in_out="INPUT", socket_type="NodeSocketFloat")
    nt = ng
    gi = nt.nodes.new("NodeGroupInput")
    go = nt.nodes.new("NodeGroupOutput")
    oinfo = nt.nodes.new("GeometryNodeObjectInfo")
    oinfo.inputs["Object"].default_value = target
    oinfo.transform_space = "RELATIVE"
    dist = nt.nodes.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "RANDOM"
    dist.inputs["Density"].default_value = density
    dist.inputs["Seed"].default_value = seed
    nt.links.new(oinfo.outputs["Geometry"], dist.inputs["Mesh"])
    na = nt.nodes.new("GeometryNodeInputNamedAttribute")
    na.data_type = "FLOAT"
    na.inputs["Name"].default_value = attr_name
    dens = na.outputs["Attribute"]
    if max_dist or min_dist:
        cd = nt.nodes.new("GeometryNodeInputNamedAttribute")
        cd.data_type = "FLOAT"
        cd.inputs["Name"].default_value = "camdist"
        if max_dist:
            m1 = nt.nodes.new("ShaderNodeMath")
            m1.operation = "LESS_THAN"
            nt.links.new(cd.outputs["Attribute"], m1.inputs[0])
            m1.inputs[1].default_value = max_dist
            m2 = nt.nodes.new("ShaderNodeMath")
            m2.operation = "MULTIPLY"
            nt.links.new(dens, m2.inputs[0])
            nt.links.new(m1.outputs[0], m2.inputs[1])
            dens = m2.outputs[0]
        if min_dist:
            m1 = nt.nodes.new("ShaderNodeMath")
            m1.operation = "GREATER_THAN"
            nt.links.new(cd.outputs["Attribute"], m1.inputs[0])
            m1.inputs[1].default_value = min_dist
            m2 = nt.nodes.new("ShaderNodeMath")
            m2.operation = "MULTIPLY"
            nt.links.new(dens, m2.inputs[0])
            nt.links.new(m1.outputs[0], m2.inputs[1])
            dens = m2.outputs[0]
    dm = nt.nodes.new("ShaderNodeMath")
    dm.operation = "MULTIPLY"
    nt.links.new(dens, dm.inputs[0])
    dm.inputs[1].default_value = density
    nt.links.new(dm.outputs[0], dist.inputs["Density"])
    ci = nt.nodes.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = proto_coll
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    inst = nt.nodes.new("GeometryNodeInstanceOnPoints")
    nt.links.new(dist.outputs["Points"], inst.inputs["Points"])
    nt.links.new(ci.outputs[0], inst.inputs["Instance"])
    inst.inputs["Pick Instance"].default_value = True
    ri = nt.nodes.new("FunctionNodeRandomValue")
    ri.data_type = "INT"
    ri.inputs[4].default_value = 0
    ri.inputs[5].default_value = len(proto_coll.objects) - 1
    ri.inputs[8].default_value = seed + 1
    nt.links.new(ri.outputs[2], inst.inputs["Instance Index"])
    rr = nt.nodes.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT"
    rr.inputs[2].default_value = 0.0
    rr.inputs[3].default_value = 6.283
    rr.inputs[8].default_value = seed + 2
    cx = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(rr.outputs[1], cx.inputs[2])
    if align:
        al = nt.nodes.new("FunctionNodeAlignRotationToVector")
        al.axis = "Z"
        al.inputs["Factor"].default_value = 0.6
        nt.links.new(dist.outputs["Normal"], al.inputs["Vector"])
        ro = nt.nodes.new("FunctionNodeRotateRotation")
        nt.links.new(al.outputs[0], ro.inputs["Rotation"])
        er = nt.nodes.new("FunctionNodeEulerToRotation")
        nt.links.new(cx.outputs[0], er.inputs[0])
        nt.links.new(er.outputs[0], ro.inputs["Rotate By"])
        nt.links.new(ro.outputs[0], inst.inputs["Rotation"])
    else:
        nt.links.new(cx.outputs[0], inst.inputs["Rotation"])
    rs = nt.nodes.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT"
    rs.inputs[2].default_value = scale[0]
    rs.inputs[3].default_value = scale[1]
    rs.inputs[8].default_value = seed + 3
    sc_out = rs.outputs[1]
    if scale_attr:
        sa = nt.nodes.new("GeometryNodeInputNamedAttribute")
        sa.data_type = "FLOAT"
        sa.inputs["Name"].default_value = scale_attr
        mm = nt.nodes.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        nt.links.new(sc_out, mm.inputs[0])
        nt.links.new(sa.outputs["Attribute"], mm.inputs[1])
        sc_out = mm.outputs[0]
    if city:
        ua = nt.nodes.new("GeometryNodeInputNamedAttribute")
        ua.data_type = "FLOAT"
        ua.inputs["Name"].default_value = "urban_t"
        sub = nt.nodes.new("ShaderNodeMath")
        sub.operation = "SUBTRACT"
        nt.links.new(ua.outputs["Attribute"], sub.inputs[0])
        nt.links.new(gi.outputs["Level"], sub.inputs[1])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.use_clamp = True
        nt.links.new(sub.outputs[0], mul.inputs[0])
        mul.inputs[1].default_value = 12.0
        m3 = nt.nodes.new("ShaderNodeMath")
        m3.operation = "MULTIPLY"
        nt.links.new(sc_out, m3.inputs[0])
        nt.links.new(mul.outputs[0], m3.inputs[1])
        sc_out = m3.outputs[0]
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = "LESS_THAN"
        nt.links.new(mul.outputs[0], gt.inputs[0])
        gt.inputs[1].default_value = 0.001
        dl = nt.nodes.new("GeometryNodeDeleteGeometry")
        dl.domain = "POINT"
        nt.links.new(dist.outputs["Points"], dl.inputs["Geometry"])
        nt.links.new(gt.outputs[0], dl.inputs["Selection"])
        nt.links.new(dl.outputs[0], inst.inputs["Points"])
    nt.links.new(sc_out, inst.inputs["Scale"])
    nt.links.new(inst.outputs[0], go.inputs[0])
    me = bpy.data.meshes.new(name + "_host")
    ob = bpy.data.objects.new(name, me)
    (coll or SC.collection).objects.link(ob)
    md = ob.modifiers.new("scatter", "NODES")
    md.node_group = ng
    sock = [it for it in ng.interface.items_tree if getattr(it, "name", "") == "Level" and it.in_out == "INPUT"][0]
    md[sock.identifier] = LEVEL
    fc = md.driver_add(f'["{sock.identifier}"]')
    drv = fc.driver
    drv.type = "SCRIPTED"
    v = drv.variables.new()
    v.name = "L"
    v.targets[0].id_type = "SCENE"
    v.targets[0].id = SC
    v.targets[0].data_path = '["city_level"]'
    drv.expression = "L"
    return ob



def blade_material(name, pal):
    m, nt, out = new_material(name)
    oi = node(nt, "ShaderNodeObjectInfo")
    at = attr(nt, "bladerand")
    ramp = node(nt, "ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    while len(els) < len(pal):
        els.new(0.5)
    for i, c in enumerate(pal):
        els[i].position = i / max(1, len(pal) - 1)
        els[i].color = c + (1.0,)
    f = math_node(nt, "FRACT", math_node(nt, "ADD", at, math_node(nt, "MULTIPLY", oi.outputs["Random"], 0.7)))
    link(nt, f, ramp.inputs["Fac"])
    tc = node(nt, "ShaderNodeTexCoord")
    sep = node(nt, "ShaderNodeSeparateXYZ")
    link(nt, tc.outputs["UV"], sep.inputs[0])
    dark = math_node(nt, "ADD", math_node(nt, "MULTIPLY", sep.outputs[1], 0.65), 0.35)
    cr = node(nt, "ShaderNodeCombineColor")
    for i in range(3):
        link(nt, dark, cr.inputs[i])
    col = mix_rgb(nt, 1.0, ramp.outputs["Color"], cr.outputs[0], "MULTIPLY")
    bsdf = finish_surface(nt, col, 0.75, None, snow_thresh=0.7)
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    tr = node(nt, "ShaderNodeBsdfTranslucent")
    link(nt, col, tr.inputs["Color"])
    mx = node(nt, "ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.3
    link(nt, bsdf.outputs[0], mx.inputs[1])
    link(nt, tr.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs["Surface"])
    return m


def build_blade_protos(coll, kind, n_var=4):
    if kind == "grass":
        pal = {"spring": [(0.12, 0.2, 0.04), (0.18, 0.26, 0.06), (0.1, 0.16, 0.04)],
               "summer": [(0.06, 0.13, 0.03), (0.09, 0.16, 0.04), (0.12, 0.17, 0.05)],
               "autumn": [(0.2, 0.15, 0.06), (0.26, 0.2, 0.09), (0.13, 0.13, 0.05), (0.3, 0.22, 0.1)],
               "winter": [(0.2, 0.16, 0.1), (0.25, 0.2, 0.13), (0.16, 0.13, 0.08)]}[SEASON]
        if WILD > 0.5 and SEASON in ("autumn", "winter"):
            pal = pal + [(0.1, 0.12, 0.04)]
    else:
        pal = {"summer": [(0.06, 0.15, 0.03), (0.08, 0.18, 0.04)],
               "autumn": [(0.42, 0.3, 0.07), (0.5, 0.36, 0.09), (0.36, 0.26, 0.07)]}.get(SEASON, [(0.2, 0.2, 0.1)])
    mat = blade_material(f"{kind}_blade", pal)
    for v in range(n_var):
        rng = random.Random(500 + v + (100 if kind == "rice" else 0))
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        lr = bm.faces.layers.float.new("bladerand")
        nb = rng.randint(14, 22) if kind == "grass" else rng.randint(16, 24)
        for b in range(nb):
            if kind == "grass":
                H = rng.uniform(0.18, 0.55)
                W = rng.uniform(0.006, 0.012)
            else:
                H = rng.uniform(0.7, 1.0)
                W = rng.uniform(0.006, 0.01)
            a = rng.uniform(0, 6.283)
            r0 = rng.uniform(0, 0.05 if kind == "grass" else 0.04)
            base = Vector((math.cos(a) * r0, math.sin(a) * r0, 0))
            lean = Vector((math.cos(a), math.sin(a), 0)) * rng.uniform(0.15, 0.5)
            side = Vector((-math.sin(a), math.cos(a), 0))
            segs = 4
            prev = None
            rr = rng.random()
            for k in range(segs + 1):
                t = k / segs
                p = base + Vector((0, 0, H * t)) + lean * H * t * t
                if kind == "rice" and SEASON == "autumn" and b % 3 == 0:
                    p = p + lean.normalized() * H * 0.35 * t ** 3 - Vector((0, 0, H * 0.25 * t ** 3))
                w = W * (1.0 - 0.85 * t)
                v1 = bm.verts.new(p - side * w)
                v2 = bm.verts.new(p + side * w)
                if prev:
                    f = bm.faces.new((prev[0], prev[1], v2, v1))
                    f[lr] = rr
                    for lp, (uu, vv) in zip(f.loops, ((0, (k - 1) / segs), (1, (k - 1) / segs), (1, t), (0, t))):
                        lp[uv].uv = (uu, vv)
                prev = (v1, v2)
        ob = bm_to_obj(bm, f"{kind}_clump{v}", mat, coll)

def import_gltf(aid, coll, tint_hsv=None, suffix=""):
    fs = glob.glob(os.path.join(MODELDIR, aid, "*.gltf"))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=fs[0])
    new = [o for o in bpy.data.objects if o not in before]
    meshes = []
    alpha = glob.glob(os.path.join(MODELDIR, aid, "textures", "*alpha*.png"))
    for o in new:
        if o.type == "MESH" and alpha:
            for slot in o.material_slots:
                if slot.material is not None and not slot.material.get("alpha_fixed"):
                    fix_alpha(slot.material, alpha[0])
        for c in list(o.users_collection):
            c.objects.unlink(o)
        if o.type == "MESH":
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
            o.location = (0, 0, 0)
            coll.objects.link(o)
            meshes.append(o)
            if tint_hsv:
                for slot in o.material_slots:
                    m = slot.material
                    if m is None:
                        continue
                    key = m.name + suffix
                    m2 = bpy.data.materials.get(key)
                    if m2 is None:
                        m2 = m.copy()
                        m2.name = key
                        tint_material(m2, tint_hsv)
                    slot.material = m2
        else:
            bpy.data.objects.remove(o)
    return meshes


def fix_alpha(m, path):
    nt = m.node_tree
    bsdf = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    diff = None
    for n in nt.nodes:
        if n.type == "TEX_IMAGE" and n.image and "diff" in n.image.name:
            diff = n
    an = nt.nodes.new("ShaderNodeTexImage")
    an.image = load_img(path, noncolor=True)
    if diff is not None and diff.inputs["Vector"].links:
        nt.links.new(diff.inputs["Vector"].links[0].from_socket, an.inputs["Vector"])
    for l in list(bsdf.inputs["Alpha"].links):
        nt.links.remove(l)
    nt.links.new(an.outputs["Color"], bsdf.inputs["Alpha"])
    m["alpha_fixed"] = 1


def tint_material(m, hsv):
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED":
            for l in list(n.inputs["Roughness"].links):
                nt.links.remove(l)
            n.inputs["Roughness"].default_value = 0.8
            n.inputs["Specular IOR Level"].default_value = 0.3
            sock = n.inputs["Base Color"]
            if sock.links:
                src = sock.links[0].from_socket
                h = nt.nodes.new("ShaderNodeHueSaturation")
                h.inputs["Hue"].default_value = hsv[0]
                h.inputs["Saturation"].default_value = hsv[1]
                h.inputs["Value"].default_value = hsv[2]
                nt.links.new(src, h.inputs["Color"])
                out = h.outputs["Color"]
                if len(hsv) > 3:
                    mx = nt.nodes.new("ShaderNodeMix")
                    mx.data_type = "RGBA"
                    mx.blend_type = "MULTIPLY"
                    mx.inputs[0].default_value = 1.0
                    nt.links.new(out, mx.inputs[6])
                    mx.inputs[7].default_value = hsv[3] + (1.0,)
                    out = mx.outputs[2]
                nt.links.new(out, sock)


def grass_hsv():
    return {"spring": (0.5, 1.0, 0.95), "summer": (0.5, 1.05, 0.85),
            "autumn": (0.47, 0.7, 0.55, (1.0, 0.82, 0.55)), "winter": (0.46, 0.4, 0.5, (1.0, 0.85, 0.7))}[SEASON]


def build_ground_cover(terr):
    pg = get_coll("proto_grass")
    build_blade_protos(pg, "grass")
    pgw = get_coll("proto_grass_wild")
    import_gltf("grass_medium_02", pgw, grass_hsv(), "_g")
    pshrub = get_coll("proto_shrub")
    for aid in ("shrub_02", "shrub_04", "fern_02"):
        import_gltf(aid, pshrub, grass_hsv(), "_s")
    pweed = get_coll("proto_weed")
    for aid in ("nettle_plant", "weed_plant_02"):
        import_gltf(aid, pweed, grass_hsv(), "_w")
    prock = get_coll("proto_rock")
    import_gltf("rock_moss_set_01", prock)
    for c in ("proto_grass", "proto_grass_wild", "proto_shrub", "proto_weed", "proto_rock"):
        get_coll(c, exclude=True)
    veg = get_coll("vegetation")
    k = 1.0 + 1.2 * WILD
    ws = 0.55 if SEASON == "winter" else 1.0
    gn_scatter("grass_near", terr, pg, 22.0 * k * ws, "grass", 31, (0.8 * k * ws, 1.4 * k * ws), city=False, max_dist=40.0, coll=veg, align=True)
    gn_scatter("grass_mid", terr, pg, 7.0 * k * ws, "grass", 37, (1.2 * k * ws, 1.9 * k * ws), city=False, min_dist=40.0, max_dist=140.0, coll=veg, align=True)
    gn_scatter("shrubs", terr, pshrub, 0.06 + 0.25 * WILD, "grass", 32, (0.9, 1.8), city=False, max_dist=160.0, coll=veg)
    gn_scatter("rocks", terr, prock, 0.03, "grass", 34, (0.8, 2.2), city=False, max_dist=90.0, coll=veg, align=True)
    if WILD > 0.2:
        gn_scatter("weeds", terr, pweed, 0.5 * WILD, "grass", 33, (1.2, 2.2), city=False, max_dist=110.0, coll=veg)
        gn_scatter("weeds_paddy", terr, pg, 10.0 * WILD, "paddy", 35, (1.6, 2.6), city=False, max_dist=200.0, coll=veg)
    if SEASON in ("summer", "autumn") and WILD < 0.5:
        pr = get_coll("proto_rice")
        build_blade_protos(pr, "rice")
        get_coll("proto_rice", exclude=True)
        gn_scatter("rice", terr, pr, 11.0, "rice", 36, (0.85, 1.05), city=False, max_dist=200.0, coll=veg)


def leaf_material():
    m, nt, out = new_material("kaki_leaf")
    tc = node(nt, "ShaderNodeTexCoord")
    sep = node(nt, "ShaderNodeSeparateXYZ")
    link(nt, tc.outputs["UV"], sep.inputs[0])
    du = math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", sep.outputs[0], 0.5), 2.0)
    dv = math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", sep.outputs[1], 0.5), 2.0)
    shape = math_node(nt, "LESS_THAN", math_node(nt, "ADD", math_node(nt, "POWER", math_node(nt, "ABSOLUTE", du), 2.0),
                                                 math_node(nt, "POWER", math_node(nt, "ABSOLUTE", dv), 1.4)), 1.0)
    oi = node(nt, "ShaderNodeObjectInfo")
    at = attr(nt, "leafrand")
    pal = {"spring": [(0.2, 0.36, 0.06), (0.28, 0.42, 0.08)], "summer": [(0.04, 0.12, 0.02), (0.06, 0.16, 0.03)],
           "autumn": [(0.62, 0.16, 0.03), (0.75, 0.38, 0.05), (0.5, 0.1, 0.03), (0.6, 0.48, 0.1)],
           "winter": [(0.3, 0.2, 0.1), (0.25, 0.15, 0.08)]}[SEASON]
    ramp = node(nt, "ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    while len(els) < len(pal):
        els.new(0.5)
    for i, c in enumerate(pal):
        els[i].position = i / max(1, len(pal) - 1)
        els[i].color = c + (1.0,)
    link(nt, at, ramp.inputs["Fac"])
    bsdf = finish_surface(nt, ramp.outputs["Color"], 0.45, None, alpha=shape, snow=0)
    tr = node(nt, "ShaderNodeBsdfTranslucent")
    link(nt, ramp.outputs["Color"], tr.inputs["Color"])
    mx = node(nt, "ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.3
    link(nt, bsdf.outputs[0], mx.inputs[1])
    link(nt, tr.outputs[0], mx.inputs[2])
    tp = node(nt, "ShaderNodeBsdfTransparent")
    mx2 = node(nt, "ShaderNodeMixShader")
    link(nt, shape, mx2.inputs[0])
    link(nt, tp.outputs[0], mx2.inputs[1])
    link(nt, mx.outputs[0], mx2.inputs[2])
    link(nt, mx2.outputs[0], out.inputs["Surface"])
    return m


def build_persimmon(coll):
    x0, y0 = PERSIMMON
    z0 = float(terrain_height(np.array([x0]), np.array([y0]))[0]) - 0.2
    rng = random.Random(77)
    cu = bpy.data.curves.new("kaki_wood", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = 2
    cu.use_fill_caps = True
    tips = []
    segs = []

    def rot_dir(d, ang, rng):
        d = d.normalized()
        a = d.orthogonal().normalized()
        a.rotate(Matrix.Rotation(rng.uniform(0, 6.283), 3, d))
        return (Matrix.Rotation(ang, 3, a) @ d).normalized()

    def branch(p, d, length, radius, depth):
        sp = cu.splines.new("POLY")
        n = 5
        sp.points.add(n - 1)
        cur = p.copy()
        dd = d.copy()
        for i in range(n):
            t = i / (n - 1)
            sp.points[i].co = (cur.x, cur.y, cur.z, 1.0)
            sp.points[i].radius = radius * (1.0 - 0.35 * t)
            if i < n - 1:
                dd = (dd + Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(-0.15, 0.2)))).normalized()
                if depth <= 2:
                    dd.z -= 0.06 * (3 - depth)
                    dd.normalize()
                cur = cur + dd * (length / (n - 1))
        segs.append((p.copy(), cur.copy(), depth))
        if depth == 0:
            tips.append((cur.copy(), dd.copy()))
            return
        kids = 2 if depth > 3 else rng.choice([2, 3, 3])
        for k in range(kids):
            nd = rot_dir(dd, math.radians(rng.uniform(25, 58)), rng)
            if depth >= 4:
                nd.z = max(nd.z, 0.25)
                nd.normalize()
            branch(cur, nd, length * rng.uniform(0.62, 0.8), radius * 0.62, depth - 1)

    base = Vector((x0, y0, z0))
    branch(base, Vector((0.08, 0.05, 1.0)).normalized(), 2.0, 0.2, 5)
    wood = pbr("kaki_bark", "bark_brown_02", scale=0.8, hsv=(0.5, 0.6, 0.6), snow_thresh=0.5)
    ob = bpy.data.objects.new("kaki_wood", cu)
    coll.objects.link(ob)
    cu.materials.append(wood)
    nleaf = {"spring": 2600, "summer": 4200, "autumn": 1500, "winter": 0}[SEASON]
    nfruit = {"spring": 0, "summer": 0, "autumn": 90, "winter": 9}[SEASON]
    if WILD > 0.8:
        nfruit = nfruit // 3
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    lr = bm.faces.layers.float.new("leafrand")
    small = [s for s in segs if s[2] <= 1]
    for i in range(nleaf):
        a, b, _ = small[rng.randrange(len(small))]
        t = rng.random()
        c = a.lerp(b, t) + Vector((rng.gauss(0, 0.25), rng.gauss(0, 0.25), rng.gauss(0, 0.18)))
        sz = rng.uniform(0.09, 0.15)
        n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 1))).normalized()
        tA = n.orthogonal().normalized()
        tB = n.cross(tA)
        vs = [bm.verts.new(c + (tA * u * 0.55 + tB * v) * sz) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f = bm.faces.new(vs)
        f[lr] = rng.random()
        for lp, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv].uv = (u, v)
    if nleaf:
        lo = bm_to_obj(bm, "kaki_leaves", leaf_material(), coll)
        me = lo.data
        a2 = me.attributes.get("leafrand")
    else:
        bm.free()
    if nfruit:
        fm = simple_mat("kaki_fruit", (0.85, 0.28, 0.02), 0.32)
        fbm = bmesh.new()
        for i in range(nfruit):
            a, b, _ = small[rng.randrange(len(small))]
            c = a.lerp(b, rng.random()) + Vector((0, 0, -0.05))
            bmesh.ops.create_icosphere(fbm, subdivisions=2, radius=rng.uniform(0.035, 0.045),
                                       matrix=Matrix.Translation(c) @ Matrix.Diagonal((1.0, 1.0, 0.85, 1.0)))
        bm_to_obj(fbm, "kaki_fruit", fm, coll, smooth=True)
    log("persimmon segs", len(segs), "leaves", nleaf, "fruit", nfruit)



def build_glow_field(terr):
    if GLOW <= 0:
        return
    pc = get_coll("proto_glow")
    for k, col in enumerate(((0.55, 0.95, 1.0), (1.0, 0.85, 0.45), (0.7, 1.0, 0.7))):
        m = simple_mat(f"glow{k}", (0.0, 0.0, 0.0), 0.5, emission=col, emit_strength=9.0 if NIGHT else 4.0)
        m.cycles.emission_sampling = "NONE"
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.05)
        bm_to_obj(bm, f"glowp{k}", m, pc)
    get_coll("proto_glow", exclude=True)
    veg = get_coll("vegetation")
    gn_scatter("glow_near", terr, pc, 1.2 * GLOW, "field", 41, (0.6, 1.6), city=False, max_dist=160.0, coll=veg)
    gn_scatter("glow_far", terr, pc, 0.12 * GLOW, "field", 42, (3.0, 6.0), city=False, min_dist=160.0, max_dist=900.0, coll=veg)


def build_festival(coll):
    if not FESTIVAL:
        return
    paper = simple_mat("chochin", (0.8, 0.22, 0.08), 0.6, emission=(1.0, 0.32, 0.1), emit_strength=3.0 if NIGHT else 1.2)
    rope = simple_mat("rope", (0.05, 0.04, 0.03), 0.9)
    rng = random.Random(55)
    acc = 0.0
    segs = []
    for (x0, y0), (x1, y1) in zip(PATH[:-1], PATH[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        segs.append((x0, y0, x1, y1, acc, L))
        acc += L
    n = 0
    s = 30.0
    while s < 130.0:
        for x0, y0, x1, y1, a0, L in segs:
            if a0 <= s < a0 + L:
                t = (s - a0) / L
                x = x0 + t * (x1 - x0)
                y = y0 + t * (y1 - y0)
                nx, ny = -(y1 - y0) / L, (x1 - x0) / L
                for side in (-1, 1):
                    px, py = x + side * 1.5 * nx, y + side * 1.5 * ny
                    z = float(terrain_height(np.array([px]), np.array([py]))[0])
                    bm = bmesh.new()
                    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.18,
                                              matrix=Matrix.Diagonal((1.0, 1.0, 1.35, 1.0)))
                    ob = bm_to_obj(bm, f"chochin{n}", paper, coll, smooth=True)
                    ob.location = (px, py, z + 2.6)
                    box(f"chpole{n}", (0.06, 0.06, 2.9), (px, py, z + 1.4), rope, coll, bevel=0.0)
                    if n % 4 == 0:
                        add_light(f"chL{n}", "POINT", (px, py, z + 2.4), None, coll, 25.0, (1.0, 0.45, 0.2), 0.2)
                    n += 1
                break
        s += 3.2
    log("lanterns", n)


# ---------------------------------------------------------------- city

def tower_material():
    m, nt, out = new_material("tower")
    geo = node(nt, "ShaderNodeNewGeometry")
    sep = node(nt, "ShaderNodeSeparateXYZ")
    link(nt, geo.outputs["Position"], sep.inputs[0])
    nsep = node(nt, "ShaderNodeSeparateXYZ")
    link(nt, geo.outputs["Normal"], nsep.inputs[0])
    horiz = math_node(nt, "ADD", math_node(nt, "MULTIPLY", sep.outputs[0], math_node(nt, "ABSOLUTE", nsep.outputs[1])),
                      math_node(nt, "MULTIPLY", sep.outputs[1], math_node(nt, "ABSOLUTE", nsep.outputs[0])))
    floor_h = 3.8
    oi0 = node(nt, "ShaderNodeObjectInfo")
    fhv = math_node(nt, "ADD", math_node(nt, "MULTIPLY", oi0.outputs["Random"], 1.2), 3.3)
    cwv = math_node(nt, "ADD", math_node(nt, "MULTIPLY", math_node(nt, "FRACT", math_node(nt, "MULTIPLY", oi0.outputs["Random"], 7.31)), 1.1), 1.3)
    fz = math_node(nt, "DIVIDE", sep.outputs[2], fhv)
    fh = math_node(nt, "DIVIDE", horiz, cwv)
    cell = node(nt, "ShaderNodeCombineXYZ")
    link(nt, math_node(nt, "FLOOR", fz), cell.inputs[0])
    link(nt, math_node(nt, "FLOOR", math_node(nt, "DIVIDE", fh, 5.0)), cell.inputs[1])
    oi = node(nt, "ShaderNodeObjectInfo")
    link(nt, oi.outputs["Random"], cell.inputs[2])
    wn = node(nt, "ShaderNodeTexWhiteNoise")
    wn.noise_dimensions = "3D"
    link(nt, cell.outputs[0], wn.inputs["Vector"])
    lit_frac = {"dawn": 0.12, "day": 0.05, "dusk": 0.2, "night": 0.26}[TOD] * (0.35 if COLLAPSE else 1.0)
    camd = node(nt, "ShaderNodeCameraData")
    farf = math_node(nt, "DIVIDE", math_node(nt, "SUBTRACT", camd.outputs["View Distance"], 900.0), 2600.0, clamp=True)
    thin = math_node(nt, "SUBTRACT", 1.0, math_node(nt, "MULTIPLY", farf, 0.55))
    lit = math_node(nt, "LESS_THAN", wn.outputs["Value"], math_node(nt, "MULTIPLY", thin, lit_frac))
    gz = math_node(nt, "LESS_THAN", math_node(nt, "FRACT", fz), 0.78)
    gh = math_node(nt, "LESS_THAN", math_node(nt, "FRACT", fh), 0.86)
    glass = math_node(nt, "MULTIPLY", gz, gh)
    vertical = math_node(nt, "LESS_THAN", math_node(nt, "ABSOLUTE", nsep.outputs[2]), 0.5)
    band = math_node(nt, "LESS_THAN", math_node(nt, "FRACT", math_node(nt, "DIVIDE", sep.outputs[2], floor_h * 12)), 0.025)
    band = math_node(nt, "MULTIPLY", band, vertical)
    win = math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", lit, glass), vertical)
    wn2 = node(nt, "ShaderNodeTexWhiteNoise")
    wn2.noise_dimensions = "3D"
    cell2 = node(nt, "ShaderNodeCombineXYZ")
    link(nt, math_node(nt, "FLOOR", fz), cell2.inputs[0])
    link(nt, math_node(nt, "FLOOR", fh), cell2.inputs[1])
    link(nt, oi.outputs["Random"], cell2.inputs[2])
    link(nt, cell2.outputs[0], wn2.inputs["Vector"])
    win = math_node(nt, "MULTIPLY", win, math_node(nt, "ADD", math_node(nt, "MULTIPLY", wn2.outputs["Value"], 0.8), 0.2))
    tramp = node(nt, "ShaderNodeValToRGB")
    tels = tramp.color_ramp.elements
    tels[0].position = 0.0
    tels[0].color = (1.0, 0.62, 0.32, 1)
    tels[1].position = 1.0
    tels[1].color = (0.62, 0.82, 1.0, 1)
    e2 = tels.new(0.45)
    e2.color = (1.0, 0.86, 0.68, 1)
    e3 = tels.new(0.75)
    e3.color = (0.92, 0.95, 1.0, 1)
    tmix = math_node(nt, "FRACT", math_node(nt, "ADD", math_node(nt, "MULTIPLY", wn2.outputs["Value"], 0.6), math_node(nt, "MULTIPLY", oi.outputs["Random"], 0.8)))
    link(nt, tmix, tramp.inputs["Fac"])
    wcol = tramp.outputs["Color"]
    accent = (0.35, 0.85, 1.0, 1.0)
    ecol = mix_rgb(nt, band, wcol, accent)
    base_e = {"dawn": 0.9, "day": 0.3, "dusk": 0.9, "night": 1.5}[TOD]
    if COLLAPSE:
        base_e *= 0.5
    es = math_node(nt, "ADD", math_node(nt, "MULTIPLY", win, base_e), math_node(nt, "MULTIPLY", band, base_e * 1.3))
    es = math_node(nt, "MULTIPLY", es, math_node(nt, "SUBTRACT", 1.0, math_node(nt, "MULTIPLY", farf, 0.45)))
    glass_col = mix_rgb(nt, glass, (0.2, 0.21, 0.22, 1.0), (0.012, 0.016, 0.022, 1.0))
    glass_col = mix_rgb(nt, math_node(nt, "MULTIPLY", oi.outputs["Random"], 0.5), glass_col, (0.05, 0.055, 0.06, 1.0))
    rough = mix_float(nt, glass, 0.6, 0.12)
    bsdf = node(nt, "ShaderNodeBsdfPrincipled")
    link(nt, glass_col, bsdf.inputs["Base Color"])
    link(nt, rough, bsdf.inputs["Roughness"])
    link(nt, math_node(nt, "MULTIPLY", glass, 0.15), bsdf.inputs["Metallic"])
    link(nt, ecol, bsdf.inputs["Emission Color"])
    link(nt, es, bsdf.inputs["Emission Strength"])
    link(nt, bsdf.outputs[0], out.inputs["Surface"])
    m.cycles.emission_sampling = "NONE"
    return m


def platform_material():
    m, nt, out = new_material("platform")
    geo = node(nt, "ShaderNodeNewGeometry")
    nsep = node(nt, "ShaderNodeSeparateXYZ")
    link(nt, geo.outputs["Normal"], nsep.inputs[0])
    tc = node(nt, "ShaderNodeTexCoord")
    sep = node(nt, "ShaderNodeSeparateXYZ")
    link(nt, tc.outputs["Object"], sep.inputs[0])
    under = math_node(nt, "LESS_THAN", nsep.outputs[2], -0.5)
    side = math_node(nt, "LESS_THAN", math_node(nt, "ABSOLUTE", nsep.outputs[2]), 0.5)
    r = math_node(nt, "SQRT", math_node(nt, "ADD", math_node(nt, "POWER", sep.outputs[0], 2.0), math_node(nt, "POWER", sep.outputs[1], 2.0)))
    ring = math_node(nt, "LESS_THAN", math_node(nt, "FRACT", math_node(nt, "MULTIPLY", r, 6.0)), 0.06)
    vor = node(nt, "ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 18.0
    link(nt, tc.outputs["Object"], vor.inputs["Vector"])
    dots = math_node(nt, "LESS_THAN", vor.outputs["Distance"], 0.08)
    gx = math_node(nt, "LESS_THAN", math_node(nt, "FRACT", math_node(nt, "MULTIPLY", sep.outputs[0], 9.0)), 0.025)
    gy = math_node(nt, "LESS_THAN", math_node(nt, "FRACT", math_node(nt, "MULTIPLY", sep.outputs[1], 9.0)), 0.025)
    under_e = math_node(nt, "MULTIPLY", under, math_node(nt, "MAXIMUM", math_node(nt, "MAXIMUM", gx, gy), dots))
    edge_r = math_node(nt, "GREATER_THAN", r, 0.93)
    under_e = math_node(nt, "MAXIMUM", under_e, math_node(nt, "MULTIPLY", under, edge_r))
    sz = math_node(nt, "FRACT", math_node(nt, "MULTIPLY", sep.outputs[2], 180.0))
    side_band = math_node(nt, "MULTIPLY", side, math_node(nt, "LESS_THAN", math_node(nt, "ABSOLUTE", math_node(nt, "SUBTRACT", sz, 0.5)), 0.22))
    e = math_node(nt, "MAXIMUM", under_e, math_node(nt, "MULTIPLY", side_band, 0.8))
    s = {"dawn": 1.6, "day": 0.6, "dusk": 2.0, "night": 4.0}[TOD]
    bsdf = node(nt, "ShaderNodeBsdfPrincipled")
    topm = math_node(nt, "GREATER_THAN", nsep.outputs[2], 0.5)
    link(nt, mix_rgb(nt, topm, (0.1, 0.11, 0.12, 1), (0.07, 0.09, 0.06, 1)), bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.5
    bsdf.inputs["Roughness"].default_value = 0.35
    bsdf.inputs["Emission Color"].default_value = (0.5, 0.88, 1.0, 1)
    link(nt, math_node(nt, "MULTIPLY", e, s), bsdf.inputs["Emission Strength"])
    link(nt, bsdf.outputs[0], out.inputs["Surface"])
    m.cycles.emission_sampling = "NONE"
    return m


def add_level_driver(ob, path, index, expr):
    fc = ob.driver_add(path, index)
    drv = fc.driver
    drv.type = "SCRIPTED"
    v = drv.variables.new()
    v.name = "L"
    v.targets[0].id_type = "SCENE"
    v.targets[0].id = SC
    v.targets[0].data_path = '["city_level"]'
    drv.expression = expr
    return drv


def tower_mesh(kind, rng, w):
    bm = bmesh.new()
    if kind == "box":
        segs = rng.choice([1, 2, 3])
        z = 0.0
        ww = w
        dd = w * rng.uniform(0.6, 1.0)
        for s in range(segs):
            h = (1.0 - z) if s == segs - 1 else rng.uniform(0.35, 0.6) * (1.0 - z)
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, z + h / 2)) @ Matrix.Diagonal((ww, dd, h, 1)))
            z += h
            ww *= rng.uniform(0.6, 0.85)
            dd *= rng.uniform(0.6, 0.85)
    elif kind == "cyl":
        r0 = w / 2
        r1 = r0 * rng.uniform(0.55, 0.95)
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r0, radius2=r1, depth=1.0, matrix=Matrix.Translation((0, 0, 0.5)))
    else:
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 0.5)) @ Matrix.Diagonal((w * 1.6, w * 0.45, 1.0, 1)))
    return bm


def build_city(coll):
    rng = random.Random(4242)
    tmat = tower_material()
    pmat = platform_material()
    MATS["plat_tree"] = canopy_material("plat_tree", "broad")
    spire_m = simple_mat("spire", (0.2, 0.21, 0.23), 0.3, metal=0.8, emission=(1.0, 0.2, 0.1), emit_strength=0.0)
    towers = []
    tries = 0
    while len(towers) < 460 and tries < 20000:
        tries += 1
        y = rng.uniform(380.0, 3600.0)
        xs = 0.62 * y + 120
        x = rng.gauss(-120.0, xs * 0.55)
        if abs(x + 120) > xs:
            continue
        t = float(urban_threshold(np.array([x]), np.array([y]))[0]) + rng.uniform(-0.05, 0.05)
        if t > 1.0:
            continue
        ok = True
        for (tx, ty, tw, _) in towers[-120:]:
            if math.hypot(tx - x, ty - y) < (tw + 40.0) * (0.5 + y / 4000):
                ok = False
                break
        if not ok:
            continue
        w = rng.uniform(20, 50)
        towers.append((x, y, w, t))
    seeds = [(  -60.0, 3100.0, 46.0, -0.32), (220.0, 2900.0, 38.0, -0.28), (-380.0, 3300.0, 40.0, -0.26), (60.0, 3400.0, 52.0, -0.3)]
    towers = seeds + towers
    for i, (x, y, w, t) in enumerate(towers):
        z = float(terrain_height(np.array([x]), np.array([y]))[0])
        kind = rng.choice(["box", "box", "cyl", "slab"])
        bm = tower_mesh(kind, rng, w)
        ob = bm_to_obj(bm, f"tower{i}", tmat, coll)
        ob.location = (x, y, z - 6.0)
        ob.rotation_euler = (0, 0, rng.uniform(-0.5, 0.5))
        crng = random.Random(9000 + i)
        if COLLAPSE and crng.random() < 0.45:
            ob.rotation_euler = (crng.uniform(-0.32, 0.32), crng.uniform(-0.32, 0.32), ob.rotation_euler[2])
        near = 1.0 - sstep(400.0, 3000.0, y)
        hmax = math.exp(rng.gauss(math.log(140.0), 0.55)) * (1.0 + 0.7 * near)
        if t > 0.55 and rng.random() < 0.12:
            hmax = rng.uniform(900.0, 2200.0)
            w = max(w, 60.0)
        if t < -0.2:
            hmax = rng.uniform(260.0, 380.0)
        if COLLAPSE and crng.random() < 0.35:
            hmax *= crng.uniform(0.25, 0.6)
        t1 = t + 0.18
        expr = f"max(0.002, {hmax:.1f} * smoothstep({t:.3f}, {t1:.3f}, L) * (0.55 + 0.45 * clamp((L - {t:.3f}) / {max(1.0 - t, 0.05):.3f}, 0, 1)))"
        ob.scale = (1, 1, 1)
        drv = add_level_driver(ob, "scale", 2, expr)
        if not drv.is_simple_expression:
            log("WARN driver not simple:", expr)
        if rng.random() < 0.35:
            sp = bmesh.new()
            slen = rng.uniform(20.0, 60.0)
            bmesh.ops.create_cone(sp, cap_ends=True, segments=6, radius1=1.2, radius2=0.15, depth=slen, matrix=Matrix.Translation((0, 0, slen / 2)))
            so = bm_to_obj(sp, f"spire{i}", spire_m, coll)
            so.location = (x, y, z - 6.0)
            hexpr = expr[len("max(0.002, "):-1]
            add_level_driver(so, "location", 2, f"{z - 6.0:.1f} + {hexpr}")
            add_level_driver(so, "scale", 2, f"max(0.002, smoothstep({t + 0.12:.3f}, {t + 0.2:.3f}, L))")
    plats = []
    for j in range(34):
        x, y, w, t = towers[rng.randrange(len(towers))]
        tp = max(t, 0.0) + rng.uniform(0.12, 0.3)
        if tp > 1.0:
            continue
        plats.append((x + rng.uniform(-60, 60), y + rng.uniform(-60, 60), rng.uniform(40.0, 160.0) * (1.0 + 0.8 * (1 - y / 3600)), tp,
                      rng.uniform(140.0, 420.0)))
    plats += [(-150.0, 2400.0, 900.0, 0.86, 560.0), (500.0, 1900.0, 650.0, 0.92, 470.0), (100.0, 1500.0, 1000.0, 0.96, 640.0)]
    if not SKY:
        plats = []
    for j, (x, y, r, tp, zz) in enumerate(plats):
        bm = bmesh.new()
        segs = rng.choice([6, 6, 8, 5])
        thick = max(5.0, r * 0.04)
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=0.97, radius2=1.0, depth=thick / r,
                              matrix=Matrix.Translation((0, 0, 0)))
        ob = bm_to_obj(bm, f"plat{j}", pmat, coll)
        ob.rotation_euler = (0, 0, rng.uniform(0, 3.14))
        if COLLAPSE:
            ob.rotation_euler = (rng.uniform(-0.45, 0.45), rng.uniform(-0.45, 0.45), ob.rotation_euler[2])
        zb = float(terrain_height(np.array([x]), np.array([y]))[0])
        ob.location = (x, y, (zb + zz if r < 400 else zz) * (0.55 if COLLAPSE else 1.0))
        s = f"max(0.001, {r:.1f} * smoothstep({tp:.3f}, {tp + 0.08:.3f}, L))"
        for ax in (0, 1, 2):
            add_level_driver(ob, "scale", ax, s)
        bv = ob.modifiers.new("bevel", "BEVEL")
        bv.width = 0.004
        bv.segments = 2
        top = thick / r / 2.0
        nb = rng.randint(4, 9)
        bm2 = bmesh.new()
        for b in range(nb):
            a = rng.uniform(0, 6.283)
            rr = rng.uniform(0.0, 0.62)
            bw = rng.uniform(0.05, 0.15)
            bh = rng.uniform(0.04, 0.45) * (0.4 if r > 400 else 1.0)
            bmesh.ops.create_cube(bm2, size=1.0, matrix=Matrix.Translation((math.cos(a) * rr, math.sin(a) * rr, top + bh / 2))
                                  @ Matrix.Rotation(rng.uniform(0, 3.14), 4, "Z") @ Matrix.Diagonal((bw, bw * rng.uniform(0.6, 1.0), bh, 1)))
        bo = bm_to_obj(bm2, f"platb{j}", tmat, coll)
        bo.parent = ob
        bm3 = bmesh.new()
        for b in range(rng.randint(5, 12)):
            a = rng.uniform(0, 6.283)
            rr = rng.uniform(0.2, 0.8)
            sz = rng.uniform(0.025, 0.05)
            blob(bm3, (math.cos(a) * rr, math.sin(a) * rr, top + sz * 0.8), (sz, sz, sz * 0.9), j * 31 + b, 0.2, 1)
        to = bm_to_obj(bm3, f"platt{j}", MATS["plat_tree"], coll, smooth=True)
        to.parent = ob
    log("towers", len(towers), "platforms", len(plats))


# ---------------------------------------------------------------- world & camera

HDRI_FOR = {
    ("dawn", "clear"): ("qwantani_dawn_puresky", 1.0, -95.0),
    ("day", "clear"): ("kloofendal_48d_partly_cloudy_puresky", 1.0, 150.0),
    ("dusk", "clear"): ("kloppenheim_06_puresky", 1.0, 110.0),
    ("night", "clear"): ("qwantani_night_puresky", 0.14, 60.0),
    ("dawn", "over"): ("kloofendal_overcast_puresky", 0.35, 0.0),
    ("day", "over"): ("kloofendal_overcast_puresky", 1.0, 0.0),
    ("dusk", "over"): ("kloofendal_overcast_puresky", 0.3, 0.0),
    ("night", "over"): ("kloppenheim_07_puresky", 0.5, 0.0),
}


FOG_BASE = [np.array([0.5, 0.55, 0.6])]
HDRI_PX = [None]


def hdri_horizon_color(px, rot_deg, strength):
    h, w = px.shape[:2]
    acc = []
    for th in np.linspace(45.0, 135.0, 24):
        for el in np.linspace(1.0, 7.0, 5):
            thh = math.radians(th + rot_deg)
            phi = math.pi - thh
            u = (phi / (2 * math.pi) + 0.5) % 1.0
            v = 0.5 + math.radians(el) / math.pi
            acc.append(px[min(int(v * h), h - 1), min(int(u * w), w - 1), :3])
    return np.median(np.array(acc), axis=0) * strength


def hdri_sun_azimuth(img):
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    HDRI_PX[0] = px
    lum = px[..., 0] * 0.2126 + px[..., 1] * 0.7152 + px[..., 2] * 0.0722
    lum[: h // 2] = 0
    i = int(np.argmax(lum))
    yy, xx = divmod(i, w)
    u = (xx + 0.5) / w
    v = (yy + 0.5) / h
    phi = 2 * math.pi * (u - 0.5)
    theta = math.pi - phi
    elev = (v - 0.5) * math.pi
    return math.degrees(theta) % 360.0, math.degrees(elev), float(lum.max())


def build_world():
    key = (TOD, "clear" if WEATHER == "clear" else "over")
    hid, strength, want_az = HDRI_FOR[key]
    path = glob.glob(os.path.join(HDRIDIR, hid + "_*.hdr"))[0]
    img = load_img(path)
    az, el, peak = hdri_sun_azimuth(img)
    rot = math.radians(az - want_az) if WEATHER == "clear" else 0.0
    FOG_BASE[0] = hdri_horizon_color(HDRI_PX[0], math.degrees(rot), strength)
    if WEATHER != "clear" and TOD in ("dusk", "dawn"):
        FOG_BASE[0] = FOG_BASE[0] * np.array([1.0, 0.75, 0.6])
    log(f"hdri {hid} sun az={az:.1f} el={el:.1f} peak={peak:.1f} rot={math.degrees(rot):.1f}")
    w = bpy.data.worlds.new("world")
    SC.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    tc = node(nt, "ShaderNodeTexCoord")
    mp = node(nt, "ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (math.radians(-3.5) if TOD in ("dusk", "dawn") and WEATHER == "clear" else 0.0, 0, rot)
    env = node(nt, "ShaderNodeTexEnvironment")
    env.image = img
    env.interpolation = "Cubic"
    bg = node(nt, "ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    out = node(nt, "ShaderNodeOutputWorld")
    link(nt, tc.outputs["Generated"], mp.inputs["Vector"])
    link(nt, mp.outputs[0], env.inputs["Vector"])
    col = env.outputs["Color"]
    if WEATHER != "clear" and TOD in ("dusk", "dawn"):
        col = mix_rgb(nt, 1.0, col, (1.0, 0.75, 0.6, 1.0), "MULTIPLY")
    link(nt, col, bg.inputs["Color"])
    link(nt, bg.outputs[0], out.inputs["Surface"])
    w.cycles.sampling_method = "MANUAL"
    w.cycles.sample_map_resolution = 2048
    return rot


def build_camera():
    cd = bpy.data.cameras.new("cam")
    cd.lens = CAM_LENS
    cd.sensor_width = 36.0
    cd.sensor_fit = "HORIZONTAL"
    cd.clip_start = 0.3
    cd.clip_end = 60000.0
    cd.dof.use_dof = True
    cd.dof.focus_distance = CAM_FOCUS
    cd.dof.aperture_fstop = CAM_FSTOP
    ob = bpy.data.objects.new("cam", cd)
    SC.collection.objects.link(ob)
    ob.location = CAM_LOC
    ob.rotation_euler = tuple(math.radians(a) for a in CAM_ROT_DEG)
    SC.camera = ob
    return ob


# ---------------------------------------------------------------- render setup & post

def setup_render(tmpdir):
    r = SC.render
    r.resolution_x = int(P["width"])
    r.resolution_y = int(P["height"])
    r.resolution_percentage = 100
    r.film_transparent = True
    cy = SC.cycles
    cy.samples = int(P["samples"])
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.max_bounces = 8
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 3
    cy.transmission_bounces = 4
    cy.transparent_max_bounces = 24
    cy.volume_bounces = 0
    cy.sample_clamp_indirect = 8.0
    cy.blur_glossy = 1.0
    cy.seed = int(P["seed"])
    cy.use_light_tree = True
    if P["texture_limit"] != "OFF":
        r.use_simplify = True
        cy.texture_limit_render = str(P["texture_limit"])
    if P["device"] == "GPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type != "CPU"
        cy.device = "GPU"
    else:
        cy.device = "CPU"
    cy.use_denoising = True
    try:
        cy.denoiser = "OPTIX" if P["device"] == "GPU" else "OPENIMAGEDENOISE"
    except TypeError:
        cy.denoiser = "OPENIMAGEDENOISE"
    SC.view_settings.view_transform = "AgX"
    SC.view_settings.look = "AgX - Medium High Contrast"
    SC.view_settings.exposure = float(P["exposure"]) + {"dawn": -0.7, "day": -0.9, "dusk": -1.0, "night": -0.2}[TOD] + (0.4 if WEATHER != "clear" else 0)
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    vl = SC.view_layers[0]
    vl.use_pass_mist = True
    vl.use_pass_emit = True
    vl.use_pass_environment = True
    SC.world.mist_settings.start = 0.0
    SC.world.mist_settings.depth = MIST_DEPTH
    SC.world.mist_settings.falloff = "LINEAR"
    SC.use_nodes = True
    nt = SC.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], comp.inputs["Image"])
    fo = nt.nodes.new("CompositorNodeOutputFile")
    fo.base_path = tmpdir
    fo.format.file_format = "OPEN_EXR"
    fo.format.color_depth = "32"
    fo.format.exr_codec = "ZIP"
    fo.format.color_mode = "RGBA"
    fo.file_slots.clear()
    for name in ("Image", "Env", "Emit", "Mist"):
        fo.file_slots.new(name)
        sock = {"Image": "Image", "Env": "Env", "Emit": "Emit", "Mist": "Mist"}[name]
        nt.links.new(rl.outputs[sock], fo.inputs[name])


def read_exr(path):
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    c = im.channels
    px = np.empty(w * h * c, dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return px.reshape(h, w, c)


def gauss_blur(img, sigma):
    h, w = img.shape[:2]
    ph, pw = h + int(3 * sigma) * 2, w + int(3 * sigma) * 2
    fy = np.fft.fftfreq(ph)[:, None]
    fx = np.fft.rfftfreq(pw)[None, :]
    k = np.exp(-2 * (math.pi * sigma) ** 2 * (fx ** 2 + fy ** 2))
    out = np.empty_like(img)
    pad = int(3 * sigma)
    for c in range(img.shape[2]):
        a = np.pad(img[..., c], ((pad, pad), (pad, pad)), mode="edge")
        a = np.fft.irfft2(np.fft.rfft2(a) * k, s=a.shape)
        out[..., c] = a[pad:pad + h, pad:pad + w]
    return out


def write_png16_gray(path, arr01):
    h, w = arr01.shape
    a = (np.clip(arr01, 0, 1) * 65535.0 + 0.5).astype(">u2")
    raw = b"".join(b"\x00" + a[y].tobytes() for y in range(h))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def write_png8_gray(path, arr01):
    h, w = arr01.shape
    a = (np.clip(arr01, 0, 1) * 255.0 + 0.5).astype(np.uint8)
    raw = b"".join(b"\x00" + a[y].tobytes() for y in range(h))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def save_display(path, rgb):
    h, w = rgb.shape[:2]
    im = bpy.data.images.new("tmp_out", w, h, alpha=False, float_buffer=True)
    im.colorspace_settings.name = "Linear Rec.709"
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = rgb
    im.pixels.foreach_set(px.ravel())
    im.save_render(path, scene=SC)
    bpy.data.images.remove(im)


def ray_dirs(w, h):
    cam = SC.camera
    sw = 36.0
    sh = sw * h / w
    xs = (np.arange(w) + 0.5) / w - 0.5
    ys = (np.arange(h) + 0.5) / h - 0.5
    X, Y = np.meshgrid(xs * sw, ys * sh)
    d = np.stack([X, Y, -np.full_like(X, CAM_LENS)], axis=-1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    R = np.array(cam.matrix_world.to_3x3())
    return d @ R.T


def meteor_layer(dirs):
    a = np.array([math.cos(math.radians(30)) * math.cos(math.radians(36)), math.sin(math.radians(36)) * math.cos(math.radians(30)) + 0.0, math.sin(math.radians(30))])
    head = np.array([0.396, 0.890, 0.225])
    head /= np.linalg.norm(head)
    tail_dir = np.array([-0.6, 0.0, 0.35])
    tail_dir -= head * np.dot(tail_dir, head)
    tail_dir /= np.linalg.norm(tail_dir)
    nrm = np.cross(head, tail_dir)
    nrm /= np.linalg.norm(nrm)
    off = dirs @ nrm
    along = np.arctan2(dirs @ tail_dir, dirs @ head)
    length = math.radians(30.0)
    t = along / length
    width = math.radians(0.05) + math.radians(0.35) * np.clip(t, 0, 1)
    core = np.exp(-(off / width) ** 2)
    fade = np.where(t < 0, np.exp(-(t / 0.008) ** 2), np.clip(1 - t, 0, 1) ** 1.6)
    inten = core * fade
    headglow = np.exp(-((np.arccos(np.clip(dirs @ head, -1, 1))) / math.radians(0.25)) ** 2)
    col_tail = np.array([1.0, 0.55, 0.25])
    col_head = np.array([0.8, 0.92, 1.0])
    mixc = np.clip(t, 0, 1)[..., None]
    rgb = inten[..., None] * (col_head * (1 - mixc) + col_tail * mixc) * 6.0 + headglow[..., None] * col_head * 40.0
    return rgb


def star_layer(h, w, dirs):
    rng = np.random.default_rng(2026)
    n = int(w * h * 0.0022)
    ys = rng.integers(0, h, n)
    xs = rng.integers(0, w, n)
    mag = rng.exponential(1.0, n) ** 1.6
    img = np.zeros((h, w), np.float32)
    np.add.at(img, (ys, xs), mag)
    el = np.clip(dirs[..., 2], 0, 1)
    img = img * smoothstep(0.02, 0.25, el)
    img = gauss_blur(img[..., None], 0.7)[..., 0] * 0.9
    tint = np.array([0.85, 0.9, 1.0], dtype=np.float32)
    return img[..., None] * tint[None, None, :] * (w / 1920.0) ** 0.0


def postprocess(tmpdir, out_path):
    w, h = int(P["width"]), int(P["height"])
    def find(name):
        fs = sorted(glob.glob(os.path.join(tmpdir, name + "*.exr")))
        return fs[-1]
    img = read_exr(find("Image"))
    env = read_exr(find("Env"))[..., :3]
    emit = read_exr(find("Emit"))[..., :3]
    mist = read_exr(find("Mist"))[..., 0]
    C = img[..., :3]
    A = np.clip(img[..., 3], 0, 1)
    dist = mist * MIST_DEPTH
    dirs = ray_dirs(w, h)
    cz = CAM_LOC[2]
    zpt = cz + dist * dirs[..., 2]
    fogk = {"clear": 1.0, "fog": 4.5, "rain": 2.2}[WEATHER]
    k_uni = 0.9e-4 * fogk
    k_val = 1.1e-3 * fogk * (1.5 if TOD in ("dawn",) else 1.0)
    Hs = 38.0 if WEATHER == "clear" else 120.0
    e0 = math.exp(-max(cz, 0) / Hs)
    e1 = np.exp(-np.clip(zpt, 0, None) / Hs)
    em = np.exp(-np.clip((cz + zpt) / 2, 0, None) / Hs)
    tau_u = dist * k_uni
    tau_v = dist * k_val * (e0 + 4 * em + e1) / 6.0
    chan = np.array([0.72, 1.0, 1.45], dtype=np.float32)
    T3 = np.exp(-(tau_u[..., None] * chan[None, None, :] + tau_v[..., None]))
    T = T3.mean(axis=2)
    fog_col = FOG_BASE[0].astype(np.float32)
    fog_col = fog_col * {"dawn": 0.5, "day": 0.6, "dusk": 0.42, "night": 0.7}[TOD]
    if WEATHER != "clear":
        g = fog_col.mean()
        fog_col = fog_col * 0.5 + g * 0.5
    cool = np.array([0.55, 0.78, 1.3], dtype=np.float32)
    if NIGHT:
        fog_col = float(fog_col.mean()) * cool
        el = np.clip(dirs[..., 2], 0.0, 1.0)
        envl = env.mean(axis=2)
        zen = np.array([0.30, 0.52, 1.35], dtype=np.float32)
        hor = np.array([0.55, 0.78, 1.25], dtype=np.float32)
        g = smoothstep(0.0, 0.35, el)[..., None]
        env = envl[..., None] * (hor * (1 - g) + zen * g) * (1.25 - 0.45 * g)
    elif WEATHER != "clear" and TOD == "dusk":
        fog_col = fog_col * 0.6 + float(fog_col.mean()) * cool * 0.4
    emitT = emit * T3
    out = C * T3 + A[..., None] * (1 - T3) * fog_col[None, None, :] + env * (1 - A)[..., None]
    if NIGHT and WEATHER == "clear":
        out += star_layer(h, w, dirs) * (1 - A)[..., None]
    if NIGHT or TOD == "dusk" or WEATHER != "clear":
        hz = gauss_blur(emit, 14.0).mean(axis=2, keepdims=True) * np.array([0.82, 0.9, 1.0], dtype=np.float32)
        out += hz * (1 - T)[..., None] * (0.3 if NIGHT else 0.2) * fogk ** 0.5
    if METEOR:
        met = meteor_layer(dirs) * (1 - A)[..., None]
        out += met
        emitT = emitT + met
    lum = out.mean(axis=2, keepdims=True)
    bright = np.clip(out - np.percentile(lum, 99.3), 0, None)
    bloom = gauss_blur(bright, 6.0) * 0.4 + gauss_blur(bright, 24.0) * 0.15
    eglow = gauss_blur(emitT, 3.0) * 0.35 + gauss_blur(emitT, 14.0) * 0.1
    out = out + bloom + eglow
    emit_out = emitT + eglow
    save_display(out_path, out)
    base = os.path.splitext(out_path)[0]
    save_display(base + "_emit.png", emit_out)
    d = np.clip(dist, DEPTH_NEAR, DEPTH_FAR)
    depth = 1.0 - np.log(d / DEPTH_NEAR) / math.log(DEPTH_FAR / DEPTH_NEAR)
    depth = depth * A
    write_png16_gray(base + "_depth.png", depth[::-1])
    write_png8_gray(base + "_sky.png", (1 - A)[::-1])
    log("fog color", fog_col.round(3).tolist(), "T mean", float(T.mean()))


# ---------------------------------------------------------------- main

def main():
    tmpdir = os.path.join(tempfile.gettempdir(), "negai_passes_" + os.path.basename(os.path.splitext(OUT)[0]))
    os.makedirs(tmpdir, exist_ok=True)
    for f in glob.glob(os.path.join(tmpdir, "*.exr")):
        os.remove(f)
    build_camera()
    build_world()
    setup_render(tmpdir)
    build_materials()
    terr = build_terrain()
    terr.data.materials.append(terrain_material())
    village = get_coll("village")
    for i, h in enumerate(HOUSES):
        pass
    house_pads(np.array([0.0]), np.array([0.0]))
    for i, h in enumerate(HOUSES):
        build_house(i, h, village)
    build_steps(village)
    build_river(village)
    build_lamps(village)
    protos = get_coll("proto_trees")
    build_tree_protos(protos)
    get_coll("proto_trees", exclude=True)
    veg = get_coll("vegetation")
    gn_scatter("forest_near", terr, protos, 0.03, "forest", 11, (0.8, 1.2), max_dist=1500.0, coll=veg)
    gn_scatter("forest_far", terr, protos, 0.006, "forest", 12, (1.6, 2.4), min_dist=1500.0, coll=veg)
    build_persimmon(village)
    build_ground_cover(terr)
    build_glow_field(terr)
    build_festival(village)
    city = get_coll("city")
    build_city(city)
    log("scene built", "ground under camera", float(terrain_height(np.array([CAM_LOC[0]]), np.array([CAM_LOC[1]]))[0]))
    if P.get("dry"):
        return
    if P.get("save_blend"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.splitext(OUT)[0] + ".blend")
    t = time.time()
    bpy.ops.render.render(write_still=False)
    log(f"render {time.time() - t:.1f}s")
    postprocess(tmpdir, OUT)
    log("done", OUT)


main()
