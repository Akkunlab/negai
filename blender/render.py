import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "negai"))
import shots

a = argparse.ArgumentParser()
a.add_argument("names", nargs="+")
a.add_argument("--draft", action="store_true")
a.add_argument("--out", default=None)
a.add_argument("--spp", type=int, default=0)
a.add_argument("--crop", type=float, nargs=4, default=None)
a.add_argument("--only", default="")
a.add_argument("--part", default="bgl")
a.add_argument("--scale", type=float, default=0)
o = a.parse_args(sys.argv[sys.argv.index("--") + 1 :])
root = os.path.join(os.path.dirname(HERE), "assets", "build")
for n in o.names:
    if o.crop:
        shots.run(n, o.out or os.path.join(root, "crop"), spp=o.spp or 96, crop=o.crop, only=o.only, part=o.part)
    elif o.scale:
        shots.run(n, o.out or os.path.join(root, "draft"), scale=o.scale, spp=o.spp or 24, noise=0.03, only=o.only, part=o.part)
    elif o.draft:
        shots.run(n, o.out or os.path.join(root, "draft"), scale=1 / 3, spp=o.spp or 40, q=0.6, noise=0.05, only=o.only, part=o.part)
    else:
        shots.run(n, o.out or os.path.join(root, "exr"), spp=o.spp or 160, only=o.only, part=o.part)
