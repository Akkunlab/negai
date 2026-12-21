import glob
import math
import os
import re
import subprocess
from fractions import Fraction

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d

SR = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
BUILD = os.path.join(HERE, "build")
OUT = os.path.abspath(os.path.join(HERE, "..", "web", "public", "audio", "bgm"))

PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6,
      "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def db(x):
    return 10 ** (x / 20.0)


def nm(s):
    m = re.match(r"^([A-G][#b]?)(-?\d)$", s)
    return PC[m.group(1)] + 12 * (int(m.group(2)) + 1)


_raw = {}


def load(path):
    if path in _raw:
        return _raw[path]
    x, sr = sf.read(path, always_2d=True, dtype="float32")
    x = np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x[:, :2]
    if sr != SR:
        f = Fraction(SR, sr).limit_denominator(1000)
        x = signal.resample_poly(x, f.numerator, f.denominator, axis=0).astype(np.float32)
    env = np.abs(x).max(1)
    idx = int(np.argmax(env > env.max() * db(-45)))
    x = np.ascontiguousarray(x[max(0, idx - int(0.003 * SR)):])
    _raw[path] = x
    return x


_shift = {}


def shifted(path, semis):
    key = (path, int(round(semis * 100)))
    if key in _shift:
        return _shift[key]
    x = load(path)
    if abs(semis) < 1e-4:
        y = x
    else:
        f = Fraction(2 ** (-semis / 12.0)).limit_denominator(500)
        y = signal.resample_poly(x, f.numerator, f.denominator, axis=0).astype(np.float32)
    _shift[key] = y
    return y


def extend_loop(x, need, xf=0.3, a=0.3, b=0.75):
    n = len(x)
    if n >= need:
        return x
    X = int(xf * SR)
    ls, le = int(n * a), int(n * b)
    seg = x[ls:le].copy()
    fi = np.sin(np.linspace(0, np.pi / 2, X))[:, None].astype(np.float32)
    fo = np.cos(np.linspace(0, np.pi / 2, X))[:, None].astype(np.float32)
    seg[:X] *= fi
    seg[-X:] *= fo
    out = np.zeros((need + len(seg) + X, 2), np.float32)
    head = x[:le].copy()
    head[-X:] *= fo
    out[:le] += head
    pos = le - X
    while pos < need:
        out[pos:pos + len(seg)] += seg
        pos += len(seg) - X
    return out[:need]


class Sampler:
    def __init__(self, paths, parse, release=0.4, loop=False, gain=1.0, vel_range=18.0, seed=0, max_shift=4, normalize=True, rr=False, layer_step=10.0):
        self.rr = rr
        self.regions = []
        for p in paths:
            r = parse(p)
            if r is not None:
                self.regions.append((r[0], r[1], p))
        assert self.regions, "no samples"
        self.layers = sorted(set(r[1] for r in self.regions))
        self.release = release
        self.loop = loop
        self.gain = gain
        self.vel_range = vel_range
        self.rng = np.random.default_rng(seed)
        self.max_shift = max_shift
        self.norm = {}
        if normalize:
            base = None
            nl = len(self.layers)
            for i, lay in enumerate(self.layers):
                ps = [r[2] for r in self.regions if r[1] == lay]
                lv = {}
                for q in ps:
                    x = load(q)
                    seg = x[int(0.1 * SR): int(1.2 * SR)]
                    lv[q] = 10 * np.log10(np.mean(seg ** 2) + 1e-12)
                med = float(np.median(list(lv.values())))
                if base is None:
                    base = med
                target = base + (layer_step * i / (nl - 1) if nl > 1 else 0.0)
                for q, v in lv.items():
                    self.norm[q] = db(float(np.clip(target - v, -30, 12)))

    def pick(self, midi, vel):
        li = min(len(self.layers) - 1, max(0, int(vel * len(self.layers))))
        for k in [0, -1, 1, -2, 2, -3, 3, -4, 4, -5, 5]:
            j = li + k
            if j < 0 or j >= len(self.layers):
                continue
            c = [r for r in self.regions if r[1] == self.layers[j]]
            d = min(abs(midi - r[0]) for r in c)
            if d <= self.max_shift:
                best = sorted([r for r in c if abs(midi - r[0]) == d], key=lambda r: (r[0], r[2]))
                return best[self.rng.integers(len(best))] if self.rr else best[0]
        d = min(abs(midi - r[0]) for r in self.regions)
        best = [r for r in self.regions if abs(midi - r[0]) == d]
        return best[0]

    def render(self, midi, vel, dur, attack=0.0, release=None, swell=0.0, offset=0.0, layer_vel=None):
        root, _, path = self.pick(midi, vel if layer_vel is None else layer_vel)
        x = shifted(path, midi - root)
        rel = self.release if release is None else release
        off = int(offset * SR)
        need = int((dur + rel) * SR) + off
        if self.loop and len(x) < need:
            x = extend_loop(x, need)
        y = x[off:need].copy()
        n = len(y)
        if n == 0:
            return y
        n_on = min(n, int(dur * SR))
        if attack > 0:
            a = min(n, int(attack * SR))
            y[:a] *= (np.sin(np.linspace(0, np.pi / 2, a)) ** 2)[:, None]
        if swell != 0 and n_on > 0:
            t = np.linspace(0, 1, n_on)
            y[:n_on] *= (1 + swell * np.sin(np.pi * t) - swell * 0.3 * t)[:, None]
        if n_on < n:
            m = n - n_on
            y[n_on:] *= np.exp(-np.arange(m) / SR * 6.9 / max(rel, 0.01))[:, None]
            k = min(m, int(0.004 * SR))
            y[-k:] *= np.linspace(1, 0, k)[:, None]
        return y * (self.gain * self.norm.get(path, 1.0) * db((vel - 1.0) * self.vel_range))


