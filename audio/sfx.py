import json
import os
import subprocess
import sys
from fractions import Fraction

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
VCSL = os.path.join(HERE, "src", "vcsl")
VSCO = os.path.join(HERE, "src", "vsco2ce")
BUILD = os.path.join(HERE, "build", "sfx")
OUT = os.path.abspath(os.path.join(HERE, "..", "web", "public", "audio", "sfx"))
PREVIEW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build", "sfx", "preview.wav")

ID = "Idiophones/Struck Idiophones"
MB = "Membranophones/Struck Membranophones"
S = {
    "bd_ff": f"{MB}/Bass Drum 2/bassdrum_hit_ff.wav",
    "bd_f": f"{MB}/Bass Drum 2/bassdrum_hit_f.wav",
    "bd_mf": f"{MB}/Bass Drum 2/bassdrum_hit_mf1.wav",
    "bd_roll": f"{MB}/Bass Drum 2/bassdrum_roll_ff.wav",
    "bd_roll_mf": f"{MB}/Bass Drum 2/bassdrum_roll_mf.wav",
    "bd_cresc": f"{MB}/Bass Drum 2/bassdrum_cresc_short.wav",
    "bd1_v7": f"{MB}/Bass Drum 1/BDrumNew_hit_v7_rr1_Sum.wav",
    "bd1_v5": f"{MB}/Bass Drum 1/BDrumNew_hit_v5_rr2_Sum.wav",
    "timp_hit": f"{MB}/Timpani 1/Hit/Timpani1_Hit_v4_rr1_Sum.wav",
    "timp_roll": f"{MB}/Timpani 1/Roll/Timpani1_Roll_v5_rr1_Sum.wav",
    "timp_roll2": f"{MB}/Timpani 1/Roll/Timpani2_Roll_v5_rr1_Sum.wav",
    "timp_roll3": f"{MB}/Timpani 1/Roll/Timpani3_Roll_v3_rr1_Sum.wav",
    "frame_mute": f"{MB}/Frame Drum/HDrumL_HitMuted_v3_rr1_Sum.wav",
    "frame_mute2": f"{MB}/Frame Drum/HDrumS_HitMuted_v3_rr2_Sum.wav",
    "ocean1": "Membranophones/Other Membranophones/Ocean Drum/OceanDrum_Sus_1_Mid.wav",
    "ocean2": "Membranophones/Other Membranophones/Ocean Drum/OceanDrum_Sus_2_Mid.wav",
    "gong_fff": f"{ID}/Gong 1/gong_fff.wav",
    "gong_f": f"{ID}/Gong 1/gong_f.wav",
    "gong_scrape": f"{ID}/Gong 1/gong_scrape_mf.wav",
    "crash_fff": f"{ID}/Clash Cymbals 2/cymbal_crash2_fff1.wav",
    "crash_fff2": f"{ID}/Clash Cymbals 2/cymbal_crash2_fff2.wav",
    "crash_short": f"{ID}/Clash Cymbals 1/cymbal_crash1_short1.wav",
    "cym_roll": f"{ID}/Suspended Cymbal 2/susCymb2_roll_fff1_nloop.wav",
    "cym_roll1": f"{ID}/Suspended Cymbal 1/susCymb1_roll_ff2_nloop.wav",
    "cym_cresc": f"{ID}/Suspended Cymbal 2/susCymb2_cresc_4s.wav",
    "cym_cresc7": f"{ID}/Suspended Cymbal 1/susCymb1_cresc_7.5s.wav",
    "cym_scrape": f"{ID}/Suspended Cymbal 1/susCymb1_scrape_1.wav",
    "cym_scrape2": f"{ID}/Suspended Cymbal 2/susCymb2_scrape_2.wav",
    "cym_bow": f"{ID}/Suspended Cymbal 1/susCymb1_bow_17.wav",
    "cym_bow2": f"{ID}/Suspended Cymbal 2/susCymb2_bowed_4.wav",
    "brake_bow1": f"{ID}/Brake Drum/BrakeDrum1_Bowed_rr2_Mid.wav",
    "brake_bow2": f"{ID}/Brake Drum/BrakeDrum2_Bowed_rr1_Mid.wav",
    "brake_ham": f"{ID}/Brake Drum/BrakeDrum1_Hammer_v3_rr1_Mid.wav",
    "brake_ham2": f"{ID}/Brake Drum/BrakeDrum2_Hammer3_v3_rr1_Mid.wav",
    "anvil": f"{ID}/Anvil/Anvil_Hit2_v3_rr1_Mid.wav",
    "anvil2": f"{ID}/Anvil/Anvil_Hit3_v2_rr1_Mid.wav",
    "slap": f"{ID}/Slapstick/slapstick_rr1.wav",
    "slap2": f"{ID}/Slapstick/slapstick_rr2.wav",
    "slap_q": f"{ID}/Slapstick/slapstick_quiet_rr1.wav",
    "claves": f"{ID}/Claves/Claves1_Hit_v3_rr1_Mid.wav",
    "claves2": f"{ID}/Claves/Claves2_Hit_v2_rr1_Mid.wav",
    "wood": f"{ID}/Woodblock/wood_click_f_rr1.wav",
    "wood_pp": f"{ID}/Woodblock/wood_click_pp_rr1.wav",
    "wood_pp2": f"{ID}/Woodblock/wood_click_pp_rr3.wav",
    "cabasa": f"{ID}/Cabasa/Cabasa1_Hit_rr1_Mid.wav",
    "cabasa_rub": f"{ID}/Cabasa/Cabasa1_Rub_v2_rr1_Mid.wav",
    "shaker": f"{ID}/Shaker, Large/LShaker_Hit_rr1_Mid.wav",
    "shaker2": f"{ID}/Shaker, Large/LShaker_Shake1D_rr2_Mid.wav",
    "guiro_slow": f"{ID}/Guiro/Guiro_Slow_rr2_Mid.wav",
    "guiro_med": f"{ID}/Guiro/Guiro_Med_rr1_Mid.wav",
    "guiro_fast": f"{ID}/Guiro/Guiro_Fast_rr1_Mid.wav",
    "ratchet_slow": f"{ID}/Ratchet/Ratchet2_Slow_rr1_Mid.wav",
    "ratchet_fast": f"{ID}/Ratchet/Ratchet1_Fast_rr1_Mid.wav",
    "vibraslap": f"{ID}/Vibraslap/Legacy/vibraslap_rr2.wav",
    "marktree_asc": f"{ID}/Mark Trees/Legacy/windchimes_asc1.wav",
    "marktree_rand": f"{ID}/Mark Trees/Legacy/windchimes_random.wav",
    "belltree": f"{ID}/Bell Tree/Stroke/BellTree_Stroke_3_Mid.wav",
    "fing_cym": f"{ID}/Finger Cymbals/Fing_Cymb.wav",
    "chime_C6": f"{ID}/Hand Chimes/sus_C6_r01_main.wav",
    "chime_A4": f"{ID}/Hand Chimes/sus_A4_r01_main.wav",
    "chime_As5": f"{ID}/Hand Chimes/sus_A#5_r01_main.wav",
    "chime_Gs5": f"{ID}/Hand Chimes/sus_G#5_r01_main.wav",
    "chime_E5": f"{ID}/Hand Chimes/sus_E5_r01_main.wav",
    "chime_D5": f"{ID}/Hand Chimes/sus_D5_r01_main.wav",
    "glock_C6s": f"{ID}/Glockenspiel/glock_soft_C6_01.wav",
    "glock_G5s": f"{ID}/Glockenspiel/glock_soft_G5_01.wav",
    "glock_C7s": f"{ID}/Glockenspiel/glock_soft_C7_03.wav",
    "glass_D5": "Idiophones/Friction Idiophones/Wine Glasses/Sustains/Slow/glass4_D5_Slow_2_Main.wav",
    "glass_As4": "Idiophones/Friction Idiophones/Wine Glasses/Sustains/Slow/glass3_A#4_Slow_1_Main.wav",
    "vibes_bow_A2": f"{ID}/Vibraphone/Bowed/Vibes_bowed_A2_rr1_Main.wav",
    "vibes_bow_E3": f"{ID}/Vibraphone/Bowed/Vibes_bowed_E3_rr1_Main.wav",
}


