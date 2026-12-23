import json
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

from sfx import SR, Bus, bp, curve, db, decode, hp, lp, make_ir, noise, reverb, sec, smooth_noise, true_peak, tv_band

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "web", "public", "audio", "amb"))
BUILD = os.path.join(HERE, "build", "amb")
D = 28.0
X = 4.0
L = D + X
WRAP = 0.2


def unit(x):
    return x / (np.sqrt(np.mean(x**2)) + 1e-9)


def sway(n, rate, rng):
    g = smooth_noise(n, rate, rng, 1)[:, 0]
    return (g - g.min()) / (np.ptp(g) + 1e-9)


def breeze(rng, fc=320, spread=0.9, depth=14.0, rate=0.10, width=1.1, whistle=0.0, wf=3.0):
    n = sec(L)
    g = sway(n, rate, rng)
    ts = np.arange(n) / SR
    f = lambda tt: fc * 2 ** (spread * (2 * np.interp(tt, ts, g) - 1))
    y = unit(tv_band(noise(n, rng), f, width))
    if whistle:
        y = y + unit(tv_band(noise(n, rng), lambda tt: f(tt) * wf, 0.07)) * whistle * (g**2)[:, None]
    return y * db(-depth * (1 - g))[:, None], g


def leaves(rng, g, lo=1800, hi=8000):
    n = sec(L)
    fl = 1 + 0.7 * smooth_noise(n, 11, rng, 2)
    return unit(bp(noise(n, rng), lo, hi) * np.clip(fl, 0.05, None)) * db(-20 * (1 - g))[:, None]


def brook(rng, rate=95, lo=420, hi=2600, bed=0.35):
    n = sec(L)
    b = Bus(L)
    for t in np.sort(rng.uniform(0, L - 0.2, int(rate * L))):
        f0 = np.exp(rng.uniform(np.log(lo), np.log(hi)))
        d = rng.uniform(0.012, 0.055) * (900 / f0) ** 0.35
        k = sec(d * 5)
        tt = np.arange(k) / SR
        ph = 2 * np.pi * (f0 * tt + 0.5 * f0 * rng.uniform(0.5, 4.0) * tt**2)
        y = np.sin(ph) * np.exp(-tt / d) * np.minimum(tt / 0.002, 1)
        b.add(np.stack([y, y], 1), t, float(rng.normal(-6, 5)) - 6 * np.log2(max(f0 / 900, 0.5)) * 0.5, pan=float(np.clip(rng.normal(0, 0.5), -1, 1)))
    y = unit(b.x)
    base = unit(bp(noise(n, rng), 350, 2400, 1) * np.clip(1 + 0.4 * smooth_noise(n, 5, rng, 2), 0.1, None))
    return y + base * bed


def tone(f, a, harm=0.05):
    ph = 2 * np.pi * np.cumsum(f) / SR
    return ((np.sin(ph) + harm * np.sin(2 * ph) + harm * 0.5 * np.sin(3 * ph)) * a).astype(np.float32)


def glide(pts):
    t = np.arange(sec(pts[-1][0])) / SR
    return np.exp(np.interp(t, [p[0] for p in pts], np.log([p[1] for p in pts])))


def level(pts, n):
    t = np.arange(n) / SR
    return np.interp(t, [p[0] for p in pts], [p[1] for p in pts])


def uguisu(rng):
    k = rng.uniform(0.96, 1.05)
    ho = rng.uniform(0.75, 1.15)
    f = glide([(0, 1500 * k), (0.12, 1590 * k), (ho, 1600 * k), (ho + 0.05, 1600 * k), (ho + 0.06, 2500 * k), (ho + 0.13, 3300 * k), (ho + 0.17, 2100 * k), (ho + 0.24, 4200 * k), (ho + 0.30, 2900 * k), (ho + 0.36, 3700 * k), (ho + 0.52, 1900 * k)])
    a = level([(0, 0), (0.25, 0.35), (ho * 0.9, 0.85), (ho, 0.5), (ho + 0.04, 0.02), (ho + 0.07, 0.9), (ho + 0.13, 0.8), (ho + 0.155, 0.1), (ho + 0.19, 1.0), (ho + 0.27, 0.9), (ho + 0.295, 0.25), (ho + 0.34, 0.85), (ho + 0.52, 0)], len(f))
    return tone(f, a, 0.03)