def glob_wavs(*parts):
    return sorted(glob.glob(os.path.join(SRC, *parts, "*.wav")))


def parse_named(offset, layer_re=None, layer_map=None):
    def f(p):
        b = os.path.basename(p)
        m = re.search(r"_([A-G]#?)(-?\d)(?=_|\.)", b)
        if not m:
            return None
        midi = PC[m.group(1)] + 12 * (int(m.group(2)) + 1) + offset
        layer = 0
        if layer_re:
            mm = re.search(layer_re, b)
            if mm:
                v = mm.group(1)
                layer = layer_map[v] if layer_map else int(v)
        return midi, layer
    return f


def lib():
    L = {}
    sal = glob.glob(os.path.join(SRC, "salamander", "**", "44.1khz16bit", "*.wav"), recursive=True)

    def psal(p):
        m = re.match(r"^([A-G]#?)(\d)v(\d+)\.wav$", os.path.basename(p))
        if not m:
            return None
        return PC[m.group(1)] + 12 * (int(m.group(2)) + 1), int(m.group(3))
    L["piano"] = lambda seed=1: PianoSampler(seed=seed)
    V = ("vsco2ce", "Strings")
    L["violins"] = lambda seed=2: Sampler(glob_wavs(*V, "Violin Section", "susVib"), parse_named(12, r"_v(\d)"), release=0.9, loop=True, vel_range=14, seed=seed)
    L["violas"] = lambda seed=3: Sampler(glob_wavs(*V, "Viola Section", "susvib"), parse_named(12, r"_v(\d)"), release=0.9, loop=True, vel_range=14, seed=seed)
    L["celli"] = lambda seed=4: Sampler(glob_wavs(*V, "Cello Section", "susvib"), parse_named(12, r"_v(\d)"), release=1.0, loop=True, vel_range=14, seed=seed)
    L["cello_trem"] = lambda seed=5: Sampler(glob_wavs(*V, "Cello Section", "trem"), parse_named(12, r"_v(\d)"), release=0.8, loop=True, vel_range=14, seed=seed)
    L["bass"] = lambda seed=6: Sampler(glob_wavs(*V, "Solo Contrabass", "SusNV"), parse_named(12, r"_v(\d)"), release=1.0, loop=True, vel_range=14, seed=seed)
    L["harp"] = lambda seed=7: Sampler(glob_wavs(*V, "Harp"), parse_named(0), release=1.5, vel_range=12, seed=seed)
    L["flute"] = lambda seed=8: Sampler(glob_wavs("vsco2ce", "Woodwinds", "Flute", "susvib"), parse_named(12), release=0.5, loop=True, vel_range=10, seed=seed)
    A = ("vcsl", "Aerophones", "Edge-blown Aerophones")
    L["recorder"] = lambda seed=9: Sampler(glob_wavs(*A, "Baroque Tenor Recorder", "SusVib") + glob_wavs(*A, "Baroque Tenor Recorder", "Sustain"),
                                           lambda p: (parse_named(12)(p)[0], 0 if "SusVib" in p else 1), release=0.25, loop=True, vel_range=8, seed=seed, layer_step=0.0)
    I = ("vcsl", "Idiophones", "Struck Idiophones")
    L["chimes"] = lambda seed=10: Sampler(glob_wavs(*I, "Hand Chimes"), parse_named(12), release=2.5, vel_range=14, seed=seed)
    L["vibes_bowed"] = lambda seed=11: Sampler(glob_wavs(*I, "Vibraphone", "Bowed"), parse_named(12), release=1.5, loop=True, vel_range=10, seed=seed, max_shift=7)
    L["vibes"] = lambda seed=12: Sampler(glob_wavs(*I, "Vibraphone", "Soft Mallets"), parse_named(12, r"_v(\d)"), release=1.2, vel_range=12, seed=seed)
    L["glock"] = lambda seed=13: Sampler(glob_wavs(*I, "Glockenspiel"), parse_named(12, r"glock_(soft|medium|loud)", {"soft": 0, "medium": 1, "loud": 2}), release=1.0, vel_range=10, seed=seed, max_shift=7)
    L["tubular"] = lambda seed=14: Sampler(glob_wavs(*I, "Tubular Bells 2"), parse_named(0, r"_v(\d)"), release=3.0, vel_range=12, seed=seed)
    M = ("vcsl", "Membranophones", "Struck Membranophones")
    bd = glob_wavs(*M, "Bass Drum 2")
    L["bassdrum"] = {k: [p for p in bd if os.path.basename(p).startswith("bassdrum_hit_" + k)] for k in ["pp", "mp", "mf", "f"]}
    L["timpani"] = glob_wavs(*M, "Timpani 1", "Hit")
    return L


