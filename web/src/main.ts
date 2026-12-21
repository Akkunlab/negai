import "@fontsource/shippori-mincho/japanese-400.css";
import "@fontsource/shippori-mincho/latin-400.css";
import "@fontsource/shippori-mincho/japanese-600.css";
import "@fontsource/shippori-mincho/latin-600.css";
import "@fontsource/zen-kaku-gothic-new/japanese-400.css";
import "@fontsource/zen-kaku-gothic-new/latin-400.css";
import "@fontsource/zen-kaku-gothic-new/japanese-500.css";
import "@fontsource/zen-kaku-gothic-new/latin-500.css";
import "./style.css";
import { clamp01, easeIn, easeInOut, easeOut, linear, now, onTick, step, tween, wait } from "./anim";
import { SFX_FILES, type SfxName, Sound } from "./sound";
import { type Particles, Stage } from "./stage";
import {
	ATTR,
	type Attr,
	type Axis,
	CREDITS,
	CREDITS_LAST,
	type Cond,
	GENDER,
	type Line,
	NAMES,
	type PartnerKey,
	PROLOGUE,
	PROLOGUE_AFTER_REWIND,
	type Rel,
	REVEAL,
	SHARE,
	SOURCES,
	STAGES,
	type Stage as StageDef,
	TITLE,
	TODAY,
	WISH,
	WORLDS,
	type Who,
	type WorldKey,
	worldOf,
} from "./story";
import { breakCost, breakLines, chunks, phraseHtml } from "./wrap";

const BASE = import.meta.env.BASE_URL;
const q = new URLSearchParams(location.search);
const CAPTURE = q.has("capture");
const AUTO = CAPTURE || q.has("auto");
const SPEED = Number(q.get("speed") ?? "1") || 1;
const PICKS = (q.get("picks") ?? "")
	.split("")
	.map(Number)
	.filter((n) => n === 0 || n === 1);
const FROM = q.get("from") ?? "";
const ATTRP: Attr = (["f", "m", "n"] as const).find((a) => a === q.get("attr")) ?? "f";
const RELP = (q.get("rel") ?? "00")
	.split("")
	.map(Number)
	.map((n) => (n === 1 ? 1 : 0));
const WISH_TEXT = q.get("wish") ?? "大切な人と、ゆっくり話す時間がほしい";
const SEASON_NAME = { spring: "春", summer: "夏", autumn: "秋", winter: "冬" } as const;

if (CAPTURE) document.body.classList.add("capture");
if (AUTO) document.body.classList.add("auto");

const canvas = document.getElementById("stage") as HTMLCanvasElement;
const ui = document.getElementById("ui") as HTMLDivElement;
const stage = new Stage(canvas, CAPTURE);
const sound = new Sound(CAPTURE);

const S = {
	picks: [] as number[],
	attr: null as Attr | null,
	partner: null as PartnerKey | null,
	love: null as boolean | null,
	relN: 0,
	visited: [] as string[],
};

let manifest: string[] = [];

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls = "", parent: HTMLElement = ui, html = ""): HTMLElementTagNameMap[K] {
	const e = document.createElement(tag);
	if (cls) e.className = cls;
	if (html) e.innerHTML = /[<&]/.test(html) ? html : phraseHtml(html);
	parent.appendChild(e);
	return e;
}

function fade(e: HTMLElement, to: number, ms: number, ease = easeInOut): Promise<void> {
	const cur = e.style.opacity === "" ? 1 : Number(e.style.opacity);
	return tween(
		(v) => {
			e.style.opacity = v.toFixed(3);
		},
		cur,
		to,
		ms,
		ease,
	);
}

function u(name: string): (v: number) => void {
	return stage.u(name);
}

function uv(name: string): number {
	return stage.mat.uniforms[name].value as number;
}

function to(name: string, target: number, ms: number, ease = easeInOut): Promise<void> {
	return tween(u(name), uv(name), target, ms, ease);
}

function sfx(name: SfxName, arg = 1) {
	sound.sfx(name, arg);
}

let waiting: (() => void)[] = [];
function advance(): Promise<void> {
	return new Promise((r) => waiting.push(r));
}
function fire() {
	const w = waiting;
	waiting = [];
	for (const r of w) r();
}
for (const ev of ["pointerup", "touchend", "click"]) window.addEventListener(ev, () => sound.resume(), { capture: true, passive: true });
window.addEventListener("pointerdown", (e) => {
	sound.resume();
	const t = e.target as HTMLElement;
	if (t.closest("a, button, textarea")) return;
	fire();
});
window.addEventListener("keydown", (e) => {
	sound.resume();
	const t = e.target as HTMLElement;
	if (t.closest?.("textarea")) return;
	if (e.key === " " || e.key === "Enter") {
		e.preventDefault();
		sound.resume();
		fire();
	}
});

const PAUSE = "、。！？…";

const fitting = new Set<Reveal>();
window.addEventListener("resize", () => requestAnimationFrame(() => {
	for (const r of fitting) r.fit();
}));

class Reveal {
	units: { spans: HTMLSpanElement[]; sep: HTMLSpanElement | null; cost: number }[] = [];
	box!: HTMLElement;
	spans: HTMLSpanElement[] = [];
	at: number[] = [];
	t0 = now();
	end = 0;
	off: () => void;
	resolve: () => void = () => {};
	done: Promise<void>;

	constructor(
		box: HTMLElement,
		text: string,
		per: number,
		readonly fadeMs = 420,
		readonly blur = 5,
	) {
		box.textContent = "";
		let d = 0;
		const cs = chunks(text);
		const spaced = cs.some((c) => c.sep);
		for (const c of cs) {
			c.phrases.forEach((ph, i) => {
				const spans: HTMLSpanElement[] = [];
				for (const ch of ph) {
					const s = document.createElement("span");
					s.className = "ch";
					s.textContent = ch;
					s.style.opacity = "0";
					box.appendChild(s);
					spans.push(s);
					this.spans.push(s);
					this.at.push(d);
					d += per + (PAUSE.includes(ch) ? per * 4 : 0);
				}
				const last = i === c.phrases.length - 1;
				let sep: HTMLSpanElement | null = null;
				if (last && c.sep) {
					sep = box.appendChild(Object.assign(document.createElement("span"), { className: "sep", textContent: c.sep }));
					d += per;
				}
				this.units.push({ spans, sep, cost: breakCost(ph, last, spaced) });
				box.appendChild(document.createElement("wbr"));
			});
		}
		this.box = box;
		this.fit();
		fitting.add(this);
		this.end = d + fadeMs;
		this.done = new Promise((r) => {
			this.resolve = r;
		});
		this.off = onTick((t) => this.update(t));
	}

