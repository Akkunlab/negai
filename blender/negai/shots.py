import glob
import json
import os
import time

import bpy

import kit

PLATE = dict(w=2880, h=1800, fov=44.0, pitch=0.0)
V = dict(set="valley", hc=13, tex=512, **PLATE)
SUNAZ = {"kloppenheim_06": 128, "qwantani_dusk_2": 130, "belfast_sunset": 128, "evening_road_01": 127, "table_mountain_2": 140, "sunflowers": 126, "industrial_sunset": 126, "quarry_04": 126, "drackenstein": 126}


def v(**k):
    return {**V, **k}


NIGHT = dict(hdr="kloofendal_overcast", env=0.018, tint=(0.50, 0.68, 1.0))
MOON = (0.60, 0.77, 1.0)


def SKY(n):
    return dict(envfile=n, env=1.0, tint=(1, 1, 1))


SHOTS = {
    "v2026": v(season="winter", snow=1.0, **NIGHT, sun=(-40, 42, 0.012, *MOON, 12), glow=0.55, city=(0.15, None), lit=0.12, year=2026),
    "v2027": v(season="spring", hdr="kloofendal_48d_partly_cloudy", sun=(-58, 47, 6.5, 1, 0.94, 0.85), sakura=1, paddy="none", city=(0.30, 0.22), year=2027),
    "v2029": v(season="autumn", hdr="kloppenheim_06", env=0.62, lift=5.0, sun=(-33, 8, 3.4, 1, 0.58, 0.29), glow=2.0, city=(0.50, 0.35), lit=0.95, year=2029),
    "v2031": v(season="summer", hdr="sunflowers", env=0.95, sun=(56, 46, 6.8, 1, 0.95, 0.88), city=(0.60, 0.42), year=2031),
    "v2036": v(season="spring", hdr="qwantani_dusk_2", env=0.28, lift=4.0, sun=(-27, 5, 2.4, 1, 0.62, 0.36), glow=1.4, paddy="seedling", city=(0.70, 0.46), lit=0.8, year=2036),
    "v2046": v(season="autumn", hdr="kloofendal_overcast", env=0.8, sun=(-50, 40, 0.8, 1, 0.97, 0.92, 14), glow=1.6, city=(0.85, 0.50), lit=1.2, line=[(-260, 352), (-150, 318), (-60, 296), (30, 302), (120, 322), (210, 306), (300, 330)], year=2046),
    "v2046n": v(season="autumn", **{**NIGHT, "env": 0.05}, sun=(-50, 40, 0.03, *MOON, 14), neo=1.0, city=(0.85, None), lit=0.14, nlit=0.42, year=2046),
    "v2061f": v(season="winter", snow=1.0, **SKY("night_winter"), sun=(38, 40, 0.10, *MOON, 0.8), neo=0.45, city=(1.0, None), lit=0.13, nlit=0.42, year=2061),
    "v2061r": v(season="winter", snow=1.0, **SKY("night_winter"), sun=(38, 40, 0.10, *MOON, 0.8), glow=0.55, city=(None, 0.60), lit=0.13, year=2061),
    "v2080f": v(season="summer", **SKY("night_summer"), sun=(-44, 34, 0.09, *MOON, 0.8), neo=0.45, city=(1.0, None), lit=0.13, nlit=0.42, year=2080),
    "v2080r": v(season="summer", **SKY("night_summer"), sun=(-44, 34, 0.09, *MOON, 0.8), glow=0.5, city=(None, 0.60), lit=0.13, year=2080),
    "v2100f": v(season="autumn", hdr="drackenstein", env=0.42, lift=3.0, sun=(-26, 5, 2.6, 1, 0.50, 0.22), neo=0.9, city=(1.0, None), lit=0.9, year=2100),
    "v2100r": v(season="autumn", hdr="drackenstein", env=0.42, lift=3.0, sun=(-26, 5, 2.6, 1, 0.50, 0.22), glow=2.0, city=(None, 0.60), lit=0.9, year=2100),
    "v2126f": v(season="spring", **SKY("night_spring"), sun=(-36, 36, 0.10, *MOON, 0.8), neo=0.5, sakura=1, city=(1.0, None), lit=0.14, nlit=0.42, year=2126),
    "v2126r": v(season="spring", **SKY("night_spring"), sun=(-36, 36, 0.10, *MOON, 0.8), glow=0.55, sakura=1, paddy="none", city=(None, 0.60), lit=0.14, year=2126),
}

F = dict(set="field", w=2880, h=1800, fov=60.0, pitch=3.8, hc=1.6, year=2126)


def f(**k):
    return {**F, **k}


