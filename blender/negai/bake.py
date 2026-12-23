import json
import math
import os

import cv2
import numpy as np

import compose as C

LOOK = {
    "v2026": dict(beta=9e-5, hs=700, ex=9.0, ins=1.0, sky="snow", city_glow=(0.030, 0.019, 0.011)),
    "v2027": dict(beta=5.5e-5, ex=1.9, ins=0.62, ft=(0.86, 1.0, 1.16)),
    "v2029": dict(beta=8.5e-5, ex=1.0, ins=0.62, sunglow=0.4, ft=(1.06, 0.95, 0.94)),
    "v2031": dict(beta=6e-5, ex=1.85, ins=0.62, ft=(0.86, 1.0, 1.16)),
    "v2036": dict(beta=5.5e-5, ex=1.05, ins=0.70, sunglow=0.30, ft=(1.06, 0.92, 1.04)),
    "v2046": dict(beta=4.2e-4, hs=520, ex=0.85, ins=0.72),
    "v2046n": dict(beta=2.2e-4, hs=520, ex=6.0, ins=0.8, sky="snow", city_glow=(0.020, 0.026, 0.034)),
    "v2061f": dict(beta=4.5e-5, ex=5.5, ins=0.9, city_glow=(0.012, 0.017, 0.026)),
    "v2061r": dict(beta=4.5e-5, ex=5.5, ins=0.9, city_glow=(0.014, 0.013, 0.014)),
    "v2080f": dict(beta=6e-5, ex=6.0, ins=0.9, city_glow=(0.012, 0.018, 0.026)),
    "v2080r": dict(beta=6e-5, ex=6.0, ins=0.9, city_glow=(0.014, 0.013, 0.014)),
    "v2100f": dict(beta=8e-5, ex=1.2, ins=0.46, sunglow=0.32, ft=(1.18, 0.84, 0.84)),
    "v2100r": dict(beta=8e-5, ex=1.2, ins=0.46, sunglow=0.32, ft=(1.18, 0.84, 0.84)),
    "v2126f": dict(beta=5e-5, ex=6.0, ins=0.9, city_glow=(0.012, 0.018, 0.028)),
    "f2027": dict(beta=8e-5, ex=1.0, ins=0.8),
    "e2031": dict(beta=6e-5, ex=1.95, ins=0.62, ft=(0.86, 1.0, 1.16)),
    "e2036": dict(beta=6e-5, ex=1.15, ins=0.70, sunglow=0.32, ft=(1.06, 0.92, 1.04)),
    "e2100f": dict(beta=8e-5, ex=1.25, ins=0.48, sunglow=0.32, ft=(1.18, 0.84, 0.84)),
    "e2100r": dict(beta=8e-5, ex=1.25, ins=0.48, sunglow=0.32, ft=(1.18, 0.84, 0.84)),
    "h2029": dict(beta=8.5e-5, ex=1.3, ins=0.75, sunglow=0.2),
    "lantern": dict(beta=5e-5, ex=6.0, ins=0.8, city_glow=(0.012, 0.011, 0.010)),
    "sleep": dict(beta=8.5e-5, ex=1.25, ins=0.75, sunglow=0.4),
    "lasthouse": dict(beta=5e-4, hs=700, ex=1.6, ins=0.55, sunglow=0.4, fill=2.3, ft=(1.08, 0.90, 0.98)),
    "ruin": dict(beta=2.5e-3, hs=60, ex=2.3, ins=0.7),
    "k2036": dict(beta=2.2e-5, hs=4000, ex=1.0, ins=0.7),
    "castle": dict(beta=2.2e-5, hs=4000, ex=1.4, ins=0.6),
    "voyage": dict(beta=3.6e-5, hs=3000, ex=6.5, ins=0.85),
    "l2026": dict(beta=1.2e-3, hs=400, ex=3.0, ins=1.0, sky="flat"),
    "ltoday": dict(beta=3.0e-4, hs=400, ex=1.5, ins=0.7),
    "r2027": dict(beta=4e-4, hs=400, ex=1.25, ins=0.7),
    "c2029": dict(beta=2.6e-4, hs=520, ex=1.25, ins=0.62, sunglow=0.3, ft=(1.14, 0.87, 0.80)),
    "n2031": dict(beta=4e-5, ex=7.0, ins=0.8),
    "cage": dict(beta=3.8e-5, ex=2.15, ins=0.62, ft=(1.02, 0.99, 1.02)),
    "collapse": dict(beta=9e-5, ex=1.25, ins=0.42, sunglow=0.30, ft=(1.12, 0.88, 0.80)),
    "mirror": dict(beta=5e-5, ex=7.5, ins=0.8, city_glow=(0.010, 0.014, 0.022)),
    "v2126r": dict(beta=5e-5, ex=6.0, ins=0.9, city_glow=(0.014, 0.014, 0.018)),
}