	fit(tries = 30) {
		if (this.units.length < 2 || !this.spans[0]) return;
		if (this.box.isConnected && !this.spans[0].isConnected) {
			fitting.delete(this);
			return;
		}
		const cs = this.box.isConnected ? getComputedStyle(this.box) : null;
		const W = cs ? this.box.clientWidth - Number.parseFloat(cs.paddingLeft) - Number.parseFloat(cs.paddingRight) : 0;
		if (W <= 0) {
			if (tries > 0) requestAnimationFrame(() => this.fit(tries - 1));
			return;
		}
		for (const b of this.box.querySelectorAll("br.lb")) b.remove();
		const k = this.box.getBoundingClientRect().width / this.box.offsetWidth || 1;
		const width = (e: HTMLElement) => e.getBoundingClientRect().width / k;
		const w = this.units.map((u) => u.spans.reduce((a, s) => a + width(s), 0));
		const gap = this.units.map((u) => (u.sep ? width(u.sep) : 0));
		if (w.reduce((a, x) => a + x, 0) + gap.slice(0, -1).reduce((a, x) => a + x, 0) <= W + 1) return;
		for (const k of breakLines(w, gap, this.units.map((u) => u.cost), W - 2)) {
			const u = this.units[k];
			(u.sep ?? u.spans[u.spans.length - 1]).after(Object.assign(document.createElement("br"), { className: "lb" }));
		}
	}

	update(t: number) {
		const e = t - this.t0;
		for (let i = 0; i < this.spans.length; i++) {
			const x = clamp01((e - this.at[i]) / this.fadeMs);
			const s = this.spans[i];
			s.style.opacity = x.toFixed(3);
			s.style.filter = x < 1 && x > 0 ? `blur(${((1 - x) * this.blur).toFixed(2)}px)` : "";
		}
		if (e >= this.end) {
			this.off();
			this.resolve();
		}
	}

	finish() {
		this.t0 = now() - this.end;
	}
}

const cursor = el("div", "cursor", ui, '<svg viewBox="0 0 24 24" width="28" height="28"><path d="M4 2 L4 19 L8.6 14.8 L11.6 21.6 L14.4 20.4 L11.4 13.8 L17.6 13.6 Z" fill="#fff" stroke="#111" stroke-width="1.3" stroke-linejoin="round"/></svg>');
const ripple = el("div", "ripple");
const cur = { x: window.innerWidth * 0.62, y: window.innerHeight * 0.7, shown: 0 };
function placeCursor() {
	cursor.style.transform = `translate(${cur.x}px, ${cur.y}px)`;
	cursor.style.opacity = cur.shown.toFixed(3);
	stage.mouseTarget.set((cur.x / window.innerWidth) * 2 - 1, -((cur.y / window.innerHeight) * 2 - 1));
}
if (AUTO) placeCursor();

async function cursorShow(on: boolean) {
	if (!AUTO) return;
	await tween(
		(v) => {
			cur.shown = v;
			placeCursor();
		},
		cur.shown,
		on ? 1 : 0,
		400,
	);
}

async function cursorTo(target: HTMLElement, ms = 700, dx = 0.15, dy = 0.3) {
	if (!AUTO) return;
	if (cur.shown < 1) void cursorShow(true);
	const r = target.getBoundingClientRect();
	const x0 = cur.x;
	const y0 = cur.y;
	const x1 = r.left + r.width * (0.5 + dx);
	const y1 = r.top + r.height * (0.5 + dy);
	const bend = (x1 - x0) * 0.12;
	await tween(
		(p) => {
			cur.x = x0 + (x1 - x0) * p;
			cur.y = y0 + (y1 - y0) * p - Math.sin(p * Math.PI) * bend;
			placeCursor();
		},
		0,
		1,
		ms / SPEED,
		easeInOut,
	);
}

async function cursorClick() {
	if (!AUTO) return;
	ripple.style.left = `${cur.x}px`;
	ripple.style.top = `${cur.y}px`;
	await tween(
		(v) => {
			ripple.style.opacity = (1 - v).toFixed(3);
			ripple.style.transform = `translate(-50%, -50%) scale(${0.3 + v * 1.4})`;
			cursor.style.transform = `translate(${cur.x}px, ${cur.y}px) scale(${1 - Math.sin(v * Math.PI) * 0.15})`;
		},
		0,
		1,
		380,
		easeOut,
	);
	ripple.style.opacity = "0";
}

function lean(axis: Axis): number {
	let sum = 0;
	let last = 0;
	S.picks.forEach((p, i) => {
		const o = STAGES[i].options[p];
		if (o.axis === axis) {
			sum += o.value;
			last = o.value;
		}
	});
	return sum !== 0 ? Math.sign(sum) : last;
}

function ok(c: Cond): boolean {
	switch (c) {
		case "love":
			return S.love === true;
		case "friend":
			return S.love === false;
		case "p:misaki":
			return S.partner === "misaki";
		case "p:souta":
			return S.partner === "souta";
		case "a1:f":
			return lean("a1") >= 0;
		case "a1:r":
			return lean("a1") < 0;
		case "a2:share":
			return lean("a2") > 0;
		case "a2:hoard":
			return lean("a2") <= 0;
		case "a3:self":
			return lean("a3") > 0;
		case "a3:ai":
			return lean("a3") <= 0;
	}
}

function pass(l: { if?: Cond[] }): boolean {
	return (l.if ?? []).every(ok);
}

function partnerName(): string {
	return NAMES[S.partner ?? (lean("a1") >= 0 ? "misaki" : "souta")];
}

function fill(text: string): string {
	return text.replaceAll("{partner}", partnerName());
}

function whoKey(w: Who): string {
	if (w === "partner") return S.partner ?? "souta";
	return w;
}

function speaker(w: Who): string {
	if (w === "narr" || w === "voice") return "";
	if (w === "partner") return partnerName();
	return NAMES[w];
}

