import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "assets", "src")
BUILD = os.path.join(ROOT, "assets", "build")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.unit_settings.system = "METRIC"
    return sc


def gpu():
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        p.compute_device_type = kind
        p.get_devices()
        if any(d.type == kind for d in p.devices):
            break
    want = os.environ.get("NEGAI_DEVICE", kind).split(",")
    for d in p.devices:
        d.use = d.type in want
    bpy.context.scene.cycles.device = "GPU"
    print("DEVICE", [d.name for d in p.devices if d.use])


def coll(name, parent=None, hide=False):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    if hide:
        c.hide_render = True
        c.hide_viewport = True
        lc = find_lc(bpy.context.view_layer.layer_collection, name)
        if lc:
            lc.exclude = True
    return c


def find_lc(lc, name):
    if lc.collection.name == name:
        return lc
    for ch in lc.children:
        r = find_lc(ch, name)
        if r:
            return r
    return None


class Tree:
    def __init__(self, nt):
        self.nt = nt

    def n(self, kind, inp=None, **props):
        nd = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(nd, k, v)
        for k, v in (inp or {}).items():
            self.set(nd.inputs[k], v)
        return nd

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
        elif isinstance(v, bpy.types.Node):
            self.nt.links.new(v.outputs[0], sock)
        else:
            if sock.type == "RGBA" and hasattr(v, "__len__") and len(v) == 3:
                v = (*v, 1.0)
            sock.default_value = v

    def math(self, op, a, b=0.0, c=None, clamp=False):
        nd = self.nt.nodes.new("ShaderNodeMath")
        nd.operation = op
        nd.use_clamp = clamp
        self.set(nd.inputs[0], a)
        self.set(nd.inputs[1], b)
        if c is not None:
            self.set(nd.inputs[2], c)
        return nd.outputs[0]

    def vmath(self, op, a, b=(0, 0, 0), scale=None):
        nd = self.nt.nodes.new("ShaderNodeVectorMath")
        nd.operation = op
        self.set(nd.inputs[0], a)
        self.set(nd.inputs[1], b)
        if scale is not None:
            self.set(nd.inputs["Scale"], scale)
        return nd.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else nd.outputs[0]

    def mix(self, f, a, b, mode="MIX"):
        nd = self.nt.nodes.new("ShaderNodeMix")
        nd.data_type = "RGBA"
        nd.blend_type = mode
        nd.clamp_factor = True
        self.set(nd.inputs[0], f)
        self.set(nd.inputs[6], a)
        self.set(nd.inputs[7], b)
        return nd.outputs[2]

    def fmix(self, f, a, b):
        nd = self.nt.nodes.new("ShaderNodeMix")
        nd.data_type = "FLOAT"
        self.set(nd.inputs[0], f)
        self.set(nd.inputs[2], a)
        self.set(nd.inputs[3], b)
        return nd.outputs[0]

    def smap(self, v, a, b, lo=0.0, hi=1.0, smooth=True):
        nd = self.nt.nodes.new("ShaderNodeMapRange")
        nd.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
        nd.clamp = True
        for i, x in enumerate((v, a, b, lo, hi)):
            self.set(nd.inputs[i], x)
        return nd.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.55, dist=0.0, dim="3D"):
        nd = self.nt.nodes.new("ShaderNodeTexNoise")
        nd.noise_dimensions = dim
        self.set(nd.inputs["Vector"], vec)
        self.set(nd.inputs["Scale"], scale)
        self.set(nd.inputs["Detail"], detail)
        self.set(nd.inputs["Roughness"], rough)
        self.set(nd.inputs["Distortion"], dist)
        return nd.outputs["Fac"]

    def attr(self, name, kind="GEOMETRY"):
        nd = self.nt.nodes.new("ShaderNodeAttribute")
        nd.attribute_name = name
        nd.attribute_type = kind
        return nd

    def ramp(self, f, stops, interp="LINEAR"):
        nd = self.nt.nodes.new("ShaderNodeValToRGB")
        nd.color_ramp.interpolation = interp
        el = nd.color_ramp.elements
        while len(el) < len(stops):
            el.new(0.5)
        for e, (p, c) in zip(el, stops):
            e.position = p
            e.color = (*c, 1) if len(c) == 3 else c
        self.set(nd.inputs[0], f)
        return nd.outputs[0]

    def hsv(self, col, h=0.5, s=1.0, v=1.0):
        nd = self.nt.nodes.new("ShaderNodeHueSaturation")
        self.set(nd.inputs["Hue"], h)
        self.set(nd.inputs["Saturation"], s)
        self.set(nd.inputs["Value"], v)
        self.set(nd.inputs["Color"], col)
        return nd.outputs[0]