def lifted(d, deg):
    el = np.arcsin(np.clip(d[..., 2], -1, 1))
    a, s = math.radians(0.5), math.radians(2.0)
    e2 = a + s * np.logaddexp(0, (el - math.radians(deg) - a) / s)
    k = np.cos(e2) / np.maximum(np.cos(el), 1e-3)
    return np.stack([d[..., 0] * k, d[..., 1] * k, np.sin(e2)], -1).astype(np.float32)


def setup(base):
    c = json.load(open(base + ".json"))
    n = os.path.basename(base)
    k = dict(LOOK.get(n, {}))
    return c, k


def sky_plate(c, k, d):
    m = k.get("sky", "hdri")
    tint = np.array(c.get("tint", (1, 1, 1)), np.float32) * c.get("env", 1.0)
    if c.get("lift"):
        d = lifted(d, c["lift"])
    if m == "snow":
        return C.env(c["env_path"], d, c.get("rot", 0)) * tint * 0.55
    if m == "flat":
        b = np.array(c["bg"], np.float32)
        return b * (1.35 - 0.9 * np.clip(d[..., 2:3], 0, 0.6))
    path = c["env_path"]
    if c.get("envfile"):
        return C.env(path.replace(".hdr", "_ns.hdr"), d, 0) * tint
    E = C.env(path, d, c.get("rot", 0))
    el = np.degrees(np.arcsin(np.clip(d[..., 2:3], -1, 1)))
    w = np.exp(-((np.maximum(el, 0) / 1.5) ** 2)) * 0.85
    q = d * [1, 1, 0] + [0, 0, 0.045]
    q = (q / np.linalg.norm(q, axis=-1, keepdims=True)).astype(np.float32)
    return (E * (1 - w) + np.minimum(C.env(path, q, c.get("rot", 0), 5), 6) * w) * tint


def fill(mask, *arrs):
    from scipy.ndimage import distance_transform_edt

    d, (i, j) = distance_transform_edt(~mask, return_indices=True)
    return [a[i, j] for a in arrs], d


def solid(L, c, cam, d):
    pos, alpha = L["pos"], L["alpha"]
    ok = (np.abs(pos).sum(-1) > 1e-3) & (alpha > 0.02)
    vol = np.zeros_like(ok)
    if c["set"] == "fates":
        vol = ~ok & (alpha > 0.02)
        pos = np.where(vol[..., None], cam + d * 5200, pos)
        ok = ok | vol
    if c["set"] == "cloudsea":
        vol = ~ok & (alpha > 0.02)
        top = cam[2] - c.get("alt", 420) + 60
        t = np.where(d[..., 2] < -0.004, (top - cam[2]) / np.minimum(d[..., 2], -0.004), 3.0e4)
        pos = np.where(vol[..., None], cam + d * np.clip(t, 60, 3.0e4)[..., None], pos)
        ok = ok | vol
    if ok.any() and not ok.all():
        (pos,), _ = fill(ok, pos)
    return pos.astype(np.float32), vol


