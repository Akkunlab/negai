import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "assets", "bg", "shots")
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "web", "public", "bg")
os.makedirs(dst, exist_ok=True)


def ff(args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


keys = []
for f in sorted(os.listdir(src)):
    if not f.endswith(".png") or f.count("_") and f.rsplit("_", 1)[1] in ("depth.png", "emit.png", "sky.png"):
        continue
    k = f[:-4]
    parts = [os.path.join(src, f"{k}{s}.png") for s in ("", "_depth", "_emit", "_sky")]
    if not all(os.path.exists(p) for p in parts):
        continue
    color, depth, emit, sky = parts
    newest = max(os.path.getmtime(p) for p in parts)
    out = os.path.join(dst, f"{k}.jpg")
    if not os.path.exists(out) or os.path.getmtime(out) < newest:
        ff(["-i", color, "-vf", "scale=1920:1080:flags=lanczos", "-q:v", "3", out])
        ff(["-i", emit, "-vf", "scale=1920:1080:flags=lanczos", "-q:v", "4", os.path.join(dst, f"{k}_emit.jpg")])
        ff(["-i", depth, "-vf", "scale=1920:1080:flags=bicubic,format=gray", os.path.join(dst, f"{k}_depth.png")])
        ff(["-i", sky, "-vf", "scale=1920:1080:flags=bicubic,format=gray", os.path.join(dst, f"{k}_sky.png")])
        print("imported", k)
    keys.append(k)
if keys:
    for f in os.listdir(dst):
        if f.startswith("ph"):
            os.remove(os.path.join(dst, f))
    json.dump(keys, open(os.path.join(dst, "manifest.json"), "w"))
print(len(keys), "shots in manifest")