SHOTS.update({
    "f2027": f(season="spring", hdr="kloofendal_48d_partly_cloudy", sun=(-58, 47, 6.5, 1, 0.94, 0.85), tscale=0.64, city=(0.30, None), year=2027, dof=(26.0, 6.0)),
    "mirror": f(tex=1024, season="spring", **SKY("night_mirror"), sun=(-60, 38, 0.05, *MOON, 0.8), glow=0.40, lamps=0.15, tscale=0.64, city=(0.85, None), lit=0.16, discs=[(-2300, 10200, 1750, 1050, 130, 460), (-5200, 14500, 2700, 900, 70, 380)], dof=(26.0, 4.0)),
})

ENG = ("engawa", "paper", "cups", "furin", "zab", "andon", "andonf", "kutsunugi", "hoshigaki", "cane")
PAIR = dict(pair=(0.0, 3.10), cups=(0.0, 3.14))
E = dict(set="engawa", fg=ENG, w=2880, h=1800, fov=54.0, pitch=-1.0, year=2031)
DUSK = dict(season="autumn", hdr="drackenstein", env=0.42, lift=3.0, sun=(-26, 5, 2.6, 1, 0.50, 0.22), lit=0.9, inner=1.8, innerc=(1.0, 0.78, 0.60), year=2100, dof=(4.2, 9.0), cane=1, kaki=[(-1.52, 6, 0.10), (-1.37, 7, 0.07), (-1.22, 6, 0.12), (-1.07, 7, 0.08)])
H = dict(set="house", w=2880, h=1800, fov=50.0, pitch=4.0, year=2126)
NEAR = dict(front=9.0, dof=(26.0, 4.0))
SHOTS.update({
    "e2031": {**E, **dict(fg=ENG + ("robot", "robot_e", "lantern", "tuft", "suika"), season="summer", hdr="kloofendal_48d_partly_cloudy", sun=(62, 50, 6.8, 1, 0.95, 0.88), furin=(-0.60, 1.80), robot=(-1.74, 5.6, 24), suika=(0.98, 3.30), cups=(0.30, 3.20), inner=9.0, city=(0.60, 0.42), dof=(5.0, 9.0))},
    "e2036": {**E, **PAIR, **dict(season="spring", hdr="qwantani_dusk_2", env=0.28, lift=4.0, sun=(-27, 5, 2.4, 1, 0.62, 0.36), paddy="seedling", vglow=1.4, lit=0.5, inner=1.6, innerc=(1.0, 0.80, 0.70), city=(None, 0.46), year=2036, dof=(4.2, 9.0))},
    "e2100f": {**E, **PAIR, **DUSK, **dict(neo=0.9, tex=1024, city=(1.0, None))},
    "e2100r": {**E, **PAIR, **DUSK, **dict(vglow=2.0, city=(None, 0.60))},
    "h2029": {**H, **NEAR, **dict(near=9.0, season="autumn", hdr="kloppenheim_06", env=0.30, sun=(-72, 6, 0.9, 1, 0.52, 0.25), glow=3.2, lamps=1.0, inn=1, lit=1.2, city=(None, 0.35), year=2029)},
    "lantern": {**H, **NEAR, **dict(season="summer", envfile="night_spring", sun=(-60, 38, 0.05, *MOON, 0.8), glow=0.9, lamps=0.14, festival=1, inn=1, lit=0.12, city=(None, 0.30), year=2030)},
    "sleep": {**H, **dict(season="autumn", hdr="wasteland_clouds", env=0.55, sun=(4, 8, 4.6, 1, 0.70, 0.40), city=None, cam_uv=(39.6, -34.9), az=-14.0, pitch=3.4, hc=1.42, near=13.0, poles=0, kaki=[(18.0, -6.5, 1.05)], dof=(46.0, 5.6))},
    "lasthouse": {**H, **NEAR, **dict(season="autumn", hdr="belfast_sunset", env=0.13, lift=2.0, sun=(18, 5, 2.0, 1, 0.50, 0.22), glow=1.5, lamps=0.5, only=[0], mega=190, gap=6.0, lit=0.34, paddy="none", city=None)},
    "ruin": {**H, **NEAR, **dict(season="summer", hdr="kloofendal_misty_morning", env=0.9, sun=(-46, 15, 4.2, 1, 0.84, 0.62, 2.0), cam_uv=(19.0, -21.0), az=-14.0, pitch=3.0, front=12.0, abandoned=1.0, only=[0], paddy="none", city=None)},
})

