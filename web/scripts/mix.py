import json, os, subprocess, sys
import numpy as np
from scipy.signal import fftconvolve

cap = sys.argv[1]
web = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public")
out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(cap, "mix.wav")
SR = 48000
meta = json.load(open(os.path.join(cap, "audio.json")))
sfx = json.load(open(os.path.join(cap, "sfx.json")))
fps, frames, skip = meta["fps"], meta["frames"], meta["skip"]
end = skip + frames / fps
N = int(end * SR) + SR
cache = {}


def load(path):
    if path not in cache:
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
        cache[path] = np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    return cache[path]


bgm = np.zeros((N, 2), np.float32)
amb = np.zeros((N, 2), np.float32)
voice = np.zeros((N, 2), np.float32)
fx = np.zeros((N, 2), np.float32)
duck = np.ones(N, np.float32) * 0.8
events = sorted(meta["events"], key=lambda e: e["t"])
active = []
airs = []
for e in events:
    t = int(e["t"] / 1000 * SR)
    if t >= N:
        continue
    if e["kind"] == "bgm":
        fade = int(e["fade"] * SR)
        for a in active:
            if a["end"] > t:
                a["fade_out"] = (t, fade)
        if e["name"]:
            active.append({"name": e["name"], "start": t, "fade": fade, "loop": e["loop"], "end": N, "fade_out": None})
    elif e["kind"] == "amb":
        fade = max(1, int(e["fade"] * SR))
        if airs and airs[-1]["name"] == e["name"]:
            airs[-1]["keys"].append((t, fade, e["gain"]))
        else:
            if airs:
                airs[-1]["keys"].append((t, fade, 0.0))
            if e["name"]:
                airs.append({"name": e["name"], "start": t, "keys": [(t, fade, e["gain"])]})
    elif e["kind"] == "voice":
        v = load(os.path.join(web, "audio", "voice", f"{e['id']}.ogg"))
        n = min(len(v), N - t)
        voice[t : t + n] += v[:n]
        a0, a1 = t, t + len(v)
        att, rel = int(0.25 * SR), int(1.2 * SR)
        seg_end = min(N, a1)
        duck[a0:seg_end] = np.minimum(duck[a0:seg_end], 0.45)
        r = np.linspace(0.45, 0.8, rel, dtype=np.float32)
        r_end = min(N, a1 + rel)
        if r_end > a1:
            duck[a1:r_end] = np.minimum(duck[a1:r_end], r[: r_end - a1])
        s = max(0, a0 - att)
        ramp = np.linspace(0.8, 0.45, a0 - s, dtype=np.float32)
        duck[s:a0] = np.minimum(duck[s:a0], ramp)
    elif e["kind"] == "sfx":
        key = f"{e['name']}:{e['arg']}"
        arr = sfx.get(key)
        if not arr:
            key = f"{e['name']}:{int(e['arg'])}" if float(e["arg"]).is_integer() else key
            arr = sfx.get(key)
        if not arr:
            continue
        a = np.stack([np.array(arr[0], np.float32), np.array(arr[1], np.float32)], 1)
        n = min(len(a), N - t)
        fx[t : t + n] += a[:n]
for a in active:
    buf = load(os.path.join(web, "audio", "bgm", f"{a['name']}.ogg"))
    start = a["start"]
    stop = a["fade_out"][0] + a["fade_out"][1] if a["fade_out"] else N
    stop = min(stop, N)
    length = stop - start
    if length <= 0:
        continue
    if a["loop"]:
        reps = int(np.ceil(length / len(buf)))
        seg = np.tile(buf, (reps, 1))[:length]
    else:
        seg = np.zeros((length, 2), np.float32)
        n = min(len(buf), length)
        seg[:n] = buf[:n]
    g = np.ones(length, np.float32)
    fi = min(a["fade"], length)
    if fi > 0:
        g[:fi] = np.linspace(0, 1, fi)
    if a["fade_out"]:
        fo_start = a["fade_out"][0] - start
        fo_len = a["fade_out"][1]
        if 0 <= fo_start < length:
            k = np.arange(length - fo_start, dtype=np.float32)
            g[fo_start:] *= np.clip(1 - k / max(fo_len, 1), 0, 1)
    bgm[start:stop] += seg * g[:, None]
for a in airs:
    buf = load(os.path.join(web, "audio", "amb", f"{a['name']}.ogg"))[int(0.1 * SR) : int(28.1 * SR)]
    g, level = np.zeros(N - a["start"], np.float32), 0.0
    for t, fade, target in a["keys"]:
        i = t - a["start"]
        level = float(g[i - 1]) if i else 0.0
        k = min(fade, len(g) - i)
        g[i : i + k] = level + (target - level) * np.arange(1, k + 1) / fade
        g[i + k :] = target
    end = len(g) if g[-1] > 0 else int(np.nonzero(g)[0].max()) + 1 if g.any() else 0
    seg = np.tile(buf, (int(np.ceil(end / len(buf))), 1))[:end]
    amb[a["start"] : a["start"] + end] += seg * g[:end, None]
rng = np.random.default_rng(777)
L = int(2.4 * SR)
ir = (rng.uniform(-1, 1, (L, 2)) * ((1 - np.arange(L) / L) ** 3)[:, None]).astype(np.float32)
ir /= np.sqrt((ir**2).sum(0))
wet = np.stack([fftconvolve(voice[:, c], ir[:, c])[:N] for c in range(2)], 1).astype(np.float32)
mix = (bgm + amb) * duck[:, None] + voice + wet * 0.2 + fx * 0.55
s0 = int(skip * SR)
mix = mix[s0 : s0 + int(frames / fps * SR)]
peak = np.abs(mix).max() or 1
mix = mix / max(peak, 1) * 0.95 if peak > 0.95 else mix
pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
import wave

with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", out, round(len(mix) / SR, 2), "s peak", round(float(peak), 3))
