import concurrent.futures as cf
import json
import os
import sys
import urllib.request

API = "https://api.polyhaven.com"
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "src")
UA = {"User-Agent": "asset-fetch/1.0"}

HDRIS = {
    "belfast_sunset_puresky": "16k",
    "drackenstein_quarry_puresky": "8k",
    "industrial_sunset_puresky": "8k",
    "kloofendal_48d_partly_cloudy_puresky": "8k",
    "kloofendal_misty_morning_puresky": "8k",
    "kloofendal_overcast_puresky": "4k",
    "kloppenheim_06_puresky": "16k",
    "qwantani_dusk_2_puresky": "8k",
    "qwantani_late_afternoon_puresky": "8k",
    "sunflowers_puresky": "16k",
    "wasteland_clouds_puresky": "16k",
}
NEAR = ["Diffuse", "nor_gl", "Rough", "Displacement"]
FLAT = ["Diffuse", "nor_gl", "Rough"]
TEXTURES = {
    "tatami_mat": ("4k", FLAT),
    "hinoki_planks": ("4k", FLAT),
    "japanese_cedar_planks": ("4k", FLAT),
    "wood_floor_worn": ("4k", FLAT),
    "japanese_wooden_wall": ("2k", FLAT),
    "clay_plaster": ("2k", FLAT),
    "thatch_roof_angled": ("2k", NEAR),
    "weathered_brown_planks": ("2k", FLAT),
    "japanese_stone_wall": ("2k", NEAR),
    "mossy_stone_wall": ("2k", NEAR),
    "grey_stone_path": ("2k", FLAT),
    "forrest_ground_01": ("2k", FLAT),
    "leafy_grass": ("2k", FLAT),
    "withered_grass": ("2k", FLAT),
    "brown_mud_02": ("2k", NEAR),
    "brown_mud_leaves_01": ("2k", FLAT),
    "sakura_bark": ("2k", FLAT),
    "rough_linen": ("2k", FLAT),
    "concrete_wall_008": ("2k", FLAT),
    "asphalt_02": ("2k", FLAT),
}
MODELS = {
    "fir_sapling_medium": "1k",
    "island_tree_01": "2k",
    "island_tree_02": "2k",
    "jacaranda_tree": "2k",
    "tree_small_02": "2k",
    "shrub_02": "1k",
    "fern_02": "1k",
    "desk_lamp_arm_01": "1k",
    "modern_arm_chair_01": "1k",
    "decorative_book_set_01": "1k",
    "potted_plant_04": "1k",
}
EXTRA = {
    "sky/starmap_2020_8k.exr": "https://svs.gsfc.nasa.gov/vis/a000000/a004800/a004851/starmap_2020_8k.exr",
    "sky/milkyway_2020_8k.exr": "https://svs.gsfc.nasa.gov/vis/a000000/a004800/a004851/milkyway_2020_8k.exr",
}


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def dl(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r, open(tmp, "wb") as f:
        while b := r.read(1 << 20):
            f.write(b)
    os.replace(tmp, dest)
    return dest


def plan(item):
    kind, aid, spec = item
    info = get_json(f"{API}/info/{aid}")
    files = get_json(f"{API}/files/{aid}")
    out = []
    if kind == "hdri":
        res = spec
        u = files["hdri"][res]["hdr"]["url"]
        out.append((u, os.path.join(ROOT, "hdri", os.path.basename(u))))
    elif kind == "texture":
        res, maps = spec
        for m in maps:
            if m in files:
                u = files[m][res]["jpg"]["url"]
                out.append((u, os.path.join(ROOT, "tex", aid, os.path.basename(u))))
    else:
        res = spec
        b = files["blend"][res]["blend"]
        base = os.path.join(ROOT, "blend", aid)
        out.append((b["url"], os.path.join(base, os.path.basename(b["url"]))))
        for rel, inc in b.get("include", {}).items():
            out.append((inc["url"], os.path.join(base, rel)))
    return aid, {"type": kind, "name": info["name"], "authors": list(info["authors"]), "res": res}, out


if __name__ == "__main__":
    items = [("hdri", k, v) for k, v in HDRIS.items()] + [("texture", k, v) for k, v in TEXTURES.items()] + [("model", k, v) for k, v in MODELS.items()]
    meta, todo = {}, [(u, os.path.join(ROOT, p)) for p, u in EXTRA.items()]
    with cf.ThreadPoolExecutor(8) as ex:
        for aid, m, out in ex.map(plan, items):
            meta[aid] = m
            todo += out
    os.makedirs(ROOT, exist_ok=True)
    with open(os.path.join(ROOT, "polyhaven_meta.json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    todo.sort(key=lambda a: "/hdri/" in a[1])
    bad = 0
    with cf.ThreadPoolExecutor(8) as ex:
        futs = {ex.submit(dl, u, p): p for u, p in todo}
        for f in cf.as_completed(futs):
            if f.exception():
                bad += 1
                print("FAIL", futs[f], f.exception(), file=sys.stderr)
    print("files:", len(todo), "failed:", bad)
