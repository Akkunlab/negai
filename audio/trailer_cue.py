import json
import os
import sys

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import uniform_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import engine as E

E.SR = 48000
SR = E.SR

from tracks import THEME, Ctx

OUTDIR = os.path.join(HERE, "build", "trailer")
WAV = os.path.join(OUTDIR, "trailer_cue.wav")
PNG = os.path.join(OUTDIR, "trailer_cue_spec.png")
REPORT = os.path.join(OUTDIR, "trailer_cue.json")
LEN = 30.0
N = int(round(LEN * SR))
CLIMAX = 23.6
RESOLVE = 27.4
VOICE = [(3.4, 7.3), (16.0, 19.1)]
UI_SFX = [13.07, 14.10, 14.97]
CLICK = 21.57
SECTIONS = [("intro_piano", 0.0, 3.0), ("wish_world", 3.0, 7.7), ("rewind", 7.7, 11.3), ("spring", 11.3, 15.8),
            ("winter_voice", 15.8, 19.1), ("winter_typing", 19.1, 21.6), ("rise", 21.6, 23.6), ("climax", 23.6, 27.4), ("resolve", 27.4, 29.2), ("fade", 29.2, 30.0)]

ID = ("vcsl", "Idiophones", "Struck Idiophones")


def sec(t):
    return int(round(t * SR))


def tgrid():
    return np.arange(N) / SR


def curve(pts):
    return E.db(np.interp(tgrid(), [p[0] for p in pts], [p[1] for p in pts])).astype(np.float32)


def path(*p):
    return os.path.join(E.SRC, *p)


def oneshot(p, semis=0.0, dur=None, fade=0.05, start=0.0):
    y = E.shifted(path(*p), semis)[sec(start):]
    if dur is not None:
        y = y[: sec(dur)]
    y = y.copy()
    k = min(len(y), sec(fade))
    if k:
        y[-k:] *= (np.linspace(1, 0, k) ** 2)[:, None]
    return y


def end_at(mix, bus, y, te, pan=0.0, gain=1.0):
    mix.add(bus, y, te - len(y) / SR, pan, gain)


def rev_cym(length, shape=2.0):
    y = oneshot(ID + ("Suspended Cymbal 1", "susCymb1_hit_f1.wav"), dur=length, fade=0.0)
    r = y[::-1].copy()
    r *= (np.linspace(0, 1, len(r)) ** shape)[:, None]
    k = sec(0.006)
    r[-k:] *= np.linspace(1, 0, k)[:, None]
    return E.lowpass(r, 8000, 2)


def rev_piano(pno, notes, vel, length):
    n = sec(length)
    acc = np.zeros((n, 2), np.float32)
    for m in notes:
        y = pno.render(m, vel, length + 0.3, layer_vel=vel)[:n]
        acc[: len(y)] += y
    r = acc[::-1].copy()
    r *= (np.linspace(0, 1, n) ** 1.6)[:, None]
    k = sec(0.008)
    r[-k:] *= np.linspace(1, 0, k)[:, None]
    return r


