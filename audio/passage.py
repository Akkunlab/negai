import json
import sys

import numpy as np
from scipy.ndimage import uniform_filter1d

from ambience import breeze, koro, leaves, lark, sparrow, suzu, tit, unit, uguisu
from sfx import SR, Bus, analyze, bp, curve, export, finish, lp, make_ir, noise, reverb, sec, varispeed, wind

DAYS = 6
SPAN = 5.6


def bell(n, at, width):
    t = np.arange(n) / SR
    return np.exp(-0.5 * ((t - at) / width) ** 2)[:, None].astype(np.float32)


def quick(y, k):
    y = np.stack([y, y], 1).astype(np.float32)
    return varispeed(y, np.full(int(len(y) / k), k))


def passing(rng):
    D = 6.4
    n = sec(D)
    b = Bus(D + 1)
    fc = lambda tt: 170 * 2 ** (3.1 * np.sin(np.pi * np.clip(tt / 6.6, 0, 1)) ** 1.3)
    b.add(wind(D, fc, [(0, -34), (0.5, -13), (1.8, -5), (3.3, 0), (4.6, -6), (5.6, -20), (D, -60)], rng, whistle=0.16, width_oct=1.1), 0, 0)
    low = unit(lp(noise(n, rng), 85, 3)) * curve(n, [(0, -30), (1.2, -6), (3.4, 0), (5.2, -14), (D, -60)])[:, None]
    b.add(low, 0, -15)
    hush = unit(bp(noise(n, rng), 1500, 7500, 1))
    songs = [sparrow, tit, lark, uguisu, sparrow, tit]
    for k in range(DAYS + 1):
        noon, dusk = SPAN * k / DAYS, SPAN * (k + 0.5) / DAYS
        loud = -7 - 9 * abs(noon / SPAN - 0.5)
        b.add(hush * bell(n, noon, 0.13), 0, loud - 17, width=1.5)
        if k:
            for _ in range(3):
                y = quick(songs[(k + int(rng.integers(0, 3))) % len(songs)](rng), rng.uniform(1.7, 2.3))[: sec(0.5)]
                y = y * np.sin(np.linspace(0, np.pi, len(y)))[:, None]
                b.add(y, max(0.0, noon - 0.25 + rng.uniform(-0.08, 0.08)), loud - 9, pan=float(rng.uniform(-0.8, 0.8)))
        if k < DAYS:
            for f, f0, p in ((lambda r, z: suzu(r, z, 0.9, 0.2), 4250, -0.5), (lambda r, z: koro(r, z, 0.4), 3500, 0.55)):
                y = f(rng, f0)
                i = int(np.argmax(uniform_filter1d(np.abs(y[: sec(12)]), sec(0.3))))
                y = y[max(0, i - sec(0.45)): i + sec(0.45)]
                y = np.stack([y, y], 1) / (np.abs(y).max() + 1e-9)
                b.add(y * bell(len(y), len(y) / SR / 2, 0.15), max(0.0, dusk - 0.45), loud - 12, pan=p)
    return b.x[:n]


def lapse_up():
    rng = np.random.default_rng(717)
    return finish(reverb(passing(rng), make_ir(2.2, seed=51, hf=0.6), 0.3), -9.0, 6.2, hpf=35, fade_out=0.6, squash=2.5)


def lapse_down():
    rng = np.random.default_rng(727)
    x = passing(rng)[: sec(6.2)][::-1].copy()
    x = varispeed(x, 1.12 - 0.26 * np.linspace(0, 1, sec(6.6)))[: sec(6.6)]
    return finish(reverb(x, make_ir(2.4, seed=53, hf=0.5), 0.34), -9.0, 6.8, hpf=35, fade_out=0.7, squash=2.5, fade_in=0.05)


def gust():
    rng = np.random.default_rng(737)
    D = 4.6
    n = sec(D)
    b = Bus(D + 1)
    w, g = breeze(rng, 300, 0.7, 5, 0.35, 1.2, 0.08, 2.6)
    env = curve(n, [(0, -44), (0.5, -14), (1.1, -2), (1.7, 0), (2.4, -9), (3.1, -26), (3.9, -52), (D, -70)])[:, None]
    b.add(unit(w[:n]) * env, 0, 0)
    rustle = leaves(rng, np.ones_like(g), 1300, 7500)[:n]
    b.add(unit(rustle) * curve(n, [(0, -60), (0.7, -22), (1.3, -4), (1.9, 0), (2.7, -11), (3.6, -34), (D, -70)])[:, None], 0, -10, width=1.4)
    return finish(reverb(b.x[:n], make_ir(1.6, seed=57, hf=0.5), 0.18), -11.0, D, hpf=45, fade_out=0.5, squash=2.0)


ALL = {f.__name__: f for f in (lapse_up, lapse_down, gust)}

if __name__ == "__main__":
    for nm in sys.argv[1:] or list(ALL):
        x = ALL[nm]()
        r = analyze(nm, x)
        r["files"] = export(nm, x)
        print(json.dumps(r, ensure_ascii=False, default=float))
