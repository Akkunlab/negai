import json, os, re, subprocess, sys, tempfile
import numpy as np
import segno
from PIL import Image
from scipy.signal import fftconvolve

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(WEB)
WORK = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "negai_trailer")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WORK, "negai_trailer.mp4")
CUE = os.path.join(ROOT, "audio", "build", "trailer", "trailer_cue.wav")
W, H, FPS, SR, DUR = 1920, 1080, 30, 48000, 30.0
URL = "https://negai.akkunlab.dev/"
BASE = "picks=0110100110&rel=00&attr=f&speed=1"
CAPS = {
    "pro": (BASE, 19.4, 12.8),
    "dive": (BASE, 45.4, 4.4),
    "hanami": (f"from=stage2&{BASE}", 42.0, 4.6),
    "wishin": (f"from=wish&{BASE}", 14.4, 8.2),
    "today": (f"from=wish&{BASE}", 13.8, 0.2),
}
CLIPS = [
    {"cap": "pro", "t0": 3.2, "t1": 7.95, "src": 19.67, "fin": 0.6, "kb": (3.2, 7.95, 1.0, 1.04)},
    {"cap": "dive", "t0": 7.7, "t1": 11.65, "src": 45.8, "fin": 0.3},
    {"cap": "hanami", "t0": 11.4, "t1": 15.95, "src": 42.0, "fin": 0.25, "kb": (11.4, 15.95, 1.12, 1.2, 0.0, 0.0)},
    {"cap": "wishin", "t0": 15.75, "t1": 23.45, "src": 14.55, "fin": 0.4, "kb": (15.75, 23.45, 1.0, 1.06, 0.0, 0.0), "patch": ("today", 417, (790, 252, 1125, 306))},
    {"still": "y2126_pro", "t0": 22.95, "t1": 30.0, "fin": 0.5, "dim": 0.6, "dim2": (27.2, 27.6, 0.34)},
]
SFX_GAIN = {}
EXTRA_SFX = [("dive", "whoosh", -2.8, 7.5)]
EXTRA_VOICE = [("today3", 16.0)]


def center(html, top, band=False):
    bg = "background:linear-gradient(90deg,transparent,rgba(0,0,0,.42) 22%,rgba(0,0,0,.42) 78%,transparent);padding:26px 0;" if band else ""
    return f'<div style="position:absolute;left:0;right:0;top:{top}px;text-align:center;{bg}">{html}</div>'


def line(text, size, track=0.14, extra="", cls=""):
    return f'<div class="{cls}" style="font-size:{size}px;letter-spacing:{track}em;margin-left:{track}em;{extra}">{text}</div>'


def role(r):
    return f'<div class="g" style="font-size:20px;letter-spacing:.3em;opacity:.72;margin:0 0 6px">{r}</div>'


def credits_html():
    story = open(os.path.join(WEB, "src", "story.ts"), encoding="utf-8").read()
    srcs = re.findall(r'\{ text: "[^"]*", src: "([^"]*)" \}', story)
    staff = [
        ("声", ["VOICEVOX:波音リツ"]),
        ("音楽", ["作曲・編曲 本作のための書き下ろし", "ピアノ「Salamander Grand Piano V3」Alexander Holm", "CC BY 3.0（改変あり）creativecommons.org/licenses/by/3.0/", "弦・笛・鐘「VSCO 2 Community Edition」", "「Versilian Community Sample Library」Versilian Studios（CC0）"]),
        ("効果音", ["本作のための自作", "打楽器「Versilian Community Sample Library」（CC0）"]),
        ("景色", ["Blender で制作 素材 Poly Haven（CC0）"]),
        ("文字", ["しっぽり明朝 Zen角ゴシック New（SIL Open Font License）"]),
    ]
    left = "".join(f'<div style="margin-bottom:22px">{role(r)}' + "".join(f'<div style="font-size:23px;line-height:1.45">{n}</div>' for n in ns) + "</div>" for r, ns in staff)
    right = role("作中の出典") + "".join(f'<div style="font-size:20px;line-height:1.62">{s}</div>' for s in srcs)
    last = "".join(f'<div style="display:inline-block;margin:0 70px;vertical-align:top">{role(r)}<div style="font-size:34px;letter-spacing:.08em">{n}</div></div>' for r, n in [("制作", "Claude Opus 5.5（Anthropic）"), ("企画・監修", "岸本 篤")])
    return (
        center(line("ねがい", 58, 0.4, "font-weight:600"), 64)
        + f'<div style="position:absolute;left:150px;width:760px;top:190px;text-align:left">{left}</div>'
        + f'<div style="position:absolute;left:930px;width:900px;top:190px;text-align:left">{right}</div>'
        + f'<div style="position:absolute;left:0;width:1500px;top:905px;text-align:center">{last}</div>'
    )