def tit(rng):
    k = rng.uniform(0.95, 1.06)
    out = []
    for _ in range(int(rng.integers(3, 7))):
        f = np.concatenate([glide([(0, 6100 * k), (0.07, 5200 * k)]), np.full(sec(0.02), 5200 * k), glide([(0, 3900 * k), (0.11, 4150 * k)]), np.full(sec(0.05), 4100 * k)])
        n = len(f)
        out.append(tone(f, level([(0, 0), (0.01, 0.8), (0.06, 0.6), (0.08, 0), (0.095, 0), (0.11, 1.0), (0.18, 0.7), (0.205, 0), (n / SR, 0)], n), 0.02))
    return np.concatenate(out)


def sparrow(rng):
    out = []
    for _ in range(int(rng.integers(1, 5))):
        k = rng.uniform(0.9, 1.12)
        d = rng.uniform(0.06, 0.10)
        f = glide([(0, 3300 * k), (d * 0.3, 4700 * k), (d, 2900 * k)])
        out += [tone(f, level([(0, 0), (d * 0.2, 1), (d, 0)], len(f)), 0.12), np.zeros(sec(rng.uniform(0.10, 0.34)), np.float32)]
    return np.concatenate(out)


def lark(rng):
    m = int(rng.integers(16, 34))
    f, a = [], []
    for _ in range(m):
        c = rng.uniform(2600, 5200)
        d = rng.uniform(0.035, 0.085)
        f.append(glide([(0, c), (d * 0.5, c * rng.uniform(0.8, 1.25)), (d, c * rng.uniform(0.85, 1.15))]))
        a.append(np.sin(np.linspace(0, np.pi, len(f[-1]))) ** 0.7 * rng.uniform(0.4, 1))
    return tone(np.concatenate(f), np.concatenate(a), 0.04)


def put(b, y, t, g, pan, far, rng):
    y = np.stack([y, y], 1)
    if far:
        y = lp(y, 7500 - 4200 * far, 1)
    b.add(y, t, g - 9 * far, pan=pan)


def suzu(rng, f0, period, start):
    n = sec(L)
    t = np.arange(n) / SR
    u = ((t + start) / period) % 1.0
    grp = ((t + start) / (period * rng.uniform(5.5, 8))) % 1.0
    env = np.clip(u / 0.12, 0, 1) * np.clip((1 - u) / 0.45, 0, 1) ** 1.4
    trill = 0.5 + 0.5 * np.cos(2 * np.pi * (27 + 2 * np.sin(2 * np.pi * 0.31 * t)) * t)
    return tone(np.full(n, f0) * (1 + 0.0015 * smooth_noise(n, 3, rng, 1)[:, 0]), env * trill**0.8 * np.clip(np.sin(np.pi * grp) * 1.8, 0, 1), 0.03)


def koro(rng, f0, gap):
    n = sec(L)
    b = np.zeros(n, np.float32)
    t = rng.uniform(0, gap)
    while t < L - 1.5:
        m = int(rng.integers(6, 11))
        for i in range(m):
            d = 0.052
            f = np.full(sec(d), f0) * np.linspace(1.012, 0.985, sec(d))
            p = 0.5 + 0.5 * np.cos(2 * np.pi * 62 * np.arange(sec(d)) / SR)
            j = sec(t + i * 0.082)
            b[j : j + sec(d)] += tone(f, np.sin(np.linspace(0, np.pi, sec(d))) * p * (0.35 + 0.65 * np.sin(np.pi * (i + 0.7) / (m + 0.4))), 0.05)
        t += m * 0.082 + gap * rng.uniform(0.5, 1.5)
    return b


def kane(rng, f0, step):
    n = sec(L)
    b = np.zeros(n, np.float32)
    t = rng.uniform(0, 2)
    while t < L - 1:
        for _ in range(int(rng.integers(7, 14))):
            k = sec(0.16)
            tt = np.arange(k) / SR
            j = sec(t)
            if j + k >= n:
                break
            b[j : j + k] += tone(np.full(k, f0), np.exp(-tt / 0.030) * np.minimum(tt / 0.002, 1), 0.08)
            t += step * rng.uniform(0.96, 1.04)
        t += rng.uniform(1.5, 5)
    return b


