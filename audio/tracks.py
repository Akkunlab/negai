import numpy as np

import engine as E
from engine import SR, Mix, Tempo, chord, bass_note, spread, tones

THEME = [
    (0, 1, 69), (1, 2, 78), (3, 1, 76),
    (4, 1, 74), (5, .5, 73), (5.5, .5, 74), (6, 2, 71),
    (8, 1, 67), (9, 2, 76), (11, 1, 74),
    (12, 1.5, 73), (13.5, .5, 71), (14, 2, 69),
    (16, 1, 69), (17, 2, 78), (19, 1, 79),
    (20, 1.5, 81), (21.5, .5, 79), (22, 1, 78), (23, 1, 76),
    (24, 1, 76), (25, 1, 74), (26, 1, 71), (27, 1, 73),
    (28, 4, 74),
]
THEME_CHORDS = ["D", "Bm7", "Gmaj7", "Aadd9", "D/F#", "Gadd9", ("Em7", "A7"), "Dadd9"]

THEME_34 = [
    (0, 1, 69), (1, 1.5, 78), (2.5, .5, 76),
    (3, 1, 74), (4, .5, 73), (4.5, .5, 74), (5, 1, 71),
    (6, 1, 67), (7, 1.5, 76), (8.5, .5, 74),
    (9, 1.5, 73), (10.5, .5, 71), (11, 1, 69),
    (12, 1, 69), (13, 1.5, 78), (14.5, .5, 79),
    (15, 1.5, 81), (16.5, .5, 79), (17, .5, 78), (17.5, .5, 76),
    (18, 1, 76), (19, 1, 74), (20, .5, 71), (20.5, .5, 73),
    (21, 3, 74),
]


def tr(seq, semis):
    return [(b, d, m + semis) for b, d, m in seq]


def remap(seq, mp):
    return [(b, d, mp.get(m, m)) for b, d, m in seq]


def bar_chords(chs, beats_per_bar):
    out = []
    for i, c in enumerate(chs):
        b0 = i * beats_per_bar
        if isinstance(c, tuple):
            h = beats_per_bar / 2
            out.append((b0, h, c[0]))
            out.append((b0 + h, h, c[1]))
        else:
            out.append((b0, beats_per_bar, c))
    return out


class Ctx:
    def __init__(self, tempo, mix, seed=0):
        self.tp = tempo
        self.mix = mix
        self.rng = np.random.default_rng(seed)
        self.pending = []
        mix.ctxs = getattr(mix, "ctxs", []) + [self]

    def T(self, beat, jit=0.006):
        return self.tp.t(beat) + (self.rng.normal(0, jit) if jit else 0.0)

    def D(self, beat, d):
        return self.tp.t(beat + d) - self.tp.t(beat)

    def play(self, inst, bus, beat, d, midi, vel, pan=0.0, gain=1.0, jit=0.006, vj=0.03, legato=1.0, ped=None, **kw):
        t0 = self.T(beat, jit)
        end = beat + d * legato
        if ped:
            for a, b in ped:
                if a <= end < b and beat < b:
                    end = max(end, b)
                    break
        dur = max(0.03, self.tp.t(end) - t0)
        v = float(np.clip(vel + (self.rng.normal(0, vj) if vj else 0), 0.02, 1.0))
        kw.setdefault("layer_vel", float(np.clip(vel, 0.02, 1.0)))
        if isinstance(inst, E.PianoSampler):
            self.pending.append((inst, bus, t0, dur, midi, v, pan, gain, kw))
            return
        y = inst.render(midi, v, dur, **kw)
        self.mix.add(bus, y, t0, pan, gain)

    def flush(self):
        ev = sorted(self.pending, key=lambda e: e[2])
        self.pending = []
        nxt = {}
        for i in range(len(ev) - 1, -1, -1):
            key = (id(ev[i][0]), ev[i][4])
            ev[i] = ev[i] + (nxt.get(key),)
            nxt[key] = ev[i][2]
        for inst, bus, t0, dur, midi, v, pan, gain, kw, t1 in ev:
            kw = dict(kw)
            if t1 is not None and t1 < t0 + dur:
                dur = max(0.03, t1 - t0)
                kw["release"] = 0.12
            y = inst.render(midi, v, dur, **kw)
            self.mix.add(bus, y, t0, pan, gain)

    def synth(self, fn, bus, beat, d, midi, vel, pan=0.0, gain=1.0, jit=0.003, vj=0.02, **kw):
        t0 = self.T(beat, jit)
        dur = self.D(beat, d)
        v = float(np.clip(vel + (self.rng.normal(0, vj) if vj else 0), 0.01, 1.5))
        y = fn(midi, dur, v, **kw)
        self.mix.add(bus, y, t0, pan, gain)


def pedal_from(chs, lift=0.12, catch=0.03):
    segs = []
    for b, d, _ in chs:
        segs.append((b + lift, b + d + catch))
    return segs


def arc(x, lo, hi, peak=0.7):
    x = np.clip(x, 0, 1)
    return lo + (hi - lo) * (np.sin(np.pi * np.clip(x / peak, 0, 1) / 2) if x < peak else np.cos(np.pi / 2 * (x - peak) / (1 - peak)) * 0.5 + 0.5)


def phrase_vel(beat, start, length, lo, hi):
    return float(arc((beat - start) / length, lo, hi))


