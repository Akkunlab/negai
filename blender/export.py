import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "negai"))
import webx

ROOT = os.path.dirname(HERE)
DST = os.path.join(ROOT, "web", "public", "scene")
LIST = os.path.join(ROOT, "web", "src", "view", "manifest.json")
CARD = ("voyage", "cage", "castle", "collapse", "lantern", "sleep", "lasthouse", "ruin", "mirror")
PLAIN = ("v2026", "v2046n", "f2027", "mirror", "e2036", "e2100f", "e2100r", "h2029", "lantern", "cage", "collapse")


def key(n, v):
    return n if not v or n in PLAIN or n[-1] in "fr" and n[:1] == "v" and n[1:5].isdigit() else n + v


def manifest():
    m = {}
    for k in sorted(os.listdir(DST)):
        p = os.path.join(DST, k, "meta.json")
        if k[0] != "." and os.path.exists(p):
            m[k] = json.load(open(p))
    json.dump(m, open(LIST, "w"), separators=(",", ":"))
    return m


if __name__ == "__main__":
    src = os.path.join(ROOT, "assets", "build", sys.argv[1])
    for n in sys.argv[2:]:
        vs = [v for v in "fr" if os.path.exists(os.path.join(src, f"{n}.{v}.key.0001.exr"))] or [""]
        for v in vs:
            webx.export(src, n, v, key(n, v), DST, card=n in CARD)
    print(len(manifest()), "scenes")