def frog(rng, f0, rate, burst):
    n = sec(L)
    b = np.zeros(n, np.float32)
    t = rng.uniform(0, 3)
    while t < L - 1:
        for _ in range(int(rng.integers(*burst))):
            d = rng.uniform(0.10, 0.15)
            k = sec(d)
            j = sec(t)
            if j + k >= n:
                break
            tt = np.arange(k) / SR
            pulse = np.abs(np.sin(np.pi * rng.uniform(85, 105) * tt)) ** 3
            y = (np.sin(2 * np.pi * f0 * tt) + 0.7 * np.sin(2 * np.pi * f0 * 1.92 * tt) + 0.2 * np.sin(2 * np.pi * f0 * 2.9 * tt)) * pulse
            b[j : j + k] += y * np.sin(np.linspace(0, np.pi, k)) ** 0.6
            t += rate * rng.uniform(0.92, 1.08)
        t += rng.uniform(0.6, 5)
    return b


def cicada(rng, f0, width, buzz):
    n = sec(L)
    t = np.arange(n) / SR
    y = tv_band(noise(n, rng), lambda tt: f0 * (1 + 0.012 * np.sin(2 * np.pi * 0.21 * tt)), width).mean(1)
    return unit((y * (0.55 + 0.45 * np.cos(2 * np.pi * buzz * t)))[:, None])[:, 0] * (0.45 + 0.55 * sway(n, 0.16, rng))


def minmin(rng, f0):
    n = sec(L)
    t = np.arange(n) / SR
    y = tv_band(noise(n, rng), lambda tt: f0 + 0 * tt, 0.045).mean(1) + 0.5 * tv_band(noise(n, rng), lambda tt: f0 * 1.31 + 0 * tt, 0.05).mean(1)
    e = np.zeros(n)
    s = rng.uniform(0, 3)
    while s < L - 1:
        k = int(rng.integers(8, 13))
        for i in range(k):
            d = 0.80 if i < k - 1 else 2.2
            u = (t - s) / d
            m = (u >= 0) & (u < 1)
            e[m] = np.maximum(e[m], (np.clip(u[m] / 0.25, 0, 1) * np.clip((1 - u[m]) / 0.35, 0, 1)) ** 0.8 * min(1, 0.4 + i * 0.15))
            s += d * 0.86
        s += rng.uniform(3, 7)
    return unit((y * (0.6 + 0.4 * np.cos(2 * np.pi * 74 * t)))[:, None])[:, 0] * e


def mono(b, y, g, pan, far=0.0):
    y = np.stack([y, y], 1).astype(np.float32)
    if far:
        y = lp(y, 9000 - 4500 * far, 1)
    b.add(y / (np.abs(y).max() + 1e-9), 0, g, pan=pan)


def snow():
    rng = np.random.default_rng(1)
    b = Bus(L)
    w, _ = breeze(rng, 210, 0.8, 11, 0.09, 1.0, 0.10, 3.4)
    b.add(w, 0, 0)
    w2, _ = breeze(rng, 560, 0.7, 20, 0.14, 0.7, 0.05, 2.0)
    b.add(w2, 0, -13, width=1.4)
    b.add(unit(lp(noise(sec(L), rng), 90)), 0, -9)
    return reverb(b.x, make_ir(2.4, 31, 0.2), 0.25), -27


def spring():
    rng = np.random.default_rng(12)
    b = Bus(L)
    w, g = breeze(rng, 300, 0.7, 12, 0.10)
    b.add(w, 0, -6)
    b.add(leaves(rng, g), 0, -19)
    b.add(brook(rng), 0, -7, width=0.8)
    s = Bus(L)
    for t, p, f in ((1.6, -0.55, 0.45), (9.4, 0.65, 0.75), (17.8, -0.35, 0.35), (25.6, 0.5, 0.8)):
        put(s, uguisu(rng), t, 2, p, f, rng)
    for t in (4.6, 6.2, 12.9, 14.6, 21.5, 23.1):
        put(s, tit(rng), t, -7, float(rng.uniform(-0.8, 0.8)), float(rng.uniform(0.3, 0.8)), rng)
    for t in rng.uniform(0, L - 2, 11):
        put(s, sparrow(rng), t, -9, float(rng.uniform(-0.9, 0.9)), float(rng.uniform(0.2, 0.9)), rng)
    for t in (3.0, 11.5, 19.7, 28.0):
        put(s, lark(rng), t, -15, float(rng.uniform(-0.5, 0.5)), 0.7, rng)
    b.add(reverb(s.x, make_ir(1.8, 33, 0.7, 0.02), 0.42), 0, 9)
    return b.x, -28


