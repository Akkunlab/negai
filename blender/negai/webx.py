import json
import os
import shutil
import subprocess

import cv2
import numpy as np

import bake
import compose as C
import land

W, H = 2560, 1600
HW, HH = W // 2, H // 2
ZMAX = 6.0e4


def enc(x):
    x = np.maximum(x, 0)
    return np.power(x / (1 + x), 1 / 2.2)


def av1(path, img, crf, gray=False, speed=4):
    h, w = img.shape[:2]
    a = np.clip(img * 65535 + 0.5, 0, 65535).astype("<u2")
    pix = "rgb48le"
    vf = ["-vf", "scale=out_color_matrix=bt709:out_range=full:flags=accurate_rnd+full_chroma_int", "-color_range", "pc", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1"]
    out = "yuv420p" if gray else "yuv420p10le"
    if gray:
        a = np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)
        pix = "gray"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", pix, "-s", f"{w}x{h}", "-i", "-", *vf, "-pix_fmt", out, "-c:v", "libaom-av1", "-still-picture", "1", "-crf", str(crf), "-b:v", "0", "-cpu-used", str(speed), "-row-mt", "1", "-aom-params", "tune=ssim", path]
    subprocess.run(cmd, input=a.tobytes(), check=True)
    return os.path.getsize(path)


def shrink(a, w, h):
    return cv2.resize(a.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)


