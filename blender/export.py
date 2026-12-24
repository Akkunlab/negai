import fcntl
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "negai"))
import webx

ROOT = os.path.dirname(HERE)
DST = os.path.join(ROOT, "web", "public", "scene")
LIST = os.path.join(ROOT, "web", "src", "view", "manifest.json")
CARD = ("voyage", "cage", "castle", "collapse", "lantern", "sleep", "lasthouse", "ruin")
PLAIN = ("v2026", "v2046n", "f2027", "mirror", "e2036", "e2100f", "e2100r", "h2029", "lantern", "cage", "collapse")


def key(n, v):
    return n if not v or n in PLAIN or n[-1] in "fr" and n[:1] == "v" and n[1:5].isdigit() else n + v


def enter(k, meta):
    with open(LIST, "r+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        m = json.load(f)
        m[k] = meta
        f.seek(0)
        f.truncate()
        json.dump(dict(sorted(m.items())), f, separators=(",", ":"))


if __name__ == "__main__":
    src = os.path.join(ROOT, "assets", "build", sys.argv[1])
    for n in sys.argv[2:]:
        vs = [v for v in "fr" if os.path.exists(os.path.join(src, f"{n}.{v}.key.0001.exr"))] or [""]
        for v in vs:
            k = key(n, v)
            enter(k, webx.export(src, n, v, k, DST, card=n in CARD))