def summer():
    rng = np.random.default_rng(23)
    b = Bus(L)
    w, g = breeze(rng, 330, 0.8, 13, 0.11)
    b.add(w, 0, -3)
    b.add(leaves(rng, g), 0, -14)
    s = Bus(L)
    for f0, wd, bz, gg, p, far in ((4900, 0.16, 118, -10, -0.6, 0.5), (5600, 0.18, 131, -13, 0.7, 0.7), (4400, 0.14, 109, -15, 0.1, 0.9)):
        mono(s, cicada(rng, f0, wd, bz), gg, p, far)
    mono(s, minmin(rng, 4150), -9, 0.4, 0.6)
    for t in (5.0, 13.5, 22.0):
        put(s, sparrow(rng), t, -14, float(rng.uniform(-0.8, 0.8)), 0.6, rng)
    b.add(reverb(s.x, make_ir(1.5, 35, 0.6, 0.02), 0.35), 0, 2)
    return b.x, -29


def furin(rng, f0, hit):
    n = sec(2.6)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for r, a, d in ((1.0, 1.0, 0.62), (1.0043, 0.72, 0.55), (2.58, 0.34 * hit, 0.24), (2.594, 0.26 * hit, 0.20), (4.71, 0.20 * hit**2, 0.085), (6.9, 0.10 * hit**2, 0.045)):
        y += a * np.sin(2 * np.pi * f0 * r * t + rng.uniform(0, 6.3)) * np.exp(-t / (d * rng.uniform(0.9, 1.1)))
    tick = rng.standard_normal(n) * np.exp(-t / 0.0011)
    y = y * np.minimum(t / 0.0006, 1) + tick * 0.35 * hit
    return (y * np.minimum((t[-1] - t) / 0.2, 1)).astype(np.float32)


def eaves():
    x, rms = summer()
    rng = np.random.default_rng(52)
    s = Bus(L)
    f0 = 2790.0
    for t0, m in ((1.4, 4), (6.1, 2), (9.3, 6), (15.2, 3), (18.7, 5), (24.4, 2), (26.3, 4)):
        t = t0
        for i in range(m):
            h = float(np.clip(rng.uniform(0.45, 1.0) * (1 - 0.10 * i), 0.3, 1))
            y = furin(rng, f0 * rng.uniform(0.9985, 1.0015), h)
            put(s, y / np.abs(y).max(), t, -17 + 20 * np.log10(h), -0.22, 0.0, rng)
            t += float(rng.choice([0.13, 0.21, 0.34, 0.55])) * rng.uniform(0.85, 1.2)
    k = db(rms) / np.sqrt(np.mean(x**2))
    y = x * k + reverb(s.x, make_ir(1.1, 57, 0.5, 0.01), 0.18) * db(-2)
    return y / k, rms


def autumn():
    rng = np.random.default_rng(34)
    b = Bus(L)
    w, g = breeze(rng, 260, 0.7, 13, 0.09)
    b.add(w, 0, -5)
    b.add(leaves(rng, g, 1500, 6000), 0, -17)
    s = Bus(L)
    for f0, per, gg, p, far in ((4180, 0.92, -11, -0.7, 0.3), (4330, 1.04, -15, 0.55, 0.6), (4060, 0.86, -18, 0.1, 0.9)):
        mono(s, suzu(rng, f0, per, rng.uniform(0, 5)), gg, p, far)
    for f0, gap, gg, p, far in ((3520, 0.9, -12, 0.75, 0.3), (3380, 1.3, -15, -0.35, 0.6), (3650, 1.1, -18, 0.25, 0.9)):
        mono(s, koro(rng, f0, gap), gg, p, far)
    mono(s, kane(rng, 5150, 0.62), -17, -0.15, 0.4)
    b.add(reverb(s.x, make_ir(1.6, 37, 0.6, 0.02), 0.35), 0, 4)
    return b.x, -29