def db(x):
    return 10 ** (x / 20.0)


def sec(t):
    return int(round(t * SR))


_cache = {}


def load(key, trim=True):
    k = (key, trim)
    if k in _cache:
        return _cache[k]
    path = os.path.join(VCSL, S[key])
    x, sr = sf.read(path, always_2d=True, dtype="float32")
    x = np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x[:, :2]
    if sr != SR:
        f = Fraction(SR, sr)
        x = signal.resample_poly(x, f.numerator, f.denominator, axis=0).astype(np.float32)
    x = x - x.mean(0)
    if trim:
        e = np.abs(x).max(1)
        i = int(np.argmax(e > e.max() * db(-36)))
        x = x[max(0, i - sec(0.0008)):]
        k0 = min(len(x), sec(0.0008))
        x[:k0] *= np.linspace(0, 1, k0)[:, None]
    x = np.ascontiguousarray(x / (np.abs(x).max() + 1e-12), dtype=np.float32)
    _cache[k] = x
    return x


def pitch(x, semis):
    if abs(semis) < 1e-3:
        return x.copy()
    f = Fraction(2 ** (-semis / 12.0)).limit_denominator(240)
    return signal.resample_poly(x, f.numerator, f.denominator, axis=0).astype(np.float32)


def varispeed(x, rate):
    rate = np.asarray(rate, dtype=np.float64)
    pos = np.concatenate([[0.0], np.cumsum(rate[:-1])])
    pos = pos[pos < len(x) - 1]
    i = pos.astype(np.int64)
    fr = (pos - i)[:, None]
    return (x[i] * (1 - fr) + x[i + 1] * fr).astype(np.float32)


def seg(x, start, dur, fade_in=0.005, fade_out=0.05):
    y = x[sec(start): sec(start) + sec(dur)].copy()
    if len(y) == 0:
        return y
    a = min(len(y), sec(fade_in))
    if a > 0:
        y[:a] *= np.linspace(0, 1, a)[:, None]
    b = min(len(y), sec(fade_out))
    if b > 0:
        y[-b:] *= np.linspace(1, 0, b)[:, None] ** 2
    return y


def sos_f(x, kind, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, kind, fs=SR, output="sos"), x, axis=0).astype(np.float32)


def lp(x, fc, order=2):
    return sos_f(x, "lowpass", fc, order)


def hp(x, fc, order=2):
    return sos_f(x, "highpass", fc, order)


def bp(x, lo, hi, order=2):
    return sos_f(x, "bandpass", [lo, hi], order)


def peak_eq(x, f0, gain_db, q):
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    b = np.array([1 + al * A, -2 * np.cos(w), 1 - al * A])
    a = np.array([1 + al / A, -2 * np.cos(w), 1 - al / A])
    return signal.lfilter(b / a[0], a / a[0], x, axis=0).astype(np.float32)


def stft_shape(x, gain):
    nper, hop = 2048, 512
    out = np.zeros_like(x)
    for c in range(x.shape[1]):
        f, t, Z = signal.stft(x[:, c], SR, nperseg=nper, noverlap=nper - hop, boundary="even")
        G = gain(f[:, None], t[None, :])
        _, y = signal.istft(Z * G, SR, nperseg=nper, noverlap=nper - hop, boundary=True)
        out[:, c] = y[: len(x)]
    return out


def tv_lowpass(x, fc_fn, order=2):
    return stft_shape(x, lambda f, t: 1 / np.sqrt(1 + (f / fc_fn(t)) ** (2 * order)))


def tv_band(x, fc_fn, width_oct, floor=0.0):
    def g(f, t):
        r = np.log2(np.maximum(f, 1) / fc_fn(t))
        return np.exp(-0.5 * (r / width_oct) ** 2) + floor
    return stft_shape(x, g)


def curve(n, pts, kind="db"):
    t = np.arange(n) / SR
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    v = np.interp(t, xs, ys)
    return db(v) if kind == "db" else v


def smooth_noise(n, fc, rng, ch=1):
    w = rng.standard_normal((n + sec(1.0), ch))
    y = signal.sosfiltfilt(signal.butter(2, fc, "lowpass", fs=SR, output="sos"), w, axis=0)[sec(1.0):]
    return (y / (y.std(0) + 1e-12)).astype(np.float32)


def noise(n, rng):
    return rng.standard_normal((n, 2)).astype(np.float32)


def sat(x, drive):
    return (np.tanh(x * drive) / np.tanh(drive)).astype(np.float32)