class PianoSampler(Sampler):
    def __init__(self, seed=1, release=0.32, vel_range=6.0):
        base = glob.glob(os.path.join(SRC, "salamander", "x", "*", "SalamanderGrandPianoV3Retuned.sfz"))[0]
        d = os.path.dirname(base)
        self.zones = []
        for line in open(base, encoding="utf-8", errors="replace"):
            if not line.startswith("<region>"):
                continue
            kv = dict(re.findall(r"(\w+)=(\S+)", line))
            smp = kv.get("sample", "").replace("\\", "/")
            mm = re.search(r"(?:^|/)([A-G]#?)(\d+)v\d+\.wav$", smp)
            if not mm:
                continue
            kv.setdefault("pitch_keycenter", str(PC[mm.group(1)] + 12 * (int(mm.group(2)) + 1)))
            self.zones.append((int(kv["lokey"]), int(kv["hikey"]), int(kv.get("lovel", 1)), int(kv.get("hivel", 127)),
                               int(kv["pitch_keycenter"]) - float(kv.get("tune", 0)) / 100.0, os.path.join(d, smp)))
        self.regions = [(z[4], 0, z[5]) for z in self.zones]
        self.layers = [0]
        self.release = release
        self.loop = False
        self.gain = 1.0
        self.vel_range = vel_range
        self.rng = np.random.default_rng(seed)
        self.max_shift = 2
        self.norm = {}
        self.rr = False

    def pick(self, midi, vel):
        v = int(np.clip(round(vel * 127), 1, 127))
        for lo, hi, lv, hv, root, p in self.zones:
            if lo <= midi <= hi and lv <= v <= hv:
                return root, 0, p
        c = [z for z in self.zones if z[0] <= midi <= z[1]]
        z = min(c, key=lambda z: min(abs(v - z[2]), abs(v - z[3])))
        return z[4], 0, z[5]