def night():
    rng = np.random.default_rng(45)
    b = Bus(L)
    w, _ = breeze(rng, 230, 0.6, 12, 0.08)
    b.add(w, 0, -8)
    b.add(brook(rng, 40, 380, 1700, 0.25), 0, -16, width=0.8)
    s = Bus(L)
    for i in range(15):
        far = float(rng.uniform(0.35, 1.0))
        mono(s, frog(rng, rng.uniform(1050, 1500), rng.uniform(0.24, 0.36), (5, 22)), -11 - 8 * far, float(rng.uniform(-0.95, 0.95)), far)
    for f0, gap, gg, p, far in ((3450, 1.2, -19, -0.6, 0.5), (3600, 1.5, -21, 0.5, 0.8)):
        mono(s, koro(rng, f0, gap), gg, p, far)
    b.add(reverb(s.x, make_ir(1.9, 39, 0.5, 0.02), 0.45), 0, 2)
    return b.x, -29


def city():
    rng = np.random.default_rng(56)
    n = sec(L)
    b = Bus(L)
    b.add(unit(bp(noise(n, rng), 45, 260, 1) * np.clip(1 + 0.35 * smooth_noise(n, 0.5, rng, 2), 0.2, None)), 0, 0)
    b.add(unit(bp(noise(n, rng), 300, 1400, 1) * np.clip(1 + 0.4 * smooth_noise(n, 0.35, rng, 2), 0.15, None)), 0, -11, width=1.3)
    for t in np.sort(rng.uniform(-1, L - 1, 26)):
        d = rng.uniform(2.2, 4.6)
        k = sec(d)
        fc = rng.uniform(420, 1100)
        y = tv_band(noise(k, rng), lambda tt: fc * 2 ** (0.5 - 0.9 * tt / d), 0.9)
        y = unit(y) * (np.sin(np.linspace(0, np.pi, k)) ** 2.4)[:, None]
        p0 = rng.choice([-1, 1]) * rng.uniform(0.3, 0.9)
        pan = np.linspace(p0, -p0, k)
        y = y * np.stack([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)], 1).astype(np.float32)
        b.add(y, t, float(rng.uniform(-14, -7)))
    for t, f0, p in ((7.5, 415, 0.6), (19.2, 370, -0.7)):
        k = sec(0.55)
        y = tone(np.full(k, f0), np.sin(np.linspace(0, np.pi, k)) ** 0.35, 0.4) + tone(np.full(k, f0 * 1.26), np.sin(np.linspace(0, np.pi, k)) ** 0.35, 0.4)
        b.add(lp(np.stack([y, y], 1), 1100, 2), t, -27, pan=p)
    return reverb(b.x, make_ir(2.6, 41, 0.3, 0.03), 0.5), -28


def sky():
    rng = np.random.default_rng(67)
    n = sec(L)
    t = np.arange(n) / SR
    b = Bus(L)
    w, _ = breeze(rng, 420, 0.6, 10, 0.07, 0.9, 0.05, 2.2)
    b.add(w, 0, 0, width=1.3)
    b.add(unit(lp(noise(n, rng), 110)), 0, -7)
    for f0, gg in ((55.0, -9), (82.5, -13), (110.0, -14), (165.0, -20), (220.0, -25)):
        for s, p in ((-0.11, -0.7), (0.13, 0.7)):
            y = tone(np.full(n, f0 + s), 0.65 + 0.35 * np.sin(2 * np.pi * t * rng.uniform(0.05, 0.12) + rng.uniform(0, 6)), 0.10)
            b.add(np.stack([y, y], 1), 0, gg, pan=p)
    return reverb(b.x, make_ir(3.4, 43, 0.4, 0.03), 0.4), -29


def lake():
    rng = np.random.default_rng(78)
    n = sec(L)
    b = Bus(L)
    w, _ = breeze(rng, 240, 0.6, 12, 0.07)
    b.add(w, 0, -7)
    b.add(brook(rng, 9, 260, 900, 0.0), 0, -13, width=1.2)
    lap = unit(bp(noise(n, rng), 180, 900, 1)) * (sway(n, 0.28, rng) ** 3)[:, None]
    b.add(lap, 0, -9, width=1.3)
    s = Bus(L)
    for f0, per, gg, p in ((4180, 1.10, -21, -0.8), (4010, 0.97, -24, 0.7)):
        mono(s, suzu(rng, f0, per, rng.uniform(0, 5)), gg, p, 0.9)
    air = tv_band(noise(n, rng), lambda tt: 2400 + 700 * np.sin(2 * np.pi * tt / 14), 0.35)
    s.add(unit(air) * (0.3 + 0.7 * sway(n, 0.12, rng))[:, None], 0, -36, width=1.6)
    b.add(reverb(s.x, make_ir(3.2, 45, 0.8, 0.03), 0.8), 0, 3)
    return reverb(b.x, make_ir(2.8, 46, 0.5, 0.02), 0.3), -31