def env_exp(n, attack, tau, hold=0.0):
    t = np.arange(n) / SR
    e = np.exp(-np.maximum(0, t - attack - hold) / tau)
    a = sec(attack)
    if a > 0:
        e[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    return e.astype(np.float32)


class Bus:
    def __init__(self, dur):
        self.n = sec(dur)
        self.x = np.zeros((self.n, 2), np.float32)

    def add(self, y, t=0.0, g=0.0, pan=0.0, width=1.0):
        if y is None or len(y) == 0:
            return
        y = y.astype(np.float32)
        if width != 1.0:
            m = y.mean(1, keepdims=True)
            y = m + (y - m) * width
        th = (pan + 1) * np.pi / 4
        gg = np.array([np.cos(th), np.sin(th)], np.float32) * np.sqrt(2) * db(g)
        i = sec(t)
        if i < 0:
            y = y[-i:]
            i = 0
        j = min(self.n, i + len(y))
        if j > i:
            self.x[i:j] += y[: j - i] * gg


def make_ir(rt, seed=0, hf=0.5, pre=0.01, length=None, lf=1.1):
    rng = np.random.default_rng(seed)
    n = sec(length or rt * 1.3)
    t = np.arange(n) / SR
    bands = [(None, 300, rt * lf), (300, 1500, rt), (1500, 5000, rt * (0.45 + 0.4 * hf)), (5000, None, rt * (0.2 + 0.35 * hf))]
    out = np.zeros((n, 2))
    for c in range(2):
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
        out[:, c] = acc
    out *= (1 - np.exp(-t / 0.015))[:, None]
    out /= np.sqrt((out ** 2).sum(0))
    return np.vstack([np.zeros((sec(pre), 2)), out]).astype(np.float32)


def conv(x, ir):
    return np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], 1).astype(np.float32)


def reverb(x, ir, wet, dry=1.0):
    w = conv(x, ir)[: len(x)]
    return (x * dry + w * wet).astype(np.float32)


def true_peak(x):
    up = signal.resample_poly(x, 4, 1, axis=0)
    return float(np.abs(up).max())


def limiter(x, ceiling_db, release=0.08):
    c = db(ceiling_db)
    pk = np.abs(x).max(1)
    g = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    g = minimum_filter1d(g, size=sec(0.004) * 2 + 1, mode="nearest")
    g = uniform_filter1d(g, size=sec(0.003), mode="nearest")
    out = np.empty_like(g)
    a = np.exp(-1 / (release * SR))
    s = 1.0
    for i in range(len(g)):
        s = g[i] if g[i] < s else a * s + (1 - a) * g[i]
        out[i] = s
    g2 = minimum_filter1d(out, size=sec(0.002) * 2 + 1, mode="nearest")
    return (x * g2[:, None]).astype(np.float32)


def finish(x, peak_db, length, hpf=20.0, fade_out=0.3, squash=0.0, fade_in=0.0):
    x = x[: sec(length)]
    if len(x) < sec(length):
        x = np.vstack([x, np.zeros((sec(length) - len(x), 2), np.float32)])
    x = hp(x, hpf, 2)
    if fade_in > 0:
        k = sec(fade_in)
        x[:k] *= np.linspace(0, 1, k)[:, None]
    if fade_out > 0:
        k = sec(fade_out)
        x[-k:] *= (np.cos(np.linspace(0, np.pi / 2, k)) ** 2)[:, None]
    x = x / true_peak(x)
    if squash > 0:
        x = limiter(x * db(squash), -0.3)
    for _ in range(3):
        x = x * (db(peak_db) / true_peak(x))
    return x.astype(np.float32)


def grain_bank(keys, semis_list, maxdur=0.6):
    bank = []
    for k in keys:
        base = load(k)
        for s in semis_list:
            y = pitch(base[: sec(maxdur * 2 ** (-s / 12) + 0.05)], s)[: sec(maxdur)]
            bank.append(y)
    return bank


def scatter(dur, rate_fn, level_fn, bank, rng, glen=(0.06, 0.4), lp_range=(1500, 9000), gain_sd=5.0, pan_sd=0.6, max_rate=None):
    n = sec(dur)
    out = np.zeros((n, 2), np.float32)
    tt = np.linspace(0, dur, 2000)
    mr = max_rate or float(np.max(rate_fn(tt))) + 1e-9
    t = 0.0
    while True:
        t += rng.exponential(1 / mr)
        if t >= dur:
            break
        if rng.random() > rate_fn(t) / mr:
            continue
        y = bank[rng.integers(len(bank))]
        L = min(len(y), sec(rng.uniform(*glen)))
        g = y[:L].copy()
        d = np.linspace(1, 0, L) ** rng.uniform(1.5, 4)
        g *= d[:, None]
        fc = np.exp(rng.uniform(np.log(lp_range[0]), np.log(lp_range[1])))
        g = lp(g, min(fc, SR * 0.45), 2)
        amp = level_fn(t) * db(rng.normal(0, gain_sd))
        pan = float(np.clip(rng.normal(0, pan_sd), -1, 1))
        th = (pan + 1) * np.pi / 4
        i = sec(t)
        j = min(n, i + L)
        out[i:j] += g[: j - i] * amp * np.array([np.cos(th), np.sin(th)], np.float32) * np.sqrt(2)
    return out


def nwave_train(dur, rate_fn, level_fn, rng, width=(0.002, 0.012)):
    n = sec(dur)
    imp = np.zeros((n, 2))
    tt = np.linspace(0, dur, 2000)
    mr = float(np.max(rate_fn(tt))) + 1e-9
    t = 0.0
    while True:
        t += rng.exponential(1 / mr)
        if t >= dur:
            break
        if rng.random() > rate_fn(t) / mr:
            continue
        w = sec(rng.uniform(*width))
        k = np.linspace(1, -1, w)
        a = level_fn(t) * db(rng.normal(0, 6))
        pan = float(np.clip(rng.normal(0, 0.5), -1, 1))
        i = sec(t)
        j = min(n, i + w)
        imp[i:j, 0] += k[: j - i] * a * np.cos((pan + 1) * np.pi / 4)
        imp[i:j, 1] += k[: j - i] * a * np.sin((pan + 1) * np.pi / 4)
    return imp.astype(np.float32)


def echoes(x, taps, smear_ir=None):
    out = np.zeros((len(x) + sec(max(t for t, *_ in taps)) + 1, 2), np.float32)
    for t, g, fc, pan in taps:
        y = lp(x, fc, 2) * db(g)
        if smear_ir is not None:
            y = conv(y, smear_ir)[: len(x)]
        th = (pan + 1) * np.pi / 4
        i = sec(t)
        out[i: i + len(y)] += y * np.array([np.cos(th), np.sin(th)], np.float32) * np.sqrt(2)
    return out


