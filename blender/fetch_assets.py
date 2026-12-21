import json, os, sys, urllib.request, concurrent.futures as cf

API = "https://api.polyhaven.com"
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "src")
UA = {"User-Agent": "negai-bg-fetch/1.0"}

HDRIS = {
    "qwantani_dawn_puresky": "4k",
    "kloofendal_48d_partly_cloudy_puresky": "4k",
    "qwantani_dusk_2_puresky": "4k",
    "qwantani_night_puresky": "4k",
    "kloofendal_overcast_puresky": "4k",
    "kloppenheim_07_puresky": "4k",
}
TEXTURES = {
    "thatch_roof_angled": ("2k", ["Diffuse", "nor_gl", "Rough", "Displacement"]),
    "reed_roof_04": ("2k", ["Diffuse", "nor_gl", "Rough", "Displacement"]),
    "grey_roof_tiles": ("2k", ["Diffuse", "nor_gl", "Rough", "Displacement"]),
    "white_rough_plaster": ("2k", ["Diffuse", "nor_gl", "Rough"]),
    "weathered_brown_planks": ("2k", ["Diffuse", "nor_gl", "Rough"]),
    "japanese_stone_wall": ("2k", ["Diffuse", "nor_gl", "Rough", "Displacement"]),
    "grey_stone_path": ("2k", ["Diffuse", "nor_gl", "Rough"]),
    "forrest_ground_01": ("2k", ["Diffuse", "nor_gl", "Rough"]),
    "withered_grass": ("2k", ["Diffuse", "nor_gl", "Rough"]),
    "brown_mud_02": ("2k", ["Diffuse", "nor_gl", "Rough"]),
    "dry_decay_leaves": ("2k", ["Diffuse", "nor_gl", "Rough"]),
    "snow_02": ("2k", ["Diffuse", "nor_gl", "Rough"]),
    "bark_brown_02": ("1k", ["Diffuse", "nor_gl", "Rough"]),
}
MODELS = {
    "grass_medium_02": "1k",
    "shrub_02": "1k",
    "shrub_04": "1k",
    "fern_02": "1k",
    "weed_plant_02": "1k",
    "nettle_plant": "1k",
    "rock_moss_set_01": "1k",
}


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def dl(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(tmp, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    os.replace(tmp, dest)
    return dest


def jobs():
    meta = {}
    out = []
    for aid, res in HDRIS.items():
        info = get_json(f"{API}/info/{aid}")
        files = get_json(f"{API}/files/{aid}")
        meta[aid] = {"type": "hdri", "name": info["name"], "authors": list(info["authors"].keys()), "res": res}
        u = files["hdri"][res]["hdr"]["url"]
        out.append((u, os.path.join(ROOT, "hdri", os.path.basename(u))))
    for aid, (res, maps) in TEXTURES.items():
        info = get_json(f"{API}/info/{aid}")
        files = get_json(f"{API}/files/{aid}")
        meta[aid] = {"type": "texture", "name": info["name"], "authors": list(info["authors"].keys()), "res": res}
        for m in maps:
            u = files[m][res]["jpg"]["url"]
            out.append((u, os.path.join(ROOT, "tex", aid, os.path.basename(u))))
    for aid, res in MODELS.items():
        info = get_json(f"{API}/info/{aid}")
        files = get_json(f"{API}/files/{aid}")
        meta[aid] = {"type": "model", "name": info["name"], "authors": list(info["authors"].keys()), "res": res}
        g = files["gltf"][res]["gltf"]
        base = os.path.join(ROOT, "models", aid)
        out.append((g["url"], os.path.join(base, os.path.basename(g["url"]))))
        for rel, inc in g.get("include", {}).items():
            out.append((inc["url"], os.path.join(base, rel)))
    return meta, out


if __name__ == "__main__":
    meta, todo = jobs()
    with open(os.path.join(ROOT, "polyhaven_meta.json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    with cf.ThreadPoolExecutor(8) as ex:
        for p in ex.map(lambda a: dl(*a), todo):
            print(p)
    print("files:", len(todo))