function resolveKey(key: string): string {
	if (manifest.length === 0 || manifest.includes(key)) return key;
	const alt = key.endsWith("_f") ? key.replace(/_f$/, "_r") : key.replace(/_r$/, "_f");
	if (manifest.includes(alt)) return alt;
	const y = Number(key.match(/\d{4}/)?.[0] ?? 2026);
	let best = manifest[0];
	let bd = Number.POSITIVE_INFINITY;
	for (const k of manifest) {
		const ky = Number(k.match(/\d{4}/)?.[0] ?? (k.startsWith("end") ? 2126 : 2026));
		const d = Math.abs(ky - y) + (k.slice(-2) === key.slice(-2) ? 0 : 0.5);
		if (d < bd) {
			bd = d;
			best = k;
		}
	}
	return best;
}

function bgKeyFor(st: StageDef): string {
	if (st.n === 1) return "y2026";
	return `y${st.year}_${lean("a1") >= 0 ? "f" : "r"}`;
}

const hud = el("div", "hud");
const yearEl = el("div", "year", hud);
const seasonEl = el("div", "season", hud);
hud.style.opacity = "0";
let yearShown = 2126;
let yearPrev = 2126;
yearEl.textContent = "2126";
onTick(() => {
	const sp = Math.abs(yearShown - yearPrev);
	yearPrev = yearShown;
	const b = sp > 0.25 ? `blur(${Math.min(sp * 0.5, 3).toFixed(2)}px)` : "";
	yearEl.style.filter = b;
	bigYear.style.filter = sp > 0.25 ? `blur(${Math.min(sp * 0.8, 5).toFixed(2)}px)` : "";
});

const bigYear = el("div", "bigyear");
bigYear.style.opacity = "0";

function rollYear(target: number, ms: number, big = false): Promise<void> {
	const from = yearShown;
	if (big) {
		void tween(
			(p) => {
				const a = Math.sin(Math.PI * p);
				bigYear.style.opacity = (a * 0.9).toFixed(3);
				bigYear.style.transform = `translate(-50%, -50%) scale(${(0.86 + p * 0.28).toFixed(4)})`;
				bigYear.style.letterSpacing = `${(0.05 + p * 0.2).toFixed(3)}em`;
			},
			0,
			1,
			ms,
			linear,
		);
	}
	return tween(
		(v) => {
			yearShown = v;
			const y = String(Math.round(v));
			yearEl.textContent = y;
			if (big) bigYear.textContent = y;
		},
		from,
		target,
		ms,
		easeInOut,
	);
}

async function setSeason(text: string) {
	if (seasonEl.textContent === text) return;
	await fade(seasonEl, 0, 300);
	seasonEl.textContent = text;
	await fade(seasonEl, 1, 600);
}

const timeline = el("div", "timeline");
timeline.style.opacity = "0";
const slots = STAGES.map((st) => el("div", "slot", timeline, `<span class="dot"></span><span class="yr">${st.year}</span>`));
function setCur(n: number) {
	slots.forEach((s, i) => {
		s.classList.toggle("cur", i === n - 1);
	});
}

const lineBox = el("div", "line");
const whoEl = el("div", "who", lineBox);
const textEl = el("div", "text", lineBox);
lineBox.style.opacity = "0";
const voiceBox = el("div", "voice-line");
const hint = el("div", "hint");
hint.style.opacity = "0";
let lineShown = false;
let hintOff: (() => void) | null = null;

function showHint(on: boolean) {
	if (on && !hintOff) {
		const t0 = now();
		hintOff = onTick((t) => {
			hint.style.opacity = (0.3 + 0.35 * (0.5 - 0.5 * Math.cos((t - t0) / 260))).toFixed(3);
		});
	} else if (!on && hintOff) {
		hintOff();
		hintOff = null;
		hint.style.opacity = "0";
	}
}

async function showLine(on: boolean) {
	if (lineShown === on) return;
	lineShown = on;
	await fade(lineBox, on ? 1 : 0, on ? 450 : 350);
}

type Mode = "line" | "voice" | "center";

async function say(line: Line, mode?: Mode, holdMs = 0) {
	const text = fill(line.text);
	const m: Mode = mode ?? (line.who === "voice" ? "voice" : "line");
	let target: HTMLElement;
	if (m === "line") {
		const name = speaker(line.who);
		whoEl.textContent = name;
		whoEl.className = `who who-${whoKey(line.who)}`;
		lineBox.classList.toggle("narr", !name);
		target = textEl;
		target.style.opacity = "1";
		void showLine(true);
	} else {
		void showLine(false);
		voiceBox.className = `voice-line ${m}`;
		target = voiceBox;
		target.style.opacity = "1";
		void tween((v) => voiceBox.style.setProperty("--bd", v.toFixed(3)), Number(voiceBox.style.getPropertyValue("--bd") || 0), 1, 500);
	}
	const per = (m === "voice" ? 80 : m === "center" ? 60 : 42) / SPEED;
	const r = new Reveal(target, text, per, m === "line" ? 380 : 700, m === "line" ? 4 : 7);
	const v = line.id ? sound.voice(line.id) : Promise.resolve();
	if (AUTO) {
		await Promise.all([r.done, v]);
		await wait((700 + text.length * 32) / SPEED);
	} else if (holdMs > 0) {
		await Promise.all([r.done, v]);
		await wait(holdMs);
	} else {
		const first = await Promise.race([r.done.then(() => 0), advance().then(() => 1)]);
		if (first) r.finish();
		await r.done;
		showHint(true);
		await advance();
		showHint(false);
		sound.stopVoice();
	}
	await fade(target, 0, 280);
	target.textContent = "";
	target.style.opacity = "1";
	if (target === voiceBox) voiceBox.style.setProperty("--bd", "0");
}

let pushGen = 0;
function restartPush(settleMs: number, amount = 0.045, ms = 45000) {
	const g = ++pushGen;
	void tween(
		(v) => {
			if (g === pushGen) stage.push = v;
		},
		stage.push,
		0,
		settleMs,
	).then(() => {
		if (g === pushGen)
			void tween(
				(v) => {
					if (g === pushGen) stage.push = v;
				},
				0,
				amount,
				ms,
				linear,
			);
	});
}

function particlesFor(st: StageDef): Particles {
	if (st.n === 10) return "glow";
	if (st.weather === "rain") return "rain";
	if (st.season === "winter") return "snow";
	if (st.season === "spring") return "petals";
	if (st.season === "autumn") return "leaves";
	if (st.time === "night" || st.time === "dusk") return "fireflies";
	return "none";
}

