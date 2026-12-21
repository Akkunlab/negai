import json, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get("BLENDER") or shutil.which("blender") or os.path.expanduser("~/.local/bin/blender")
shots_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "shots.json")
out_dir = os.path.expanduser(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(os.path.dirname(HERE), "assets", "bg", "shots")
extra = sys.argv[3:]
os.makedirs(out_dir, exist_ok=True)
tmp = os.environ.get("NEGAI_TMP", os.path.join(tempfile.gettempdir(), "negai_shot_params"))
os.makedirs(tmp, exist_ok=True)
with open(shots_path) as f:
    shots = json.load(f)
log = open(os.path.join(out_dir, "render_log.txt"), "a")
for key, params in shots.items():
    out = os.path.join(out_dir, key + ".png")
    if all(os.path.exists(out[:-4] + s + ".png") for s in ("", "_depth", "_emit", "_sky")):
        continue
    pj = os.path.join(tmp, key + ".json")
    with open(pj, "w") as f:
        json.dump(params, f, ensure_ascii=False)
    t = time.time()
    r = subprocess.run([BLENDER, "-b", "-P", os.path.join(HERE, "stage.py"), "--", pj, out] + extra,
                       capture_output=True, text=True)
    dt = time.time() - t
    peak = ""
    for line in r.stdout.splitlines():
        if "Peak:" in line:
            peak = line.split("Peak:")[1].split(" ")[0].strip(",")
    ok = os.path.exists(out)
    msg = f"{key}\t{'ok' if ok else 'FAIL'}\t{dt:.0f}s\tpeak={peak}"
    print(msg, flush=True)
    log.write(msg + "\n")
    log.flush()
    if not ok:
        with open(os.path.join(tmp, key + ".err.txt"), "w") as f:
            f.write(r.stdout[-20000:] + "\n" + r.stderr[-20000:])
