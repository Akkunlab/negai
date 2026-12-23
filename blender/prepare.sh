#!/bin/sh
set -e
cd "$(dirname "$0")"
mkdir -p ../assets/src/dem ../assets/build/pylib
python3 fetch_assets.py
python3 dem.py 138.86 37.07 ../assets/src/dem/uonuma.npz
for n in night_mirror night_spring night_summer night_winter night_voyage; do python3 negai/nightsky.py $n; done
python3 negai/nightsky.py stars ../web/public/scene/stars.bin
python3 negai/envs.py
python3 negai/labels.py
python3 -m pip install --target ../assets/build/pylib --python-version 3.11 --only-binary=:all: scipy