ROOM = ("sroom", "sglass", "stable", "cups2", "modern_arm_chair_01")
K = dict(set="cloudsea", w=2880, h=1800, fov=58.0, pitch=-4.0, year=2036)
SHOTS.update({
    "k2036": {**K, **dict(spp=96, hdr="qwantani_dusk_2", env=0.28, sun=(-34, 11, 3.0, 1, 0.70, 0.46), room=1, fg=ROOM, alt=430, spires=[(-1500, 3400, 90, 330), (1300, 4200, 80, 420), (2100, 5600, 110, 300), (-3100, 6200, 90, 380), (350, 7200, 110, 520), (-620, 5200, 70, 210)], lit=0.8, dof=(5.0, 9.0))},
    "castle": {**K, **dict(spp=96, hdr="belfast_sunset", env=0.10, lift=-1.0, sun=(-14, 5, 2.4, 1, 0.52, 0.24), room=1, fg=ROOM, two=0, mull=3, alt=640, seed=5, cloud="sea5", spires=[(-2300, 6200, 90, 60), (2600, 7600, 100, 120)], lit=0.5, pitch=-3.0, year=2126, dof=(5.0, 9.0))},
    "voyage": {**K, **dict(spp=96, envfile="night_voyage", sun=(-70, 26, 0.05, *MOON, 0.8), alt=520, at=(0, 0, 0), seed=7, cloud="sea7", fov=62.0, pitch=7.0, discs=[(-900, 5200, 330, 1050, 150, 520), (3400, 9200, 620, 1100, 90, 460)], port=(1500, 6400, 640), lit=0.14, glows=[(-900, 4700, -330, 9.0e6, (0.55, 0.8, 1.0), 200), (1500, 5900, -260, 9.0e6, (1.0, 0.62, 0.34), 160), (300, 2600, -420, 1.6e6, (1.0, 0.62, 0.34), 120), (3300, 8300, -200, 9.0e6, (0.6, 0.8, 1.0), 200)], year=2126)},
    "l2026": dict(set="lab", w=2880, h=1800, fov=50.0, pitch=-2.5, bg=(0.010, 0.0125, 0.019), lit=1.0, year=2026),
    "ltoday": dict(set="lab", w=2880, h=1800, fov=50.0, pitch=-5.5, cx=1.08, az=1.0, hdr="qwantani_dusk_2", env=0.42, sun=(-24, 9, 3.6, 1, 0.66, 0.40), lit=0.5, screen=0, phone=0, page=(1.02, 0.20, 0.10), mug=(1.46, 0.30), pot=0.66, lamp_at=(1.84, 0.40), lamp_rz=290, lamp_glow=None, lampw=24.0, snow=0, year=2026),
    "r2027": dict(set="river", w=2880, h=1800, fov=54.0, pitch=2.0, hdr="kloofendal_48d_partly_cloudy", sun=(-48, 47, 6.5, 1, 0.94, 0.85), year=2027),
    "c2029": dict(set="downtown", w=2880, h=1800, fov=50.0, pitch=-2.0, hdr="kloppenheim_06", env=0.30, lift=2.0, sun=(2.5, 6.5, 1.7, 1, 0.55, 0.27), lit=1.0, year=2029),
})

SHOTS.update({
    "n2031": {**H, **dict(season="summer", envfile="night_summer", sun=(-100, 30, 0.05, *MOON, 0.8), glow=0.30, lit=0.0, city=None, cam_uv=(7.5, -19.0), az=31.0, pitch=19.0, fov=66.0, hc=1.2, year=2031)},
    "cage": dict(set="fates", kind="cage", season="spring", w=2880, h=1800, fov=58.0, pitch=7.0, hc=13, neo=0.02, sakura=1, hdr="qwantani_late_afternoon", env=0.55, sun=(-126, 41, 4.6, 1, 0.93, 0.83, 1.5), lit=0.5, year=2126),
    "collapse": dict(set="fates", kind="collapse", season="autumn", w=2880, h=1800, fov=50.0, pitch=3.5, hc=13, neo=0.12, hdr="industrial_sunset", env=0.34, lift=3.0, sun=(-32, 6, 2.0, 1, 0.46, 0.22), nlit=0.05, lit=0.10, year=2126),
})


def hdri(prefix):
    f = [p for p in glob.glob(os.path.join(kit.SRC, "hdri", prefix + "*.hdr"))]
    return max(f, key=os.path.getsize)