def img(path, data=False):
    im = bpy.data.images.get(os.path.basename(path)) or bpy.data.images.load(path)
    im.name = os.path.basename(path)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return im


def texfile(aid, key):
    d = os.path.join(SRC, "tex", aid)
    pat = {"diff": ("diff", "_col"), "nor": ("nor_gl",), "rough": ("rough",), "disp": ("disp",)}[key]
    for f in sorted(os.listdir(d)):
        if any(p in f.lower() for p in pat):
            return os.path.join(d, f)
    return None


def pbr_nodes(t, aid, vec, scale=1.0, blend=0.25, box=True, rot=0.0):
    mp = t.n("ShaderNodeMapping", {"Vector": vec, "Scale": (1 / scale,) * 3, "Rotation": (0, 0, rot)})
    out = {}
    for k in ("diff", "nor", "rough", "disp"):
        p = texfile(aid, k)
        if not p:
            continue
        nd = t.n("ShaderNodeTexImage", {"Vector": mp.outputs[0]}, image=img(p, k != "diff"))
        if box:
            nd.projection = "BOX"
            nd.projection_blend = blend
        out[k] = nd.outputs[0]
    return out


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m, None, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = Tree(m.node_tree)
    out = t.n("ShaderNodeOutputMaterial")
    return m, t, out


def bsdf(t, out, **inp):
    names = {"color": "Base Color", "rough": "Roughness", "metal": "Metallic", "normal": "Normal", "spec": "Specular IOR Level", "trans": "Transmission Weight", "ior": "IOR", "emit": "Emission Color", "emits": "Emission Strength", "sheen": "Sheen Weight", "coat": "Coat Weight", "sss": "Subsurface Weight", "alpha": "Alpha"}
    b = t.n("ShaderNodeBsdfPrincipled")
    for k, v in inp.items():
        if v is not None:
            t.set(b.inputs[names[k]], v)
    t.nt.links.new(b.outputs[0], out.inputs[0])
    return b


def bump(t, h, strength=0.4, dist=0.02, normal=None):
    nd = t.n("ShaderNodeBump", {"Height": h, "Strength": strength, "Distance": dist})
    if normal is not None:
        t.set(nd.inputs["Normal"], normal)
    return nd.outputs[0]


def simple(name, color, rough=0.6, metal=0.0, **kw):
    m, t, out = material(name)
    if t:
        bsdf(t, out, color=color, rough=rough, metal=metal, **kw)
    return m


def pbr(name, aid, scale=1.0, tint=None, sat=1.0, val=1.0, hue=0.5, rmul=1.0, nstr=1.0, coords="Object", box=True, rot=0.0, dirt=0.0, vary=0.0, coat=0.0):
    m, t, out = material(name)
    if not t:
        return m
    tc = t.n("ShaderNodeTexCoord")
    vec = tc.outputs[coords]
    p = pbr_nodes(t, aid, vec, scale, box=box, rot=rot)
    col = t.hsv(p["diff"], hue, sat, val)
    if tint:
        col = t.mix(1.0, col, tint, "MULTIPLY")
    if dirt:
        nz = t.noise(vec, 0.7, 6, 0.65)
        col = t.mix(t.smap(nz, 0.45, 0.75, 0, dirt), col, (0.05, 0.045, 0.035))
    if vary:
        r = t.n("ShaderNodeObjectInfo").outputs["Random"]
        col = t.hsv(col, 0.5, 1.0, t.smap(r, 0, 1, 1 - vary, 1 + vary, False))
    rough = t.math("MULTIPLY", p["rough"], rmul, clamp=True) if "rough" in p else 0.7
    nrm = None
    if "nor" in p:
        nrm = t.n("ShaderNodeNormalMap", {"Color": p["nor"], "Strength": nstr}).outputs[0]
    b = bsdf(t, out, color=col, rough=rough, normal=nrm, coat=coat)
    b.inputs["Coat Roughness"].default_value = 0.25
    return m