def m2f(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


_tables = {}


def table(kind, kmax):
    key = (kind, kmax)
    if key in _tables:
        return _tables[key]
    N = 4096
    t = np.arange(N) / N
    y = np.zeros(N)
    for k in range(1, kmax + 1):
        if kind == "saw":
            y += np.sin(2 * np.pi * k * t) / k
        elif kind == "tri" and k % 2 == 1:
            y += ((-1) ** ((k - 1) // 2)) * np.sin(2 * np.pi * k * t) / k ** 2
        elif kind == "sq" and k % 2 == 1:
            y += np.sin(2 * np.pi * k * t) / k
    y /= np.abs(y).max()
    y = np.append(y, y[0])
    _tables[key] = y
    return y


def wt(f, n, kind="saw", fmax=8000, ph0=0.0):
    f = np.broadcast_to(np.asarray(f, dtype=np.float64), (n,))
    kmax = max(1, int(fmax / max(1.0, float(np.max(f)))))
    tb = table(kind, min(kmax, 64))
    ph = (ph0 + np.cumsum(f) / SR) % 1.0
    return np.interp(ph * 4096, np.arange(4097), tb)


def adsr(n, a, r, n_on):
    e = np.ones(n)
    A = min(n, int(a * SR))
    if A > 0:
        e[:A] = np.sin(np.linspace(0, np.pi / 2, A)) ** 2
    if n_on < n:
        m = n - n_on
        e[n_on:] *= np.exp(-np.arange(m) / SR * 6.9 / max(r, 0.01))
    return e


def synth_pad(m, dur, vel=0.5, attack=1.5, release=2.5, detune=9, bright=2500, kind="saw", seed=0):
    rng = np.random.default_rng(seed + int(m * 7))
    n = int((dur + release) * SR)
    n_on = int(dur * SR)
    f0 = m2f(m)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for ch in range(2):
        for d in (-detune, 0, detune):
            dd = d + rng.normal(0, 2)
            lfo = 1 + 0.0015 * np.sin(2 * np.pi * rng.uniform(0.15, 0.4) * t + rng.uniform(0, 6.28))
            out[:, ch] += wt(f0 * 2 ** (dd / 1200) * lfo, n, kind, fmax=bright * 3, ph0=rng.random())
    sos = signal.butter(2, bright, "lowpass", fs=SR, output="sos")
    out = signal.sosfilt(sos, out, axis=0)
    out *= adsr(n, attack, release, n_on)[:, None] / 3.0
    return (out * vel).astype(np.float32)


def synth_pluck(m, dur, vel=0.5, decay=0.3, index=1.5, ratio=2.0, bright=1.0, release=0.08):
    n = int((dur + release + decay * 3) * SR)
    t = np.arange(n) / SR
    f = m2f(m)
    env = np.exp(-t / decay)
    ienv = index * np.exp(-t / (decay * 0.35)) * bright
    y = np.sin(2 * np.pi * f * t + ienv * np.sin(2 * np.pi * f * ratio * t))
    y += 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / (decay * 0.5))
    n_on = int(dur * SR)
    if n_on < n:
        env[n_on:] *= np.exp(-np.arange(n - n_on) / SR * 6.9 / release)
    a = int(0.002 * SR)
    env[:a] *= np.linspace(0, 1, a)
    y = y * env * vel
    return np.stack([y, y], 1).astype(np.float32)


def synth_bell(m, dur, vel=0.5, decay=2.5, ratio=3.5, index=2.0, release=1.5):
    n = int((dur + release + 1.0) * SR)
    t = np.arange(n) / SR
    f = m2f(m)
    env = np.exp(-t / decay)
    ienv = index * np.exp(-t / (decay * 0.3))
    y = np.sin(2 * np.pi * f * t + ienv * np.sin(2 * np.pi * f * ratio * t))
    y += 0.3 * np.sin(2 * np.pi * f * 2.0 * t + 0.5 * ienv * np.sin(2 * np.pi * f * 1.0 * t)) * np.exp(-t / (decay * 0.6))
    n_on = int(dur * SR)
    if n_on < n:
        env[n_on:] *= np.exp(-np.arange(n - n_on) / SR * 6.9 / release)
    a = int(0.003 * SR)
    env[:a] *= np.linspace(0, 1, a)
    y = y * env * vel
    return np.stack([y, y], 1).astype(np.float32)


def synth_sine(m, dur, vel=0.5, attack=0.02, release=0.3, vib=0.0, h2=0.0):
    n = int((dur + release) * SR)
    t = np.arange(n) / SR
    f = m2f(m) * (1 + vib * np.sin(2 * np.pi * 5.0 * t) * np.clip(t / 0.6, 0, 1))
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) + h2 * np.sin(2 * ph)
    y = y * adsr(n, attack, release, int(dur * SR)) * vel
    return np.stack([y, y], 1).astype(np.float32)


def noise_burst(dur=0.04, vel=0.3, lo=3000, hi=9000, seed=0):
    rng = np.random.default_rng(seed)
    n = int(dur * SR * 3)
    y = rng.standard_normal(n)
    sos = signal.butter(2, [lo, hi], "bandpass", fs=SR, output="sos")
    y = signal.sosfilt(sos, y) * np.exp(-np.arange(n) / SR / (dur * 0.4)) * vel
    return np.stack([y, y], 1).astype(np.float32)


def pingpong(x, delay_s, fb=0.35, mix=0.3, taps=8, loop=False):
    d = int(delay_s * SR)
    out = x.copy()
    for k in range(1, taps + 1):
        g = mix * fb ** (k - 1)
        sh = np.roll(x, d * k, axis=0) if loop else np.vstack([np.zeros((d * k, 2), np.float32), x[:-d * k]]) if d * k < len(x) else np.zeros_like(x)
        if k % 2 == 1:
            out[:, 0] += sh[:, 1] * g * 0.3
            out[:, 1] += sh[:, 0] * g
        else:
            out[:, 0] += sh[:, 0] * g
            out[:, 1] += sh[:, 1] * g * 0.3
    return out


class Tempo:
    def __init__(self, bpm, points=None, beats=400):
        pts = sorted(points or [(0, bpm)])
        if pts[0][0] > 0:
            pts = [(0, bpm)] + pts
        self.res = 96
        b = np.arange(beats * self.res + 1) / self.res
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bpm_at = np.interp(b, xs, ys)
        dt = 60.0 / bpm_at / self.res
        self.tab = np.concatenate([[0], np.cumsum(dt[:-1])])
        self.b = b

    def t(self, beat):
        return float(np.interp(beat, self.b, self.tab))


class Mix:
    def __init__(self, length_s, seed=0):
        self.n = int(length_s * SR)
        self.buses = {}
        self.rng = np.random.default_rng(seed)

    def bus(self, name):
        if name not in self.buses:
            self.buses[name] = np.zeros((self.n, 2), np.float32)
        return self.buses[name]

    def add(self, name, y, t, pan=0.0, gain=1.0):
        if y is None or len(y) == 0:
            return
        buf = self.bus(name)
        i = int(round(t * SR))
        if i < 0:
            y = y[-i:]
            i = 0
        j = min(self.n, i + len(y))
        if j <= i:
            return
        th = (pan + 1) * np.pi / 4
        g = np.array([np.cos(th), np.sin(th)], np.float32) * np.sqrt(2) * gain
        buf[i:j] += y[: j - i] * g


def make_ir(rt=3.0, pre=0.02, seed=0, hf=0.5, length=None):
    rng = np.random.default_rng(seed)
    n = int((length or rt * 1.4) * SR)
    t = np.arange(n) / SR
    bands = [(None, 400, rt * 1.1), (400, 2000, rt), (2000, 5000, rt * (0.5 + 0.4 * hf)), (5000, None, rt * (0.25 + 0.4 * hf))]
    out = np.zeros((n, 2))
    for ch in range(2):
        nz = rng.standard_normal(n)
        acc = np.zeros(n)
        for lo, hi, r in bands:
            if lo is None:
                sos = signal.butter(4, hi, "lowpass", fs=SR, output="sos")
            elif hi is None:
                sos = signal.butter(4, lo, "highpass", fs=SR, output="sos")
            else:
                sos = signal.butter(4, [lo, hi], "bandpass", fs=SR, output="sos")
            acc += signal.sosfilt(sos, nz) * 10 ** (-3 * t / r)
        out[:, ch] = acc
    out *= (1 - np.exp(-t / 0.02))[:, None]
    er = np.zeros((n, 2))
    for k in range(10):
        d = int(rng.uniform(0.008, 0.07) * SR)
        er[d, k % 2] += rng.uniform(0.3, 0.7) * (1 if rng.random() > 0.5 else -1)
    out = out / np.sqrt((out ** 2).sum(0)) + er * 0.08
    out = np.vstack([np.zeros((int(pre * SR), 2)), out])
    return out.astype(np.float32)


def convolve(x, ir):
    return np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], 1).astype(np.float32)


