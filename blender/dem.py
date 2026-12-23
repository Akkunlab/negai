import concurrent.futures as cf
import io
import math
import os
import sys
import urllib.request

import numpy as np
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "src", "dem")
UA = {"User-Agent": "asset-fetch/1.0"}
R = 6378137.0


def lonlat_to_px(lon, lat, z):
    n = 256 * 2**z
    x = (lon + 180) / 360 * n
    s = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def tile(z, x, y):
    p = os.path.join(ROOT, f"{z}_{x}_{y}.png")
    if not os.path.exists(p):
        try:
            u = f"https://cyberjapandata.gsi.go.jp/xyz/dem_png/{z}/{x}/{y}.png"
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
                b = r.read()
        except Exception:
            b = b""
        with open(p, "wb") as f:
            f.write(b)
    b = open(p, "rb").read()
    if not b:
        return np.zeros((256, 256), np.float32)
    a = np.asarray(Image.open(io.BytesIO(b)).convert("RGB")).astype(np.int64)
    v = a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]
    h = np.where(v < 2**23, v, v - 2**24) * 0.01
    h[v == 2**23] = 0
    return h.astype(np.float32)


def grid(lon, lat, e0, e1, n0, n1, step, z):
    k = math.cos(math.radians(lat))
    cx, cy = lonlat_to_px(lon, lat, z)
    mpp = 2 * math.pi * R / (256 * 2**z) * k
    e = np.arange(e0, e1 + step / 2, step)
    n = np.arange(n0, n1 + step / 2, step)
    px = cx + e / mpp
    py = cy - n / mpp
    x0, x1 = int(px.min() // 256), int(px.max() // 256)
    y0, y1 = int(py.min() // 256), int(py.max() // 256)
    jobs = [(z, x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    with cf.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda a: tile(*a), jobs))
    M = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.float32)
    for (_, x, y), t in zip(jobs, res):
        M[(y - y0) * 256 : (y - y0 + 1) * 256, (x - x0) * 256 : (x - x0 + 1) * 256] = t
    from scipy.ndimage import map_coordinates

    gy, gx = np.meshgrid(py - y0 * 256 - 0.5, px - x0 * 256 - 0.5, indexing="ij")
    H = map_coordinates(M, [gy, gx], order=1, mode="nearest").astype(np.float32)
    return e.astype(np.float32), n.astype(np.float32), H


if __name__ == "__main__":
    lon, lat = float(sys.argv[1]), float(sys.argv[2])
    out = sys.argv[3]
    e1, n1, h1 = grid(lon, lat, -6000, 20000, -21000, 6000, 10, 14)
    e2, n2, h2 = grid(lon, lat, -32000, 45000, -48000, 32000, 60, 12)
    np.savez(out, e1=e1, n1=n1, h1=h1, e2=e2, n2=n2, h2=h2, lon=lon, lat=lat)
    print(h1.shape, h2.shape, h1.min(), h1.max(), h2.max())