def emission(name, color, strength):
    m, t, out = material(name)
    if t:
        e = t.n("ShaderNodeEmission", {"Color": color, "Strength": strength})
        t.nt.links.new(e.outputs[0], out.inputs[0])
    return m


class Mesh:
    def __init__(self):
        self.v, self.f, self.m, self.n = [], [], [], 0
        self.uv = []
        self.mats = []

    def mat(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def add(self, v, f, mat, uv=None):
        v = np.asarray(v, np.float32).reshape(-1, 3)
        f = np.asarray(f, np.int64)
        self.v.append(v)
        self.f.append(f + self.n)
        self.m.append(np.full(len(f), self.mat(mat), np.int32))
        self.uv.append(np.zeros((len(f) * f.shape[1], 2), np.float32) if uv is None else np.asarray(uv, np.float32).reshape(-1, 2))
        self.n += len(v)

    def box(self, c, s, mat, rz=0.0, taper=0.0):
        x, y, z = np.asarray(s, float) / 2
        k = 1 - taper
        v = np.array([[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z], [-x * k, -y * k, z], [x * k, -y * k, z], [x * k, y * k, z], [-x * k, y * k, z]])
        if rz:
            ca, sa = math.cos(rz), math.sin(rz)
            v[:, :2] = v[:, :2] @ np.array([[ca, sa], [-sa, ca]])
        v = v + np.asarray(c, float)
        self.add(v, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], mat)

    def quad(self, a, b, c, d, mat, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
        self.add([a, b, c, d], [[0, 1, 2, 3]], mat, uv)

    def beam(self, a, b, w, h, mat, up=(0, 0, 1)):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        upv = Vector(up)
        if abs(d.dot(upv)) > 0.98:
            upv = Vector((1, 0, 0))
        s = d.cross(upv).normalized() * (w / 2)
        u = s.cross(d).normalized() * (h / 2)
        v = [a - s - u, a + s - u, a + s + u, a - s + u, b - s - u, b + s - u, b + s + u, b - s + u]
        self.add([tuple(p) for p in v], [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]], mat)

    def tube(self, pts, rad, mat, k=8, side=None):
        pts = np.asarray(pts, float)
        rad = np.broadcast_to(np.asarray(rad, float), (len(pts),))
        d = np.gradient(pts, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        if side is None:
            s = np.cross(d, np.where(np.abs(d[:, 2:3]) > 0.95, [[1.0, 0, 0]], [[0, 0, 1.0]]))
            s /= np.linalg.norm(s, axis=1, keepdims=True) + 1e-9
        else:
            s = np.broadcast_to(np.asarray(side, float), d.shape)
        u = np.cross(s, d)
        a = np.arange(k) / k * 2 * np.pi
        v = pts[:, None] + rad[:, None, None] * (np.cos(a)[None, :, None] * s[:, None] + np.sin(a)[None, :, None] * u[:, None])
        n = len(pts)
        i = np.arange(n - 1)[:, None] * k
        j = np.arange(k)[None]
        j2 = (j + 1) % k
        f = np.stack([i + j, i + j2, i + k + j2, i + k + j], -1).reshape(-1, 4)
        self.add(v.reshape(-1, 3), f, mat)

    def build(self, name, collection=None, smooth=False, lightgroup=None, loc=(0, 0, 0), rz=0.0):
        me = bpy.data.meshes.new(name)
        v = np.concatenate(self.v)
        nl = sum(f.size for f in self.f)
        npoly = sum(len(f) for f in self.f)
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.ravel())
        me.loops.add(nl)
        me.loops.foreach_set("vertex_index", np.concatenate([f.ravel() for f in self.f]).astype(np.int32))
        tot = np.concatenate([np.full(len(f), f.shape[1], np.int32) for f in self.f])
        me.polygons.add(npoly)
        me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(tot)[:-1]]).astype(np.int32))
        me.polygons.foreach_set("material_index", np.concatenate(self.m))
        me.polygons.foreach_set("use_smooth", np.full(npoly, smooth))
        for m in self.mats:
            me.materials.append(m)
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", np.concatenate(self.uv).ravel())
        me.update(calc_edges=True)
        o = bpy.data.objects.new(name, me)
        o.location = loc
        o.rotation_euler = (0, 0, rz)
        (collection or bpy.context.scene.collection).objects.link(o)
        if lightgroup:
            o.lightgroup = lightgroup
        return o