def impact():
    rng = np.random.default_rng(101)
    D = 10.0
    n = sec(D)
    dry = Bus(D)

    crack = Bus(1.0)
    nw = np.zeros((sec(0.02), 2), np.float32)
    k = np.concatenate([np.linspace(0, 1, sec(0.0004)), np.linspace(1, -0.8, sec(0.006)), np.linspace(-0.8, 0, sec(0.004))])
    nw[: len(k)] = k[:, None]
    crack.add(hp(nw, 120), 0, 0)
    burst = noise(sec(0.25), rng) * env_exp(sec(0.25), 0.0005, 0.018)[:, None]
    crack.add(hp(burst, 400), 0, -4)
    crack.add(seg(pitch(load("slap"), -4), 0, 0.5, 0, 0.2), 0.0, -3, width=1.3)
    crack.add(seg(pitch(load("crash_fff"), -5), 0, 0.9, 0, 0.6) * env_exp(sec(0.9), 0.0, 0.12)[:, None], 0.0, -4)
    crack.add(seg(pitch(load("brake_ham"), -9), 0, 0.6, 0, 0.3) * env_exp(sec(0.6), 0, 0.06)[:, None], 0.002, -10)
    ck = sat(crack.x * 1.4, 2.2)
    dry.add(ck, 0, -2)

    sub_n = sec(7.0)
    t = np.arange(sub_n) / SR
    f = 31 + 52 * np.exp(-t / 0.14)
    ph = 2 * np.pi * np.cumsum(f) / SR
    sub = np.sin(ph) * env_exp(sub_n, 0.003, 0.5, hold=0.05)
    sub = sat(sub[:, None].repeat(2, 1) * 1.0, 1.8)
    dry.add(sub, 0.0, -6)
    psub = lp(noise(sub_n, rng), 55, 4) * env_exp(sub_n, 0.01, 0.9, hold=0.1)[:, None]
    dry.add(psub / (np.abs(psub).max() + 1e-9), 0.0, -8, width=0.5)

    dry.add(seg(pitch(load("bd_ff"), -7), 0, 6.0, 0, 1.5), 0.003, 0, width=0.6)
    dry.add(seg(pitch(load("bd1_v7"), -5), 0, 5.0, 0, 1.5), 0.0, -3, width=0.6)
    dry.add(seg(pitch(load("timp_hit"), -12), 0, 5.0, 0, 1.5), 0.006, -5)

    roar_src = pitch(load("cym_roll"), -12)[: sec(8)]
    roar_src = hp(roar_src, 40)
    roar_env = curve(len(roar_src), [(0, -40), (0.03, 0), (0.35, -2), (1.0, -9), (2.0, -16), (4, -28), (8, -60)])
    roar = tv_lowpass(roar_src, lambda tt: 300 + 5000 * np.exp(-tt / 0.8), 2) * roar_env[:, None]
    roar /= np.abs(roar).max() + 1e-9
    dry.add(sat(roar * 1.5, 1.5), 0.01, -8, width=1.4)

    blast = noise(sec(8), rng)
    turb = 1 + 0.45 * smooth_noise(len(blast), 9, rng, 2)
    blast *= turb * curve(len(blast), [(0, -60), (0.004, 0), (0.3, -3), (1.0, -9), (2.5, -18), (5.0, -30), (8, -60)])[:, None]
    blast = tv_lowpass(blast, lambda tt: 150 + 6000 * np.exp(-tt / 0.3) + 1200 * np.exp(-tt / 1.4), 2)
    dry.add(blast, 0.0, -3, width=1.2)

    gong = pitch(load("gong_fff"), -14)[: sec(10)]
    gong = lp(gong, 900, 2) * curve(len(gong), [(0, 0), (3, -6), (7, -18), (10, -40)])[:, None]
    dry.add(gong, 0.0, -10, width=1.5)

    swell = pitch(load("timp_roll"), -19)[: sec(10)]
    swell = lp(swell, 300, 2) * curve(len(swell), [(0, -30), (0.1, -2), (0.4, 0), (1.2, -6), (3, -14), (6, -24), (10, -45)])[:, None]
    dry.add(swell, 0.0, -4, width=1.3)

    rumble_src = pitch(load("bd_roll"), -12)[: sec(10)]
    am = np.clip(1 + 0.8 * smooth_noise(len(rumble_src), 1.6, rng, 1), 0.1, None)
    rumble = lp(rumble_src, 220, 2) * am * curve(len(rumble_src), [(0, -30), (0.3, -4), (0.8, 0), (2.0, -6), (4, -13), (7, -24), (10, -45)])[:, None]
    dry.add(rumble, 0.1, -6, width=1.3)

    thunder_imp = nwave_train(9.0, lambda tt: 40 + 180 * np.exp(-((tt - 1.4) / 1.3) ** 2) + 90 * np.exp(-((tt - 3.6) / 1.2) ** 2),
                              lambda tt: np.exp(-tt / 2.4) * (0.6 + 0.4 * np.sin(tt * 2.3) ** 2), rng)
    thunder = tv_lowpass(thunder_imp, lambda tt: 160 + 900 * np.exp(-tt / 0.9), 2)
    thunder = conv(thunder, make_ir(1.2, seed=7, hf=0.1, pre=0.0))[: len(thunder_imp)]
    thunder /= np.abs(thunder).max() + 1e-9
    dry.add(thunder, 0.25, -6, width=1.5)

    bank = grain_bank(["claves", "claves2", "wood", "slap_q", "cabasa", "shaker", "frame_mute2", "brake_ham2"], [-12, -8, -5, -2, 1])
    deb = scatter(8.5, lambda tt: 70 * np.exp(-((tt - 1.6) / 1.0) ** 2) + 20 * np.exp(-((tt - 3.2) / 1.5) ** 2) + 4,
                  lambda tt: np.clip((tt - 0.3) / 0.6, 0, 1) * np.exp(-max(0, tt - 1.6) / 1.8), bank, rng,
                  glen=(0.05, 0.35), lp_range=(1200, 7000), gain_sd=5.0, pan_sd=0.7)
    deb = hp(deb, 150)
    deb /= np.abs(deb).max() + 1e-9
    dry.add(deb, 0.0, -6)

    grav = hp(pitch(load("ocean1"), -7), 120)
    grav = seg(grav, 2.0, 7.0, 0.3, 2.0) * curve(sec(7), [(0, -30), (0.8, -6), (1.8, 0), (3.5, -8), (7, -40)])[:, None]
    grav = lp(grav, 3500)
    dry.add(grav / (np.abs(grav).max() + 1e-9), 0.5, -12, width=1.4)

    bank_h = grain_bank(["bd_mf", "frame_mute", "timp_hit"], [-10, -6, -3], maxdur=1.2)
    chunks = scatter(7.0, lambda tt: 3.0 * np.exp(-((tt - 1.8) / 1.2) ** 2) + 0.3, lambda tt: np.exp(-max(0, tt - 1.5) / 2.0), bank_h, rng,
                     glen=(0.4, 1.0), lp_range=(250, 900), gain_sd=4.0, pan_sd=0.7)
    chunks /= np.abs(chunks).max() + 1e-9
    dry.add(chunks, 0.6, -8)

    x = dry.x
    head = x[: sec(1.2)].copy()
    head[sec(0.9):] *= np.linspace(1, 0, sec(0.3))[:, None]
    smear = make_ir(0.35, seed=3, hf=0.2, pre=0.0)
    taps = [(0.42, -7, 1800, -0.7), (0.71, -9, 1300, 0.75), (1.18, -11, 900, -0.4), (1.65, -12, 700, 0.5),
            (2.3, -15, 500, -0.8), (3.05, -17, 380, 0.6), (3.9, -20, 300, -0.2), (4.9, -24, 240, 0.3)]
    ech = echoes(sat(head * 0.8, 1.5), taps, smear)
    mix = x.copy()
    k = min(n, len(ech))
    mix[:k] += ech[:k]
    ir = make_ir(3.6, seed=11, hf=0.15, pre=0.03, lf=1.25)
    mix = reverb(mix, ir, 0.32)
    mix = peak_eq(mix, 42, 1.5, 0.8)
    mix = peak_eq(mix, 350, -2.5, 0.9)
    mix = sat(mix / (np.abs(mix).max() + 1e-9) * 1.2, 1.3)
    return finish(mix, -1.0, 9.5, hpf=22, fade_out=1.6, squash=3.0)


