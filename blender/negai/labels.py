import os

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "build", "label")
SERIF = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
GOTHIC = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def put(d, xy, s, path, size, fill, w=0):
    d.text(xy, s, font=ImageFont.truetype(path, size), fill=fill, anchor="mm", stroke_width=w, stroke_fill=fill)


def paper(name, chars):
    im = Image.new("L", (2048, 1024), 255)
    d = ImageDraw.Draw(im)
    size = 430 if len(chars) == 1 else 330
    for u in (0.25, 0.75):
        for i, c in enumerate(chars):
            put(d, (u * 2048, 512 + (i - (len(chars) - 1) / 2) * size * 1.02), c, SERIF, size, 12, 9)
    im.save(os.path.join(OUT, name + ".png"))


def valance(name, s, bg, fg, edge):
    im = Image.new("RGB", (2496, 416), bg)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 2496, 26), fill=edge)
    n, size = len(s), 270
    step = min(1900 / max(n - 1, 1), 440)
    for i, c in enumerate(s):
        put(d, (1248 + (i - (n - 1) / 2) * step, 208), c, GOTHIC, size, fg, 5)
    im.save(os.path.join(OUT, name + ".png"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    paper("matsuri", "祭")
    paper("gosairei", "御祭")
    valance("st_kori", "かき氷", (238, 243, 246), (22, 74, 168), (22, 74, 168))
    valance("st_tako", "たこ焼き", (196, 28, 22), (250, 238, 214), (250, 206, 60))
    valance("st_kingyo", "金魚すくい", (250, 206, 60), (186, 22, 24), (186, 22, 24))
