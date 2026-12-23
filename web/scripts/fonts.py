import os, re, subprocess, sys

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(WEB, "src")
OUT = os.path.join(SRC, "fonts")
MINCHO, GOTHIC = "shippori-mincho", "zen-kaku-gothic-new"
COVER = [
    (MINCHO, 400, "ねがい"),
    (MINCHO, 600, "願えば叶う世界で あなたは何を願う"),
    (GOTHIC, 400, "音が出ます クリックで始める タップで始める 読み込み中… はじめる"),
]


def letters():
    text = ""
    for root, _, names in os.walk(SRC):
        for name in names:
            if name.endswith(".ts"):
                with open(os.path.join(root, name), encoding="utf-8") as f:
                    text += f.read()
    return "".join(sorted(set(re.findall(r"[^\x00-\x7f]", text)))) + "".join(map(chr, range(0x20, 0x7f)))


def cut(package, weight, text, name):
    source = os.path.join(WEB, "node_modules/@fontsource", package, "files", f"{package}-japanese-{weight}-normal.woff2")
    out = os.path.join(OUT, name)
    subprocess.run([sys.executable, "-m", "fontTools.subset", source, f"--text={text}", "--layout-features=*", "--name-IDs=*", "--flavor=woff2", f"--output-file={out}"], check=True)
    print(f"{name}: {len(set(text))} 字 {os.path.getsize(out) / 1000:.1f} KB")


for package, weight, text in COVER:
    cut(package, weight, text, f"cover-{package}-{weight}.woff2")
story = letters()
for package, weight in [(MINCHO, 400), (MINCHO, 600), (GOTHIC, 400), (GOTHIC, 500)]:
    cut(package, weight, story, f"{package}-{weight}.woff2")