def approach():
    rng = np.random.default_rng(202)
    D = 2.5
    n = sec(D)
    b = Bus(D + 0.1)
    t = np.arange(n) / SR
    grow = lambda lo, hi, p=2.2: curve(n, [(tt, lo + (hi - lo) * (tt / D) ** p) for tt in np.linspace(0, D, 60)])

    rate = 2 ** ((-17 + 3.5 * (t / D) ** 2) / 12)
    low = varispeed(load("timp_roll2")[sec(1.0):], rate)[:n]
    low = lp(low, 400) * grow(-22, 0, 1.1)[: len(low), None]
    b.add(low, 0, -3, width=1.2)

    rate2 = 2 ** ((-10 + 4 * (t / D) ** 2) / 12)
    roar = varispeed(load("cym_roll")[sec(2.0):], rate2)[:n]
    roar = tv_lowpass(hp(roar, 60), lambda tt: 250 + 3800 * (tt / D) ** 1.8, 2) * grow(-30, 0, 1.3)[: len(roar), None]
    b.add(sat(roar * 1.5, 1.6), 0, -3, width=1.3)

    fire = noise(n, rng) * (1 + 0.7 * smooth_noise(n, 14, rng, 2))
    fire = tv_band(fire, lambda tt: 160 + 900 * (tt / D) ** 1.6, 1.3) * grow(-32, 0, 1.4)[:, None]
    b.add(fire, 0, -6, width=1.3)

    rumble = varispeed(load("bd_roll")[sec(1.5):], np.full(n, 2 ** (-9 / 12)))[:n]
    rumble = lp(rumble, 250) * grow(-22, 0, 1.0)[: len(rumble), None]
    b.add(rumble, 0, -4)

    bank = grain_bank(["claves", "wood", "cabasa", "shaker", "slap_q", "claves2"], [-7, -3, 0, 3, 6], maxdur=0.15)
    crackle = scatter(D, lambda tt: 8 + 140 * (tt / D) ** 2.2, lambda tt: 0.05 + (tt / D) ** 2.4, bank, rng,
                      glen=(0.008, 0.06), lp_range=(2500, 12000), gain_sd=6.0, pan_sd=0.8)
    crackle = hp(crackle, 500)
    crackle /= np.abs(crackle).max() + 1e-9
    b.add(crackle, 0, -5)

    pops = np.zeros((n, 2), np.float32)
    tc = 0.0
    while True:
        tc += rng.exponential(1 / 60)
        if tc >= D:
            break
        if rng.random() > 0.1 + 0.9 * (tc / D) ** 2:
            continue
        L = sec(rng.uniform(0.002, 0.012))
        g = rng.standard_normal((L, 2)) * np.exp(-np.arange(L) / (L * 0.25))[:, None]
        i = sec(tc)
        pops[i: i + L] += (g * db(rng.normal(0, 6)) * ((tc / D) ** 2 + 0.03))[: len(pops) - i]
    pops = bp(pops, 1200, 9000)
    pops /= np.abs(pops).max() + 1e-9
    b.add(pops, 0, -6, width=1.5)

    for tt, key, s, g in [(1.2, "cym_scrape", -7, -22), (1.6, "guiro_fast", -10, -22), (1.9, "cym_scrape2", -5, -18), (2.15, "guiro_med", -9, -17)]:
        y = pitch(load(key), s)
        y = seg(lp(sat(hp(y, 200) * 2.5, 2.0), 2800, 2), 0, D - tt + 0.05, 0.12, 0.05)
        b.add(y, tt, g, pan=float(rng.uniform(-0.5, 0.5)))

    x = b.x[:n]
    x = reverb(x, make_ir(1.4, seed=5, hf=0.3), 0.18)
    x = sat(x / (np.abs(x).max() + 1e-9) * 1.1, 1.2)
    y = finish(x, -3.0, D, hpf=25, fade_out=0.012, squash=2.0)
    return y