function musicFor(st: StageDef): string {
	if (st.n <= 2) return "now";
	if (st.n === 7) return "crisis";
	if (st.n === 10) return "title";
	return lean("a1") >= 0 ? "tenso" : "sato";
}

function envFor(st: StageDef) {
	const f = lean("a1") >= 0;
	stage.setParticles(particlesFor(st), st.weather === "fog" ? 0.5 : 0.85);
	stage.setCars(st.year < 2029 ? 0 : Math.min(1, (f ? st.cityLevel.f : st.cityLevel.r) * 1.1));
	void to("uWarm", f ? 0 : 0.5, 2500);
	void sound.bgm(musicFor(st));
}

async function choose(labels: string[], autoPick: number, slot: number | null): Promise<number> {
	await showLine(false);
	const wrap = el("div", "choices");
	const btns = labels.map((label, i) => el("button", "choice", wrap, `<span class="key">${i + 1}</span><span class="label">${phraseHtml(label)}</span>`));
	if (labels.length > 2) for (const b of btns) b.classList.add("small");
	const hov = labels.map(() => 0);
	const enter = labels.map(() => 0);
	const lift = labels.map(() => 0);
	const setH = (i: number, v: number) => {
		hov[i] = v;
		btns[i].style.setProperty("--h", v.toFixed(3));
	};
	const hover = (i: number, on: boolean) => {
		if (on) sfx("tick");
		void tween((v) => setH(i, v), hov[i], on ? 1 : 0, on ? 220 : 380);
	};
	btns.forEach((b, i) => {
		b.style.opacity = "0";
		b.addEventListener("pointerenter", () => hover(i, true));
		b.addEventListener("pointerleave", () => hover(i, false));
	});
	const off = onTick((t) => {
		btns.forEach((b, i) => {
			if (lift[i] < 0) return;
			const e = enter[i];
			b.style.opacity = e.toFixed(3);
			b.style.transform = `translateY(${((1 - e) * 36 + Math.sin(t / 1100 + i * 1.7) * 5 - hov[i] * 6).toFixed(2)}px) scale(${(1 + hov[i] * 0.035).toFixed(4)})`;
			b.style.filter = e < 1 ? `blur(${((1 - e) * 8).toFixed(2)}px)` : "";
		});
	});
	await Promise.all(
		btns.map((_, i) =>
			wait(i * 200).then(() =>
				tween(
					(v) => {
						enter[i] = v;
					},
					0,
					1,
					900,
					easeOut,
				),
			),
		),
	);
	let keyHandler: ((e: KeyboardEvent) => void) | null = null;
	const idx = await new Promise<number>((res) => {
		btns.forEach((b, i) => {
			b.addEventListener("click", () => res(i));
		});
		keyHandler = (e: KeyboardEvent) => {
			const k = Number(e.key);
			if (k >= 1 && k <= btns.length) res(k - 1);
		};
		window.addEventListener("keydown", keyHandler);
		if (AUTO) {
			const i = autoPick;
			void (async () => {
				await wait(500 / SPEED);
				const j = (i + 1) % btns.length;
				await cursorTo(btns[j], 650);
				hover(j, true);
				await wait(450 / SPEED);
				hover(j, false);
				await cursorTo(btns[i], 550);
				hover(i, true);
				await wait(450 / SPEED);
				await cursorClick();
				res(i);
			})();
		}
	});
	if (keyHandler) window.removeEventListener("keydown", keyHandler);
	for (const b of btns) b.disabled = true;
	sfx("chime", [1, 1.122, 1.26][idx] ?? 1);
	off();
	const chosen = btns[idx];
	const others = btns.filter((_, j) => j !== idx);
	if (slot === null) {
		void tween(
			(v) => {
				for (const other of others) {
					other.style.opacity = (1 - v).toFixed(3);
					other.style.filter = `blur(${(v * 10).toFixed(2)}px)`;
				}
			},
			0,
			1,
			700,
			easeOut,
		);
		void cursorShow(false);
		const base0 = chosen.style.transform;
		await tween(
			(p) => {
				chosen.style.transform = `${base0} translateY(${(-p * 40).toFixed(1)}px) scale(${(1 + p * 0.06).toFixed(4)})`;
				chosen.style.opacity = (1 - easeIn(p)).toFixed(3);
				chosen.style.filter = `blur(${(easeIn(p) * 6).toFixed(2)}px)`;
			},
			0,
			1,
			1100,
			easeInOut,
		);
		wrap.remove();
		return idx;
	}
	const r = chosen.getBoundingClientRect();
	const dot = slots[slot].querySelector(".dot") as HTMLElement;
	const d = dot.getBoundingClientRect();
	const dx = d.left + d.width / 2 - (r.left + r.width / 2);
	const dy = d.top + d.height / 2 - (r.top + r.height / 2);
	const base = chosen.style.transform;
	void tween(
		(v) => {
			for (const other of others) {
				other.style.opacity = (1 - v).toFixed(3);
				other.style.filter = `blur(${(v * 10).toFixed(2)}px)`;
				other.style.transform = `scale(${(1 + v * 0.08).toFixed(4)})`;
			}
		},
		0,
		1,
		700,
		easeOut,
	);
	await wait(350);
	void cursorShow(false);
	await tween(
		(p) => {
			const arc = Math.sin(p * Math.PI) * -90;
			chosen.style.transform = `${base} translate(${(dx * p).toFixed(1)}px, ${(dy * p + arc).toFixed(1)}px) scale(${(1 - p * 0.92).toFixed(4)})`;
			chosen.style.opacity = (1 - easeIn(p) * 0.85).toFixed(3);
		},
		0,
		1,
		950,
		easeInOut,
	);
	wrap.remove();
	slots[slot].classList.add("filled");
	await tween(
		(v) => {
			dot.style.transform = `scale(${(1 + Math.sin(v * Math.PI) * 1.6).toFixed(3)})`;
		},
		0,
		1,
		500,
	);
	dot.style.transform = "";
	return idx;
}