def biquad_peak(f0, gain_db, q):
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    b = [1 + al * A, -2 * np.cos(w), 1 - al * A]
    a = [1 + al / A, -2 * np.cos(w), 1 - al / A]
    return signal.tf2sos(np.array(b) / a[0], np.array(a) / a[0])


def biquad_shelf(f0, gain_db, high=True, s=0.8):
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / 2 * np.sqrt((A + 1 / A) * (1 / s - 1) + 2)
    c = np.cos(w)
    if high:
        b = [A * ((A + 1) + (A - 1) * c + 2 * np.sqrt(A) * al), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - 2 * np.sqrt(A) * al)]
        a = [(A + 1) - (A - 1) * c + 2 * np.sqrt(A) * al, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - 2 * np.sqrt(A) * al]
    else:
        b = [A * ((A + 1) - (A - 1) * c + 2 * np.sqrt(A) * al), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - 2 * np.sqrt(A) * al)]
        a = [(A + 1) + (A - 1) * c + 2 * np.sqrt(A) * al, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - 2 * np.sqrt(A) * al]
    return signal.tf2sos(np.array(b) / a[0], np.array(a) / a[0])


def filt(x, sos, loop=False):
    if not loop:
        return signal.sosfilt(sos, x, axis=0).astype(np.float32)
    w = min(len(x), 5 * SR)
    y = signal.sosfilt(sos, np.concatenate([x[-w:], x]), axis=0)
    return y[w:].astype(np.float32)