def rumble():
    rng = np.random.default_rng(303)
    D = 9.0
    n = sec(D)
    b = Bus(D + 1)
    base_env = [(0, -14), (0.6, -6), (2.0, 0), (5.5, 0), (7.4, -6), (9, -30)]

    r1 = pitch(load("timp_roll3")[sec(0.5):], -19)[:n]
    am = np.clip(1 + 0.6 * smooth_noise(len(r1), 1.2, rng, 1), 0.15, None)
    b.add(lp(r1, 220) * am * curve(len(r1), base_env)[:, None], 0, -2, width=1.3)
    r2 = pitch(load("bd_roll")[sec(0.5):], -12)[:n]
    b.add(lp(r2, 200) * curve(len(r2), base_env)[:, None], 0, -4, width=1.2)
    br = lp(noise(n, rng), 90, 2) * (1 + 0.5 * smooth_noise(n, 0.8, rng, 2)) * curve(n, base_env)[:, None]
    br /= np.abs(br).max() + 1e-9
    b.add(br, 0, -6)

    for tt, key, s, bend, g, pan in [(0.6, "brake_bow1", -17, -4.0, -15, -0.5), (2.2, "vibes_bow_A2", -14, -5.0, -19, 0.4),
                                     (3.6, "brake_bow2", -20, 4.0, -15, 0.6), (5.4, "cym_bow", -14, -4.0, -18, -0.4),
                                     (6.6, "brake_bow1", -22, -5.0, -16, 0.2)]:
        src = load(key)[sec(0.15):]
        L = sec(2.6)
        tt_ = np.arange(L) / SR
        glide = bend * (tt_ / (L / SR)) ** 1.5 + 0.8 * smooth_noise(L, 1.5, rng, 1)[:, 0] + 0.25 * smooth_noise(L, 12, rng, 1)[:, 0]
        y = varispeed(src, 2 ** ((s + glide) / 12))[:L]
        rough = np.clip(1 + 0.7 * smooth_noise(len(y), 28, rng, 1), 0.05, None)
        y = seg(y * rough, 0, len(y) / SR, 0.35, 0.9)
        y = bp(y, 60, 1800)
        y = sat(y * 2.5, 1.6)
        b.add(y, tt, g, pan=pan)

    for tt, key, s, g, pan, rkey, rs in [(1.4, "guiro_slow", -12, -11, 0.5, "brake_ham", -12), (3.0, "ratchet_slow", -14, -15, -0.6, "anvil", -17),
                                         (4.6, "guiro_slow", -16, -10, -0.2, "brake_ham2", -9), (7.2, "guiro_med", -14, -13, 0.6, "anvil2", -14)]:
        ex = pitch(load(key), s)[: sec(1.8)]
        res = load(rkey)[: sec(0.6)]
        res = res * env_exp(len(res), 0, 0.15)[:, None]
        y = conv(ex, pitch(res, rs))[: len(ex)]
        y = seg(y / (np.abs(y).max() + 1e-9), 0, len(y) / SR, 0.02, 0.3)
        b.add(lp(y, 3000), tt, g, pan=pan)

    cracks = [(1.0, -3), (2.5, -1), (3.4, -4), (4.1, 0), (5.2, -2), (6.1, -3), (7.0, -5)]
    bank = grain_bank(["claves", "claves2", "wood", "slap_q", "cabasa", "shaker", "frame_mute2"], [-12, -8, -4, -1, 2])
    for tt, g in cracks:
        c = Bus(1.0)
        c.add(seg(pitch(load("slap" if rng.random() > 0.5 else "slap2"), rng.uniform(-9, -4)), 0, 0.5, 0, 0.2), 0, 0)
        c.add(seg(pitch(load("claves"), rng.uniform(-14, -8)), 0, 0.4, 0, 0.2), 0.004, -4)
        c.add(seg(pitch(load("bd_f"), -5), 0, 0.9, 0, 0.5), 0.01, -6)
        y = sat(c.x * 1.5, 2.0)
        b.add(y, tt, -6 + g, pan=float(rng.uniform(-0.6, 0.6)))
        sh = scatter(1.6, lambda x_: 60 * np.exp(-x_ / 0.45) + 3, lambda x_: np.exp(-x_ / 0.6), bank, rng,
                     glen=(0.04, 0.3), lp_range=(1500, 8000), gain_sd=5.0, pan_sd=0.5)
        sh = hp(sh, 150)
        sh /= np.abs(sh).max() + 1e-9
        b.add(sh, tt + 0.05, -14 + g)

    grav = hp(pitch(load("ocean2"), -9), 100)
    grav = seg(grav, 1.0, D, 0.5, 2.0) * curve(sec(D), [(0, -24), (2, -8), (4.5, 0), (6.5, -4), (9, -30)])[:, None]
    b.add(lp(grav, 3000), 0, -18, width=1.4)

    for tt, s, g, fc in [(2.9, -7, -4, 700), (4.6, -9, -2, 500), (6.0, -12, -5, 350), (7.6, -10, -8, 300)]:
        y = seg(pitch(load("bd_ff"), s), 0, 3.0, 0, 1.0)
        b.add(lp(y, fc), tt, g, pan=float(rng.uniform(-0.5, 0.5)))
    gs = seg(pitch(load("gong_scrape"), -12), 0, 4.0, 0.3, 1.5)
    b.add(bp(gs, 80, 1800), 4.0, -16, pan=-0.3)
    far = seg(pitch(load("gong_f"), -24), 0, 5.0, 0.01, 2.0)
    b.add(lp(far, 500), 5.3, -10, pan=0.4)
    far2 = seg(pitch(load("crash_fff2"), -12), 0, 3.0, 0, 1.5)
    b.add(lp(far2, 1500), 5.32, -18, pan=0.4)

    x = b.x[:n]
    x = reverb(x, make_ir(3.0, seed=13, hf=0.2, pre=0.02), 0.35)
    x = peak_eq(x, 45, 2.0, 0.8)
    x = sat(x / (np.abs(x).max() + 1e-9) * 1.1, 1.2)
    return finish(x, -3.0, D, hpf=24, fade_out=1.5, squash=3.0)


def shimmer():
    rng = np.random.default_rng(404)
    D = 3.0
    n = sec(D)
    b = Bus(D + 1)
    mt = hp(load("marktree_asc"), 2500)
    b.add(seg(mt, 0, 3.0, 0.004, 1.2), 0.0, -12, width=1.4)
    for key, s, tt, g, pan in [("chime_C6", -12, 0.0, -4, -0.3), ("chime_E5", 0, 0.03, -8, 0.35), ("chime_As5", -3, 0.09, -10, 0.5),
                               ("glock_G5s", 5, 0.16, -16, -0.4), ("glock_C7s", -10, 0.26, -18, 0.1)]:
        y = seg(pitch(load(key), s), 0, D, 0.004, 1.0)
        b.add(y, tt, g, pan=pan)
    glass = seg(pitch(load("glass_D5")[sec(0.3):], -2), 0, D, 0.6, 1.2)
    b.add(glass, 0.0, -16, width=1.5)
    glass2 = seg(pitch(load("glass_As4")[sec(0.3):], -10), 0, D, 0.8, 1.2)
    b.add(glass2, 0.0, -20, width=1.5)
    air = noise(n, rng) * (1 + 0.25 * smooth_noise(n, 2, rng, 2))
    air = tv_band(air, lambda tt: 1800 + 1800 * np.minimum(1, tt / 1.2), 1.0) * curve(n, [(0, -28), (0.5, -6), (1.1, 0), (2.0, -6), (3.0, -40)])[:, None]
    air /= np.abs(air).max() + 1e-9
    b.add(air, 0, -17, width=1.6)
    x = b.x[:n]
    x = reverb(x, make_ir(3.2, seed=17, hf=0.9, pre=0.015), 0.6, 0.8)
    x = hp(x, 250)
    return finish(x, -8.0, D, hpf=200, fade_out=0.9)