async function playStage(st: StageDef) {
	const key = bgKeyFor(st);
	S.visited[st.n - 1] = key;
	setCur(st.n);
	if (st.n > 1) {
		const prev = STAGES[st.n - 2];
		const ms = 3400 / Math.min(SPEED, 1.5);
		sfx("whoosh", ms / 1000);
		void to("uCollapse", 0, 800);
		void to("uMeteor", 0, 800);
		void stage.setCars(0);
		void setSeason(SEASON_NAME[st.season]);
		restartPush(ms);
		await Promise.all([stage.timelapse(resolveKey(key), st.year - prev.year, ms / 1000), rollYear(st.year, ms, true)]);
	} else {
		void setSeason(SEASON_NAME[st.season]);
	}
	envFor(st);
	if (st.n === 7) void to("uMeteor", 0.55, 26000, linear);
	for (const [i, l] of st.lines.entries()) {
		if (st.rel && st.rel.at === i) await playRel(st.rel);
		if (pass(l)) await say(l);
	}
	const idx = await choose(
		st.options.map((o) => o.label),
		PICKS[st.n - 1] ?? (Math.random() < 0.5 ? 0 : 1),
		st.n - 1,
	);
	const o = st.options[idx];
	S.picks.push(idx);
	if (st.n === 7) {
		sfx("approach");
		await to("uMeteor", 1, 2400, easeIn);
		sfx("impact");
		void tween(u("uWhite"), 0.9, 0, 2200, easeOut);
		void tween(u("uShake"), 1, 0, 2600, easeOut);
		void to("uMeteor", 0, 10);
		await wait(1600);
		if (ok("a2:hoard")) void to("uCollapse", 0.55, 3000);
	}
	for (const l of o.after) if (pass(l)) await say(l);
	for (const oc of st.outcome ?? []) if (oc.if.every(ok)) for (const l of oc.lines) if (pass(l)) await say(l);
	if (st.rel?.at === "end") await playRel(st.rel);
}

function romance(): boolean {
	return S.attr !== null && S.attr !== "n" && S.partner !== null && GENDER[S.partner] === S.attr;
}

function applyRel(rel: Rel, i: number) {
	if (rel.plain && !romance()) {
		S.love = false;
		return;
	}
	const r = rel.options[i];
	if (r.partner) S.partner = r.partner;
	if (r.love !== undefined) S.love = r.love;
}

async function playRel(rel: Rel) {
	if (rel.plain && !romance()) {
		S.relN++;
		S.love = false;
		for (const l of rel.plain) if (pass(l)) await say(l);
		return;
	}
	for (const l of rel.lines) if (pass(l)) await say(l);
	const i = await choose(
		rel.options.map((r) => fill(r.label)),
		RELP[S.relN] ?? 0,
		null,
	);
	S.relN++;
	applyRel(rel, i);
	for (const l of rel.options[i].after) if (pass(l)) await say(l);
}

function endingEnv(w: WorldKey) {
	const parts: Record<WorldKey, Particles> = {
		voyage: "glow",
		cage: "none",
		castle: "none",
		collapse: "none",
		lantern: "fireflies",
		sleep: "none",
		lasthouse: "leaves",
		ruin: "leaves",
	};
	stage.setParticles(parts[w], 0.8);
	stage.setCars(w === "voyage" || w === "cage" || w === "castle" ? 0.9 : w === "lantern" ? 0.25 : 0);
	void to("uWarm", w === "lantern" || w === "lasthouse" ? 0.6 : 0, 3000);
	if (w === "voyage") void to("uGlow", 0.8, 6000);
	if (w === "collapse") {
		sfx("rumble", 9);
		void tween(u("uShake"), 0, 0.6, 3000).then(() => tween(u("uShake"), 0.6, 0.05, 6000));
		void to("uCollapse", 1, 9000, linear);
	}
	if (w === "ruin") void to("uCollapse", 0.85, 6000);
}

async function ending() {
	const w = worldOf(lean("a1"), lean("a2"), lean("a3"));
	const W = WORLDS[w];
	await showLine(false);
	void fade(timeline, 0, 800);
	void sound.bgm(W.tone === "light" ? "ending_light" : "ending_dark", 3, false);
	sfx("whoosh", 4);
	restartPush(4000, 0.06, 60000);
	await stage.timelapse(resolveKey(`end_${w}`), 20, 4);
	endingEnv(w);
	const box = el("div", "world");
	const kicker = el("div", "kicker", box, "2126年　あなたの世界は");
	const name = el("div", "name", box);
	kicker.style.opacity = "0";
	await fade(kicker, 1, 1200);
	const r = new Reveal(name, W.name, 260 / SPEED, 1200, 14);
	await r.done;
	await wait(1400 / SPEED);
	await tween(
		(v) => {
			box.style.transform = `translateY(${(-v * 26).toFixed(2)}vh) scale(${(1 - v * 0.45).toFixed(4)})`;
		},
		0,
		1,
		1400,
	);
	for (const t of W.lines) await say({ who: "narr", text: t }, "center");
	await fade(box, 0, 900);
	box.remove();
	for (const l of REVEAL) await say(l);
}

async function rewind() {
	void sound.bgm("rewind", 0.8, false);
	sfx("tape", 1.4);
	void to("uRewind", 1, 600);
	void to("uGlow", 0, 600);
	void to("uCollapse", 0, 600);
	void to("uShake", 0, 300);
	stage.setParticles("none");
	stage.setCars(0);
	restartPush(800, 0.02, 30000);
	void fade(timeline, 1, 600);
	setCur(0);
	const epi = el("div", "epi");
	const head = el("div", "head", epi);
	const body = el("div", "body", epi);
	for (let i = 9; i >= 0; i--) {
		const st = STAGES[i];
		const o = st.options[S.picks[i]];
		sfx("tape", 0.7);
		setCur(i + 1);
		void setSeason(SEASON_NAME[st.season]);
		await Promise.all([stage.rewindTo(resolveKey(S.visited[i] ?? "y2026"), 0.7), rollYear(st.year, 700)]);
		const dot = (slots[i].querySelector(".dot") as HTMLElement).getBoundingClientRect();
		const dx = dot.left + dot.width / 2 - window.innerWidth / 2;
		const dy = dot.top + dot.height / 2 - window.innerHeight / 2;
		slots[i].classList.remove("filled");
		head.textContent = `${st.year}　${o.tag}`;
		head.style.opacity = "1";
		void tween(
			(p) => {
				const q = 1 - p;
				epi.style.transform = `translate(-50%, -50%) translate(${(dx * q).toFixed(1)}px, ${(dy * q - Math.sin(p * Math.PI) * 60).toFixed(1)}px) scale(${(0.08 + 0.92 * p).toFixed(4)})`;
				epi.style.opacity = Math.min(1, p * 1.6).toFixed(3);
				epi.style.filter = p < 1 ? `blur(${(q * 6).toFixed(2)}px)` : "";
			},
			0,
			1,
			520,
			easeOut,
		);
		const r = new Reveal(body, o.epilogue, 26 / SPEED, 380, 4);
		await r.done;
		if (AUTO) await wait(900 / SPEED);
		else await Promise.race([wait(2200), advance()]);
		await Promise.all([fade(head, 0, 250), fade(body, 0, 250)]);
		body.textContent = "";
		body.style.opacity = "1";
	}
	epi.remove();
	setCur(0);
	void fade(timeline, 0, 600);
	const d = new Date();
	sfx("whoosh", -1.8);
	void sound.bgm(null, 1.5);
	await Promise.all([stage.rewindTo(resolveKey("today"), 1.2), rollYear(d.getFullYear(), 1200, true)]);
	void setSeason(`${d.getMonth() + 1}月${d.getDate()}日`);
	void to("uRewind", 0, 500);
	sfx("flash");
	await tween(u("uWhite"), 1, 0, 2400, easeOut);
}