QR = segno.make(URL, error="m").png_data_uri(scale=7, border=3, dark="#111111", light="#f4f1ea")
QR_HTML = f'<div style="position:absolute;left:1555px;top:756px;width:245px;text-align:center"><img src="{QR}" style="display:block;width:245px;height:245px;border-radius:10px"><div class="g" style="font-size:24px;letter-spacing:.06em;margin-top:14px">{URL.split("//")[1].rstrip("/")}</div></div>'
INFO = "".join(f'<span style="margin:0 1.1em">{x}</span>' for x in ["10回の2択で 100年をたどる", "結末は8つ", "プレイ時間 約10分"])
CARDS = {
    "open_a": (center(line("20代の あなたへ", 34, 0.45, "opacity:.9", "g"), 430), 0.3, 3.0, 0.6, 0.5),
    "open_b": (center(line("今日の小さな選択が 100年後をつくる", 60), 520), 0.9, 3.0, 0.6, 0.5),
    "what": (center(line("ブラウザで遊べる ノベルゲーム", 38, 0.3, "", "g"), 910, True), 3.9, 7.7, 0.6, 0.5),
    "dive": (center(line("この世界を決めたのは 100年前のあなた", 58), 150, True), 7.9, 11.35, 0.4, 0.35),
    "choose": (center(line("クリックかタップで どちらかを選ぶ", 44, 0.16), 800, True), 11.8, 15.7, 0.4, 0.35),
    "type": (center(line("自分の言葉で 願いを打ち込む", 44, 0.16), 850, True), 16.6, 21.3, 0.4, 0.4),
    "title": (center(line("ねがい", 200, 0.4, "font-weight:600;line-height:1") + line("願えば叶う世界で あなたは何を願う", 50, 0.24, "margin-top:56px") + line(INFO, 30, 0.12, "margin-top:64px;opacity:.92", "g"), 300), 23.6, 27.2, 0.7, 0.4),
    "credits": (credits_html(), 27.3, 30.0, 0.4, 0.0),
    "qr": (QR_HTML, 23.9, 30.0, 0.5, 0.0),
}

env = dict(os.environ, PATH=os.path.expanduser("~/.volta/bin") + ":" + os.environ["PATH"])
only = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else set()
os.makedirs(WORK, exist_ok=True)
for name, (q, skip, sec) in CAPS.items():
    d = os.path.join(WORK, name)
    if os.path.exists(os.path.join(d, "audio.json")) and name not in only:
        continue
    subprocess.run(["node", "scripts/capture.mjs", f"--query={q}", f"--w={W}", f"--h={H}", f"--fps={FPS}", f"--skip={skip}", f"--sec={sec}", "--every=1", f"--out={d}"], cwd=WEB, env=env, check=True)
card_dir = os.path.join(WORK, "cards")
json.dump({k: v[0] for k, v in CARDS.items()}, open(os.path.join(WORK, "cards.json"), "w"), ensure_ascii=False)
subprocess.run(["node", "scripts/trailer_cards.mjs", os.path.join(WORK, "cards.json"), card_dir], cwd=WEB, env=env, check=True)


def ramp(t, a, b):
    return float(np.clip((t - a) / max(b - a, 1e-6), 0, 1))


def rgb(path):
    return np.asarray(Image.open(path).convert("RGB"), np.float32) / 255