def wind(D, fc_fn, env_pts, rng, whistle=0.35, width_oct=0.8):
    n = sec(D)
    x = noise(n, rng) * (1 + 0.5 * smooth_noise(n, 6, rng, 2))
    jitter = smooth_noise(sec(D + 0.5), 1.5, rng, 1)[:, 0]
    jt = np.interp
    main = tv_band(x, lambda tt: fc_fn(tt) * 2 ** (0.15 * jt(tt, np.arange(len(jitter)) / SR, jitter)), width_oct, 0.0)
    wh = tv_band(noise(n, rng), lambda tt: fc_fn(tt) * 2.3, 0.08)
    y = main + wh * whistle * (1 + 0.6 * smooth_noise(n, 3, rng, 2))
    return y * curve(n, env_pts)[:, None]


def whoosh_up():
    rng = np.random.default_rng(505)
    D = 4.0
    n = sec(D)
    b = Bus(D + 1)
    fc = lambda tt: 220 * (16 ** np.clip(tt / 3.2, 0, 1.25))
    env = [(0, -22), (0.8, -12), (1.8, -4), (2.5, 0), (3.0, -6), (3.5, -18), (4.0, -50)]
    b.add(wind(D, fc, env, rng), 0, 0)
    cr = load("cym_cresc")
    i_pk = int(np.argmax(np.abs(cr).max(1)))
    c = cr[max(0, i_pk - sec(2.6)): i_pk + sec(1.6)]
    rate = 2 ** ((-3 + 8 * np.linspace(0, 1, n) ** 1.5) / 12)
    c = varispeed(c, rate)[:n]
    c = hp(c, 900) * curve(len(c), [(0, -30), (1.5, -10), (2.5, 0), (3.2, -10), (4, -50)])[:, None]
    b.add(c, 0, -10, width=1.3)
    low = lp(noise(n, rng), 160) * curve(n, [(0, -10), (1.2, -6), (2.2, -14), (3, -40), (4, -60)])[:, None]
    b.add(low / (np.abs(low).max() + 1e-9), 0, -16)
    x = b.x[:n]
    pan = np.linspace(-0.4, 0.5, n)
    x[:, 0] *= np.cos((pan + 1) * np.pi / 4) * np.sqrt(2)
    x[:, 1] *= np.sin((pan + 1) * np.pi / 4) * np.sqrt(2)
    x = reverb(x, make_ir(2.0, seed=19, hf=0.6), 0.25)
    return finish(x, -8.0, D, hpf=40, fade_out=0.4, squash=3.0)


def whoosh_down():
    rng = np.random.default_rng(606)
    D = 3.0
    n = sec(D)
    b = Bus(D + 1)
    fc = lambda tt: 3600 * (1 / 16) ** np.clip(tt / 2.4, 0, 1.1)
    env = [(0, -12), (0.25, -3), (0.6, 0), (1.2, -4), (2.0, -12), (2.6, -24), (3.0, -50)]
    b.add(wind(D, fc, env, rng, whistle=0.3), 0, 0)
    cr = load("cym_roll1")[sec(3.0): sec(8.0)]
    rate = 2 ** ((2 - 14 * np.linspace(0, 1, n) ** 1.2) / 12)
    c = varispeed(cr, rate)[:n]
    c = tv_lowpass(hp(c, 200), lambda tt: 9000 * (1 / 20) ** np.clip(tt / 2.6, 0, 1), 2)
    c = c * curve(len(c), [(0, -16), (0.3, -2), (0.7, 0), (1.6, -8), (2.6, -26), (3, -50)])[:, None]
    b.add(c, 0, -9, width=1.3)
    low = lp(noise(n, rng), 140) * curve(n, [(0, -30), (1.0, -14), (1.8, -8), (2.5, -20), (3, -60)])[:, None]
    b.add(low / (np.abs(low).max() + 1e-9), 0, -15)
    x = b.x[:n]
    pan = np.linspace(0.5, -0.4, n)
    x[:, 0] *= np.cos((pan + 1) * np.pi / 4) * np.sqrt(2)
    x[:, 1] *= np.sin((pan + 1) * np.pi / 4) * np.sqrt(2)
    x = reverb(x, make_ir(2.0, seed=23, hf=0.5), 0.25)
    return finish(x, -8.0, D, hpf=40, fade_out=0.3, squash=3.0)