def fire():
    rng = np.random.default_rng(89)
    n = sec(L)
    b = Bus(L)
    b.add(unit(lp(noise(n, rng), 95, 3) * np.clip(1 + 0.6 * smooth_noise(n, 0.7, rng, 2), 0.1, None)), 0, 0)
    w, _ = breeze(rng, 380, 0.9, 10, 0.16)
    b.add(w, 0, -3)
    roar = unit(bp(noise(n, rng), 120, 900, 1) * np.clip(1 + 0.8 * smooth_noise(n, 8, rng, 2), 0.05, None))
    b.add(roar, 0, -7)
    c = np.zeros((n, 2), np.float32)
    for t in rng.uniform(0, L - 0.1, int(26 * L)):
        k = sec(rng.uniform(0.002, 0.014))
        i = sec(t)
        p = (float(np.clip(rng.normal(0, 0.55), -1, 1)) + 1) * np.pi / 4
        y = rng.standard_normal(k) * np.exp(-np.arange(k) / (k * 0.22)) * db(rng.normal(0, 7))
        c[i : i + k] += np.stack([y * np.cos(p), y * np.sin(p)], 1)
    b.add(unit(bp(c, 900, 7000)), 0, -10)
    for t in (4.0, 11.3, 17.6, 24.9):
        k = sec(3.4)
        y = unit(lp(noise(k, rng), rng.uniform(130, 260), 3)) * curve(k, [(0, -30), (0.05, 0), (0.5, -6), (1.6, -18), (3.4, -50)])[:, None]
        b.add(y, t, -3, pan=float(rng.uniform(-0.6, 0.6)))
    return reverb(b.x, make_ir(2.6, 47, 0.25, 0.03), 0.4), -25


def room():
    rng = np.random.default_rng(90)
    n = sec(L)
    t = np.arange(n) / SR
    b = Bus(L)
    w, _ = breeze(rng, 170, 0.6, 9, 0.09, 0.8)
    b.add(lp(w, 420), 0, 0)
    b.add(unit(bp(noise(n, rng), 90, 700, 1)), 0, -9)
    for f0, gg in ((60, -20), (120, -23), (240, -33)):
        y = tone(np.full(n, float(f0)), 0.9 + 0.1 * np.sin(2 * np.pi * 0.2 * t), 0.0)
        b.add(np.stack([y, y], 1), 0, gg)
    return b.x, -33


AMB = {f.__name__: f for f in (snow, spring, summer, eaves, autumn, night, city, sky, lake, fire, room)}


def ring(x):
    n, m = sec(D), sec(X)
    y = x[:n].copy()
    w = np.sin(np.linspace(0, np.pi / 2, m))[:, None]
    y[:m] = y[:m] * w + x[n : n + m] * np.sqrt(1 - w**2)
    return y


def main(names):
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(BUILD, exist_ok=True)
    for nm in names:
        x, rms = AMB[nm]()
        y = ring(hp(x[: sec(L)], 35, 2))
        y = y * db(rms) / np.sqrt(np.mean(y**2))
        pk = true_peak(y)
        if pk > db(-3):
            y = np.tanh(y / db(-3)) * db(-3)
        z = np.concatenate([y, y[: sec(WRAP)]]).astype(np.float32)
        wav = os.path.join(BUILD, nm + ".wav")
        sf.write(wav, z, SR, subtype="FLOAT")
        for ext, args in (("ogg", ["-c:a", "libvorbis", "-q:a", "3"]), ("mp3", ["-c:a", "libmp3lame", "-b:a", "112k"])):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-ar", str(SR), "-ac", "2", *args, os.path.join(OUT, f"{nm}.{ext}")], check=True)
        q = decode(os.path.join(OUT, nm + ".ogg"))
        seam = float(np.abs(y[0] - y[-1]).max() / (np.abs(np.diff(y, axis=0)).max() + 1e-9))
        print(json.dumps({"name": nm, "sec": round(len(q) / SR, 3), "rms": round(float(20 * np.log10(np.sqrt(np.mean(y**2)))), 1), "peak": round(float(20 * np.log10(np.abs(y).max())), 1), "seam": round(seam, 2), "kB": [os.path.getsize(os.path.join(OUT, f"{nm}.{e}")) // 1024 for e in ("ogg", "mp3")]}), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or list(AMB))
