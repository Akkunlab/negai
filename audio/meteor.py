import json
import os
import re
import subprocess

import numpy as np
import soundfile as sf

from sfx import SR, analyze, db, export, limiter, sec

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "meteor")
HIT = 2.4
LENGTH = 12.4
ONSET = 0.655
LEAD = 0.012
LOUDNESS = -12.7


def load(name):
    x, sr = sf.read(os.path.join(SRC, name + ".wav"), always_2d=True)
    assert sr == SR and x.shape[1] == 2
    return x


def shape(x, gain):
    f = np.fft.rfftfreq(len(x), 1 / SR)[:, None] + 1e-9
    return np.fft.irfft(np.fft.rfft(x, axis=0) * gain(f), len(x), axis=0)


def band(x, lo=None, hi=None):
    y = shape(x, lambda f: 1 / np.sqrt(1 + (lo / f) ** 4)) if lo else x
    return shape(y, lambda f: 1 / np.sqrt(1 + (f / hi) ** 4)) if hi else y


def lift(x, fc, gain_db):
    return shape(x, lambda f: 1 + (db(gain_db) - 1) * (f / fc) ** 2 / (1 + (f / fc) ** 2))


def norm(x, peak_db):
    return x * db(peak_db) / np.abs(x).max()


def env(x, pts):
    t, g = zip(*pts)
    return x * db(np.interp(np.arange(len(x)) / SR, t, g))[:, None]


def put(bus, x, at):
    i = sec(at)
    x = x[max(0, -i): len(bus) - i]
    i = max(0, i)
    bus[i: i + len(x)] += x


def falling():
    x = lift(load("roar")[sec(2.2): sec(4.95)], 500, 13)
    x = env(norm(x, 1), [(0, -50), (0.15, -11), (0.8, -7.44), (1.6, -3.6), (2.2, -1), (2.42, 0), (2.75, -40)])
    bus = np.zeros((sec(LENGTH), 2))
    put(bus, x + np.tanh(3 * band(x, 250, 5000)) / 6, 0)
    return bus


def landing():
    bus = np.zeros((sec(LENGTH), 2))
    x = norm(lift(load("blast"), 450, 6), -2)
    x += 1.6 * np.tanh(7 * band(x, 180)) / 7
    x[: sec(ONSET - LEAD)] = 0
    put(bus, x, HIT - ONSET)
    for late, g, hi, left, right in [(0.62, -13, 1400, 0.7, 1.2), (1.15, -17, 900, 1.2, 0.7), (1.95, -21, 600, 0.7, 1.2)]:
        put(bus, band(x, 60, hi) * db(g) * np.array([left, right]), HIT - ONSET + late)
    x = norm(lift(load("slide"), 500, 8), -6)
    put(bus, env(x, [(0, -60), (0.45, -30), (0.75, -4), (1.6, -3), (4, -5), (7, -8), (10.6, -14), (11, -60)]), HIT - 0.35)
    x = norm(lift(band(load("thunder"), None, 1500), 350, 8), -4)
    put(bus, env(x, [(0, -60), (0.35, -3), (5, 0), (9, -3), (10, -60)]), HIT + 0.4)
    bus[-sec(1.6):] *= np.linspace(1, 0, sec(1.6))[:, None] ** 1.5
    return bus


def loudness(x):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "ebur128", "-f", "null", "-"],
                         input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stderr.decode()
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", out)[-1])


def main():
    near, far = band(falling(), 24), band(landing(), 24)
    top = np.abs(near + far).max()
    near, far = (np.tanh(1.5 * db(-1) * x / top) for x in (near, far))
    gain = 1.0
    for _ in range(4):
        a, b = limiter(near * gain, -1.5), limiter(far * gain, -1.5)
        gain *= db(LOUDNESS - loudness(a + b))
    parts = {"approach": a[: sec(HIT + 0.35)], "impact": b[sec(HIT - LEAD):]}
    for name, x in parts.items():
        r = analyze(name, x)
        r["files"] = export(name, x)
        print(json.dumps(r, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