def lowpass(x, fc, order=2, loop=False):
    return filt(x, signal.butter(order, fc, "lowpass", fs=SR, output="sos"), loop)


def highpass(x, fc, order=2, loop=False):
    return filt(x, signal.butter(order, fc, "highpass", fs=SR, output="sos"), loop)


def render_mix(mix, sends, irs, loop_len=None, bus_gain=None, bus_fx=None):
    for c in getattr(mix, "ctxs", []):
        c.flush()
    total = np.zeros((mix.n, 2), np.float32)
    wet_in = {k: np.zeros((mix.n, 2), np.float32) for k in irs}
    for name, buf in mix.buses.items():
        g = (bus_gain or {}).get(name, 1.0)
        b = buf * g
        if bus_fx and name in bus_fx:
            b = bus_fx[name](b)
        total += b
        for rv, amt in sends.get(name, {}).items():
            wet_in[rv] += b * amt
    out_len = mix.n
    res = np.zeros((out_len + max(len(i) for i in irs.values()), 2), np.float32)
    res[:out_len] += total
    for k, ir in irs.items():
        if np.abs(wet_in[k]).max() > 0:
            w = convolve(wet_in[k], ir)
            res[: len(w)] += w
    if loop_len is not None:
        L = int(round(loop_len * SR))
        body = res[:L].copy()
        tail = res[L:]
        pos = 0
        while pos < len(tail):
            seg = tail[pos: pos + L]
            body[: len(seg)] += seg
            pos += L
        return body
    e = np.abs(res).max(1)
    thr = e.max() * db(-80)
    last = len(e) - int(np.argmax(e[::-1] > thr))
    return res[: min(len(res), last + int(0.05 * SR))]


def true_peak_db(x):
    up = signal.resample_poly(x, 4, 1, axis=0)
    return 20 * np.log10(np.abs(up).max() + 1e-12)


def lufs(x):
    m = pyln.Meter(SR)
    if len(x) < SR * 3:
        x = np.concatenate([x] * int(np.ceil(3 * SR / len(x))))
    return m.integrated_loudness(x.astype(np.float64))


