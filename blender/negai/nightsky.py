import math
import os
import sys

os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2
import numpy as np

import compose as C

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKY = os.path.join(ROOT, "assets", "src", "sky")
OUT = os.path.join(ROOT, "assets", "build", "sky")
LAT = 37.07


def eq_dirs(w, h):
    u, v = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    th = (0.5 - u) * 2 * np.pi
    el = (0.5 - v) * np.pi
    return np.stack([np.cos(el) * np.cos(th), np.cos(el) * np.sin(th), np.sin(el)], -1).astype(np.float32)


def celestial(d, az0, lst):
    a = math.radians(az0)
    e = d[..., 0] * math.cos(a) + d[..., 1] * math.sin(a)
    n = -d[..., 0] * math.sin(a) + d[..., 1] * math.cos(a)
    z = d[..., 2]
    p = math.radians(LAT)
    x = z * math.cos(p) - n * math.sin(p)
    zc = z * math.sin(p) + n * math.cos(p)
    ha = np.arctan2(-e, x)
    ra = (lst / 24 * 2 * np.pi - ha) % (2 * np.pi)
    return ra, np.arcsin(np.clip(zc, -1, 1))


def sample(E, ra, dec):
    H, W = E.shape[:2]
    u = (0.5 - ra / (2 * np.pi)) % 1.0
    v = 0.5 - dec / np.pi
    return cv2.remap(E, (u * W - 0.5).astype(np.float32), (v * H - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def land_sm(el):
    x = np.clip((el + 0.09) / 0.10, 0, 1).astype(np.float32)
    return x * x * (3 - 2 * x)


def make(name, lst=16.3, az0=137.0, lo=(0.0125, 0.0185, 0.0330), hi=(0.0016, 0.0034, 0.0095), mw=1.0, stars=1.0, w=8192, tint=(0.92, 0.98, 1.12), low=1.0, pw=1.18, sat=0.72):
    os.makedirs(OUT, exist_ok=True)
    d = eq_dirs(w, w // 2)
    ra, dec = celestial(d, az0, lst)
    M = C.exr(os.path.join(SKY, "milkyway_2020_8k.exr"))[..., :3]
    S = C.exr(os.path.join(SKY, "starmap_2020_8k.exr"))[..., :3]
    m = np.maximum(sample(M, ra, dec), 0)
    s = np.maximum(sample(S, ra, dec) - m, 0)
    el = np.arcsin(np.clip(d[..., 2], -1, 1))
    t = np.clip(el / 1.0, 0, 1)[..., None]
    lo, hi = np.array(lo, np.float32), np.array(hi, np.float32)
    base = lo * (1 - t) ** 4 + hi * (1 - (1 - t) ** 4)
    ext = np.clip(np.sin(np.clip(el, 0, 1.5)) * 5.5 * low, 0, 1)[..., None] ** 1.3
    k = np.percentile(m.mean(-1), 99.5)
    g = np.array(tint, np.float32)
    mm = m / k
    l = mm.mean(-1, keepdims=True)
    mm = np.maximum(l + (mm - l) * sat, 0) ** pw * np.array([0.94, 0.98, 1.10], np.float32)
    mm = 1.35 * mm / (1 + 0.35 * mm)
    mm = 0.55 * cv2.GaussianBlur(mm, (0, 0), 1.0) + 0.45 * cv2.GaussianBlur(mm, (0, 0), 3.0)
    sky = base + mm * 0.040 * mw * ext * g + s / k * 0.30 * stars * ext
    dn = land_sm(el)[..., None]
    sky = sky * dn + lo * 0.72 * (1 - dn)
    p = os.path.join(OUT, name + ".hdr")
    cv2.imwrite(p, sky[..., ::-1].astype(np.float32))
    soft = base + mm * 0.040 * mw * ext * g
    soft = soft * dn + lo * 0.72 * (1 - dn)
    cv2.imwrite(os.path.join(OUT, name + "_ns.hdr"), soft[..., ::-1].astype(np.float32))
    print(p, sky.max(), np.percentile(sky, 99))
    return p


NIGHTS = {
    "night_mirror": dict(lst=14.7, lo=(0.0040, 0.0074, 0.0185), hi=(0.0009, 0.0022, 0.0076), mw=0.52, low=2.0, pw=1.6, sat=0.92, stars=0.22),
    "night_spring": dict(lst=16.3),
    "night_winter": dict(lst=4.6, lo=(0.0100, 0.0160, 0.0300), hi=(0.0014, 0.0031, 0.0092), mw=1.3),
    "night_summer": dict(lst=19.2, lo=(0.0120, 0.0180, 0.0310), hi=(0.0016, 0.0034, 0.0095)),
    "night_voyage": dict(lst=16.3, az0=165.0, lo=(0.0060, 0.0110, 0.0260), hi=(0.0012, 0.0026, 0.0078), mw=1.4),
}


def catalog(path, n=24000):
    M = C.exr(os.path.join(SKY, "milkyway_2020_8k.exr"))[..., :3]
    S = np.maximum(C.exr(os.path.join(SKY, "starmap_2020_8k.exr"))[..., :3] - M, 0)
    l = S.mean(-1)
    f = cv2.boxFilter(l, -1, (5, 5), normalize=False)
    pk = (l == cv2.dilate(l, np.ones((7, 7), np.uint8))) & (l > np.percentile(l, 99.0))
    y, x = np.nonzero(pk)
    H, W = l.shape
    dec = (0.5 - (y + 0.5) / H) * np.pi
    flux = f[y, x] * np.cos(dec)
    i = np.argsort(-flux)[:n]
    y, x, dec, flux = y[i], x[i], dec[i], flux[i]
    ra = (0.5 - (x + 0.5) / W) % 1.0 * 2 * np.pi
    rgb = np.stack([cv2.boxFilter(S[..., k], -1, (5, 5))[y, x] for k in range(3)], -1)
    rgb = rgb / rgb.max(-1, keepdims=True)
    v = np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], -1)
    mag = np.clip(np.log2(flux / flux[-1]) / np.log2(flux[0] / flux[-1]), 0, 1)
    out = np.concatenate([np.round(v * 32767).astype("<i2").view(np.uint8).reshape(n, 6), np.round(np.stack([mag, rgb[:, 0], rgb[:, 1], rgb[:, 2]], -1) * 255).astype(np.uint8)], 1)
    out.tofile(path)
    print(path, os.path.getsize(path), "range", flux[0] / flux[-1])


if __name__ == "__main__":
    n = sys.argv[1]
    catalog(sys.argv[2]) if n == "stars" else make(n, **NIGHTS[n])