cards = {}
for k in CARDS:
    a = np.asarray(Image.open(os.path.join(card_dir, f"{k}.png")).convert("RGBA"), np.float32) / 255
    cards[k] = (a[..., :3], a[..., 3:])
stills = {c["still"]: Image.open(os.path.join(WEB, "public", "bg", c["still"] + ".jpg")).convert("RGB") for c in CLIPS if "still" in c}


clean = {}


def patched(f, cap, idx, box):
    x0, y0, x1, y1 = box
    if (cap, idx) not in clean:
        clean[(cap, idx)] = rgb(os.path.join(WORK, cap, f"f{idx:05d}.jpg"))
    g = clean[(cap, idx)]
    side = np.r_[x0 - 50 : x0 - 5, x1 + 5 : x1 + 50]
    ratio = f[y0:y1, side].mean(1, keepdims=True) / np.maximum(g[y0:y1, side].mean(1, keepdims=True), 1e-3)
    fy, fx = np.minimum(np.arange(y1 - y0), np.arange(y1 - y0)[::-1]), np.minimum(np.arange(x1 - x0), np.arange(x1 - x0)[::-1])
    m = (np.clip(fy / 10, 0, 1)[:, None] * np.clip(fx / 16, 0, 1)[None, :])[..., None]
    f = f.copy()
    f[y0:y1, x0:x1] = f[y0:y1, x0:x1] * (1 - m) + g[y0:y1, x0:x1] * ratio * m
    return f


def clip_frame(c, t):
    if "still" in c:
        im = stills[c["still"]]
        z = 1.0 + 0.05 * (t - c["t0"]) / (c["t1"] - c["t0"])
        cw, ch = im.width / z, im.height / z
        x0, y0 = (im.width - cw) / 2, (im.height - ch) * 0.45
        f = np.asarray(im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch)), np.float32) / 255
        dim = c.get("dim", 1.0)
        if "dim2" in c:
            a, b, d2 = c["dim2"]
            dim = dim + (d2 - dim) * ramp(t, a, b)
        return f * dim
    s = c["src"] + (t - c["t0"]) * c.get("rate", 1.0)
    path = os.path.join(WORK, c["cap"], f"f{int(round(s * FPS)):05d}.jpg")
    f = rgb(path)
    if "patch" in c:
        f = patched(f, *c["patch"])
    if "kb" not in c:
        return f
    ta, tb, z0, z1, *cc = c["kb"]
    cx, cy = cc if cc else (0.5, 0.5)
    z = z0 + (z1 - z0) * ramp(t, ta, tb)
    cw, ch = W / z, H / z
    x0, y0 = min(max(cx * W - cw / 2, 0), W - cw), min(max(cy * H - ch / 2, 0), H - ch)
    im = Image.fromarray((np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8))
    return np.asarray(im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch)), np.float32) / 255