def tape_source(rng, dur=40.0):
    b = Bus(dur + 3)
    harp = sorted(p for p in os.listdir(os.path.join(VSCO, "Strings", "Harp")) if p.endswith(".wav"))
    vib = sorted(os.listdir(os.path.join(VSCO, "Strings", "Violin Section", "susVib")))
    vib = [p for p in vib if p.endswith(".wav")]

    def ld(path):
        x, sr = sf.read(path, always_2d=True, dtype="float32")
        x = np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x[:, :2]
        f = Fraction(SR, sr)
        if sr != SR:
            x = signal.resample_poly(x, f.numerator, f.denominator, axis=0).astype(np.float32)
        return x / (np.abs(x).max() + 1e-9)

    hs = [ld(os.path.join(VSCO, "Strings", "Harp", p)) for p in harp[:: max(1, len(harp) // 14)]]
    vs = [ld(os.path.join(VSCO, "Strings", "Violin Section", "susVib", p)) for p in vib[:: max(1, len(vib) // 8)]]
    t = 0.0
    while t < dur:
        y = hs[rng.integers(len(hs))][: sec(1.2)]
        b.add(seg(y, 0, 1.2, 0.002, 0.3), t, rng.uniform(-8, 0), pan=float(rng.uniform(-0.6, 0.6)))
        t += rng.choice([0.12, 0.18, 0.24, 0.36])
    t = 0.0
    while t < dur:
        y = vs[rng.integers(len(vs))][sec(0.1): sec(2.0)]
        b.add(seg(y, 0, 1.6, 0.1, 0.3), t, -6, pan=float(rng.uniform(-0.5, 0.5)))
        t += 0.8
    return b.x


def tape():
    rng = np.random.default_rng(707)
    D = 2.0
    n = sec(D)
    src = tape_source(rng)
    src = lp(src, 1500, 4)[::-1][sec(4.0):].copy()
    t = np.arange(n) / SR
    spd = 1.5 + 12.5 * (1 - np.exp(-t / 0.22))
    spd *= 1 + 0.08 * np.sin(2 * np.pi * 7.5 * t) + 0.05 * smooth_noise(n, 4, rng, 1)[:, 0]
    y = varispeed(src, spd)[:n]
    y = bp(y, 250, 9000)
    y = sat(y / (np.abs(y).max() + 1e-9) * 1.6, 1.6)
    b = Bus(D + 0.5)
    b.add(y, 0, 0)
    motor_f = 380 * spd / 14
    ph = 2 * np.pi * np.cumsum(motor_f) / SR
    motor = (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * curve(n, [(0, -40), (0.15, 0), (2, 0)])
    b.add(np.stack([motor, motor], 1).astype(np.float32), 0, -36)
    fr = noise(n, rng) * (1 + 0.6 * np.sin(2 * np.pi * (spd / 14 * 9) * t))[:, None]
    fr = bp(fr, 2000, 7000) * curve(n, [(0, -30), (0.2, 0), (2, 0)])[:, None]
    b.add(fr / (np.abs(fr).max() + 1e-9), 0, -24)
    clk = seg(pitch(load("wood_pp"), -7), 0, 0.12, 0, 0.05)
    b.add(hp(clk, 300), 0, -14)
    x = b.x[:n]
    return finish(x, -8.0, D, hpf=60, fade_out=0.08)


def chime():
    b = Bus(3.0)
    main = seg(load("chime_A4"), 0, 2.5, 0.0, 0.6)
    b.add(main * env_exp(len(main), 0.0, 1.0)[:, None], 0, 0, width=0.8)
    gl = seg(pitch(load("glock_C7s"), -3), 0, 2.0, 0.0, 0.6)
    b.add(gl * env_exp(len(gl), 0.0, 0.5)[:, None], 0.0, -14, width=0.6)
    x = b.x
    x = reverb(x, make_ir(1.6, seed=29, hf=0.8, pre=0.01), 0.22)
    return finish(x, -10.0, 2.5, hpf=150, fade_out=0.5, squash=6.0)


def tick():
    b = Bus(0.2)
    y = seg(pitch(load("wood_pp2"), 3), 0, 0.1, 0.0, 0.06)
    b.add(hp(y, 900), 0, 0, width=0.4)
    p = seg(load("claves"), 0, 0.03, 0.0, 0.02)
    b.add(hp(p, 3000), 0.0, -10, width=0.4)
    x = b.x
    x *= env_exp(len(x), 0.0, 0.018)[:, None]
    return finish(x, -20.0, 0.1, hpf=400, fade_out=0.03)


SFX = {"approach": approach, "impact": impact, "rumble": rumble, "shimmer": shimmer, "whoosh_up": whoosh_up,
       "whoosh_down": whoosh_down, "tape": tape, "chime": chime, "tick": tick}


def band_db(x, lo, hi, t0=0.0, t1=None):
    m = x[sec(t0): sec(t1) if t1 else None].mean(1)
    y = signal.sosfiltfilt(signal.butter(4, [lo, hi], "bandpass", fs=SR, output="sos"), m)
    return 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-12)


def analyze(name, x):
    a = np.abs(x).max(1)
    pk = float(a.max())
    res = {"name": name, "seconds": round(len(x) / SR, 3), "peak_dBFS": round(20 * np.log10(pk), 2),
           "true_peak_dBTP": round(20 * np.log10(true_peak(x)), 2),
           "onset_ms_-60dBFS": round(1000 * int(np.argmax(a > db(-60))) / SR, 2),
           "onset_ms_peak-40dB": round(1000 * int(np.argmax(a > pk * db(-40))) / SR, 2),
           "rms_dBFS": round(float(10 * np.log10(np.mean(x ** 2) + 1e-12)), 2)}
    m = x.mean(1)
    f, P = signal.welch(m, SR, nperseg=16384)
    tot = P.sum()
    res["share_<60Hz_%"] = round(100 * P[f < 60].sum() / tot, 1)
    res["share_60-250Hz_%"] = round(100 * P[(f >= 60) & (f < 250)].sum() / tot, 1)
    res["share_>2kHz_%"] = round(100 * P[f >= 2000].sum() / tot, 1)
    if name == "impact":
        res["first20ms_peak_dBFS"] = round(20 * np.log10(a[: sec(0.02)].max()), 2)
        res["t_to_-6dB_of_peak_ms"] = round(1000 * int(np.argmax(a > pk * db(-6))) / SR, 2)
        res["band30-60_rms_0-1.5s_dBFS"] = round(band_db(x, 30, 60, 0, 1.5), 1)
        res["band60-120_rms_0-1.5s_dBFS"] = round(band_db(x, 60, 120, 0, 1.5), 1)
        res["band1k-4k_rms_0-1.5s_dBFS"] = round(band_db(x, 1000, 4000, 0, 1.5), 1)
        res["band30-60_rms_tail4-9s_dBFS"] = round(band_db(x, 30, 60, 4, 9), 1)
        res["full_rms_0-1.5s_dBFS"] = round(10 * np.log10(np.mean(x[: sec(1.5)] ** 2)), 1)
    if name == "approach":
        res["rms_last100ms_dBFS"] = round(10 * np.log10(np.mean(x[-sec(0.1):] ** 2)), 1)
        res["rms_first300ms_dBFS"] = round(10 * np.log10(np.mean(x[: sec(0.3)] ** 2)), 1)
        res["t_of_peak_s"] = round(int(np.argmax(a)) / SR, 3)
    return res


def decode(path):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).reshape(-1, 2)


def export(name, x):
    os.makedirs(BUILD, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(BUILD, name + ".wav")
    sf.write(wav, x, SR, subtype="FLOAT")
    ogg = os.path.join(OUT, name + ".ogg")
    mp3 = os.path.join(OUT, name + ".mp3")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-ar", str(SR), "-ac", "2", "-c:a", "libvorbis", "-q:a", "6", ogg], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-ar", str(SR), "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", mp3], check=True)
    info = {}
    for k, p in (("ogg", ogg), ("mp3", mp3)):
        y = decode(p)
        a = np.abs(y).max(1)
        info[k] = {"kB": os.path.getsize(p) // 1024, "seconds": round(len(y) / SR, 3), "peak_dBFS": round(20 * np.log10(a.max()), 2),
                   "onset_ms_-60dBFS": round(1000 * int(np.argmax(a > db(-60))) / SR, 2)}
    return info


def preview(names):
    gap = np.zeros((sec(1.0), 2), np.float32)
    parts = []
    for nm in names:
        x, _ = sf.read(os.path.join(BUILD, nm + ".wav"), always_2d=True, dtype="float32")
        parts += [x, gap]
    sf.write(PREVIEW, np.concatenate(parts), SR, subtype="PCM_24")


def main(names):
    os.makedirs(BUILD, exist_ok=True)
    report = []
    for nm in names:
        x = SFX[nm]()
        assert x.shape[1] == 2 and np.isfinite(x).all()
        r = analyze(nm, x)
        r["files"] = export(nm, x)
        print(json.dumps(r, ensure_ascii=False, default=float))
        report.append(r)
    with open(os.path.join(BUILD, "report.json"), "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=1, default=float)
    if all(os.path.exists(os.path.join(BUILD, k + ".wav")) for k in SFX):
        preview(list(SFX))


if __name__ == "__main__":
    main(sys.argv[1:] or list(SFX))
