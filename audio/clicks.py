import sys

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import maximum_filter1d, uniform_filter1d


def clicks(path, loop=False):
    x, sr = sf.read(path, dtype="float64")
    m = x.mean(1)
    if loop:
        m = np.concatenate([m[-sr:], m, m[:sr]])
    sos = signal.butter(4, 7000, "highpass", fs=sr, output="sos")
    h = signal.sosfiltfilt(sos, m)
    loc = np.sqrt(uniform_filter1d(h ** 2, int(0.03 * sr)) + 1e-12)
    wide = np.sqrt(uniform_filter1d(m ** 2, int(0.05 * sr)) + 1e-12)
    spike = np.abs(h) / loc
    hits = np.where((spike > 6) & (np.abs(h) > wide * 0.25) & (np.abs(h) > 10 ** (-50 / 20)))[0]
    t = sorted(set((hits / sr).round(2)))
    if loop:
        t = [round(v - 1.0, 2) for v in t]
    return t


if __name__ == "__main__":
    for p in sys.argv[1:]:
        loop = any(k in p for k in ("title", "now", "sato", "tenso", "crisis", "wish"))
        t = clicks(p, loop)
        print(p.split("/")[-1], len(t), t[:20])