enc = subprocess.Popen(
    ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", os.path.join(WORK, "video.mp4")],
    stdin=subprocess.PIPE,
)
for n in range(int(DUR * FPS)):
    t = n / FPS
    canvas = np.zeros((H, W, 3), np.float32)
    for c in CLIPS:
        if not (c["t0"] <= t < c["t1"]):
            continue
        a = ramp(t, c["t0"], c["t0"] + c.get("fin", 0))
        if c.get("fout"):
            a *= 1 - ramp(t, c["t1"] - c["fout"], c["t1"])
        if a > 0:
            canvas = canvas * (1 - a) + clip_frame(c, t) * a
    for k, (_, t0, t1, fi, fo) in CARDS.items():
        if not (t0 <= t < t1):
            continue
        a = ramp(t, t0, t0 + fi) * ((1 - ramp(t, t1 - fo, t1)) if fo else 1)
        col, al = cards[k]
        canvas = canvas * (1 - al * a) + col * (al * a)
    canvas *= 1 - ramp(t, DUR - 0.5, DUR)
    enc.stdin.write((np.clip(canvas, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
enc.stdin.close()
enc.wait()
print("video done", flush=True)

N = int(DUR * SR)


def load(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def put(buf, a, t):
    i = int(round(t * SR))
    if i < 0:
        a, i = a[-i:], 0
    n = min(len(a), N - i)
    if n > 0:
        buf[i : i + n] += a[:n]


def sfx_arr(arr):
    return np.stack([np.array(arr[0], np.float32), np.array(arr[1], np.float32)], 1)


voice = np.zeros((N, 2), np.float32)
fx = np.zeros((N, 2), np.float32)
duck = np.ones(N, np.float32)
for c in CLIPS:
    if "cap" not in c:
        continue
    d = os.path.join(WORK, c["cap"])
    meta = json.load(open(os.path.join(d, "audio.json")))
    sfx = json.load(open(os.path.join(d, "sfx.json")))
    rate = c.get("rate", 1.0)
    lo, hi = c["src"], c["src"] + (c["t1"] - c["t0"]) * rate
    for e in meta["events"]:
        s = e["t"] / 1000
        if not (lo <= s < hi):
            continue
        t = c["t0"] + (s - lo) / rate
        if e["kind"] == "voice":
            v = load(os.path.join(WEB, "public", "audio", "voice", f"{e['id']}.ogg"))
            put(voice, v, t)
            duck[max(int((t - 0.25) * SR), 0) : min(int((t + len(v) / SR + 0.6) * SR), N)] = 0.62
            print("voice", e["id"], round(t, 2))
        elif e["kind"] == "sfx" and f"{e['name']}:{e['arg']}" in sfx:
            put(fx, sfx_arr(sfx[f"{e['name']}:{e['arg']}"]) * SFX_GAIN.get(e["name"], 1.0), t)
            print("sfx", e["name"], round(t, 2))
for vid, t in EXTRA_VOICE:
    v = load(os.path.join(WEB, "public", "audio", "voice", f"{vid}.ogg"))
    put(voice, v, t)
    duck[max(int((t - 0.25) * SR), 0) : min(int((t + len(v) / SR + 0.6) * SR), N)] = 0.62
    print("voice+", vid, t)
for cap, name, arg, t in EXTRA_SFX:
    if name:
        a = sfx_arr(json.load(open(os.path.join(WORK, cap, "sfx.json")))[f"{name}:{arg}"])
    else:
        a = load(os.path.join(WEB, "public", "audio", "sfx", f"{cap}.ogg")) * 0.6
    put(fx, a * SFX_GAIN.get(name, 1.0), t)
    print("sfx+", cap, name or "", t)
k = int(0.3 * SR)
duck = np.convolve(duck, np.ones(k) / k, mode="same").astype(np.float32)
rng = np.random.default_rng(777)
L = int(2.4 * SR)
ir = (rng.uniform(-1, 1, (L, 2)) * ((1 - np.arange(L) / L) ** 3)[:, None]).astype(np.float32)
ir /= np.sqrt((ir**2).sum(0))
wet = np.stack([fftconvolve(voice[:, c], ir[:, c])[:N] for c in range(2)], 1).astype(np.float32)
music = load(CUE)[:N] if os.path.exists(CUE) else np.zeros((N, 2), np.float32)
if len(music) < N:
    music = np.vstack([music, np.zeros((N - len(music), 2), np.float32)])
tt = np.arange(N) / SR
lift = 1 + (10 ** (5 / 20) - 1) * np.clip(np.minimum((tt - 18.9) / 0.4, (21.7 - tt) / 0.4), 0, 1)
mix = music * (duck * lift)[:, None] + voice + wet * 0.18 + fx * 0.5
mix *= np.clip((DUR - np.arange(N) / SR) / 0.5, 0, 1)[:, None]
mix_path = os.path.join(WORK, "mix.wav")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_f32le", mix_path], input=mix.astype(np.float32).tobytes(), check=True)
probe = subprocess.run(["ffmpeg", "-hide_banner", "-i", mix_path, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
m = json.loads(probe[probe.rindex("{") :])
ln = f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true"
subprocess.run(
    ["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(WORK, "video.mp4"), "-i", mix_path, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", ln + ",aresample=48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", str(DUR), OUT],
    check=True,
)
print("wrote", OUT)