def level(hz):
    h, w = hz.shape[:2]
    s = cv2.resize(hz.astype(np.float32), (w // 24, h // 24), interpolation=cv2.INTER_AREA)
    s = cv2.GaussianBlur(s, (0, 0), w / 24 * 0.2, borderType=cv2.BORDER_REPLICATE)
    return cv2.resize(s, (w, h), interpolation=cv2.INTER_CUBIC)


def linear(base, var=""):
    c, k = setup(base)
    L = C.layer(base)
    h, w = L["alpha"].shape
    d = C.cam_dirs(w, h, c.get("az", 0), c["pitch"], c["fov"])
    sky = sky_plate(c, k, d)
    cam = np.array(c["cam"], np.float32)
    s = c.get("sun") or [0, -10, 0]
    dh = d * [1, 1, 0] + [0, 0, 0.05]
    dh = (dh / np.linalg.norm(dh, axis=-1, keepdims=True)).astype(np.float32)
    env = np.array(c.get("tint", (1, 1, 1)), np.float32) * c.get("env", 1.0)
    if k.get("sky") == "flat":
        hz = np.broadcast_to(np.array(c["bg"], np.float32) * 1.3, d.shape)
    else:
        q = lifted(dh, c["lift"]) if c.get("lift") else dh
        hz = np.minimum(C.env(c["env_path"], q, c.get("rot", 0), 5), 4) * env * (0.55 if k.get("sky") == "snow" else 1)
    mu = np.clip(d @ C.sunvec(s[0], s[1]), -1, 1)[..., None]
    g = 0.76
    mie = (1 - g * g) / (1 + g * g - 2 * g * mu) ** 1.5 * 0.08
    hz = level(hz) * np.array(k.get("ft", (1, 1, 1)), np.float32)
    ins = hz * k.get("ins", 0.9) + k.get("sunglow", 0) * np.array([1, 0.74, 0.46], np.float32) * mie
    if k.get("city_glow"):
        cd = np.array([260, 4700, 60], np.float32) - cam
        cd /= np.linalg.norm(cd)
        a = np.arccos(np.clip(d @ cd, -1, 1))
        v = np.abs(np.arcsin(np.clip(d[..., 2], -1, 1)) - math.asin(cd[2]))
        gl = (np.exp(-((a / 0.30) ** 2)) * np.exp(-v / 0.075))[..., None] * np.array(k["city_glow"], np.float32)
        sky = sky + gl
        ins = ins + gl * 0.8

    def fog(rgb, pos):
        T = np.exp(-C.fog_tau(cam, pos, k.get("beta", 6e-5), k.get("hs", 900)))[..., None]
        return rgb * T, ins * (1 - T), T

    alpha = L["alpha"][..., None]
    pos, vol = solid(L, c, cam, d)
    gain = k.get("fill", 1.0)
    lit = L["key"] + L["fill"] * gain
    cc, ii, T = fog(lit, pos)
    A = cc + ii * alpha
    B = L["prac"] * T
    kr = L["key"].sum(-1) / np.maximum(lit.sum(-1), 1e-6) * T[..., 0]
    al, sway, water = L["alpha"], L["sway"], L["water"]
    p = base + "." + var
    if var and os.path.exists(p + ".key.0001.exr"):
        X = C.layer(p)
        a2 = X["alpha"]
        pos2, _ = solid(X, c, cam, d)
        l2 = X["key"] + X["fill"] * gain
        c2, i2, T2 = fog(l2, pos2)
        e = a2[..., None]
        A = A * (1 - e) + c2 + i2 * e
        B = B * (1 - e) + X["prac"] * T2
        kr = kr * (1 - a2) + a2 * X["key"].sum(-1) / np.maximum(l2.sum(-1), 1e-6) * T2[..., 0]
        far = a2 > 0.5
        pos = np.where(far[..., None], pos2, pos)
        sway, water = sway * (1 - a2), water * (1 - a2)
        al = al * (1 - a2) + a2
    fw = C.cam_dirs(1, 1, c.get("az", 0), c["pitch"], c["fov"])[0, 0]
    z = np.maximum((pos - cam) @ fw, 0.05)
    out = dict(sky=sky, A=A, B=B, alpha=np.clip(al, 0, 1), key=np.clip(kr, 0, 1), pos=pos, z=z, sway=sway, water=water, vol=vol, cam=cam, dirs=d, ex=k.get("ex", 1.0), look=k, cfg=c)
    if c.get("inside") and os.path.exists(base + ".fg.key.0001.exr"):
        F = C.layer(base + ".fg")
        fp, _ = solid(F, {"set": ""}, cam, d)
        out["F"], out["Fa"], out["Fz"] = F["key"] + F["fill"] + F["prac"], np.clip(F["alpha"], 0, 1), np.maximum((fp - cam) @ fw, 0.05)
    return out


def flat(o):
    a = o["alpha"][..., None]
    img = o["A"] + o["B"] + o["sky"] * (1 - a)
    if "F" in o:
        img = img * (1 - o["Fa"][..., None]) + o["F"]
    return img * o["ex"]


def preview(base, var=""):
    return C.agx(C.bloom(flat(linear(base, var))), 1.18, 1.12)
