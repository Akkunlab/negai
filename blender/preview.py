import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "negai"))
import cv2
import numpy as np

import bake

d, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
ims = []
for n in names:
    k, _, v = n.partition(".")
    im = bake.preview(os.path.join(d, k), v)
    im = cv2.resize(im, (960, round(960 * im.shape[0] / im.shape[1])), interpolation=cv2.INTER_AREA)
    cv2.putText(im, n, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (1, 1, 1), 2)
    ims.append(im)
c = 2 if len(ims) > 1 else 1
rows = [np.concatenate(ims[i : i + c] + [np.zeros_like(ims[0])] * (c - len(ims[i : i + c])), 1) for i in range(0, len(ims), c)]
cv2.imwrite(out, (np.concatenate(rows)[..., ::-1] * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 90])
