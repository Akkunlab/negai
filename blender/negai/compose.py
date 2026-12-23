import math
import os

os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2
import numpy as np


def exr(p):
    a = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    if a is None:
        raise FileNotFoundError(p)
    if a.ndim == 2:
        a = a[..., None]
    if a.shape[2] >= 3:
        a = np.concatenate([a[..., 2::-1], a[..., 3:]], -1)
    return np.nan_to_num(a.astype(np.float32), nan=0, posinf=1e6, neginf=0)


def layer(base):
    g = lambda k: exr(f"{base}.{k}.0001.exr")
    out = {k: g(k)[..., :3] for k in ("key", "fill", "prac")}
    m = g("mask")
    out["alpha"], out["sway"], out["water"] = m[..., 0], m[..., 1], m[..., 2]
    out["pos"] = g("pos")[..., :3]
    return out


def cam_dirs(w, h, az, pitch, fov):
    f = w / 2 / math.tan(math.radians(fov / 2))
    x, y = np.meshgrid(np.arange(w) - w / 2 + 0.5, h / 2 - np.arange(h) - 0.5)
    d = np.stack([x, np.full_like(x, f), y], -1).astype(np.float32)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    p = math.radians(pitch)
    c, s = math.cos(p), math.sin(p)
    d = np.stack([d[..., 0], d[..., 1] * c - d[..., 2] * s, d[..., 1] * s + d[..., 2] * c], -1)
    a = math.radians(-az)
    c, s = math.cos(a), math.sin(a)
    return np.stack([d[..., 0] * c - d[..., 1] * s, d[..., 0] * s + d[..., 1] * c, d[..., 2]], -1)


_env = {}


def env(path, d, rot=0.0, lod=0):
    key = (path, lod)
    if key not in _env:
        base = exr(path) if (path, 0) not in _env else _env[(path, 0)]
        _env[(path, 0)] = base
        if lod:
            s = 2**lod
            base = cv2.resize(base, (base.shape[1] // s, base.shape[0] // s), interpolation=cv2.INTER_AREA)
        _env[key] = base
    E = _env[key]
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    x, y, z = d[..., 0] * c - d[..., 1] * s, d[..., 0] * s + d[..., 1] * c, d[..., 2]
    u = (0.5 - np.arctan2(y, x) / (2 * np.pi)) % 1.0
    v = 0.5 - np.arcsin(np.clip(z, -1, 1)) / np.pi
    H, W = E.shape[:2]
    return cv2.remap(E, (u * W - 0.5).astype(np.float32), (v * H - 0.5).astype(np.float32), cv2.INTER_CUBIC if lod == 0 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def sunvec(az, el):
    a, e = math.radians(az), math.radians(el)
    return np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)], np.float32)


def fog_tau(cam, pos, beta, scale):
    d = np.linalg.norm(pos - cam, axis=-1)
    dz = pos[..., 2] - cam[2]
    k = np.where(np.abs(dz) < 0.5, 0.5, dz) / scale
    e = np.exp(-np.clip(cam[2] / scale, -8, 8)) * (1 - np.exp(-np.clip(k, -12, 12))) / k
    return beta * d * e


M_IN = np.array([[0.842479062253094, 0.0784335999999992, 0.0792237451477643], [0.0423282422610123, 0.878468636469772, 0.0791661274605434], [0.0423756549057051, 0.0784336, 0.879142973793104]], np.float32)
M_OUT = np.linalg.inv(M_IN)


def agx(c, sat=1.0, contrast=1.0, exposure=0.0):
    c = np.maximum(c * 2.0**exposure, 0) @ M_IN.T
    c = np.clip((np.log2(np.maximum(c, 1e-10)) + 12.47393) / (12.47393 + 4.026069), 0, 1)
    x2 = c * c
    x4 = x2 * x2
    c = 15.5 * x4 * x2 - 40.14 * x4 * c + 31.96 * x4 - 6.868 * x2 * c + 0.4298 * x2 + 0.1191 * c - 0.00232
    l = (c @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    c = l + (c - l) * sat
    c = np.power(np.maximum(c, 0), contrast)
    c = c @ M_OUT.T
    return np.clip(c, 0, 1)


def bloom(c, amt=0.06, th=1.0):
    h, w = c.shape[:2]
    b = np.maximum(c - th, 0)
    out = np.zeros_like(c)
    for s in (4, 10, 26, 64):
        k = max(1, s // 4)
        q = cv2.resize(b, (w // k, h // k), interpolation=cv2.INTER_AREA)
        q = cv2.GaussianBlur(q, (0, 0), s * w / 2560 / k + 0.3)
        out += cv2.resize(q, (w, h), interpolation=cv2.INTER_LINEAR)
    return c + out * amt


def save(p, rgb, q=92):
    cv2.imwrite(p, (np.clip(rgb[..., ::-1], 0, 1) * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, q])
