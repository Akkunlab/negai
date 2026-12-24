import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";

const [storyPath, outDir, host = "http://127.0.0.1:50121", speaker = "9"] = process.argv.slice(2);
const src = fs.readFileSync(storyPath, "utf8");
const re = /\{ who: "voice", id: "([a-z0-9]+)", text: t\("([^"]+)", "[^"]+"\) \}/g;
const lines = [...src.matchAll(re)].map((m) => ({ id: m[1], text: m[2] }));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "negai-vv-"));
fs.mkdirSync(outDir, { recursive: true });
const manifest = [];
for (const { id, text } of lines) {
	const spoken = text.replace(/……/g, "、");
	const q = await (await fetch(`${host}/audio_query?speaker=${speaker}&text=${encodeURIComponent(spoken)}`, { method: "POST" })).json();
	q.speedScale = 0.9;
	q.intonationScale = 1.05;
	q.prePhonemeLength = 0.15;
	q.postPhonemeLength = 0.35;
	q.pauseLengthScale = 1.35;
	q.outputSamplingRate = 48000;
	q.outputStereo = false;
	const r = await fetch(`${host}/synthesis?speaker=${speaker}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(q) });
	if (!r.ok) throw new Error(`${id} ${r.status}`);
	const wav = path.join(tmp, `${id}.wav`);
	fs.writeFileSync(wav, Buffer.from(await r.arrayBuffer()));
	const out = path.join(outDir, `${id}.ogg`);
	execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", wav, "-af", "loudnorm=I=-17:TP=-1.5:LRA=7", "-ar", "48000", "-ac", "1", "-c:a", "libvorbis", "-q:a", "6", out]);
	const dur = Number(execFileSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out]).toString().trim());
	manifest.push({ id, text, dur });
	console.log(id, dur.toFixed(2), text);
}
fs.writeFileSync(path.join(outDir, "lines.json"), JSON.stringify(manifest, null, "\t"));