def grid_mesh(name, X, Y, Z, attrs=None, mat=None, collection=None, smooth=True, wrap=False):
    r, c = X.shape
    v = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange(r - 1)[:, None] * c
    j = np.arange(c if wrap else c - 1)[None]
    j2 = (j + 1) % c
    f = np.stack([i + j, i + j2, i + c + j2, i + c + j], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(f.size)
    me.loops.foreach_set("vertex_index", f.ravel().astype(np.int32))
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", (np.arange(len(f)) * 4).astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.full(len(f), smooth))
    for k, a in (attrs or {}).items():
        a = np.asarray(a, np.float32)
        if a.ndim == 3:
            at = me.attributes.new(k, "FLOAT_VECTOR", "POINT")
            at.data.foreach_set("vector", a.reshape(-1))
        else:
            at = me.attributes.new(k, "FLOAT", "POINT")
            at.data.foreach_set("value", a.reshape(-1))
    if mat:
        me.materials.append(mat)
    me.update(calc_edges=True)
    o = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(o)
    return o


def scatter_group():
    g = bpy.data.node_groups.get("Scatter")
    if g:
        return g
    g = bpy.data.node_groups.new("Scatter", "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Collection", in_out="INPUT", socket_type="NodeSocketCollection")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    t = Tree(g)
    gi, go = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    ci = t.n("GeometryNodeCollectionInfo", {"Collection": gi.outputs[1], "Separate Children": True, "Reset Children": True}, transform_space="ORIGINAL")
    m2p = t.n("GeometryNodeMeshToPoints", {"Mesh": gi.outputs[0]})

    def na(name, typ):
        nd = g.nodes.new("GeometryNodeInputNamedAttribute")
        nd.data_type = typ
        nd.inputs["Name"].default_value = name
        return nd.outputs["Attribute"]

    ip = t.n("GeometryNodeInstanceOnPoints", {"Points": m2p.outputs[0], "Instance": ci.outputs[0], "Pick Instance": True, "Instance Index": na("idx", "INT"), "Rotation": na("rot", "FLOAT_VECTOR"), "Scale": na("scl", "FLOAT_VECTOR")})
    st = t.n("GeometryNodeStoreNamedAttribute", {"Geometry": ip.outputs[0], "Name": "tint"}, data_type="FLOAT", domain="INSTANCE")
    g.links.new(na("tint", "FLOAT"), st.inputs["Value"])
    g.links.new(st.outputs[0], go.inputs[0])
    return g


def scatter(name, pos, source, idx=None, rz=None, scale=None, tilt=None, tint=None, collection=None, lightgroup=None, seed=0):
    pos = np.asarray(pos, np.float32)
    n = len(pos)
    if n == 0:
        return None
    rng = np.random.default_rng(seed)
    kids = len(source.objects)
    idx = rng.integers(0, kids, n) if idx is None else np.asarray(idx)
    rot = np.zeros((n, 3), np.float32)
    rot[:, 2] = rng.uniform(0, 2 * np.pi, n) if rz is None else rz
    if tilt is not None:
        rot[:, :2] = tilt
    s = np.ones(n, np.float32) if scale is None else np.asarray(scale, np.float32)
    if s.ndim == 1:
        s = np.repeat(s[:, None], 3, 1)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set("co", pos.ravel())
    me.attributes.new("idx", "INT", "POINT").data.foreach_set("value", idx.astype(np.int32))
    me.attributes.new("rot", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", rot.ravel())
    me.attributes.new("scl", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", s.astype(np.float32).ravel())
    me.attributes.new("tint", "FLOAT", "POINT").data.foreach_set("value", (rng.uniform(0, 1, n) if tint is None else np.asarray(tint)).astype(np.float32))
    o = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(o)
    md = o.modifiers.new("Scatter", "NODES")
    md.node_group = scatter_group()
    md["Socket_1"] = source
    if lightgroup:
        o.lightgroup = lightgroup
    return o


def split(pick, name="near"):
    def get(me, key, k, typ=np.float32):
        out = np.zeros(len(me.vertices) * k, typ)
        me.attributes[key].data.foreach_get("vector" if k == 3 else "value", out)
        return out.reshape(-1, k) if k > 1 else out

    for o in list(bpy.data.objects):
        md = o.modifiers.get("Scatter")
        if not md or o.parent:
            continue
        me = o.data
        p = get(me, "position", 3)
        m = pick(p)
        if not m.any():
            continue
        idx, tint, rot, scl = get(me, "idx", 1, np.int32), get(me, "tint", 1), get(me, "rot", 3), get(me, "scl", 3)
        src, lg, own = md["Socket_1"], o.lightgroup, o.name
        bpy.data.objects.remove(o)
        for n, k in ((name, m), (own, ~m)):
            scatter(n, p[k], src, idx[k], rot[k, 2], scl[k], rot[k, :2], tint[k], lightgroup=lg)


def camera(loc, az=0.0, pitch=0.0, fov=54.0, roll=0.0, near=0.05, far=1e5, dof=None):
    cd = bpy.data.cameras.new("cam")
    cd.sensor_width = 36
    cd.angle = math.radians(fov)
    cd.clip_start, cd.clip_end = near, far
    if dof:
        cd.dof.use_dof = True
        cd.dof.focus_distance, cd.dof.aperture_fstop = dof
        cd.dof.aperture_blades = 7
    o = bpy.data.objects.new("cam", cd)
    o.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(math.radians(-az), 4, "Z") @ Matrix.Rotation(math.radians(90 + pitch), 4, "X") @ Matrix.Rotation(math.radians(roll), 4, "Z")
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def small_env(path, sharp=False):
    p = os.path.join(BUILD, "env", os.path.splitext(os.path.basename(path))[0] + ("_half.exr" if sharp else "_4k.hdr"))
    return p if os.path.exists(p) else path


def shrink_images(limit):
    for im in bpy.data.images:
        m = max(im.size)
        if im.source == "FILE" and im.users and m > limit and not im.filepath.lower().endswith(".hdr"):
            im.scale(im.size[0] * limit // m, im.size[1] * limit // m)
            im.pack()


def world(path=None, rot=0.0, strength=1.0, color=(0, 0, 0), tint=(1, 1, 1), clamp=6.0):
    w = bpy.data.worlds.new("world")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    t = Tree(w.node_tree)
    out = t.n("ShaderNodeOutputWorld")
    if path:
        tc = t.n("ShaderNodeTexCoord")
        mp = t.n("ShaderNodeMapping", {"Vector": tc.outputs["Generated"], "Rotation": (0, 0, math.radians(rot))})
        im = bpy.data.images.load(path)
        im.colorspace_settings.name = "Linear Rec.709"
        e = t.n("ShaderNodeTexEnvironment", {"Vector": mp.outputs[0]}, image=im)
        rgb = t.n("ShaderNodeSeparateColor", {"Color": e.outputs[0]})
        mx = t.math("MAXIMUM", t.math("MAXIMUM", rgb.outputs[0], rgb.outputs[1]), t.math("MAXIMUM", rgb.outputs[2], 1e-4))
        k = t.math("MINIMUM", 1.0, t.math("DIVIDE", clamp, mx))
        col = t.mix(1.0, e.outputs[0], t.n("ShaderNodeCombineXYZ", {"X": k, "Y": k, "Z": k}).outputs[0], "MULTIPLY")
        col = t.mix(1.0, col, tint, "MULTIPLY")
    else:
        col = color
    bg = t.n("ShaderNodeBackground", {"Color": col, "Strength": strength})
    w.node_tree.links.new(bg.outputs[0], out.inputs[0])
    w.lightgroup = "fill"
    w.cycles.sampling_method = "MANUAL"
    w.cycles.sample_map_resolution = 1024
    return w


def sun(az, el, strength, color=(1, 1, 1), angle=0.6):
    ld = bpy.data.lights.new("sun", "SUN")
    ld.energy, ld.color, ld.angle = strength, color, math.radians(angle)
    o = bpy.data.objects.new("sun", ld)
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    o.lightgroup = "key"
    return o


def lamp(loc, power, color=(1, 0.62, 0.3), radius=0.1, kind="POINT", group="prac", collection=None):
    ld = bpy.data.lights.new("lamp", kind)
    ld.energy, ld.color = power, color
    if kind == "AREA":
        ld.size = radius
    else:
        ld.shadow_soft_size = radius
    o = bpy.data.objects.new("lamp", ld)
    o.location = loc
    (collection or bpy.context.scene.collection).objects.link(o)
    o.lightgroup = group
    return o


GROUPS = ("key", "fill", "prac")


def setup_render(w, h, spp, out, noise=0.02, transparent=True, bounces=8, clamp=8.0):
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    gpu()
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.film_transparent = transparent
    r.use_persistent_data = False
    c.samples = spp
    c.use_adaptive_sampling = True
    c.adaptive_threshold = noise
    c.adaptive_min_samples = min(32, spp)
    c.use_denoising = False
    c.max_bounces = bounces
    c.diffuse_bounces = 4
    c.glossy_bounces = 4
    c.transmission_bounces = 8
    c.transparent_max_bounces = 24
    c.volume_bounces = 2
    c.sample_clamp_indirect = clamp
    c.sample_clamp_direct = 0
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.blur_glossy = 0.5
    c.use_light_tree = True
    c.use_auto_tile = True
    c.tile_size = 2048
    sc.view_settings.view_transform = "AgX"
    vl = sc.view_layers[0]
    for g in GROUPS:
        if g not in [x.name for x in vl.lightgroups]:
            vl.lightgroups.add(name=g)
    vl.use_pass_z = True
    vl.use_pass_position = True
    vl.use_pass_object_index = False
    vl.use_pass_material_index = False
    vl.cycles.denoising_store_passes = True
    for a in ("sway", "water"):
        if a not in [x.name for x in vl.aovs]:
            x = vl.aovs.add()
            x.name = a
            x.type = "VALUE"
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    fo = nt.nodes.new("CompositorNodeOutputFile")
    fo.base_path = os.path.dirname(out)
    fo.format.file_format = "OPEN_EXR"
    fo.format.color_mode = "RGBA"
    fo.format.color_depth = "16"
    fo.format.exr_codec = "ZIP"
    fo.file_slots.clear()
    base = os.path.basename(out)

    def slot(name, sock, full=False):
        s = fo.file_slots.new(f"{base}.{name}.")
        i = len(fo.inputs) - 1
        fs = fo.file_slots[i]
        if full:
            fs.use_node_format = False
            fs.format.file_format = "OPEN_EXR"
            fs.format.color_depth = "32"
            fs.format.color_mode = "RGB"
        nt.links.new(sock, fo.inputs[i])
        return s

    for g in GROUPS:
        dn = nt.nodes.new("CompositorNodeDenoise")
        dn.prefilter = "ACCURATE"
        nt.links.new(rl.outputs[f"Combined_{g}"], dn.inputs["Image"])
        nt.links.new(rl.outputs["Denoising Normal"], dn.inputs["Normal"])
        nt.links.new(rl.outputs["Denoising Albedo"], dn.inputs["Albedo"])
        slot(g, dn.outputs[0])
    mk = nt.nodes.new("CompositorNodeCombineColor")
    for i, k in enumerate(("Alpha", "sway", "water")):
        nt.links.new(rl.outputs[k], mk.inputs[i])
    slot("mask", mk.outputs[0])
    sx = nt.nodes.new("CompositorNodeSeparateXYZ")
    cx = nt.nodes.new("CompositorNodeCombineColor")
    nt.links.new(rl.outputs["Position"], sx.inputs[0])
    for i in range(3):
        nt.links.new(sx.outputs[i], cx.inputs[i])
    slot("pos", cx.outputs[0], True)
    cp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], cp.inputs[0])
    r.image_settings.file_format = "PNG"
    r.filepath = out + ".combined.png"


def aov(t, name, value):
    nd = t.n("ShaderNodeOutputAOV", aov_name=name)
    t.set(nd.inputs["Value"], value)
    return nd


def holdout(objs):
    for o in objs:
        if o.type in ("MESH", "CURVE"):
            o.is_holdout = True


def render():
    sc = bpy.context.scene
    sc.frame_set(1)
    bpy.ops.render.render(write_still=True)
