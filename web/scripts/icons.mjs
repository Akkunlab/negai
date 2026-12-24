import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import puppeteer from "puppeteer-core";

const WEB = path.dirname(path.dirname(new URL(import.meta.url).pathname));
const FS = path.join(WEB, "node_modules/@fontsource");
const out = process.argv[2] ?? path.join(os.tmpdir(), "negai_icons");
fs.mkdirSync(out, { recursive: true });
const font = `
@import url("file://${FS}/shippori-mincho/japanese-600.css");
@import url("file://${FS}/shippori-mincho/latin-600.css");
@import url("file://${FS}/shippori-mincho/japanese-500.css");
@import url("file://${FS}/shippori-mincho/latin-500.css");
@import url("file://${FS}/zen-kaku-gothic-new/japanese-500.css");
@import url("file://${FS}/zen-kaku-gothic-new/latin-500.css");
@import url("file://${FS}/eb-garamond/latin-500.css");
@import url("file://${FS}/eb-garamond/latin-600.css");
html,body{margin:0;background:transparent;overflow:hidden}
body{font-family:"Shippori Mincho",serif;color:#f4f0e6;-webkit-font-smoothing:antialiased}
`;
const icon = (radius) => `
<div style="position:absolute;inset:0;border-radius:${radius}%;overflow:hidden;
 background:radial-gradient(circle at 50% 32%,#2b3766 0%,#141b36 52%,#0a0e1c 100%)">
 <div style="position:absolute;left:0;right:0;top:44px;text-align:center;font-weight:600;font-size:372px;line-height:1;
  text-shadow:0 0 22px rgba(243,184,114,.38),0 0 60px rgba(243,184,114,.18)">ね</div>
 <div style="position:absolute;left:356px;top:70px;width:92px;height:92px;border-radius:50%;
  background:radial-gradient(circle,#fff6e2 0%,#ffd9a0 22%,rgba(243,184,114,.55) 42%,rgba(243,184,114,0) 70%)"></div>
</div>`;
const bg = path.join(path.dirname(WEB), "docs/images/cover.jpg");
const scene = `
<div style="position:absolute;inset:0;background:url('file://${bg}') 30% 55%/1310px auto"></div>
<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,rgba(6,9,18,.42) 0%,rgba(6,9,18,.10) 78%)"></div>`;
const og = `${scene}
<div style="position:absolute;left:0;right:0;top:170px;text-align:center;text-shadow:0 0 5px rgba(0,0,0,.9),0 0 18px rgba(0,0,0,.8),0 0 44px rgba(4,8,20,.7)">
 <div style="font-weight:600;font-size:150px;letter-spacing:.4em;margin-left:.4em;line-height:1">ねがい</div>
 <div style="font-weight:500;font-size:40px;letter-spacing:.22em;margin-left:.22em;margin-top:44px">願えば叶う世界で あなたは何を願う</div>
 <div style="font-family:'Zen Kaku Gothic New',sans-serif;font-weight:500;font-size:26px;letter-spacing:.16em;margin-top:40px;opacity:.88">ブラウザで遊べる ノベルゲーム</div>
</div>`;
const ogEn = `${scene}
<div style="position:absolute;left:0;right:0;top:104px;text-align:center;font-family:'EB Garamond',serif;text-shadow:0 0 5px rgba(0,0,0,.9),0 0 18px rgba(0,0,0,.8),0 0 44px rgba(4,8,20,.7)">
 <div style="font-weight:500;font-size:190px;letter-spacing:.06em;margin-left:.06em;line-height:1">Negai</div>
 <div style="font-weight:600;font-size:50px;line-height:1.28;margin-top:32px">In a world where every wish comes true,<br>what will you wish for?</div>
 <div style="font-family:'Zen Kaku Gothic New',sans-serif;font-weight:500;font-size:26px;letter-spacing:.04em;margin-top:34px;opacity:.88">A visual novel to play in your browser</div>
</div>`;
const jobs = [
	{ name: "icon-512.png", w: 512, h: 512, html: icon(22) },
	{ name: "apple-touch-icon-512.png", w: 512, h: 512, html: icon(0) },
	{ name: "og.png", w: 1200, h: 630, html: og },
	{ name: "og-en.png", w: 1200, h: 630, html: ogEn },
];
const exe = path.join(os.homedir(), ".cache/puppeteer/chrome-headless-shell/linux-154.0.8037.57/chrome-headless-shell-linux64/chrome-headless-shell");
const b = await puppeteer.launch({ executablePath: exe, headless: "shell", args: ["--allow-file-access-from-files", "--font-render-hinting=none"] });
const p = await b.newPage();
for (const j of jobs) {
	await p.setViewport({ width: j.w, height: j.h, deviceScaleFactor: 1 });
	const file = path.join(out, `${j.name}.html`);
	fs.writeFileSync(file, `<!doctype html><meta charset="utf-8"><style>${font}</style><body>${j.html}</body>`);
	await p.goto(`file://${file}`, { waitUntil: "load" });
	await p.evaluate(async () => {
		await document.fonts.ready;
	});
	await new Promise((r) => setTimeout(r, 200));
	await p.screenshot({ path: path.join(out, j.name), omitBackground: true });
	console.log("icon", j.name);
}
await b.close();