function seasonParticles(d: Date): Particles {
	const m = d.getMonth() + 1;
	if (m === 12 || m <= 2) return "snow";
	if (m <= 5) return "petals";
	if (m <= 8) return "fireflies";
	return "leaves";
}

async function wishInput(): Promise<string> {
	await showLine(false);
	const w = el("div", "wish");
	el("p", "lead", w, WISH.lead);
	el("p", "lead2", w, WISH.lead2);
	const ta = el("textarea", "", w);
	ta.maxLength = 120;
	ta.rows = 2;
	const btn = el("button", "btn", w, WISH.submit);
	el("p", "note", w, WISH.privacy);
	w.style.opacity = "0";
	await fade(w, 1, 900);
	if (!AUTO) ta.focus();
	const text = await new Promise<string>((res) => {
		const go = () => {
			const v = ta.value.trim();
			if (v) res(v);
		};
		btn.addEventListener("click", go);
		ta.addEventListener("keydown", (e) => {
			if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
				e.preventDefault();
				go();
			}
		});
		if (AUTO) {
			void (async () => {
				await cursorTo(ta, 800, 0, 0);
				await cursorClick();
				ta.classList.add("focus");
				for (const ch of WISH_TEXT) {
					ta.value += ch;
					await wait((ch === "、" ? 320 : 110) / SPEED);
				}
				await wait(600 / SPEED);
				await cursorTo(btn, 600);
				await cursorClick();
				res(ta.value.trim());
			})();
		}
	});
	void cursorShow(false);
	sfx("chime", 0.75);
	sfx("whoosh", 3.5);
	const tr = ta.getBoundingClientRect();
	const cs = getComputedStyle(ta);
	const fly = el("div", "fly");
	fly.style.left = `${tr.left}px`;
	fly.style.top = `${tr.top}px`;
	fly.style.width = `${tr.width}px`;
	fly.style.padding = cs.padding;
	fly.style.fontSize = cs.fontSize;
	fly.style.lineHeight = cs.lineHeight;
	const spans = [...text].map((ch) => el("span", "", fly, ch === " " ? "&nbsp;" : ch));
	ta.style.visibility = "hidden";
	void fade(btn, 0, 400);
	for (const c of w.querySelectorAll<HTMLElement>(".note, .lead, .lead2")) void fade(c, 0, 400);
	void fade(w, 0, 2400);
	const seeds = spans.map((_, i) => ({ d: i * 55, x: (Math.sin(i * 12.9898) * 43758.5453) % 1, s: 0.6 + ((i * 7) % 5) / 8 }));
	void to("uGlow", 1, 5000);
	await tween(
		(t) => {
			spans.forEach((s, i) => {
				const p = clamp01((t - seeds[i].d) / 3200);
				const e = easeIn(p);
				s.style.transform = `translate(${(seeds[i].x * 120 * e).toFixed(1)}px, ${(-e * window.innerHeight * 0.75 * seeds[i].s).toFixed(1)}px) scale(${(1 - e * 0.5).toFixed(3)})`;
				s.style.opacity = (1 - clamp01((p - 0.35) / 0.65)).toFixed(3);
				s.style.filter = `blur(${(e * 6).toFixed(2)}px)`;
				s.style.textShadow = `0 0 ${(8 + e * 30).toFixed(1)}px rgba(255, 220, 160, ${(0.4 + e * 0.6).toFixed(2)})`;
			});
		},
		0,
		3200 + spans.length * 55,
		3200 + spans.length * 55,
		linear,
	);
	w.remove();
	fly.remove();
	return text;
}

async function credits() {
	void to("uFade", 0.72, 2500);
	const c = el("div", "credits");
	c.style.visibility = "hidden";
	const inner = el("div", "inner", c);
	el("div", "title-s", inner, TITLE.name);
	el("div", "copy-s", inner, TITLE.copy);
	for (const cr of CREDITS) {
		const b = el("div", "block", inner);
		el("div", "role", b, cr.role);
		for (const n of cr.names) el("div", "name", b, n);
	}
	const sb = el("div", "block", inner);
	el("div", "role", sb, "出典");
	for (const s of SOURCES) {
		el("div", "src-text", sb, s.text);
		el("div", "src", sb, s.src);
	}
	for (const cr of CREDITS_LAST) {
		const b = el("div", "block", inner);
		el("div", "role", b, cr.role);
		for (const n of cr.names) el("div", "name", b, n);
	}
	el("div", "end", inner, "おわり");
	await wait(50);
	const h = inner.getBoundingClientRect().height;
	const vh = window.innerHeight;
	inner.style.transform = `translateY(${vh}px)`;
	c.style.visibility = "";
	const dur = (h + vh) * (AUTO ? 9 : 22);
	let fast = 1;
	const speedUp = () => {
		if (AUTO) return;
		fast = 10;
		void advance().then(speedUp);
	};
	void advance().then(speedUp);
	await new Promise<void>((done) => {
		let p = 0;
		const off = onTick((_t, dt) => {
			p = Math.min(1, p + (dt * fast * SPEED) / dur);
			inner.style.transform = `translateY(${(vh - p * (h + vh * 0.5)).toFixed(1)}px)`;
			if (p >= 1) {
				off();
				done();
			}
		});
	});
	for (const b of inner.querySelectorAll<HTMLElement>(":scope > :not(.end)")) void fade(b, 0, 900);
	await endPanel();
}

