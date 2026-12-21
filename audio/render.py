import json
import os
import subprocess
import sys
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

import engine as E
import tracks as T

SR = E.SR
CHECK = os.path.join(E.HERE, "build", "check")


def rms_db(x, win=0.05):
    w = int(win * SR)
    m = x.mean(1) if x.ndim == 2 else x
    p = np.convolve(m ** 2, np.ones(w) / w, mode="same")
    return 10 * np.log10(p + 1e-12)


def spectro(x, path, title, loop):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mono = x.mean(1)
    f, t, Z = signal.stft(mono, SR, nperseg=4096, noverlap=3072)
    S = 20 * np.log10(np.abs(Z) + 1e-9)
    top = S.max()
    fig, ax = plt.subplots(3, 1, figsize=(14, 10), gridspec_kw={"height_ratios": [3, 1, 1]})
    ax[0].pcolormesh(t, np.maximum(f, 1), S, vmin=top - 90, vmax=top, shading="auto", cmap="magma")
    ax[0].set_yscale("log")
    ax[0].set_ylim(25, 20000)
    ax[0].set_ylabel("Hz")
    ax[0].set_title(title)
    for yy in (60, 120, 250, 500, 1000, 2000, 4000, 8000, 16000):
        ax[0].axhline(yy, color="w", lw=0.3, alpha=0.4)
    st = rms_db(x, 0.4)
    tt = np.arange(len(st)) / SR
    ax[1].plot(tt[::200], st[::200], lw=0.8)
    ax[1].set_ylabel("RMS 400ms dB")
    ax[1].set_xlim(0, len(x) / SR)
    ax[1].set_ylim(-60, 0)
    ax[1].grid(alpha=0.3)
    ax[2].plot(tt[::50], x[::50, 0], lw=0.3)
    ax[2].set_xlim(0, len(x) / SR)
    ax[2].set_ylim(-1, 1)
    ax[2].set_ylabel("wave L")
    plt.tight_layout()
    plt.savefig(path, dpi=70)
    plt.close(fig)


def seam(x, path, title):
    k = int(2.0 * SR)
    cat = np.concatenate([x[-k:], x[:k]])
    r = rms_db(cat, 0.05)
    tt = (np.arange(len(cat)) - k) / SR
    fig, ax = plt.subplots(2, 1, figsize=(12, 6))
    ax[0].plot(tt, cat[:, 0], lw=0.4)
    ax[0].plot(tt, cat[:, 1], lw=0.4, alpha=0.6)
    ax[0].axvline(0, color="r", lw=0.8)
    ax[0].set_title(title + " loop seam (end | start)")
    ax[1].plot(tt[::20], r[::20], lw=0.8)
    ax[1].axvline(0, color="r", lw=0.8)
    ax[1].set_ylabel("RMS 50ms dB")
    ax[1].grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(path, dpi=70)
    plt.close(fig)
    w = int(0.5 * SR)
    before = 10 * np.log10(np.mean(x[-w:] ** 2) + 1e-12)
    after = 10 * np.log10(np.mean(x[:w] ** 2) + 1e-12)
    d = np.abs(np.diff(np.concatenate([x[-200:], x[:200]]), axis=0)).max(1)
    jump = float(np.abs(x[0] - x[-1]).max())
    typical = float(np.median(np.abs(np.diff(x, axis=0)).max(1)))
    p99 = float(np.percentile(np.abs(np.diff(x, axis=0)).max(1), 99.9))
    return {"rms_last500ms": round(before, 2), "rms_first500ms": round(after, 2), "seam_jump": round(jump, 5), "diff_p99.9": round(p99, 5), "diff_median": round(typical, 6)}


def hf_ratio(x):
    mono = x.mean(1)
    f, P = signal.welch(mono, SR, nperseg=8192)
    tot = P.sum()
    return {"hf>12k_dB": round(10 * np.log10(P[f > 12000].sum() / tot + 1e-15), 1),
            "lf<60_dB": round(10 * np.log10(P[f < 60].sum() / tot + 1e-15), 1),
            "mid1-4k_dB": round(10 * np.log10(P[(f > 1000) & (f < 4000)].sum() / tot + 1e-15), 1)}


def decoded_len(path):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True).stdout
    return len(out) // 8


def run(name):
    t0 = time.time()
    raw, loop = T.TRACKS[name]()
    pre_peak = float(np.abs(raw).max())
    x, info = E.master(raw, loop=loop, fade_end=None)
    wav = E.export(name, x, loop)
    res = {"name": name, "loop": loop, "seconds": round(len(x) / SR, 2), "samples": len(x), "lufs": round(info["lufs"], 2), "true_peak_dBTP": round(info["tp"], 2),
           "limiter_min_gain": round(info["min_gain"], 3), "pre_master_peak": round(pre_peak, 3)}
    res.update(hf_ratio(x))
    spectro(x, os.path.join(CHECK, name + "_spec.png"), f"{name}  {res['seconds']}s  {res['lufs']} LUFS  TP {res['true_peak_dBTP']}", loop)
    if loop:
        res.update(seam(x, os.path.join(CHECK, name + "_seam.png"), name))
    ogg = os.path.join(E.OUT, name + ".ogg")
    res["ogg_decoded_samples"] = decoded_len(ogg)
    res["ogg_kB"] = os.path.getsize(ogg) // 1024
    res["mp3_kB"] = os.path.getsize(os.path.join(E.OUT, name + ".mp3")) // 1024
    res["render_s"] = round(time.time() - t0, 1)
    res = {k: (float(v) if isinstance(v, (np.floating,)) else v) for k, v in res.items()}
    print(json.dumps(res, ensure_ascii=False))
    with open(os.path.join(CHECK, name + ".json"), "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return res


if __name__ == "__main__":
    os.makedirs(CHECK, exist_ok=True)
    names = sys.argv[1:] or list(T.TRACKS)
    for n in names:
        run(n)
