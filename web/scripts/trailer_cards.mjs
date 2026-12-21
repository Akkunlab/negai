import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import puppeteer from "puppeteer-core";
const FS = path.join(path.dirname(path.dirname(new URL(import.meta.url).pathname)), "node_modules/@fontsource");
const [specPath, out] = process.argv.slice(2);
const spec = JSON.parse(fs.readFileSync(specPath, "utf8"));
fs.mkdirSync(out, { recursive: true });
const css = `
@import url("file://${FS}/shippori-mincho/japanese-500.css");
@import url("file://${FS}/shippori-mincho/latin-500.css");
@import url("file://${FS}/shippori-mincho/japanese-600.css");
@import url("file://${FS}/shippori-mincho/latin-600.css");
@import url("file://${FS}/zen-kaku-gothic-new/japanese-500.css");
@import url("file://${FS}/zen-kaku-gothic-new/latin-500.css");
html,body{margin:0;width:1920px;height:1080px;background:transparent;overflow:hidden}
body{color:#f4f1ea;font-family:"Shippori Mincho",serif;font-weight:500;
 text-shadow:0 0 4px rgba(0,0,0,.9),0 0 18px rgba(0,0,0,.7);
 -webkit-font-smoothing:antialiased}
.g{font-family:"Zen Kaku Gothic New",sans-serif;font-weight:500}
`;
const exe = path.join(os.homedir(), ".cache/puppeteer/chrome-headless-shell/linux-154.0.8037.57/chrome-headless-shell-linux64/chrome-headless-shell");
const b = await puppeteer.launch({ executablePath: exe, headless: "shell", args: ["--allow-file-access-from-files", "--font-render-hinting=none"] });
const p = await b.newPage();
await p.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 1 });
for (const [name, html] of Object.entries(spec)) {
	const file = path.join(out, `${name}.html`);
	fs.writeFileSync(file, `<!doctype html><meta charset="utf-8"><style>${css}</style><body>${html}</body>`);
	await p.goto(`file://${file}`, { waitUntil: "load" });
	await p.evaluate(async () => { await document.fonts.ready; });
	await new Promise((r) => setTimeout(r, 200));
	await p.screenshot({ path: path.join(out, `${name}.png`), omitBackground: true });
	console.log("card", name);
}
await b.close();
