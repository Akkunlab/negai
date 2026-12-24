import os, subprocess, sys, tempfile
from PIL import Image

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(WEB, "public")
work = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "negai_icons")
env = dict(os.environ, PATH=os.path.expanduser("~/.volta/bin") + ":" + os.environ["PATH"])
subprocess.run(["node", "scripts/icons.mjs", work], cwd=WEB, env=env, check=True)
icon = Image.open(os.path.join(work, "icon-512.png")).convert("RGBA")
icon.save(os.path.join(PUB, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
icon.resize((192, 192), Image.LANCZOS).save(os.path.join(PUB, "icon-192.png"), optimize=True)
icon.save(os.path.join(PUB, "icon-512.png"), optimize=True)
Image.open(os.path.join(work, "apple-touch-icon-512.png")).convert("RGB").resize((180, 180), Image.LANCZOS).save(os.path.join(PUB, "apple-touch-icon.png"), optimize=True)
for name in ("og", "og-en"):
    Image.open(os.path.join(work, f"{name}.png")).convert("RGB").save(os.path.join(PUB, f"{name}.jpg"), quality=88, optimize=True)
print("icons written to", PUB)
