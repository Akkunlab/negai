import json, os, subprocess, sys, tempfile

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "negai_trailer")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WORK, "negai_trailer.mp4")
W, H, FPS = 1920, 1080, 30
XF = 0.5
BASE = "picks=0110100110&rel=00&speed=1.6"
SEGMENTS = [
    ("title", BASE, 1.8, 5.0),
    ("dive", BASE, 38.8, 3.5),
    ("lapse", f"from=stage5&{BASE}", 0.2, 3.5),
    ("meteor", f"from=stage7&{BASE}", 21.0, 6.0),
    ("ending", f"from=ending&{BASE}", 3.6, 4.4),
    ("rewind", f"from=rewind&{BASE}", 0.0, 4.4),
    ("wish", f"from=wish&{BASE}", 15.2, 5.8),
]
only = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
os.makedirs(WORK, exist_ok=True)
env = dict(os.environ, PATH=os.path.expanduser("~/.volta/bin") + ":" + os.environ["PATH"])
for name, q, skip, sec in SEGMENTS:
    d = os.path.join(WORK, name)
    if only and name not in only and os.path.exists(os.path.join(d, "seg.mp4")):
        continue
    os.makedirs(d, exist_ok=True)
    subprocess.run(["node", "scripts/capture.mjs", f"--query={q}", f"--w={W}", f"--h={H}", f"--fps={FPS}", f"--skip={skip}", f"--sec={sec}", f"--out={d}", f"--video={d}/video.mp4"], cwd=WEB, env=env, check=True)
    subprocess.run(["python3", "scripts/mix.py", d, os.path.join(WEB, "public"), f"{d}/mix.wav"], cwd=WEB, check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{d}/video.mp4", "-i", f"{d}/mix.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", f"{d}/seg.mp4"], check=True)
    print("segment", name, "done", flush=True)

inputs = []
for name, _, _, sec in SEGMENTS:
    inputs += ["-i", os.path.join(WORK, name, "seg.mp4")]
fc = []
durs = [s[3] for s in SEGMENTS]
v_prev, a_prev = "[0:v]", "[0:a]"
offset = 0.0
for i in range(1, len(SEGMENTS)):
    offset += durs[i - 1] - XF
    fc.append(f"{v_prev}[{i}:v]xfade=transition=fade:duration={XF}:offset={offset:.3f}[v{i}]")
    fc.append(f"{a_prev}[{i}:a]acrossfade=d={XF}:c1=tri:c2=tri[a{i}]")
    v_prev, a_prev = f"[v{i}]", f"[a{i}]"
total = sum(durs) - XF * (len(SEGMENTS) - 1)
fc.append(f"{v_prev}fade=t=in:st=0:d=0.6,fade=t=out:st={total - 1.0:.3f}:d=1.0,format=yuv420p[vout]")
fc.append(f"{a_prev}afade=t=in:st=0:d=0.4,afade=t=out:st={total - 1.2:.3f}:d=1.2,loudnorm=I=-16:TP=-1.5:LRA=11[aout]")
subprocess.run(
    ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-crf", "20", "-preset", "slow", "-r", str(FPS), "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", OUT],
    check=True,
)
print("wrote", OUT, f"{total:.1f}s")