function shareUrl(): string {
	return `${location.origin}${location.pathname}`;
}

function shareText(): string {
	return SHARE.text(WORLDS[worldOf(lean("a1"), lean("a2"), lean("a3"))].name);
}

async function shareCard(): Promise<Blob | null> {
	const w = worldOf(lean("a1"), lean("a2"), lean("a3"));
	const img = new Image();
	img.src = `${BASE}bg/${resolveKey(`end_${w}`)}.jpg`;
	await img.decode().catch(() => undefined);
	await Promise.all([document.fonts.load('400 160px "Shippori Mincho"'), document.fonts.load('600 96px "Shippori Mincho"')]);
	const W = 1080;
	const H = 1350;
	const c = document.createElement("canvas");
	c.width = W;
	c.height = H;
	const g = c.getContext("2d");
	if (!g) return null;
	g.fillStyle = "#000";
	g.fillRect(0, 0, W, H);
	if (img.naturalWidth) {
		const s = H / img.naturalHeight;
		const iw = img.naturalWidth * s;
		g.drawImage(img, (W - iw) / 2, 0, iw, H);
	}
	const grad = g.createLinearGradient(0, 0, 0, H);
	grad.addColorStop(0, "rgba(2,4,10,0.55)");
	grad.addColorStop(0.45, "rgba(2,4,10,0.35)");
	grad.addColorStop(1, "rgba(2,4,10,0.8)");
	g.fillStyle = grad;
	g.fillRect(0, 0, W, H);
	g.textAlign = "center";
	g.fillStyle = "#f4f0e6";
	g.shadowColor = "rgba(0,0,0,0.8)";
	g.shadowBlur = 24;
	g.font = '400 150px "Shippori Mincho"';
	g.fillText([...TITLE.name].join(" "), W / 2, 330);
	g.font = '600 40px "Shippori Mincho"';
	g.fillText(TITLE.copy, W / 2, 430);
	g.font = '400 38px "Shippori Mincho"';
	g.fillStyle = "rgba(244,240,230,0.85)";
	g.fillText(SHARE.card.kicker, W / 2, 900);
	g.fillStyle = "#f4f0e6";
	g.font = '600 104px "Shippori Mincho"';
	g.fillText(`「${WORLDS[w].name}」`, W / 2, 1050);
	g.font = '400 30px "Shippori Mincho"';
	g.fillStyle = "rgba(244,240,230,0.75)";
	g.fillText(`#${SHARE.tag}`, W / 2, 1250);
	return new Promise((res) => c.toBlob(res, "image/png"));
}

async function shareImage() {
	const blob = await shareCard();
	if (!blob) return;
	const file = new File([blob], "negai.png", { type: "image/png" });
	const text = `${shareText()}\n#${SHARE.tag}\n${shareUrl()}`;
	if (navigator.canShare?.({ files: [file] })) {
		await navigator.share({ files: [file], text }).catch(() => undefined);
		return;
	}
	const a = document.createElement("a");
	a.href = URL.createObjectURL(blob);
	a.download = "negai.png";
	a.click();
	setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}