def unpremul(rgb, alpha, th=0.30):
    ok = alpha > th
    u = rgb / np.maximum(alpha, 1e-3)[..., None]
    if ok.all():
        return rgb
    if not ok.any():
        return rgb * 0
    (f,), d = bake.fill(ok, u)
    s = cv2.resize(f, (f.shape[1] // 8, f.shape[0] // 8), interpolation=cv2.INTER_AREA)
    s = cv2.resize(cv2.GaussianBlur(s, (0, 0), 6), (f.shape[1], f.shape[0]), interpolation=cv2.INTER_LINEAR)
    t = np.clip((d - 5) / 40, 0, 1)[..., None]
    return np.where(ok[..., None], u, f * (1 - t) + s * t)


def despeck(x):
    m = cv2.medianBlur(np.ascontiguousarray(x.astype(np.float32)), 5)
    hot = (x.max(-1) > 1.8 * m.max(-1) + 0.015).astype(np.uint8)
    _, lab, st, _ = cv2.connectedComponentsWithStats(hot, connectivity=8)
    small = st[:, cv2.CC_STAT_AREA] <= 18
    small[0] = False
    k = cv2.dilate(small[lab].astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    return np.where(k[..., None], m, x)


def depth_tile(z, alpha, zn, th=0.30):
    q = np.sqrt(np.clip(zn / np.minimum(z, ZMAX), 0, 1)).astype(np.float32)
    ok = alpha > th
    if ok.any() and not ok.all():
        (q,), d = bake.fill(ok, q)
        s = cv2.GaussianBlur(q, (0, 0), 14)
        t = np.clip((d - 14) / 50, 0, 1)
        q = q * (1 - t) + s * t
    q = cv2.dilate(q, np.ones((3, 3), np.uint8))
    return shrink(cv2.medianBlur(np.ascontiguousarray(q.astype(np.float32)), 5), HW, HH)


def line_tile(pos, line, r=24.0):
    P = np.array(line, np.float32)
    x = pos[..., :2]
    best = np.full(x.shape[:2], 1e9, np.float32)
    sgn = np.zeros_like(best)
    for a, b in zip(P[:-1], P[1:]):
        ab = b - a
        t = np.clip(((x - a) @ ab) / (ab @ ab), 0, 1)
        q = x - a - t[..., None] * ab
        d = np.linalg.norm(q, axis=-1)
        s = np.sign(ab[0] * q[..., 1] - ab[1] * q[..., 0])
        m = d < best
        best, sgn = np.where(m, d, best), np.where(m, s, sgn)
    near = best < 2 * r
    tall = np.zeros(near.shape, np.uint8)
    L, p = land.Land(), pos[near]
    yard = np.any([np.hypot(p[:, 0] - a, p[:, 1] - b) < c for a, b, _, c in L.pads], axis=0)
    tall[near] = p[:, 2] - L.height(p[:, 0], p[:, 1])["h"] > np.where(yard, 0.7, 2.6)
    tall = cv2.dilate(tall, np.ones((7, 7), np.uint8)) > 0
    side = np.where(cv2.GaussianBlur(sgn * ~tall, (0, 0), 9) < 0, -r, r)
    return np.clip(0.5 + np.where(tall, side, sgn * best) / (2 * r), 0, 1)


def export(src, base, var, key, dst, card=False):
    o = bake.linear(os.path.join(src, base), var)
    c = o["cfg"]
    home, d = os.path.join(dst, key), os.path.join(dst, ".new_" + key)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    ex = o["ex"]
    al = o["alpha"]
    A, S = shrink(unpremul(o["A"], al) * ex, W, H), o["sky"] * ex
    B = shrink(o["B"] * ex, W, H)
    a = shrink(al, W, H)
    z, vis = o["z"], al > 0.3
    zn = float(np.percentile(z[vis], 0.3)) if vis.any() else 1.0
    size = {"a": av1(f"{d}/a.avif", enc(A), 14)}
    m = dict(fov=c["fov"], pitch=c["pitch"], az=c.get("az", 0), zn=round(zn, 3), cam=[round(float(x), 2) for x in o["cam"]])
    if np.percentile(B.max(-1), 99.9) > 0.03 or (B.max(-1) > 0.4).sum() > 60:
        size["b"] = av1(f"{d}/b.avif", enc(B), 19)
        m["b"] = 1
    if a.min() < 0.995:
        size["s"] = av1(f"{d}/s.avif", cv2.bilateralFilter(enc(shrink(S, 1600, 1000)).astype(np.float32), 13, 0.022, 4.5), 17)
        size["k"] = av1(f"{d}/k.avif", a, 22, True)
        m["s"] = 1
    third = o["sway"]
    if o["vol"].any():
        third = cv2.GaussianBlur(o["vol"].astype(np.float32), (0, 0), 2)
        m["cloud"] = 1
    fourth = o["water"]
    if c.get("line"):
        fourth = line_tile(o["pos"], c["line"])
        m["line"] = 1
    elif fourth.max() > 0.5:
        m["water"] = 1
    t = np.zeros((2 * HH, 2 * HW), np.float32)
    t[:HH, :HW] = depth_tile(z, al, zn)
    t[:HH, HW:] = shrink(o["key"], HW, HH)
    t[HH:, :HW] = shrink(third, HW, HH)
    t[HH:, HW:] = shrink(fourth, HW, HH)
    size["m"] = av1(f"{d}/m.avif", t, 16, True)
    if "F" in o:
        fa = o["Fa"]
        F = o["F"] if c.get("front") else despeck(o["F"])
        size["f"] = av1(f"{d}/f.avif", enc(shrink(unpremul(F, fa, 0.04) * ex, W, H)), 16)
        fv = fa > 0.3
        fn = float(np.percentile(o["Fz"][fv], 0.3))
        g = np.zeros((H + HH, W), np.float32)
        g[:H] = shrink(fa, W, H)
        g[H:, :HW] = depth_tile(o["Fz"], fa, fn, 0.04)
        size["g"] = av1(f"{d}/g.avif", g, 18, True)
        m["fn"] = round(fn, 3)
        if c.get("front"):
            m["near"] = 1
    if c.get("envfile"):
        m["stars"] = c["envfile"]
    if c.get("neo"):
        m["neo"] = 1
    s = c.get("sun")
    if s:
        m["sun"] = [s[0], s[1]]
    if c.get("water") is not None:
        m["wz"] = round(float(c["water"]), 3)
    if c.get("tree_at"):
        m["tree"] = [round(float(x), 2) for x in c["tree_at"]]
    if card:
        img = C.agx(C.bloom(shrink(bake.flat(o), 1600, 1000)), 1.18, 1.12)
        C.save(f"{d}/card.jpg", img, 88)
    with open(f"{d}/meta.json", "w") as f:
        json.dump(m, f)
    os.makedirs(home, exist_ok=True)
    new = os.listdir(d)
    for f in new:
        os.replace(os.path.join(d, f), os.path.join(home, f))
    for f in set(os.listdir(home)) - set(new):
        os.remove(os.path.join(home, f))
    os.rmdir(d)
    print(key, {k: f"{v/1024:.0f}K" for k, v in size.items()}, f"total {sum(size.values())/1024:.0f}K zn {zn:.1f}", flush=True)
    return m