def limiter(x, ceiling_db=-1.3, loop=False):
    c = db(ceiling_db)
    up = signal.resample_poly(x, 4, 1, axis=0)
    pk = np.abs(up).max(1)
    pk = pk[: (len(pk) // 4) * 4].reshape(-1, 4).max(1)
    pk = np.pad(pk, (0, max(0, len(x) - len(pk))), mode="edge")[: len(x)]
    g = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    mode = "wrap" if loop else "nearest"
    g = minimum_filter1d(g, size=int(0.03 * SR) * 2 + 1, mode=mode)
    g = uniform_filter1d(g, size=int(0.02 * SR), mode=mode)
    g = minimum_filter1d(g, size=int(0.01 * SR) * 2 + 1, mode=mode)
    g = uniform_filter1d(g, size=int(0.008 * SR), mode=mode)
    return (x * g[:, None]).astype(np.float32), float(g.min())


def master(x, loop=False, target=-18.0, ceiling=-1.0, voice_dip=-2.0, fade_end=None):
    x = highpass(x, 32, 2, loop)
    x = filt(x, biquad_peak(2600, voice_dip, 0.8), loop)
    x = filt(x, biquad_peak(300, -1.0, 0.9), loop)
    x = lowpass(x, 15500, 2, loop)
    if fade_end:
        k = int(fade_end * SR)
        x[-k:] *= np.linspace(1, 0, k)[:, None] ** 2
    gr = 1.0
    for _ in range(4):
        L = lufs(x)
        x = x * db(target - L)
        tp = true_peak_db(x)
        if tp <= ceiling - 0.05:
            break
        x, gr = limiter(x, ceiling - 0.35, loop)
    if not loop:
        k = int(0.003 * SR)
        x[:k] *= np.linspace(0, 1, k)[:, None]
    return x.astype(np.float32), {"lufs": lufs(x), "tp": true_peak_db(x), "min_gain": gr}


def export(name, x, loop):
    os.makedirs(BUILD, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(BUILD, name + ".wav")
    sf.write(wav, x, SR, subtype="FLOAT")
    meta = ["-metadata", "LOOPSTART=0", "-metadata", f"LOOPLENGTH={len(x)}"] if loop else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-c:a", "libvorbis", "-q:a", "5", *meta, os.path.join(OUT, name + ".ogg")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-c:a", "libmp3lame", "-q:a", "2", os.path.join(OUT, name + ".mp3")], check=True)
    return wav


QUAL = {"": [0, 4, 7], "m": [0, 3, 7], "7": [0, 4, 7, 10], "m7": [0, 3, 7, 10], "maj7": [0, 4, 7, 11],
        "add9": [0, 4, 7, 14], "madd9": [0, 3, 7, 14], "sus4": [0, 5, 7], "7sus4": [0, 5, 7, 10], "sus2": [0, 2, 7],
        "m6": [0, 3, 7, 9], "6": [0, 4, 7, 9], "m7b5": [0, 3, 6, 10], "maj9": [0, 4, 7, 11, 14], "m9": [0, 3, 7, 10, 14],
        "maj7#11": [0, 4, 7, 11, 18], "dim": [0, 3, 6], "6add9": [0, 4, 7, 9, 14], "m11": [0, 3, 7, 10, 17], "5": [0, 7]}


def chord(sym):
    main, _, bass = sym.partition("/")
    m = re.match(r"^([A-G][#b]?)(.*)$", main)
    root = PC[m.group(1)]
    iv = QUAL[m.group(2)]
    bpc = PC[bass] if bass else root
    return root, bpc, iv


def tones(sym, lo, hi):
    root, _, iv = chord(sym)
    pcs = set((root + i) % 12 for i in iv)
    return [m for m in range(lo, hi + 1) if m % 12 in pcs]


def bass_note(sym, lo=36):
    _, b, _ = chord(sym)
    m = lo + ((b - lo) % 12)
    return m


def spread(sym, lo, n_low=None):
    root, b, iv = chord(sym)
    bass = bass_note(sym, lo)
    out = [bass]
    for i in iv:
        p = root + i
        m = bass + ((p - bass) % 12)
        if m == bass:
            m += 12
        while m < bass + 7:
            m += 12
        out.append(m)
    return sorted(set(out))
