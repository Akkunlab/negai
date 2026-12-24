import json
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import ptts

MODEL = "hf://gradium/phonon-31m-en@92741c5b07d085ff840e26fea8ce43110b87852f"
VOICE = "Everly"
RATE = 24000
LUFS = -17.0
LIMIT = "alimiter=limit=0.8:attack=4:release=60:level=false"
YEARS = {
    "2026": "twenty twenty-six",
    "2027": "twenty twenty-seven",
    "2029": "twenty twenty-nine",
    "2031": "twenty thirty-one",
    "2036": "twenty thirty-six",
    "2046": "twenty forty-six",
    "2061": "twenty sixty-one",
    "2080": "twenty eighty",
    "2100": "twenty-one hundred",
    "2126": "twenty-one twenty-six",
}
TAKES = {
    "pro1": (0.35, 4, 0.88),
    "pro2": (1.5, 0, 0.98),
    "pro3": (0.35, 1, 1),
    "pro4": (1, 20, 1),
    "pro5": (2.5, 11, 1),
    "pro6": (2.5, 11, 0.94),
    "s2v1": (1.5, 1, 0.94),
    "s3v1": (0.5, 3, 1),
    "s4v1": (0.5, 9, 0.95),
    "s5v1": (1.5, 0, 0.92),
    "s5v2": (1, 59, 0.84),
    "s6v1": (0.5, 6, 0.88),
    "s7v1": (1.5, 10, 0.99),
    "s7v2": (1, 47, 0.84),
    "s7v3": (2.5, 4, 1),
    "s8v1": (0.5, 10, 0.88),
    "s9v1": (1.5, 11, 0.94),
    "s10v1": (1.5, 11, 1),
    "s10v2": (0.5, 10, 0.92),
    "s10v3": (2.5, 9, 1),
    "rev1": (0.35, 1, 0.84),
    "rev2": (0.5, 57, 1),
    "today1": (2.5, 0, 1),
    "today2": (2.5, 6, 1),
    "today3": (0.35, 3, 0.84),
    "wish1": (0.35, 1, 0.86),
    "wish2": (1, 48, 1),
}


def lines(story):
    return re.findall(r'\{ who: "voice", id: "([a-z0-9]+)", text: t\("[^"]*", "([^"]*)"\) \}', Path(story).read_text(encoding="utf-8"))


def spoken(text):
    text = re.sub(r"\d{4}", lambda m: YEARS[m[0]], text).replace("’", "'")
    return text[0].upper() + text[1:]


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-y", *map(str, args)], check=True, capture_output=True, text=True).stderr


def speak(tts, text, delta, seed):
    tts.set_conditions({"duration_delta": delta})
    return np.asarray(tts.synth(spoken(text), voice=VOICE, seed=seed), dtype=np.float32)


def trim(a):
    hop = RATE // 100
    n = len(a) // hop
    rms = np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1) + 1e-12)
    on = np.flatnonzero(rms > np.percentile(rms, 95) * 10 ** (-38 / 20))
    return a[max(0, on[0] - 3) * hop : (on[-1] + 9) * hop]


def loudness(wav, gain):
    out = ffmpeg("-i", wav, "-af", f"volume={gain}dB,{LIMIT},ebur128", "-f", "null", "-").rsplit("Summary:", 1)[1]
    return float(re.search(r"I:\s+(-?[\d.]+)", out)[1])


def finish(a, tempo, out, name):
    a = trim(a)
    with tempfile.TemporaryDirectory() as tmp:
        raw, wav = Path(tmp, "raw.wav"), Path(tmp, "out.wav")
        with wave.open(str(raw), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((a / max(1, np.abs(a).max()) * 32767).astype("<i2").tobytes())
        ffmpeg("-i", raw, "-af", f"aresample=48000:resampler=soxr:precision=28,atempo={tempo},afade=t=in:d=0.02,areverse,afade=t=in:d=0.06,areverse,adelay=150,apad=pad_dur=0.35", "-c:a", "pcm_f32le", wav)
        gain = 0.0
        for _ in range(3):
            gain = round(gain + LUFS - loudness(wav, gain), 2)
        for ext, codec in (("ogg", ("-c:a", "libvorbis", "-q:a", 6)), ("mp3", ("-c:a", "libmp3lame", "-b:a", "128k"))):
            ffmpeg("-i", wav, "-af", f"volume={gain}dB,{LIMIT}", "-ar", 48000, "-ac", 1, *codec, "-fflags", "+bitexact", "-flags:a", "+bitexact", Path(out, f"{name}.{ext}"))


def manifest(story, out):
    rows = []
    for i, text in lines(story):
        dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", Path(out, f"{i}.ogg")], check=True, capture_output=True, text=True).stdout
        rows.append({"id": i, "text": text, "dur": float(dur)})
    Path(out, "lines.json").write_text(json.dumps(rows, ensure_ascii=False, indent="\t"), encoding="utf-8")


def main(story, out, *only):
    Path(out).mkdir(parents=True, exist_ok=True)
    tts = ptts.TTS(MODEL, lang="en", quant="q8")
    for i, text in lines(story):
        if only and i not in only:
            continue
        delta, seed, tempo = TAKES[i]
        finish(speak(tts, text, delta, seed), tempo, out, i)
        print(i, text)
    manifest(story, out)


if __name__ == "__main__":
    main(*sys.argv[1:])
