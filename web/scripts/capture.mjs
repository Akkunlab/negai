import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import puppeteer from "puppeteer-core";

const args = Object.fromEntries(
	process.argv.slice(2).map((a) => {
		const [k, ...v] = a.replace(/^--/, "").split("=");
		return [k, v.join("=") || "1"];
	}),
);
const url = args.url ?? "http://127.0.0.1:5180/";
const query = args.query ?? "";
const fps = Number(args.fps ?? 30);
const width = Number(args.w ?? 1920);
const height = Number(args.h ?? 1080);
const maxSec = Number(args.sec ?? 60);
const skipSec = Number(args.skip ?? 0);
const out = args.out ?? path.join(os.tmpdir(), "negai_cap");
const every = Number(args.every ?? 0);
const video = args.video ?? "";
const exe = path.join(os.homedir(), ".cache/puppeteer/chrome-headless-shell/linux-154.0.8037.57/chrome-headless-shell-linux64/chrome-headless-shell");

fs.mkdirSync(out, { recursive: true });
const browser = await puppeteer.launch({
	executablePath: exe,
	headless: "shell",
	protocolTimeout: 900000,
	args: ["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required", "--font-render-hinting=none"],
});
const page = await browser.newPage();
await page.setViewport({ width, height, deviceScaleFactor: 1 });
page.on("pageerror", (e) => console.log("PAGEERROR", e.message));
page.on("console", (m) => {
	if (m.type() === "error" || m.type() === "warn") console.log("CONSOLE", m.type(), m.text());
});
await page.goto(`${url}?capture=1&${query}`, { waitUntil: "load" });
await page.waitForFunction("window.__ready === true", { timeout: 300000, polling: 200 });

let ff = null;
let ffDone = null;
if (video) {
	ff = spawn(
		"ffmpeg",
		["-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", String(fps), "-i", "-", "-vf", "scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", video],
		{ stdio: ["pipe", "inherit", "inherit"] },
	);
	ffDone = new Promise((res, rej) => ff.on("close", (c) => (c ? rej(new Error(`ffmpeg ${c}`)) : res())));
}

const dt = 1000 / fps;
const skipFrames = Math.round(skipSec * fps);
const frame = (draw) =>
	page.evaluate(
		async (d, on) => {
			while (window.__busy()) await new Promise((r) => setTimeout(r, 4));
			window.__frame(d, on);
			return window.__done === true;
		},
		dt,
		draw,
	);
for (let i = 0; i < skipFrames; i++) await frame(false);
const t0 = Date.now();
const total = Math.round(maxSec * fps);
let n = 0;
for (let i = 0; i < total; i++) {
	const shoot = Boolean(video || (every && i % every === 0));
	const done = await frame(shoot);
	if (shoot) {
		const buf = await page.screenshot({ type: "jpeg", quality: 92 });
		if (video) {
			if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once("drain", r));
		}
		if (every && i % every === 0) fs.writeFileSync(path.join(out, `f${String(i + skipFrames).padStart(5, "0")}.jpg`), buf);
	}
	n++;
	if (i % (fps * 5) === 0) console.log(`t=${((i + skipFrames) / fps).toFixed(1)}s real=${((Date.now() - t0) / 1000).toFixed(0)}s`);
	if (done) break;
}
const log = await page.evaluate(() => window.__audioLog());
const sfxKinds = [...new Set(log.filter((e) => e.kind === "sfx").map((e) => `${e.name}:${e.arg}`))];
const sfx = {};
for (const k of sfxKinds) {
	const [name, arg] = k.split(":");
	sfx[k] = await page.evaluate((nm, a) => window.__renderSfx(nm, a), name, Number(arg));
}
fs.writeFileSync(path.join(out, "audio.json"), JSON.stringify({ fps, frames: n, skip: skipSec, events: log }));
fs.writeFileSync(path.join(out, "sfx.json"), JSON.stringify(sfx));
if (ff) {
	ff.stdin.end();
	await ffDone;
}
await browser.close();
console.log(`done frames=${n} sec=${(n / fps).toFixed(1)} real=${((Date.now() - t0) / 1000).toFixed(0)}s`);