def light(c):
    s = c.get("sun")
    if s:
        az = next((a for k, a in SUNAZ.items() if c.get("hdr", "").startswith(k)), 125)
        c.setdefault("rot", s[0] - az)
        kit.sun(s[0], s[1], s[2], s[3:6] or (1, 1, 1), s[6] if len(s) > 6 else 0.6)
    if c.get("hdr") or c.get("envfile"):
        c["env_path"] = hdri(c["hdr"]) if c.get("hdr") else os.path.join(kit.BUILD, "sky", c["envfile"] + ".hdr")
        if c.get("envfile"):
            c["rot"] = 0
        p = kit.small_env(c["env_path"], c["set"] == "field") if c["set"] in ("valley", "fates", "house", "engawa", "field") else c["env_path"]
        kit.world(p, rot=c.get("rot", 0), strength=c.get("env", 1.0), tint=c.get("tint", (1, 1, 1)))
    else:
        kit.world(None, color=c.get("bg", (0, 0, 0)), strength=1.0)


def valley(c, q):
    import city
    import land
    import sky
    import town
    import valley as VL

    A = VL.Valley(c["season"], L=land.Land(calm=True), snow=c.get("snow", 0), q=q, hc=c["hc"], fov=c["fov"], pitch=c["pitch"], glow=c.get("glow", 0), paddy=c.get("paddy"), flooded=c.get("flooded"), neo=c.get("neo", 0), sakura=c.get("sakura", 0))
    A.ground(1700)
    A.fields()
    A.banks()
    A.forest()
    A.yard_trees()
    if c.get("neo"):
        A.modern(c.get("nlit", c.get("lit", 0)) * 1.2)
    else:
        A.houses()
        A.poles()
    c["cam"] = [A.cam[0], A.cam[1], A.z]
    lay = []
    for var, lv in zip("fr", c["city"]):
        if lv is None:
            continue

        def add(var=var, lv=lv):
            C = city.layout(A.L, lv, carpet=False)
            C.build("city", city.m_facade("facade_" + var, lit=c.get("lit", 0), future=C.k["fut"], frac=c.get("frac", 0.24), curtain=0.62), "prac")
            town.Town(A.L, lv).build("town", c.get("lit", 0), c.get("snow", 0))
            if c.get("lit"):
                C.beacons("city_b", c["lit"], 3.2, 150)
            sky.layer(c["year"], var, c.get("lit", 0))

        lay.append((var, add))
    return lay


def aim(objs, on):
    for o in objs:
        o.visible_camera = on


def run(name, out, scale=1.0, spp=160, q=1.0, noise=0.012, crop=None, only="", part="bgl"):
    c = dict(SHOTS[name])
    t0 = time.time()
    kit.reset()
    if c["set"] == "valley":
        layers = valley(c, q)
    else:
        mod = __import__(c["set"])
        layers = mod.build(c, q) or []
    if c.get("tex"):
        kit.shrink_images(c["tex"])
    light(c)
    w, h = int(c["w"] * scale), int(c["h"] * scale)
    os.makedirs(out, exist_ok=True)
    base = os.path.join(out, name)
    names = set(c.pop("fg", ()))
    if c.get("front"):
        kit.split(lambda p: (p[:, 0] - c["cam"][0]) ** 2 + (p[:, 1] - c["cam"][1]) ** 2 < c["front"] ** 2)
        names.add("near")
    fg = [o for o in bpy.data.objects if o.name.split(".")[0] in names]
    rest = [o for o in bpy.data.objects if o not in fg and o.type in ("MESH", "VOLUME", "CURVE") and not any(k.name.startswith("SRC_") for k in o.users_collection)]
    vol = c.pop("_vol", 0)

    def shoot(path, n, th):
        kit.setup_render(w, h, n, path, noise=th)
        cy = bpy.context.scene.cycles
        if vol:
            cy.volume_bounces, cy.max_bounces, cy.sample_clamp_indirect = 14, 18, 4
        if crop:
            r = bpy.context.scene.render
            r.use_border = r.use_crop_to_border = True
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = crop[0], crop[2], 1 - crop[3], 1 - crop[1]
        t = time.time()
        kit.render()
        print(f"SHOT {os.path.basename(path)} {time.time()-t:.0f}s", flush=True)

    n = c.get("spp", spp) if scale == 1 else spp
    c["inside"] = bool(fg)
    c["crop"] = crop
    json.dump({k: x for k, x in c.items()}, open(base + ".json", "w"), indent=1)
    print(f"BUILD {name} {time.time()-t0:.0f}s", flush=True)
    aim(fg, False)
    if "b" in part:
        shoot(base, n, noise)
    if fg and "g" in part:
        aim(fg, True)
        aim(rest, False)
        shoot(base + ".fg", n, noise)
        aim(fg, False)
        aim(rest, True)
    before = list(bpy.data.objects)
    kit.holdout([o for o in before if o not in fg])
    for lab, add in layers if "l" in part else ():
        if only and lab not in only:
            continue
        add()
        new = [o for o in bpy.data.objects if o not in before]
        shoot(base + "." + lab, max(24, n * 5 // 8), noise * 1.3)
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
