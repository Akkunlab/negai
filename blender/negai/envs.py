import glob
import os

os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2
import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets")
OUT = os.path.join(ROOT, "build", "env")
CLAMP = 6.0

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for p in sorted(glob.glob(os.path.join(ROOT, "src", "hdri", "*.hdr")) + glob.glob(os.path.join(ROOT, "build", "sky", "*.hdr"))):
        q = os.path.join(OUT, os.path.splitext(os.path.basename(p))[0] + "_4k.hdr")
        if os.path.exists(q) or p.endswith("_ns.hdr"):
            continue
        a = cv2.imread(p, -1)
        if a.shape[1] <= 4096:
            continue
        a *= np.minimum(1, CLAMP / np.maximum(a.max(-1, keepdims=True), 1e-4))
        cv2.imwrite(q, cv2.resize(a, (4096, 2048), interpolation=cv2.INTER_AREA))
        if "mirror" in p:
            cv2.imwrite(q.replace("_4k.hdr", "_half.exr"), a, [cv2.IMWRITE_EXR_TYPE, cv2.IMWRITE_EXR_TYPE_HALF])
        print(os.path.basename(q), a.mean())