async function endPanel() {
	const text = shareText();
	const url = shareUrl();
	const e = encodeURIComponent;
	const links: [string, string][] = [
		["X", `https://x.com/intent/tweet?text=${e(text)}&url=${e(url)}&hashtags=${e(SHARE.tag)}`],
		["LINE", `https://social-plugins.line.me/lineit/share?url=${e(url)}&text=${e(text)}`],
		["Threads", `https://www.threads.net/intent/post?text=${e(`${text}\n#${SHARE.tag}\n${url}`)}`],
		["Facebook", `https://www.facebook.com/sharer/sharer.php?u=${e(url)}`],
	];
	const p = el("div", "end-panel");
	el("p", "head", p, SHARE.head);
	const row = el("div", "share-row", p);
	for (const [name, href] of links) {
		const a = el("a", "btn share", row, name);
		a.href = href;
		a.target = "_blank";
		a.rel = "noopener";
	}
	const img = el("button", "btn share", row, SHARE.image);
	img.addEventListener("click", () => void shareImage());
	const cp = el("button", "btn share", row, SHARE.copy);
	cp.addEventListener("click", () => {
		void navigator.clipboard.writeText(`${text}\n#${SHARE.tag}\n${url}`).then(() => {
			cp.textContent = SHARE.copied;
			setTimeout(() => {
				cp.textContent = SHARE.copy;
			}, 1800);
		});
	});
	const again = el("button", "btn again", p, SHARE.again);
	again.addEventListener("click", () => {
		location.href = `${location.pathname}`;
	});
	p.style.opacity = "0";
	await fade(p, 1, 1200);
}

async function gate(ready: Promise<unknown>) {
	let loaded = false;
	void ready.then(() => {
		loaded = true;
	});
	const g = el("div", "gate", ui, `<p>音が出ます</p><p class="sub">${matchMedia("(pointer: coarse)").matches ? "タップ" : "クリック"}で始める</p>`);
	if (AUTO) await wait(400);
	else await advance();
	sound.resume();
	if (!loaded) {
		(g.querySelector(".sub") as HTMLElement).textContent = "読み込み中…";
		await Promise.race([ready, wait(15000)]);
	}
	await fade(g, 0, 700);
	g.remove();
}

async function title() {
	void stage.show(resolveKey("y2126_pro"), 0.01);
	stage.setParticles("glow");
	stage.setCars(0.6);
	restartPush(10, 0.05, 60000);
	void to("uFade", 0, 3500);
	void sound.bgm("title", 4);
	const t = el("div", "title");
	const h = el("h1", "", t);
	const copy = el("p", "copy", t, TITLE.copy);
	const b = el("button", "btn", t, "はじめる");
	copy.style.opacity = "0";
	b.style.opacity = "0";
	await wait(800);
	const r = new Reveal(h, TITLE.name, 420, 1800, 18);
	await wait(1600);
	void fade(copy, 1, 2000);
	await r.done;
	void fade(b, 1, 1200);
	if (AUTO) {
		await wait(500);
		await cursorTo(b, 800);
		await cursorClick();
	} else {
		await new Promise<void>((res) => b.addEventListener("click", () => res(), { once: true }));
	}
	sfx("chime", 0.75);
	void cursorShow(false);
	await fade(t, 0, 900);
	t.remove();
}

async function askAttr() {
	const a = el("div", "ask");
	el("p", "lead", a, ATTR.lead);
	el("p", "q", a, ATTR.ask);
	a.style.opacity = "0";
	await fade(a, 1, 900);
	const i = await choose(
		ATTR.options.map((o) => o.label),
		Math.max(
			0,
			ATTR.options.findIndex((o) => o.key === ATTRP),
		),
		null,
	);
	S.attr = ATTR.options[i].key;
	await fade(a, 0, 700);
	a.remove();
}

async function prologue() {
	for (const l of PROLOGUE) await say(l);
	hud.style.opacity = "0";
	yearShown = 2126;
	yearEl.textContent = "2126";
	seasonEl.textContent = "春";
	await fade(hud, 1, 800);
	sfx("whoosh", -2.8);
	await Promise.all([
		rollYear(2026, 2800, true),
		tween(
			(v) => {
				stage.zoomFx = v;
			},
			0,
			0.4,
			2800,
			easeIn,
		),
		wait(1700).then(() => to("uWhite", 1, 1100, easeIn)),
	]);
	stage.zoomFx = 0;
	await stage.show(resolveKey("y2026"), 0.01);
	S.visited[0] = "y2026";
	envFor(STAGES[0]);
	void setSeason("冬");
	restartPush(10);
	await to("uWhite", 0, 1800, easeOut);
	for (const l of PROLOGUE_AFTER_REWIND) await say(l);
	void fade(timeline, 1, 1000);
}

async function today() {
	const d = new Date();
	stage.setParticles(seasonParticles(d), 0.7);
	void sound.bgm("wish", 3);
	restartPush(10, 0.03, 60000);
	for (const l of TODAY) await say(l);
	await wishInput();
	for (const l of WISH.after) await say(l);
	await say(WISH.closing, "center", 3000);
	await credits();
}

function jump(): number {
	const n = FROM.startsWith("stage") ? Number(FROM.slice(5)) : FROM === "ending" ? 11 : FROM === "rewind" ? 12 : FROM === "wish" ? 13 : 0;
	if (!n) return 0;
	S.attr = ATTRP;
	for (let i = 0; i < Math.min(n - 1, 10); i++) {
		const st = STAGES[i];
		if (st.rel?.at !== "end" && st.rel) {
			applyRel(st.rel, RELP[S.relN] ?? 0);
			S.relN++;
		}
		S.visited[i] = bgKeyFor(st);
		S.picks.push(PICKS[i] ?? 0);
		if (st.rel?.at === "end") {
			applyRel(st.rel, RELP[S.relN] ?? 0);
			S.relN++;
		}
		slots[i].classList.add("filled");
	}
	return n;
}

async function main() {
	try {
		const r = await fetch(`${BASE}bg/manifest.json`);
		if (r.ok) manifest = (await r.json()) as string[];
	} catch {
		manifest = [];
	}
	const bgm = ["title", "now", "sato", "tenso", "crisis", "ending_light", "ending_dark", "rewind", "wish"];
	const voices = [...PROLOGUE, ...PROLOGUE_AFTER_REWIND, ...STAGES.flatMap((s) => [...s.lines, ...(s.outcome ?? []).flatMap((o) => o.lines)]), ...REVEAL, ...TODAY, ...WISH.after, WISH.closing]
		.map((l) => l.id)
		.filter((x): x is string => Boolean(x));
	const first = sound.preload([sound.bgmUrl("title"), ...SFX_FILES.map((f) => sound.sfxUrl(f))]);
	const rest = () => Promise.all([sound.preload(voices.map((v) => sound.voiceUrl(v))), sound.preload(bgm.map((b) => sound.bgmUrl(b)))]);
	if (CAPTURE) {
		await Promise.all([first, rest(), ...manifest.map((k) => stage.load(k))]);
		await document.fonts.ready;
		(window as unknown as { __ready: boolean }).__ready = true;
	} else {
		stage.preload(["y2126_pro", "y2026"].map(resolveKey));
		void first.then(rest);
	}
	const n = jump();
	if (n === 0) {
		await gate(first);
		await title();
		await askAttr();
		await prologue();
	} else {
		stage.mat.uniforms.uFade.value = 0;
		hud.style.opacity = "1";
		timeline.style.opacity = n <= 10 ? "1" : "0";
		if (n > 1 && n <= 11) {
			const st = STAGES[n - 2];
			yearShown = st.year;
			yearEl.textContent = String(st.year);
			await stage.show(resolveKey(S.visited[n - 2]), 0.01);
		}
		if (n >= 12) {
			yearShown = 2126;
			yearEl.textContent = "2126";
			await stage.show(resolveKey(`end_${worldOf(lean("a1"), lean("a2"), lean("a3"))}`), 0.01);
		}
		if (n === 13) {
			const d = new Date();
			yearShown = d.getFullYear();
			yearEl.textContent = String(yearShown);
			seasonEl.textContent = `${d.getMonth() + 1}月${d.getDate()}日`;
			await stage.show(resolveKey("today"), 0.01);
		}
	}
	for (const st of STAGES) if (st.n >= Math.max(1, n)) await playStage(st);
	if (n <= 11) await ending();
	if (n <= 12) await rewind();
	await today();
	(window as unknown as { __done: boolean }).__done = true;
}

if (CAPTURE) {
	const w = window as unknown as Record<string, unknown>;
	w.__frame = (dt: number) => {
		step(dt);
		stage.render(now() / 1000);
	};
	w.__now = () => now();
	w.__audioLog = () => sound.log;
	w.__renderSfx = (name: SfxName, arg: number) => sound.renderSfx(name, arg);
	w.__resize = (wd: number, ht: number) => stage.resize(wd, ht);
} else {
	let last = performance.now();
	const loop = () => {
		const t = performance.now();
		step(Math.min(t - last, 100));
		last = t;
		stage.render(now() / 1000);
		requestAnimationFrame(loop);
	};
	requestAnimationFrame(loop);
}

void main();