def title():
    bpm, bpb, bars = 60, 4, 20
    tp = Tempo(bpm, [(0, 60), (14, 59), (16, 60), (46, 58.5), (48, 60), (78, 58), (80, 60)])
    L = tp.t(bars * bpb)
    mix = Mix(L + 10, seed=11)
    c = Ctx(tp, mix, seed=11)
    lib = E.lib()
    vln, vla, vc, cb = lib["violins"](21), lib["violas"](22), lib["celli"](23), lib["bass"](24)
    chimes, tub, vib = lib["chimes"](25), lib["tubular"](26), lib["vibes_bowed"](27)
    plan = ["Dadd9", "Gmaj7/D", "Bm7", ("Asus4", "A")] + THEME_CHORDS + ["Bm7", "Gmaj7", "Em7", ("Asus4", "A")] + ["Dadd9", "Gmaj7/D", "Em7", ("Asus4", "A")]
    chs = bar_chords(plan, bpb)
    for b, d, sym in chs:
        bar = int(b // bpb)
        dyn = 0.36 + 0.1 * np.sin(np.pi * ((b % 16) / 16))
        bn = bass_note(sym, 38)
        c.play(vc, "str", b, d, bn, dyn, pan=-0.15, legato=1.04, attack=0.7, jit=0.02, release=2.0)
        c.play(cb, "str", b, d, bn - 12 if bn - 12 >= 28 else bn, dyn - 0.08, pan=0.1, gain=0.55, legato=1.04, attack=0.9, jit=0.02, release=2.0)
        mid = [m for m in tones(sym, 52, 66) if m != bn][:3]
        for i, m in enumerate(mid[:2] if len(mid) > 2 else mid):
            c.play(vla, "str", b, d, m, dyn - 0.05, pan=0.2 - 0.2 * i, gain=0.6, legato=1.04, attack=0.9, jit=0.02, release=2.0)
        in_theme = 16 <= b < 48
        if not in_theme:
            hi = [m for m in tones(sym, 69, 81)]
            pick = [hi[0], hi[-1]] if len(hi) > 1 else hi
            for i, m in enumerate(pick):
                c.play(vln, "str", b, d, m, dyn - 0.08, pan=-0.35 + 0.7 * i, gain=0.38, legato=1.04, attack=1.2, jit=0.02, release=2.0)
        for m in tones(sym, 86, 98)[:2]:
            c.synth(E.synth_pad, "air", b, d * 1.02, m, 0.022, pan=c.rng.uniform(-0.6, 0.6), attack=1.8, release=3.0, bright=3500, kind="tri")
    mel = tr(THEME, 0)
    for b, d, m in mel:
        bb = b + 16
        v = phrase_vel(b % 16, 0, 16, 0.38, 0.48)
        c.play(vln, "mel", bb, d, m, v, pan=-0.1, legato=1.06 if d >= 1 else 1.1, attack=0.18 if d >= 1 else 0.08, jit=0.012, swell=0.12)
        c.play(vib, "mel", bb, d, m, 0.45, pan=0.25, gain=0.18, legato=1.0, attack=0.25, jit=0.008)
    for b, d, m in mel:
        if b % 4 == 0 or d >= 2:
            c.play(chimes, "bell", b + 16, 2, m + 12, 0.35 + 0.08 * (d >= 2), pan=0.3, gain=0.28, jit=0.008)
    head = [(0, 2, 69), (2, 4, 78), (6, 2, 76), (8, 4, 74), (12, 2, 74), (14, 2, 73)]
    for b, d, m in head:
        c.play(chimes, "bell", b, d, m, 0.34 if b == 0 else 0.4, pan=-0.2, gain=0.3, jit=0.01)
    head2 = [(48, 1, 81), (49, 2, 90), (51, 1, 88), (52, 2, 86), (54, 1, 85), (55, 1, 83), (56, 1, 81), (57, 2, 90), (59, 1, 91),
             (60, 1.5, 93), (61.5, .5, 91), (62, 1, 90), (63, 1, 88)]
    for b, d, m in head2:
        c.play(chimes, "bell", b, d, m - 12, 0.4, pan=0.25 * np.sin(b), gain=0.42, jit=0.01)
    tail = [(64, 4, 74), (68, 2, 78), (70, 2, 76), (72, 3, 71), (76, 2, 74), (78, 2, 73)]
    for b, d, m in tail:
        c.play(chimes, "bell", b, d, m, 0.33, pan=-0.2, gain=0.4, jit=0.01)
    for b in (16, 48):
        c.play(tub, "toll", b, 6, 62, 0.35, pan=0.0, gain=0.5, jit=0.0)
    irs = {"hall": E.make_ir(4.8, 0.035, seed=5, hf=0.45)}
    sends = {"str": {"hall": 0.5}, "mel": {"hall": 0.45}, "bell": {"hall": 0.8}, "toll": {"hall": 0.7}, "air": {"hall": 0.9}}
    gains = {"str": 0.6, "mel": 3.0, "bell": 0.75, "toll": 0.7, "air": 0.3}
    fx = {"air": lambda x: E.lowpass(x, 3500, 2), "str": lambda x: E.lowpass(x, 9000, 2),
          "mel": lambda x: E.filt(E.lowpass(x, 7000, 2), E.biquad_peak(3000, -3.0, 0.8)), "bell": lambda x: E.filt(x, E.biquad_peak(3000, -3.0, 0.8))}
    x = E.render_mix(mix, sends, irs, loop_len=L, bus_gain=gains, bus_fx=fx)
    return x, True


def now():
    bpm, bpb = 100, 4
    plan = ["D", "Bm7", "Gmaj7", ("Asus4", "A")] + THEME_CHORDS + ["Em7", "F#m7", "Gmaj7", ("Asus4", "A7")] + THEME_CHORDS + ["D", "Bm7", "Gmaj7", ("Asus4", "A")]
    bars = len(plan)
    tp = Tempo(bpm, [(0, 100), (bars * bpb, 100)])
    L = tp.t(bars * bpb)
    mix = Mix(L + 8, seed=12)
    c = Ctx(tp, mix, seed=12)
    lib = E.lib()
    pno = lib["piano"](31)
    chs = bar_chords(plan, bpb)
    ped = pedal_from(chs, lift=0.1, catch=0.04)
    pat = [0, 1, 2, 3, 1, 2, 3, 2]
    for b, d, sym in chs:
        bar = int(b // bpb)
        bn = bass_note(sym, 38)
        lowp = 0.34 if bar < 4 or bar >= bars - 4 else 0.38
        c.play(pno, "pno", b, min(d, 2), bn, lowp + 0.04, pan=-0.2, ped=ped, jit=0.005)
        if d >= 4:
            c.play(pno, "pno", b + 2, 2, bn + 7 if bn + 7 < 55 else bn - 5, lowp - 0.02, pan=-0.2, ped=ped, jit=0.005)
        hi_lo = 55 if 4 <= bar < 12 else 52
        tl = [m for m in tones(sym, hi_lo, hi_lo + 16)][:4]
        while len(tl) < 4:
            tl.append(tl[-1] + 12)
        nsx = int(d * 4)
        for k in range(nsx):
            bb = b + k * 0.25
            v = 0.24 + (0.06 if k % 4 == 0 else 0.02 if k % 2 == 0 else 0.0) + 0.03 * np.sin(np.pi * (bar % 4 + k / nsx) / 4)
            c.play(pno, "pno", bb, 0.25, tl[pat[k % 8]], v, pan=0.15, ped=ped, jit=0.004, vj=0.025)
    mel1 = [(b + 16, d, m + 12) for b, d, m in THEME]
    for b, d, m in mel1:
        v = phrase_vel(b - 16, 0, 32, 0.42, 0.55)
        c.play(pno, "pnomel", b, d, m, v, pan=0.05, ped=ped, jit=0.006)
    frag = [(48, 1, 71), (49, 2, 79), (51, 1, 78), (52, 1, 73), (53, 2, 81), (55, 1, 76), (56, 1, 74), (57, 2, 83), (59, 1, 81), (60, 2, 76), (62, 2, 73)]
    for b, d, m in frag:
        c.synth(E.synth_sine, "lead", b, d * 0.95, m, 0.085, pan=0.1, attack=0.03, release=0.4, vib=0.003, h2=0.15)
    for b, d, m in THEME:
        bb = b + 64
        v = phrase_vel(b, 0, 32, 0.08, 0.105)
        c.synth(E.synth_sine, "lead", bb, d * 0.96, m, v, pan=0.0, attack=0.025, release=0.5, vib=0.003, h2=0.18)
        c.synth(E.synth_bell, "lead", bb, d, m + 12, 0.02, pan=0.2, decay=0.6, ratio=2.0, index=1.0, release=0.4)
    rng = np.random.default_rng(7)
    for b, d, sym in chs:
        top = tones(sym, 86, 98)
        nsx = int(d * 4)
        for k in range(nsx):
            bb = b + k * 0.25
            if (k % 4 == 2 and rng.random() < 0.8) or (k % 4 == 3 and rng.random() < 0.25):
                m = top[rng.integers(len(top))]
                c.synth(E.synth_pluck, "blip", bb, 0.12, m, 0.05, pan=rng.uniform(-0.5, 0.5), decay=0.09, index=1.0, ratio=3.0)
            if k % 2 == 1:
                y = E.noise_burst(0.03, 0.012 if k % 4 == 3 else 0.007, 5000, 10000, seed=int(bb * 8))
                mix.add("tick", y, c.T(bb, 0.002), pan=0.35 if k % 4 == 1 else -0.35)
        bn = bass_note(sym, 38)
        for k in range(int(d * 2)):
            c.synth(E.synth_sine, "sub", b + k * 0.5, 0.35, bn, 0.10 if k % 2 == 0 else 0.06, attack=0.008, release=0.12)
    irs = {"room": E.make_ir(1.9, 0.015, seed=6, hf=0.55)}
    sends = {"pno": {"room": 0.28}, "pnomel": {"room": 0.35}, "lead": {"room": 0.4}, "blip": {"room": 0.5}, "tick": {"room": 0.15}}
    gains = {"pno": 0.64, "pnomel": 1.58, "lead": 0.71, "blip": 1.0, "tick": 1.0, "sub": 0.55}
    fx = {"blip": lambda x: E.pingpong(x, tp.t(0.75), 0.4, 0.5, 6), "sub": lambda x: E.lowpass(x, 160, 2)}
    x = E.render_mix(mix, sends, irs, loop_len=L, bus_gain=gains, bus_fx=fx)
    return x, True


def sato():
    bpb = 3
    G = -7
    plan = ["G", "Em7", "Cmaj7", ("Dsus4", "D")] + ["G", "Em7", "Cmaj7", "Dadd9", "G/B", "Cadd9", ("Am7", "D7"), "G"] * 2 + ["Em7", "Cmaj7", "Am7", "D7"]
    bars = len(plan)
    pts = [(0, 80)]
    for k in range(4, bars + 1, 4):
        pts += [(k * bpb - 1.0, 80), (k * bpb - 0.2, 75), (k * bpb, 80)]
    tp = Tempo(80, pts)
    L = tp.t(bars * bpb)
    mix = Mix(L + 8, seed=13)
    c = Ctx(tp, mix, seed=13)
    lib = E.lib()
    pno, rec, vc, vla, harp = lib["piano"](41), lib["recorder"](42), lib["celli"](43), lib["violas"](44), lib["harp"](45)
    chs = bar_chords(plan, bpb)
    ped = pedal_from(chs, 0.1, 0.04)
    for b, d, sym in chs:
        bar = int(b // bpb)
        bn = bass_note(sym, 40)
        sp = [m for m in tones(sym, 50, 64) if m != bn]
        acc = 0.3 if 12 <= bar < 20 else 0.34
        if d >= 3:
            c.play(pno, "pno", b, 1, bn, acc + 0.06, pan=-0.2, ped=ped, jit=0.008)
            seq = [sp[0], sp[1] if len(sp) > 1 else sp[0] + 12, sp[2] if len(sp) > 2 else sp[0] + 12, sp[1] if len(sp) > 1 else sp[0]]
            for k, m in enumerate(seq):
                c.play(pno, "pno", b + 1 + k * 0.5, 0.5, m, acc - 0.02 + (0.03 if k == 0 else 0), pan=-0.05, ped=ped, jit=0.008)
        else:
            c.play(pno, "pno", b, 0.5, bn, acc + 0.04, pan=-0.2, ped=ped, jit=0.008)
            for k, m in enumerate(sp[:2]):
                c.play(pno, "pno", b + 0.5 + k * 0.5, 0.5, m, acc - 0.03, pan=-0.05, ped=ped, jit=0.008)
        c.play(vc, "str", b, d, bn, 0.36 if bar < 4 or bar >= 20 else 0.4, pan=-0.25, gain=0.5, legato=1.03, attack=0.5, jit=0.015)
        if 4 <= bar < 20:
            mids = [m for m in tones(sym, 62, 74)][:2]
            for i, m in enumerate(mids):
                c.play(vla, "str", b, d, m, 0.34, pan=0.3 - 0.15 * i, gain=0.32, legato=1.03, attack=0.8, jit=0.015)
    m1 = tr(THEME_34, G)
    for b, d, m in m1:
        bb = b + 12
        v = phrase_vel(b, 0, 24, 0.42, 0.56)
        c.play(pno, "pnomel", bb, d, m + 12, v, pan=0.1, ped=ped, jit=0.01)
    for b, d, m in m1:
        bb = b + 36
        v = phrase_vel(b, 0, 24, 0.5, 0.75)
        c.play(rec, "rec", bb, d * (0.92 if d <= 0.5 else 0.97), m + 12, v, pan=0.15, attack=0.03, jit=0.01, release=0.18)
    counter = [59, 59, 60, 57, 62, 64, 60, 59]
    for i, m in enumerate(counter):
        c.play(vc, "cnt", 36 + i * 3, 3, m, 0.42 + 0.06 * np.sin(np.pi * i / 8), pan=-0.3, gain=0.55, legato=1.05, attack=0.35, jit=0.012)
    echo = [(60, 1, 62 + 12), (61, 1.5, 71 + 12), (62.5, .5, 69 + 12), (63, 3, 67 + 12)]
    for b, d, m in echo:
        c.play(rec, "rec", b, d * 0.95, m, 0.5, pan=0.15, attack=0.04, jit=0.01, release=0.2)
    for b, m in [(0, 74 + 12), (3, 71 + 12), (6, 76 + 12), (9, 74 + 12)]:
        c.play(harp, "harp", b + 2, 1, m, 0.35, pan=0.35, gain=0.35, jit=0.01)
    irs = {"room": E.make_ir(2.3, 0.02, seed=7, hf=0.3)}
    sends = {"pno": {"room": 0.3}, "pnomel": {"room": 0.33}, "rec": {"room": 0.35}, "str": {"room": 0.4}, "cnt": {"room": 0.4}, "harp": {"room": 0.5}}
    gains = {"pno": 0.71, "pnomel": 1.34, "rec": 1.88, "str": 4.5, "cnt": 7.5, "harp": 5.6}
    fx = {"rec": lambda x: E.lowpass(x, 7500, 2), "str": lambda x: E.lowpass(x, 9000, 2), "cnt": lambda x: E.lowpass(x, 9000, 2)}
    x = E.render_mix(mix, sends, irs, loop_len=L, bus_gain=gains, bus_fx=fx)
    return x, True


def tenso():
    bpb = 4
    lyd = {67: 68, 79: 80, 55: 56}
    plan = ["Dmaj9", "E/D", "Dmaj9", "E/D"] + ["Dmaj9", "Bm9", "E/G#", "Aadd9", "D/F#", "F#m7", ("E", "A"), "Dmaj7#11"] * 2 + ["Dmaj9", "E/D", "Dmaj9", "E/D"]
    bars = len(plan)
    tp = Tempo(104, [(0, 104)])
    L = tp.t(bars * bpb)
    mix = Mix(L + 10, seed=14)
    c = Ctx(tp, mix, seed=14)
    lib = E.lib()
    glock, vib = lib["glock"](51), lib["vibes_bowed"](52)
    chs = bar_chords(plan, bpb)
    for b, d, sym in chs:
        bar = int(b // bpb)
        bn = bass_note(sym, 38)
        for m in tones(sym, 52, 71)[:4]:
            c.synth(E.synth_pad, "pad", b, d * 1.01, m, 0.08, pan=c.rng.uniform(-0.5, 0.5), attack=1.2, release=2.2, bright=1500, detune=11)
        c.synth(E.synth_sine, "sub", b, d * 0.98, bn, 0.16, attack=0.3, release=0.6)
        hi = tones(sym, 57, 86)
        n16 = int(d * 4)
        dens = 1.0 if 12 <= bar < 20 else 0.85
        seq = hi[:6] if bar < 12 else hi[2:8]
        if len(seq) < 4:
            seq = hi[-4:]
        order = list(range(len(seq))) + list(range(len(seq) - 2, 0, -1))
        for k in range(n16):
            if c.rng.random() > dens and k % 4 != 0:
                continue
            m = seq[order[(bar * 16 + k) % len(order)] % len(seq)]
            v = 0.085 + (0.025 if k % 4 == 0 else 0)
            c.synth(E.synth_pluck, "arp", b + k * 0.25, 0.2, m, v, pan=0.6 * np.sin(k * 0.9 + bar), decay=0.18, index=0.6, ratio=2.0)
        if bar < 4 or bar >= 20:
            for m in tones(sym, 74, 84)[:2]:
                c.play(vib, "glass", b, d, m, 0.4, pan=c.rng.uniform(-0.4, 0.4), gain=0.35, attack=0.8, jit=0.02)
    mel = remap(THEME, lyd)
    for rep, (off, oct_, vlo, vhi) in enumerate([(16, 0, 0.2, 0.28), (48, 0, 0.21, 0.3)]):
        for b, d, m in mel:
            v = phrase_vel(b, 0, 32, vlo, vhi)
            c.synth(E.synth_bell, "lead", b + off, d, m + oct_, v * 0.85, pan=-0.1, decay=1.4, ratio=3.5, index=1.0, release=0.9)
            c.synth(E.synth_sine, "lead", b + off, d * 0.95, m + oct_, v * 0.35, pan=0.1, attack=0.05, release=0.6, vib=0.002)
            if rep == 1 and (b % 4 == 0 or d >= 2):
                c.play(glock, "glk", b + off, 1, m + 12, 0.3, pan=0.3, gain=0.3, jit=0.004)
    irs = {"hall": E.make_ir(3.6, 0.03, seed=8, hf=0.85)}
    sends = {"pad": {"hall": 0.45}, "arp": {"hall": 0.35}, "lead": {"hall": 0.5}, "glass": {"hall": 0.6}, "glk": {"hall": 0.6}}
    gains = {"pad": 1.0, "arp": 1.0, "lead": 0.71, "glass": 3.2, "glk": 6.0, "sub": 0.44}
    fx = {"arp": lambda x: E.lowpass(E.pingpong(x, tp.t(0.75), 0.4, 0.4, 8), 5000, 2), "lead": lambda x: E.lowpass(E.pingpong(x, tp.t(1.5), 0.3, 0.25, 4), 7000, 2), "sub": lambda x: E.lowpass(x, 140, 2)}
    x = E.render_mix(mix, sends, irs, loop_len=L, bus_gain=gains, bus_fx=fx)
    return x, True


def crisis():
    bpb = 4
    plan = ["Dm", "Dm", "Bb/D", "Bb/D", "Gm/D", "Gm/D", "A/D", "A7/D", "Dm", "Eb/D", "Dm", "Eb/D", "Bb/D", "Gm/D", "A/D", "A7/D"]
    bars = len(plan)
    tp = Tempo(66, [(0, 66)])
    L = tp.t(bars * bpb)
    mix = Mix(L + 8, seed=15)
    c = Ctx(tp, mix, seed=15)
    lib = E.lib()
    cb, vc, trem, vla, vln = lib["bass"](61), lib["celli"](62), lib["cello_trem"](63), lib["violas"](64), lib["violins"](65)
    timp = lib["timpani"]
    bd = lib["bassdrum"]
    for i in range(0, bars, 2):
        b = i * bpb
        g = {0: 0.8, 2: 0.85, 4: 0.9, 6: 0.95, 8: 1.05, 10: 1.12, 12: 1.2, 14: 0.95}[i]
        c.play(cb, "low", b, 8, 38, 0.42, pan=0.0, gain=0.8 * g, legato=1.05, attack=1.2, swell=0.25, jit=0.0)
        c.play(vc, "low", b, 8, 38, 0.4, pan=-0.2, gain=0.6 * g, legato=1.05, attack=1.0, swell=0.25, jit=0.0)
        c.play(vc, "low", b, 8, 45, 0.38, pan=0.2, gain=0.45 * g, legato=1.05, attack=1.4, swell=0.3, jit=0.0)
    chs = bar_chords(plan, bpb)
    for b, d, sym in chs:
        bar = int(b // bpb)
        mids = [m for m in tones(sym, 53, 65) if m % 12 != 2][:2]
        for k, m in enumerate(mids):
            c.play(vla, "mid", b, d, m, 0.4, pan=0.3 - 0.6 * k, gain=0.9 + 0.25 * (8 <= bar < 14), legato=1.04, attack=0.9, jit=0.02, swell=0.2)
        if bar >= 8:
            tm = [m for m in tones(sym, 50, 60) if m % 12 != 2]
            if tm:
                c.play(trem, "trem", b, d, tm[0], 0.4, pan=-0.3, gain=1.6 if bar < 14 else 1.1, legato=1.02, attack=1.0, swell=0.4, jit=0.02)
    frag = [(0, 1, 57), (1, 2, 65), (3, 1, 64)]
    for k, start in enumerate([8, 24, 40, 56]):
        sh = [0, -2, 0, 1][k]
        for b, d, m in frag:
            c.play(vla, "frag", start + b, d * 1.02, m + sh, 0.42 + 0.02 * k, pan=-0.1, gain=1.1, legato=1.03, attack=0.12, jit=0.01, swell=0.15)
    c.play(vln, "high", 48, 8, 81, 0.25, pan=0.3, gain=0.35, attack=2.5, jit=0.0, swell=0.3)
    c.play(vln, "high", 52, 4, 82, 0.25, pan=-0.3, gain=0.28, attack=2.0, jit=0.0, swell=0.3)
    c.play(vln, "high", 56, 8, 81, 0.25, pan=0.3, gain=0.3, attack=2.5, jit=0.0, swell=0.2)
    rng = np.random.default_rng(3)
    for beat in range(bars * bpb):
        bar = beat // bpb
        k = "mp" if 8 <= bar < 14 else "pp"
        y = E.load(bd[k][rng.integers(len(bd[k]))])[: int(1.5 * SR)].copy()
        y[-int(0.3 * SR):] *= np.linspace(1, 0, int(0.3 * SR))[:, None]
        g = 0.5 + 0.12 * (8 <= bar < 14) + 0.03 * np.sin(beat * 0.7)
        mix.add("beat", y, c.T(beat, 0.004), 0.0, g)
        y2 = E.load(bd["pp"][rng.integers(len(bd["pp"]))])[: int(1.2 * SR)].copy()
        y2[-int(0.3 * SR):] *= np.linspace(1, 0, int(0.3 * SR))[:, None]
        mix.add("beat", y2, c.T(beat + 0.36, 0.004), 0.0, g * 0.45)
    for b in (0, 32):
        y = E.load(timp[2])[: int(4 * SR)].copy()
        y[-int(0.8 * SR):] *= np.linspace(1, 0, int(0.8 * SR))[:, None]
        mix.add("timp", y, c.T(b, 0), 0.0, 0.3)
    irs = {"hall": E.make_ir(3.2, 0.03, seed=9, hf=0.2)}
    sends = {"low": {"hall": 0.35}, "mid": {"hall": 0.45}, "trem": {"hall": 0.4}, "frag": {"hall": 0.45}, "high": {"hall": 0.7}, "beat": {"hall": 0.15}, "timp": {"hall": 0.4}}
    gains = {"low": 1.0, "mid": 1.43, "trem": 3.2, "frag": 5.0, "high": 2.7, "beat": 0.8, "timp": 2.5}
    fx = {"beat": lambda x: E.filt(E.highpass(E.lowpass(x, 260, 2), 58, 4), E.biquad_peak(110, 5.0, 1.0)), "low": lambda x: E.highpass(x, 55, 4), "timp": lambda x: E.highpass(x, 50, 4)}
    x = E.render_mix(mix, sends, irs, loop_len=L, bus_gain=gains, bus_fx=fx)
    return x, True


def ending_light():
    bpb = 4
    plan = ["Dadd9", "Gmaj7"] + THEME_CHORDS + THEME_CHORDS + ["Gmaj7", "Gm6", "Dadd9", "Dadd9"]
    bars = len(plan)
    tp = Tempo(66, [(0, 64), (8, 66), (36, 66), (40, 64), (44, 67), (68, 66), (72, 62), (80, 52), (84, 44), (88, 40)])
    mix = Mix(tp.t(bars * bpb) + 12, seed=16)
    c = Ctx(tp, mix, seed=16)
    lib = E.lib()
    pno, vln, vla, vc, cb = lib["piano"](71), lib["violins"](72), lib["violas"](73), lib["celli"](74), lib["bass"](75)
    tub, chimes = lib["tubular"](76), lib["chimes"](77)
    chs = bar_chords(plan, bpb)
    ped = pedal_from(chs, 0.12, 0.04)
    for b, d, sym in chs:
        bar = int(b // bpb)
        big = 10 <= bar < 18
        bn = bass_note(sym, 38)
        sp = spread(sym, bn)
        notes = sorted(set([bn] + [m for m in sp[1:]] + [m + 12 for m in sp[1:3]]))
        notes = [m for m in notes if m <= 76]
        n8 = int(d * 2)
        base = 0.3 if bar < 2 else (0.36 if not big else 0.48)
        if bar >= 20:
            base = 0.3
        for k in range(n8):
            m = notes[[0, 1, 2, 3, 4, 3, 2, 1][k % 8] % len(notes)]
            v = base + (0.06 if k % 4 == 0 else 0) + (0.05 if k == 0 else 0)
            c.play(pno, "pno", b + k * 0.5, 0.5, m, v, pan=-0.1, ped=ped, jit=0.007)
            if bar >= 21:
                break
        if bar >= 6:
            sv = 0.32 if not big else 0.5
            if bar >= 18:
                sv = 0.42
            c.play(vc, "str", b, d, bn, sv, pan=-0.3, gain=0.7, legato=1.04, attack=0.6, jit=0.015, swell=0.15)
            for i, m in enumerate([m for m in tones(sym, 57, 69)][:2]):
                c.play(vla, "str", b, d, m, sv - 0.04, pan=0.25 - 0.2 * i, gain=0.5, legato=1.04, attack=0.7, jit=0.015)
        if big or bar >= 18:
            c.play(cb, "str", b, d, bn - 12 if bn - 12 >= 28 else bn, 0.5, pan=0.1, gain=0.55, legato=1.04, attack=0.6, jit=0.015)
    for b, d, m in THEME:
        bb = b + 8
        v = phrase_vel(b, 0, 32, 0.45, 0.62)
        c.play(pno, "mel", bb, d, m, v, pan=0.05, ped=ped, jit=0.008)
    counter = [(0, 4, 62), (4, 4, 66), (8, 4, 67), (12, 2, 69), (14, 2, 61), (16, 4, 66), (20, 4, 62), (24, 2, 64), (26, 2, 67), (28, 4, 66)]
    for b, d, m in THEME:
        bb = b + 40
        v = phrase_vel(b, 0, 32, 0.6, 0.85)
        c.play(vln, "mel2", bb, d, m, v, pan=-0.15, legato=1.05, attack=0.1 if d < 1 else 0.15, jit=0.01, swell=0.1)
        c.play(vla, "mel2", bb, d, m - 12, v - 0.1, pan=0.2, gain=0.5, legato=1.05, attack=0.15, jit=0.01)
        c.play(pno, "mel", bb, d, m + 12, v - 0.18, pan=0.05, ped=ped, jit=0.008)
    for b, d, m in counter:
        c.play(vc, "cnt", b + 40, d, m - 12, 0.55, pan=-0.35, gain=0.75, legato=1.04, attack=0.25, jit=0.012)
    for b, v in [(40, 0.4), (60, 0.5)]:
        c.play(tub, "bell", b, 8, 62 if b == 40 else 69, v, gain=0.55, jit=0.0)
    for b, d, m in [(80, 2, 81), (82, 2, 90), (84, 1, 88), (85, 3, 86)]:
        c.play(chimes, "bell", b, d, m - 12, 0.38, pan=0.25, gain=0.75, jit=0.01)
    c.play(pno, "mel", 84, 6, 86, 0.3, pan=0.1, jit=0.0)
    c.play(pno, "pno", 84, 6, 50, 0.32, pan=-0.1, jit=0.0)
    c.play(pno, "pno", 84.05, 6, 57, 0.28, pan=-0.1, jit=0.0)
    c.play(pno, "pno", 84.1, 6, 64, 0.27, pan=-0.1, jit=0.0)
    c.play(pno, "pno", 84.15, 6, 66, 0.27, pan=-0.1, jit=0.0)
    irs = {"hall": E.make_ir(3.4, 0.03, seed=10, hf=0.5)}
    sends = {"pno": {"hall": 0.32}, "mel": {"hall": 0.35}, "mel2": {"hall": 0.45}, "str": {"hall": 0.45}, "cnt": {"hall": 0.45}, "bell": {"hall": 0.7}}
    gains = {"pno": 0.63, "mel": 1.58, "mel2": 4.4, "str": 1.2, "cnt": 2.3, "bell": 0.8}
    fx = {k: (lambda x: E.lowpass(x, 9000, 2)) for k in ("str", "mel2", "cnt")}
    x = E.render_mix(mix, sends, irs, loop_len=None, bus_gain=gains, bus_fx=fx)
    return x, False


def ending_dark():
    bpb = 4
    mn = {78: 77, 66: 65, 73: 72, 71: 70, 61: 60}
    plan = ["Dm", "Dm", "Dm", "Bbmaj7", "Gm6", "Am", "Dm/F", "Gm", ("Em7b5", "Am"), "Bbmaj7", "Bbmaj7", "Dm"]
    bars = len(plan)
    tp = Tempo(50, [(0, 50), (36, 48), (40, 44), (48, 40)])
    mix = Mix(tp.t(bars * bpb) + 14, seed=17)
    c = Ctx(tp, mix, seed=17)
    lib = E.lib()
    pno, vc, cb, vln = lib["piano"](81), lib["celli"](82), lib["bass"](83), lib["violins"](84)
    chs = bar_chords(plan, bpb)
    ped = pedal_from(chs, 0.15, 0.05)
    for b, d, sym in chs:
        bar = int(b // bpb)
        bn = bass_note(sym, 38)
        c.play(pno, "pno", b, d, bn - 12, 0.3, pan=-0.15, ped=ped, jit=0.01)
        if bar in (0, 4, 7, 10):
            c.play(pno, "pno", b + 2.5, 1.5, bn + 7, 0.2, pan=-0.1, ped=ped, jit=0.01)
        c.play(vc, "str", b, d, bn, 0.3, pan=-0.2, gain=0.45, legato=1.05, attack=1.5, jit=0.02, swell=0.2)
        if bar < 2 or bar >= 10:
            c.play(cb, "str", b, d, 38, 0.32, pan=0.1, gain=0.45, legato=1.05, attack=1.5, jit=0.02)
    mel = remap(THEME, mn)
    drop = {(5, .5), (5.5, .5), (13.5, .5), (21.5, .5)}
    for b, d, m in mel:
        if (b, d) in drop:
            continue
        bb = b + 8
        v = phrase_vel(b, 0, 32, 0.28, 0.4)
        dd = d * 0.7 if d <= 1 else d * 0.8
        c.play(pno, "mel", bb, dd, m, v, pan=0.05, jit=0.015, vj=0.04)
    c.play(pno, "mel", 40.5, 4, 69, 0.22, pan=0.1, jit=0.0)
    c.play(pno, "mel", 42, 3, 76, 0.18, pan=0.2, jit=0.0)
    c.play(vln, "high", 40, 8, 81, 0.2, pan=0.3, gain=0.25, attack=3.0, jit=0.0)
    c.play(pno, "pno", 44, 6, 26, 0.3, pan=-0.1, jit=0.0)
    c.play(pno, "pno", 44.1, 6, 38, 0.25, pan=-0.1, jit=0.0)
    irs = {"hall": E.make_ir(4.2, 0.04, seed=11, hf=0.25)}
    sends = {"pno": {"hall": 0.4}, "mel": {"hall": 0.45}, "str": {"hall": 0.4}, "high": {"hall": 0.8}}
    gains = {"pno": 0.9, "mel": 1.41, "str": 3.6, "high": 3.16}
    x = E.render_mix(mix, sends, irs, loop_len=None, bus_gain=gains)
    return x, False


def rewind():
    bpb = 4
    tp = Tempo(132, [(0, 132)])
    mix = Mix(tp.t(36) + 8, seed=18)
    c = Ctx(tp, mix, seed=18)
    lib = E.lib()
    pno, chimes, vln, vc = lib["piano"](91), lib["chimes"](92), lib["violins"](93), lib["celli"](94)
    chs = bar_chords(THEME_CHORDS, bpb)
    for b, d, sym in chs:
        bn = bass_note(sym, 38)
        for k, m in enumerate([bn] + [x for x in tones(sym, 55, 69)][:3]):
            c.play(pno, "pno", b + k * 0.08, d, m, 0.4, pan=-0.1, jit=0.003)
        c.play(vc, "str", b, d, bn, 0.4, gain=0.6, legato=1.05, attack=0.3)
        for m in tones(sym, 69, 79)[:2]:
            c.play(vln, "str", b, d, m, 0.35, gain=0.35, legato=1.05, attack=0.3)
    for b, d, m in THEME:
        c.play(chimes, "bell", b, d, m + 12, 0.45, pan=0.2, gain=0.8, jit=0.003)
        c.play(pno, "pno", b, d, m, 0.5, pan=0.1, jit=0.003)
    irs = {"hall": E.make_ir(3.5, 0.02, seed=12, hf=0.6)}
    sends = {"pno": {"hall": 0.6}, "bell": {"hall": 0.8}, "str": {"hall": 0.6}}
    fwd = E.render_mix(mix, sends, irs, loop_len=None, bus_gain={"pno": 0.8, "bell": 0.8, "str": 0.7})
    cut = int((tp.t(32) + 2.5) * SR)
    fwd = fwd[:cut].copy()
    k0 = int(1.2 * SR)
    fwd[-k0:] *= np.linspace(1, 0, k0)[:, None] ** 2
    rev = fwd[::-1].copy()
    from scipy.ndimage import uniform_filter1d
    env = np.sqrt(uniform_filter1d((rev ** 2).mean(1), int(0.4 * SR)))
    i0 = max(0, int(np.argmax(env > env.max() * E.db(-26))) - int(1.0 * SR))
    rev = rev[i0:]
    n_in = len(rev)
    out_len = int(n_in / 1.04)
    tau = np.linspace(0, 1, out_len)
    up = np.clip(tau / 0.7, 0, 1)
    speed = 1.0 + 0.14 * (3 * up ** 2 - 2 * up ** 3)
    dn = np.clip((tau - 0.86) / 0.14, 0, 1)
    speed = speed - (speed - 0.72) * (3 * dn ** 2 - 2 * dn ** 3)
    pos = np.cumsum(speed)
    pos = pos / pos[-1] * (n_in - 1)
    y = np.stack([np.interp(pos, np.arange(n_in), rev[:, ch]) for ch in range(2)], 1).astype(np.float32)
    g = np.ones(out_len)
    k = int(0.8 * SR)
    g[:k] = np.linspace(0, 1, k) ** 2
    k2 = int(2.0 * SR)
    g[-k2:] = np.linspace(1, 0, k2) ** 1.5
    y *= g[:, None]
    st = out_len - int(0.7 * SR)
    total = st + int(7.0 * SR)
    out = np.zeros((total, 2), np.float32)
    out[:out_len] += y
    rng = np.random.default_rng(5)
    nz = rng.standard_normal((out_len, 2))
    sos_lo = E.signal.butter(2, [300, 3000], "bandpass", fs=SR, output="sos")
    wind = E.signal.sosfilt(sos_lo, nz, axis=0) * (np.sin(np.pi * tau) ** 2 * 0.05)[:, None]
    out[:out_len] += wind.astype(np.float32)
    m2 = Mix(10, seed=19)
    c2 = Ctx(Tempo(60), m2, seed=19)
    for k_, m in enumerate([50, 57, 62, 66, 69]):
        c2.play(pno, "pno", 0 + k_ * 0.06, 5, m, 0.3, pan=-0.1, jit=0.0)
    c2.play(chimes, "bell", 0, 4, 74, 0.4, pan=0.2, gain=0.6, jit=0.0)
    end = E.render_mix(m2, {"pno": {"hall": 0.5}, "bell": {"hall": 0.7}}, {"hall": E.make_ir(3.0, 0.02, seed=13, hf=0.5)}, loop_len=None)
    seg = end[: total - st]
    out[st: st + len(seg)] += seg * 1.25
    e = np.abs(out).max(1)
    last = len(e) - int(np.argmax(e[::-1] > e.max() * E.db(-70)))
    return out[: last + int(0.05 * SR)], False


def wish():
    bpb = 4
    plan = ["Dadd9", "Bm7", "Gmaj7", ("Asus4", "A")] + THEME_CHORDS + ["Gmaj7", "F#m7", "Em7", ("A7sus4", "A7")]
    bars = len(plan)
    pts = [(0, 60), (14, 60), (15.5, 56), (16, 60), (30, 60), (31.5, 55), (32, 60), (46, 60), (47.5, 56), (48, 60), (62, 60), (63.5, 57.5), (64, 60)]
    tp = Tempo(60, pts)
    L = tp.t(bars * bpb)
    mix = Mix(L + 10, seed=20)
    c = Ctx(tp, mix, seed=20)
    pno = E.lib()["piano"](101)
    chs = bar_chords(plan, bpb)
    ped = pedal_from(chs, 0.15, 0.05)
    for b, d, sym in chs:
        bar = int(b // bpb)
        bn = bass_note(sym, 38)
        sp = [m for m in spread(sym, bn)][1:]
        lh = [bn] + sp[:2] + [sp[0] + 12 if sp else bn + 12]
        lh = [m for m in lh if m <= 66]
        while len(lh) < 4:
            lh.append(lh[-1])
        n8 = int(d * 2)
        for k in range(n8):
            idx = [0, 1, 2, 3, 2, 1, 2, 3][k % 8]
            v = 0.24 + ((0.05 if bar else 0.025) if k == 0 else 0.02 if k % 2 == 0 else 0) + 0.02 * np.sin(np.pi * bar / 4)
            c.play(pno, "lh", b + k * 0.5, 0.5, lh[idx], v, pan=-0.12, ped=ped, jit=0.01, vj=0.02)
    intro = [(2, 2, 81), (6, 2, 78), (10, 1, 79), (11, 1, 78), (14, 2, 76)]
    for b, d, m in intro:
        c.play(pno, "rh", b, d, m, 0.3, pan=0.1, ped=ped, jit=0.012)
    for b, d, m in THEME:
        v = phrase_vel(b, 0, 32, 0.4, 0.55)
        if d >= 2:
            v += 0.02
        c.play(pno, "rh", b + 16, d, m, v, pan=0.08, ped=ped, jit=0.012)
    coda = [(48, 1, 81), (49, 2, 90), (51, 1, 88), (52, 2, 85), (54, 2, 81), (56, 1, 83), (57, 2, 79), (59, 1, 76), (60, 2, 74), (62, 2, 73), (62.02, 2, 69), (63, 1, 76)]
    for b, d, m in coda:
        c.play(pno, "rh", b, d, m, 0.31, pan=0.1, ped=ped, jit=0.012)
    irs = {"room": E.make_ir(2.6, 0.02, seed=14, hf=0.4)}
    sends = {"lh": {"room": 0.33}, "rh": {"room": 0.36}}
    x = E.render_mix(mix, sends, irs, loop_len=L, bus_gain={"lh": 0.6, "rh": 1.26})
    return x, True


TRACKS = {"title": title, "now": now, "sato": sato, "tenso": tenso, "crisis": crisis,
          "ending_light": ending_light, "ending_dark": ending_dark, "rewind": rewind, "wish": wish}