def interp_map(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return lambda b: float(np.interp(b, xs, ys))


def instruments():
    L = E.lib()
    return {"pno": L["piano"](301), "vln": L["violins"](302), "vla": L["violas"](303), "vc": L["celli"](304), "cb": L["bass"](305),
            "harp": L["harp"](306), "chimes": L["chimes"](307), "tub": L["tubular"](308), "glock": L["glock"](309)}


def wish_world(c, mix, I, autos):
    pno, vln, chimes, glock = I["pno"], I["vln"], I["chimes"], I["glock"]
    BA, A0 = 0.9, 0.25
    ta = lambda b: A0 + BA * b
    ped = [(0.0, ta(4) + 0.02), (ta(4) + 0.05, 7.72)]
    for b, d, m in THEME:
        if b >= 8:
            continue
        v = 0.3 + 0.04 * (d >= 2) if b < 4 else 0.25 + 0.03 * (d >= 2) + 0.02 * (b - 4) / 10
        c.play(pno, "pno", ta(b), BA * d, m, v, pan=0.08, ped=ped, jit=0.0 if b == 0 else 0.006, vj=0.012)
    for b, m, v in [(0, 38, 0.25), (1, 45, 0.2), (2, 52, 0.17), (4, 35, 0.22), (5, 42, 0.17), (6, 50, 0.16), (7, 57, 0.14)]:
        c.play(pno, "pno", ta(b) + 0.01, BA, m, v, pan=-0.12, ped=ped, jit=0.0 if b == 0 else 0.006, vj=0.01)
    for t0, t1, ms in [(3.0, 7.9, [50, 54, 57]), (ta(4), 7.9, [47])]:
        for m in ms:
            c.synth(E.synth_pad, "pad", t0, t1 - t0, m, 0.03, pan=0.3 * np.sin(m), attack=1.8, release=1.4, bright=1100, detune=7, kind="tri", jit=0.0, vj=0.0)
    for i, m in enumerate([86, 93]):
        c.synth(E.synth_pad, "air", 3.0, 4.9, m, 0.018, pan=-0.5 + i, attack=2.2, release=1.6, bright=3500, kind="tri", jit=0.0, vj=0.0)
    for i, m in enumerate([78, 81]):
        c.play(vln, "hstr", 4.6, 3.15, m, 0.3, pan=-0.3 + 0.6 * i, attack=1.8, release=0.6, jit=0.0, vj=0.0)
    c.play(chimes, "spark", 3.02, 1.5, 86, 0.3, pan=0.3, jit=0.0, vj=0.0)
    c.play(glock, "spark", 5.0, 1.5, 110, 0.18, pan=-0.4, jit=0.0, vj=0.0)
    c.synth(E.synth_bell, "spark", 6.4, 1.2, 98, 0.04, pan=0.3, decay=1.4, ratio=4.0, index=1.2, release=1.0, jit=0.0, vj=0.0)
    mix.add("spark", oneshot(ID + ("Mark Trees", "Legacy", "windchimes_asc1.wav"), dur=3.0, fade=1.2), 3.0, 0.2, 0.3)
    autos["pno"] = [(0, 0), (3.0, 0), (3.5, -3), (7.6, -3), (8.0, 0), (11.2, 0), (11.3, -3), (15.6, -3), (15.75, 0), (LEN, 0)]
    for b in ("pad", "air", "spark"):
        autos[b] = [(0, -6), (3.0, -6), (7.7, -3), (LEN, -3)]
    autos["hstr"] = [(0, -6), (3.0, -6), (7.7, -3), (8.3, -30), (LEN, -60)]


def rewind(c, mix, I, autos):
    pno, vln, vla, vc, cb, harp = I["pno"], I["vln"], I["vla"], I["vc"], I["cb"], I["harp"]
    chords = [(7.7, "Bm7", 47, 86), (8.4, "A", 45, 85), (9.1, "F#m7", 42, 81), (9.75, "Em9", 40, 83), (10.35, "D7sus4", 38, 84), (10.8, "D7", 38, 84)]
    ends = [ch[0] for ch in chords[1:]] + [11.32]
    for (t0, sym, bn, top), t1 in zip(chords, ends):
        d = t1 - t0
        kw = dict(attack=0.25, release=0.35, legato=1.03, jit=0.0, vj=0.0)
        c.play(vc, "rw", t0, d, bn if bn >= 40 else bn + 12, 0.56, pan=-0.25, **kw)
        c.play(cb, "rw", t0, d, bn - 12 if bn - 12 >= 28 else bn, 0.55, pan=0.1, gain=0.7, **kw)
        for i, m in enumerate(E.tones(sym, 55, 67)[:2]):
            c.play(vla, "rw", t0, d, m, 0.55, pan=0.3 - 0.3 * i, gain=0.8, **kw)
        c.play(vln, "rw", t0, d, top, 0.62, pan=-0.15, **kw)
        inner = E.tones(sym, 69, top - 1)
        if inner:
            c.play(vln, "rw", t0, d, inner[-1], 0.56, pan=0.3, gain=0.7, **kw)
    autos["rw"] = [(0, -120), (7.65, -120), (7.7, -20), (9.1, -10), (10.2, -3), (10.8, 0), (11.05, -5), (11.3, -13), (11.8, -60), (LEN, -120)]
    end_at(mix, "rfx", rev_piano(pno, [42, 49, 52, 57, 61, 64, 69], 0.45, 1.2), 9.1, -0.1, 0.5)
    end_at(mix, "rfx", rev_cym(1.0, 2.0), 9.1, -0.2, 0.2)
    end_at(mix, "rfx", rev_piano(pno, [38, 45, 50, 55, 57, 60, 67], 0.56, 1.6), 10.8, 0.1, 1.0)
    end_at(mix, "rfx", rev_cym(2.0, 2.2), 10.8, 0.15, 1.0)
    scale = [93, 91, 90, 88, 86, 85, 83, 81, 79, 78, 76, 74, 73, 71, 69, 67, 66, 64, 62, 61, 59, 57]
    for i, m in enumerate(scale):
        c.play(harp, "gliss", 7.78 + i * 0.04, 0.5, m, 0.36 + 0.06 * np.sin(np.pi * i / len(scale)), pan=0.4 - 0.7 * i / len(scale), jit=0.0, vj=0.0)
    d7 = [96, 93, 90, 86, 84, 81, 78, 74, 72, 69, 66, 62]
    for i, m in enumerate(d7):
        c.play(harp, "gliss", 10.86 + i * 0.035, 0.5, m, 0.44 - 0.16 * i / len(d7), pan=-0.4 + 0.7 * i / len(d7), jit=0.0, vj=0.0)


def spring(c, mix, I, autos):
    pno, harp = I["pno"], I["harp"]
    sm = interp_map([(0, 11.30), (1, 11.86), (3, 12.84), (4, 13.40), (5.5, 14.32), (6, 14.62), (8, 15.80)])
    ped = [(11.28, 13.38), (13.42, 15.78)]
    for b, d, m in [(0, 1, 67), (1, 2, 76), (3, 1, 74), (4, 1.5, 73), (5.5, 0.5, 71), (6, 2, 69)]:
        t0 = sm(b)
        v = 0.4 + (0.04 if d >= 2 else 0.0)
        c.play(pno, "pno", t0, sm(b + d) - t0, m + 12, v, pan=0.1, ped=ped, jit=0.0, vj=0.0)
        c.play(pno, "pno", t0 + 0.004, sm(b + d) - t0, m, v - 0.16, pan=0.0, ped=ped, jit=0.0, vj=0.0)
    c.play(pno, "pno", 11.30, 2.0, 43, 0.27, pan=-0.15, ped=ped, jit=0.0, vj=0.0)
    c.play(pno, "pno", 13.40, 2.0, 45, 0.26, pan=-0.15, ped=ped, jit=0.0, vj=0.0)
    pat = {0: [43, 50, 55, 59, 62, 66, 62, 59], 1: [45, 52, 57, 61, 64, 69, 64, 61]}
    for k in range(16):
        b = k * 0.5
        t0 = sm(b)
        if min(abs(t0 - q) for q in UI_SFX) < 0.16:
            continue
        m = pat[0 if b < 4 else 1][k % 8]
        v = 0.36 + (0.04 if k % 2 == 0 else 0.0) - 0.06 * (b >= 7)
        c.play(harp, "harp_sp", t0, 0.6, m, v, pan=-0.25 + 0.5 * (m - 43) / 26, jit=0.0, vj=0.0)
    for inst, m, t, d, pan in [("vc", 43, 11.3, 2.1, -0.25), ("vla", 59, 11.3, 2.1, 0.25), ("vla", 62, 11.3, 2.1, 0.05),
                               ("vc", 45, 13.4, 2.4, -0.25), ("vla", 61, 13.4, 2.4, 0.25), ("vla", 64, 13.4, 2.4, 0.05)]:
        c.play(I[inst], "str_sp", t, d, m, 0.36, pan=pan, attack=0.5, release=0.6, legato=1.03, jit=0.0, vj=0.0)
    autos["str_sp"] = [(0, -3), (11.3, -3), (12.5, 0), (15.3, 0), (15.9, -8), (LEN, -8)]


def winter(c, mix, I, autos):
    pno, harp = I["pno"], I["harp"]
    ped = [(15.78, 19.92), (19.94, 21.93), (21.96, 23.575)]
    for t0, m, v, pan in [(15.82, 35, 0.24, -0.15), (15.83, 42, 0.18, -0.1), (16.75, 78, 0.23, 0.08), (18.35, 76, 0.21, 0.08),
                          (19.95, 74, 0.21, 0.08), (19.95, 43, 0.15, -0.15), (21.95, 73, 0.26, 0.08), (21.95, 45, 0.2, -0.15), (22.8, 71, 0.29, 0.08)]:
        c.play(pno, "pno", t0, 0.6, m, v, pan=pan, ped=ped, jit=0.0, vj=0.0)
    for inst, m, pan in [("vc", 47, -0.25), ("vla", 54, 0.25), ("vla", 62, 0.0), ("vln", 71, 0.3)]:
        c.play(I[inst], "land", 15.8, 0.9, m, 0.36, pan=pan, attack=0.3, release=0.8, jit=0.0, vj=0.0)
    autos["land"] = [(0, -8), (15.8, -8), (16.2, -14), (16.9, -40), (17.4, -120), (LEN, -120)]
    for i, m in enumerate([90, 95]):
        c.synth(E.synth_pad, "wair", 15.8, 5.6, m, 0.012, pan=-0.4 + 0.8 * i, attack=1.5, release=1.0, bright=3500, kind="tri", jit=0.0, vj=0.0)
    for i, m in enumerate([93, 100]):
        c.synth(E.synth_pad, "wair", 21.6, 1.97, m, 0.014, pan=0.4 - 0.8 * i, attack=1.4, release=0.3, bright=4500, kind="tri", jit=0.0, vj=0.0)
    autos["wair"] = [(0, 0), (21.6, 0), (23.0, 3), (23.55, 3), (23.6, -6), (LEN, -6)]
    mix.add("wair", oneshot(ID + ("Mark Trees", "Legacy", "windchimes_slowAsc1.wav"), start=1.0, dur=2.6, fade=0.8), 21.85, 0.3, 0.5)
    for inst, m, pan in [("vc", 45, -0.25), ("vla", 52, 0.2), ("vla", 57, -0.05), ("vln", 73, -0.3), ("vln", 76, 0.3)]:
        c.play(I[inst], "inhale", 21.65, 1.95, m, 0.55, pan=pan, attack=1.2, release=0.1, jit=0.0, vj=0.0)
    gl = [57, 59, 61, 62, 64, 66, 67, 69, 71, 73, 74, 76, 78, 79, 81]
    for i, m in enumerate(gl):
        c.play(harp, "inhale", 23.15 + i * 0.027, 0.4, m, 0.3 + 0.25 * i / len(gl), pan=-0.3 + 0.6 * i / len(gl), jit=0.0, vj=0.0)
    end_at(mix, "inhale", rev_cym(1.2, 2.2), 23.572, 0.1, 0.35)
    autos["inhale"] = [(0, -120), (21.64, -120), (21.65, -26), (22.6, -12), (23.45, -1), (23.54, 0), (23.574, -60), (23.59, -120), (LEN, -120)]


def climax(c, mix, I, autos):
    pno, vln, vla, vc, cb, harp, chimes, glock = I["pno"], I["vln"], I["vla"], I["vc"], I["cb"], I["harp"], I["chimes"], I["glock"]
    tI = interp_map([(0, CLIMAX), (4, 26.06), (6, RESOLVE), (10, 30.0)])
    segs = [(0, 2, "D", 38), (2, 3, "D/F#", 42), (3, 4, "Gadd9", 43), (4, 5, "Em7", 40), (5, 5.5, "A7sus4", 45), (5.5, 6, "A7", 45)]
    mel = [(0, 1, 69), (1, 1.5, 78), (2.5, 0.5, 79), (3, 1, 81), (4, 0.5, 79), (4.5, 0.5, 78), (5, 1, 76)]
    pedI = [(tI(b0) + 0.06, tI(b1) + 0.02) for b0, b1, _, _ in segs]
    for b, d, m in mel:
        t0 = tI(b)
        dd = tI(b + d) - t0
        v = 0.74 + 0.06 * (m >= 79)
        jit = 0.0 if b == 0 else 0.006
        c.play(vln, "mel", t0, dd, m, v, pan=-0.12, attack=0.06 if d < 1 else 0.09, legato=1.06, jit=jit, vj=0.0, swell=0.08)
        c.play(vla, "mel", t0, dd, m - 12, v - 0.12, pan=0.2, gain=0.55, attack=0.08, legato=1.06, jit=jit, vj=0.0)
        c.play(pno, "pmel", t0, dd, m + 12, 0.5 + 0.04 * (m >= 79), pan=0.1, ped=pedI, jit=jit, vj=0.01)
    for b, m, v in [(0, 81, 0.42), (1, 90, 0.38), (3, 93, 0.4)]:
        c.play(chimes, "bell", tI(b), 1.5, m, v, pan=0.3, gain=0.5, jit=0.0, vj=0.0)
    mix.add("bell", oneshot(ID + ("Tubular Bells 2", "TB_hit_D4_v2_1.wav"), dur=6.0, fade=2.0), CLIMAX, 0.0, 0.5)
    mix.add("bell", oneshot(ID + ("Mark Trees", "Legacy", "windchimes_fastAsc1.wav"), dur=3.5, fade=1.5), CLIMAX, -0.2, 0.3)
    c.play(glock, "bell", CLIMAX, 1.0, 86, 0.3, pan=0.35, gain=0.35, jit=0.0, vj=0.0)
    for b0, b1, sym, bn in segs:
        t0, t1 = tI(b0), tI(b1)
        c.play(vc, "str", t0, t1 - t0, bn if bn >= 40 else bn + 12, 0.58, pan=-0.25, attack=0.05, release=0.3, legato=1.03, jit=0.0, vj=0.0)
        c.play(cb, "str", t0, t1 - t0, bn - 12 if bn - 12 >= 28 else bn, 0.55, pan=0.1, gain=0.7, attack=0.06, release=0.3, legato=1.03, jit=0.0, vj=0.0)
        for i, m in enumerate(E.tones(sym, 57, 70)[:2]):
            c.play(vla, "str", t0, t1 - t0, m, 0.5, pan=0.3 - 0.3 * i, gain=0.7, attack=0.06, release=0.3, legato=1.03, jit=0.0, vj=0.0)
        sp = E.spread(sym, bn)
        lh = sorted(set([bn] + sp[1:] + [x + 12 for x in sp[1:3]]))
        lh = [m for m in lh if m <= 69]
        for k in range(int(round((b1 - b0) * 2))):
            bb = b0 + k * 0.5
            m = lh[[0, 1, 2, 3, 2, 1][k % 6] % len(lh)]
            c.play(pno, "plh", tI(bb), tI(bb + 0.5) - tI(bb), m, 0.4 + (0.06 if k == 0 else 0.0), pan=-0.12, ped=pedI, jit=0.0 if bb == 0 else 0.004, vj=0.015)
        hp_ = E.tones(sym.split("/")[0], 62, 88)
        for k in range(int(round((b1 - b0) * 4))):
            bb = b0 + k * 0.25
            m = hp_[(k + int(b0 * 4)) % len(hp_)]
            c.play(harp, "harp", tI(bb), 0.3, m, 0.38 + (0.06 if k % 4 == 0 else 0.0), pan=0.35 * np.sin(bb * 2.1), jit=0.0 if bb == 0 else 0.004, vj=0.02)

    TR = RESOLVE
    for i, (m, v) in enumerate([(38, 0.32), (45, 0.27), (54, 0.25), (64, 0.24), (69, 0.24)]):
        c.play(pno, "pno", TR + 0.03 * i, 2.6, m, v, pan=-0.1, jit=0.0, vj=0.0)
    c.play(pno, "pmel", TR, 2.6, 86, 0.36, pan=0.1, jit=0.0, vj=0.0)
    c.play(pno, "pmel", 28.15, 1.8, 81, 0.25, pan=0.15, jit=0.0, vj=0.0)
    c.play(pno, "pmel", 28.7, 1.3, 90, 0.23, pan=0.2, jit=0.0, vj=0.0)
    c.play(vln, "mel", TR, 2.5, 74, 0.6, pan=-0.12, attack=0.08, release=1.2, jit=0.0, vj=0.0)
    for inst, m, pan, g in [("vc", 50, -0.25, 1.0), ("cb", 38, 0.1, 0.7), ("vla", 57, 0.3, 0.7), ("vla", 66, 0.0, 0.7), ("vln", 78, 0.3, 0.45)]:
        c.play(I[inst], "str", TR, 2.5, m, 0.48, pan=pan, gain=g, attack=0.12, release=1.2, jit=0.0, vj=0.0)
    c.play(chimes, "bell", TR, 2.0, 86, 0.36, pan=0.25, gain=0.5, jit=0.0, vj=0.0)
    for i, m in enumerate([50, 57, 62]):
        c.play(harp, "harp", TR + 0.1 * i, 1.0, m, 0.4 - 0.02 * i, pan=-0.2 + 0.2 * i, jit=0.0, vj=0.0)
    for m in (86, 93):
        c.synth(E.synth_pad, "cair", CLIMAX, LEN - CLIMAX, m, 0.02, pan=-0.4 if m == 86 else 0.4, attack=0.8, release=1.5, bright=3500, kind="tri", jit=0.0)
    res = [(0, 0), (27.1, 0), (27.4, -4), (28.0, -7), (28.9, -12), (29.5, -18), (LEN, -26)]
    for b in ("str", "mel", "harp", "cair"):
        autos[b] = res
    autos["pmel"] = [(0, 0), (27.3, 0), (27.4, -4), (LEN, -4)]


def score(I):
    mix = E.Mix(LEN, seed=51)
    c = Ctx(E.Tempo(60), mix, seed=51)
    autos = {}
    wish_world(c, mix, I, autos)
    rewind(c, mix, I, autos)
    spring(c, mix, I, autos)
    winter(c, mix, I, autos)
    climax(c, mix, I, autos)
    sends = {"pno": {"room": 0.3, "hall": 0.18}, "plh": {"room": 0.3, "hall": 0.12}, "pmel": {"room": 0.3, "hall": 0.2}, "pad": {"hall": 0.5},
             "air": {"hall": 0.9}, "hstr": {"hall": 0.6}, "spark": {"hall": 0.75}, "rw": {"hall": 0.5}, "rfx": {"hall": 0.35},
             "gliss": {"hall": 0.6}, "land": {"hall": 0.5}, "inhale": {"hall": 0.4}, "mel": {"hall": 0.42}, "str": {"hall": 0.45},
             "harp": {"hall": 0.45}, "bell": {"hall": 0.6}, "cair": {"hall": 0.9}, "harp_sp": {"hall": 0.42}, "str_sp": {"hall": 0.45},
             "wair": {"hall": 0.9}}
    gains = {"pno": 1.0, "plh": 0.5, "pmel": 1.7, "pad": 0.8, "air": 0.4, "hstr": 1.1, "spark": 0.45, "rw": 2.5, "rfx": 0.4,
             "gliss": 2.1, "land": 1.2, "inhale": 1.6, "mel": 6.4, "str": 2.2, "harp": 3.2, "bell": 1.5, "cair": 0.3, "harp_sp": 5.4,
             "str_sp": 2.1, "wair": 0.4}
    fx = {"air": lambda x: E.lowpass(x, 3500, 2), "cair": lambda x: E.lowpass(x, 3500, 2), "pad": lambda x: E.lowpass(x, 1400, 2),
          "hstr": lambda x: E.filt(E.lowpass(x, 7000, 2), E.biquad_peak(2500, -4.0, 0.7)), "mel": lambda x: E.lowpass(x, 9000, 2),
          "str": lambda x: E.lowpass(x, 9000, 2), "rw": lambda x: E.lowpass(x, 9000, 2), "spark": lambda x: E.highpass(x, 400, 2),
          "wair": lambda x: E.highpass(E.lowpass(x, 6000, 2), 400, 2), "str_sp": lambda x: E.lowpass(x, 9000, 2)}
    return mix, sends, gains, fx, autos


def render(mix, sends, gains, fx, autos, irs):
    for c in getattr(mix, "ctxs", []):
        c.flush()
    dry = np.zeros((N, 2), np.float32)
    wet_in = {k: np.zeros((N, 2), np.float32) for k in irs}
    stems = {}
    for name, buf in mix.buses.items():
        b = buf * gains.get(name, 1.0)
        if name in fx:
            b = fx[name](b)
        if name in autos:
            b = b * curve(autos[name])[:, None]
        stems[name] = b
        dry += b
        for rv, amt in sends.get(name, {}).items():
            wet_in[rv] += b * amt
    wet = np.zeros((N, 2), np.float32)
    for k, ir in irs.items():
        if np.abs(wet_in[k]).max() > 0:
            wet += E.convolve(wet_in[k], ir)[:N]
    return dry + wet, stems


def carve(x, windows, depth_db=-4.0, lo=320, hi=4000, ramp=0.2):
    sos = signal.butter(2, [lo, hi], "bandpass", fs=SR, output="sos")
    band = signal.sosfiltfilt(sos, x, axis=0).astype(np.float32)
    k = 1 - E.db(depth_db)
    pts = [(0, 0)]
    for a, b in windows:
        pts += [(a - ramp, 0), (a, k), (b, k), (b + ramp, 0)]
    pts.append((LEN, 0))
    g = np.interp(tgrid(), [p[0] for p in pts], [p[1] for p in pts]).astype(np.float32)
    return (x - band * g[:, None]).astype(np.float32)


def build():
    I = instruments()
    irs = {"hall": E.make_ir(3.8, 0.03, seed=61, hf=0.5), "room": E.make_ir(2.2, 0.02, seed=62, hf=0.45)}
    x, stems = render(*score(I), irs)
    x = carve(x, VOICE)
    fade = np.ones(N, np.float32)
    k = sec(0.8)
    fade[-k:] = np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    x *= fade[:, None]
    return x, stems


def rms_db(x):
    return float(10 * np.log10(np.mean(x ** 2) + 1e-20))


def band_rms_db(x, lo, hi):
    sos = signal.butter(4, [lo, hi], "bandpass", fs=SR, output="sos")
    y = signal.sosfiltfilt(sos, x.mean(1))
    return float(10 * np.log10(np.mean(y ** 2) + 1e-20))


def onset_at(x, target):
    m = x.mean(1)
    a = sec(target - 0.2)
    e = np.sqrt(uniform_filter1d(m[a: sec(target + 0.3)] ** 2, sec(0.004)) + 1e-20)
    le = 20 * np.log10(e)
    rel = lambda t: sec(t) - a
    floor = float(np.median(le[rel(target - 0.025): rel(target - 0.005)]))
    plateau = float(np.median(le[rel(target + 0.02): rel(target + 0.2)]))
    thr = floor + 0.5 * (plateau - floor)
    i0 = rel(target - 0.03)
    i_cross = i0 + int(np.argmax(le[i0:] > thr))
    d = np.diff(uniform_filter1d(le, sec(0.003)))
    i_rise = i0 + int(np.argmax(d[i0: rel(target + 0.1)]))
    pre = rms_db(m[sec(target - 0.1): sec(target - 0.005)])
    post = rms_db(m[sec(target): sec(target + 0.2)])
    return {"floor_4ms_dB": round(floor, 1), "plateau_4ms_dB": round(plateau, 1), "pre_100ms_rms_dB": round(pre, 1), "post_200ms_rms_dB": round(post, 1),
            "jump_dB": round(post - pre, 1), "onset_halfway_s": round((a + i_cross) / SR, 4), "onset_maxrise_s": round((a + i_rise) / SR, 4)}


def accent_at(x, t, win=0.15):
    m = x.mean(1)
    e = 10 * np.log10(uniform_filter1d(m ** 2, sec(0.01)) + 1e-20)
    a, b = sec(t - win), sec(t + win)
    lag = sec(0.02)
    rise = e[a:b] - e[a - lag: b - lag]
    ctx = e[sec(t - 0.6): sec(t + 0.6)]
    return {"max_rise_20ms_dB": round(float(rise.max()), 1), "local_max_dB": round(float(e[a:b].max()), 1), "context_median_dB": round(float(np.median(ctx)), 1)}


def rms400(x, a, b):
    ts = np.arange(a, b - 0.39, 0.05)
    v = [rms_db(x[sec(t): sec(t + 0.4)]) for t in ts]
    i = int(np.argmax(v))
    return round(v[i], 1), round(float(ts[i]) + 0.2, 2)


def analyze(x):
    res = {"samples": int(len(x)), "seconds": len(x) / SR, "sr": SR, "peak_dBFS": round(20 * np.log10(np.abs(x).max()), 2),
           "true_peak_dBTP": round(E.true_peak_db(x), 2), "lufs": round(E.lufs(x), 2)}
    rows = []
    for name, a, b in SECTIONS:
        seg = x[sec(a): sec(b)]
        mx, at = rms400(x, a, b)
        rows.append({"section": name, "from": a, "to": b, "rms_dBFS": round(rms_db(seg), 1), "rms400_max_dBFS": mx, "rms400_max_at_s": at,
                     "peak_dBFS": round(20 * np.log10(np.abs(seg).max() + 1e-12), 1)})
    res["sections"] = rows
    res["rewind_peak"] = dict(zip(("rms400_dBFS", "at_s"), rms400(x, 7.7, 11.3)))
    res["ui_sfx_accents"] = {f"{t:.2f}": accent_at(x, t) for t in UI_SFX + [CLICK]}
    res["climax_onset"] = onset_at(x, CLIMAX)
    vb = {}
    for a, b in VOICE:
        seg = x[sec(a): sec(b)]
        vb[f"{a}-{b}"] = {"rms_dBFS": round(rms_db(seg), 1), "band300-4k_dBFS": round(band_rms_db(seg, 300, 4000), 1)}
    seg = x[sec(CLIMAX): sec(RESOLVE)]
    vb["climax_ref"] = {"rms_dBFS": round(rms_db(seg), 1), "band300-4k_dBFS": round(band_rms_db(seg, 300, 4000), 1)}
    res["voice_windows"] = vb
    res["last_sample_abs"] = float(np.abs(x[-1]).max())
    res["rms_last_0.2s_dBFS"] = round(rms_db(x[-sec(0.2):]), 1)
    return res


def spectro(x, path_, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    mono = x.mean(1)
    f, t, Z = signal.stft(mono, SR, nperseg=4096, noverlap=3584)
    S = 20 * np.log10(np.abs(Z) + 1e-9)
    top = S.max()
    fig, ax = plt.subplots(2, 1, figsize=(16, 9), gridspec_kw={"height_ratios": [3, 1]}, sharex=True)
    ax[0].pcolormesh(t, np.maximum(f, 1), S, vmin=top - 90, vmax=top, shading="auto", cmap="magma")
    ax[0].set_yscale("log")
    ax[0].set_ylim(25, 20000)
    ax[0].set_ylabel("Hz")
    ax[0].set_title(title)
    lo_, hi_ = np.log10(300 / 25) / np.log10(20000 / 25), np.log10(4000 / 25) / np.log10(20000 / 25)
    for a, b in VOICE:
        ax[0].axvspan(a, b, ymin=lo_, ymax=hi_, fill=False, ec="c", lw=1.0)
    r = 10 * np.log10(uniform_filter1d(mono ** 2, sec(0.05)) + 1e-12)
    tt = np.arange(len(r)) / SR
    ax[1].plot(tt[::100], r[::100], lw=0.8)
    ax[1].set_ylim(-80, 0)
    ax[1].set_ylabel("RMS 50ms dB")
    ax[1].grid(alpha=0.3)
    for _, a, _ in SECTIONS[1:]:
        for k in range(2):
            ax[k].axvline(a, color="w" if k == 0 else "k", lw=0.6, alpha=0.7)
    ax[1].set_xlim(0, LEN)
    ax[1].set_xticks(np.arange(0, 31, 1))
    plt.tight_layout()
    plt.savefig(path_, dpi=72)
    plt.close(fig)


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    raw, _ = build()
    x, info = E.master(raw, loop=False, target=-18.0, ceiling=-1.0, voice_dip=-2.0, fade_end=None)
    x = x[:N]
    if len(x) < N:
        x = np.vstack([x, np.zeros((N - len(x), 2), np.float32)])
    x[-1] = 0.0
    sf.write(WAV, x, SR, subtype="PCM_24")
    y, sr = sf.read(WAV, always_2d=True, dtype="float64")
    assert sr == SR and len(y) == N and y.shape[1] == 2
    res = analyze(y)
    res["limiter_min_gain"] = round(info["min_gain"], 3)
    with open(REPORT, "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    spectro(y, PNG, f"trailer_cue  {res['seconds']:.3f}s  {res['lufs']} LUFS  TP {res['true_peak_dBTP']} dBTP")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
