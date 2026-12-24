import { clamp01, easeIn, easeInOut, easeOut, linear, now, onTick, step, tween, wait } from "./anim";
import { both, EN, t, turn } from "./lang";
import { type SfxName, Sound } from "./sound";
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
import { coverType, storyType, wishType } from "./type";
import { type Ctx, type Cue, cue, ENDING, scenesFor, valley } from "./view/cues";
import { type Air, isValley } from "./view/shots";
import { coarse, type Fx, type Fxg, Stage } from "./view/stage";
import { breakCost, breakLines, chunks, isWords, phraseHtml, wordCost } from "./wrap";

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
const WISH_TEXT = q.get("wish") ?? t("大切な人と、ゆっくり話す時間がほしい", "More time to talk with the people I love");
const SEASON_NAME = both(() => ({ spring: t("春", "Spring"), summer: t("夏", "Summer"), autumn: t("秋", "Autumn"), winter: t("冬", "Winter") }));
const pace = () => t(1, 0.45);
const serif = () => t('"Shippori Mincho"', '"EB Garamond"');

if (CAPTURE) document.body.classList.add("capture");
if (AUTO) document.body.classList.add("auto");

const canvas = document.getElementById("stage") as HTMLCanvasElement;
const ui = document.getElementById("ui") as HTMLDivElement;
const stage = new Stage(canvas, CAPTURE);
const sound = new Sound(CAPTURE);
stage.onshot = (s, sec) => void sound.amb(s.amb?.[0] ?? null, s.amb?.[1] ?? 0, Math.min(5, Math.max(1.4, sec)));

const S = {
	picks: [] as number[],
	attr: null as Attr | null,
	partner: null as PartnerKey | null,
	love: null as boolean | null,
	relN: 0,
	visited: [] as string[],
};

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

function to(name: Fxg, target: number, ms: number, ease = easeInOut): Promise<void> {
	return stage.to(name, target, ms, ease);
}

function fx(name: Fx, target: number, ms: number, ease = easeInOut): Promise<void> {
	return stage.fx(name, target, ms, ease);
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
	if (t.closest?.("a, button, textarea")) return;
	if (e.key === " " || e.key === "Enter") {
		e.preventDefault();
		sound.resume();
		fire();
	}
});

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
		const pause = t("、。！？…", ".,;:!?…");
		let d = 0;
		const cs = chunks(text);
		const words = isWords(text);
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
					d += per + (pause.includes(ch) ? per * 4 : 0);
				}
				const last = i === c.phrases.length - 1;
				let sep: HTMLSpanElement | null = null;
				if (last && c.sep) {
					sep = box.appendChild(Object.assign(document.createElement("span"), { className: "sep", textContent: c.sep }));
					d += per;
				}
				this.units.push({ spans, sep, cost: words ? wordCost(ph) : breakCost(ph, last, spaced) });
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
		const seps = this.units.map((u) => (u.sep ? width(u.sep) : 0));
		const gap = EN ? seps.map((_, i) => (this.units[i].sep ? Math.max(...seps) : 0)) : seps;
		if (w.reduce((a, x) => a + x, 0) + gap.slice(0, -1).reduce((a, x) => a + x, 0) <= W + t(1, -1)) return;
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

function ctx(): Ctx {
	return { f: lean("a1") >= 0, share: lean("a2") > 0 };
}

const valleyOf = (st: StageDef) => valley(st.year, ctx().f);
const soon = (job: Promise<unknown>, ms: number) => Promise.race([job, wait(ms)]);

async function play(c: Cue | null): Promise<void> {
	if (!c) return;
	for (const [k, v, ms] of c.g ?? []) void to(k, v, ms);
	if (c.sfx) sfx(c.sfx);
	if (c.amb) void sound.amb(sound.airName, c.amb[0], c.amb[1] / 1000);
	if (c.scene && stage.has(c.scene) && (c.scene !== stage.key || c.scene !== stage.goal)) {
		const sec = c.sec ?? 2;
		const here = c.scene === stage.key;
		void stage.show(c.scene, sec).then(() => {
			if (stage.key === c.scene) for (const [k, v, ms] of c.fx ?? []) void fx(k, v, ms);
		});
		if (here) return;
		void showLine(false);
		await wait(c.hold ?? Math.min(sec * 430, 1300));
		return;
	}
	for (const [k, v, ms] of c.fx ?? []) void fx(k, v, ms);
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
	fitCorner();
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

onTick(() => {
	stage.shade.hud = Number(hud.style.opacity || 1);
	stage.shade.rail = Number(timeline.style.opacity || 1);
});
const fitCorner = () => {
	const r = hud.getBoundingClientRect();
	stage.corner.set((r.right * 2.1) / window.innerWidth, (r.bottom * 2.2) / window.innerHeight);
};
window.addEventListener("resize", fitCorner);
fitCorner();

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
	stage.line(on);
	await fade(lineBox, on ? 1 : 0, on ? 450 : 350);
}

const fitLine = () => {
	stage.lineTop = 1 - (whoEl.textContent ? whoEl : textEl).getBoundingClientRect().top / window.innerHeight;
};
window.addEventListener("resize", () => requestAnimationFrame(() => {
	if (lineShown) fitLine();
}));

type Mode = "line" | "voice" | "center";
const voiceId = (id: string) => t(id, `en/${id}`);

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
		stage.words(null);
		void showLine(true);
	} else {
		void showLine(false);
		voiceBox.className = `voice-line ${m}`;
		target = voiceBox;
		target.style.opacity = "1";
		stage.words(m === "voice" ? [0.53, 0.22] : [0.52, 0.32]);
	}
	const per = ((m === "voice" ? 80 : m === "center" ? 60 : 42) * pace()) / SPEED;
	const r = new Reveal(target, text, per, m === "line" ? 380 : 700, m === "line" ? 4 : 7);
	if (m === "line") fitLine();
	const v = line.id ? soon(sound.voice(voiceId(line.id)), 20000) : Promise.resolve();
	if (AUTO) {
		await Promise.all([r.done, v]);
		await wait((700 + text.length * 32 * pace()) / SPEED);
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
	if (target === voiceBox) stage.words(null, 1600);
}

function musicFor(st: StageDef): string {
	if (st.n <= 2) return "now";
	if (st.n === 7) return "crisis";
	if (st.n === 10) return "title";
	return lean("a1") >= 0 ? "tenso" : "sato";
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
	const key = valleyOf(st);
	S.visited[st.n - 1] = key;
	setCur(st.n);
	const at = (id: string) => play(cue(`${st.n}:${id}`, ctx()));
	if (st.n > 1) {
		const ms = 5600 / Math.min(SPEED, 1.5);
		void showLine(false);
		void to("dull", 0, 1500);
		void to("dream", 0, 1500);
		if (!isValley(stage.key)) await soon(stage.show(S.visited[st.n - 2], 1.2), 5000);
		await soon(stage.load(key), 12000);
		sfx("lapse", ms / 1000);
		void wait(ms * 0.62).then(() => setSeason(SEASON_NAME[st.season]));
		await Promise.all([soon(stage.lapse(key, ms / 1000), ms + 3000), rollYear(st.year, ms, true)]);
	} else void setSeason(SEASON_NAME[st.season]);
	void sound.bgm(musicFor(st));
	stage.preload([...scenesFor(st.n, ctx()), ...nextValley(st)]);
	for (const [i, l] of st.lines.entries()) {
		if (st.rel && st.rel.at === i) await playRel(st, st.rel);
		if (!pass(l)) continue;
		await at(`${i}`);
		await say(l);
	}
	await at("choice");
	const idx = await choose(
		st.options.map((o) => o.label),
		PICKS[st.n - 1] ?? (Math.random() < 0.5 ? 0 : 1),
		st.n - 1,
	);
	const o = st.options[idx];
	S.picks.push(idx);
	stage.preload(nextValley(st));
	if (st.n === 7) await impact();
	for (const [i, l] of o.after.entries()) {
		if (!pass(l)) continue;
		await at(`after${idx}:${i}`);
		await say(l);
	}
	for (const oc of st.outcome ?? []) if (oc.if.every(ok)) for (const l of oc.lines) if (pass(l)) await say(l);
	if (st.rel?.at === "end") await playRel(st, st.rel);
}

function nextValley(st: StageDef): string[] {
	const n = STAGES[st.n];
	if (n) return [valleyOf(n), ...(n.n === 10 ? ["mirror"] : [])];
	return [worldOf(lean("a1"), lean("a2"), lean("a3"))];
}

async function impact() {
	sfx("approach");
	void fx("metTail", 0.5, 1500);
	void fx("met", 3.4, 2400, easeIn);
	void fx("metLit", 0.9, 2400, easeIn);
	void fx("metX", 0.59, 2400, easeIn);
	await fx("metY", 0.3, 2400, easeIn);
	sfx("impact");
	stage.live.fx.met = 0;
	stage.live.fx.ember = 1.6;
	stage.live.fx.metLit = 5;
	stage.g.white = 0.9;
	stage.g.shake = 1;
	void to("white", 0, 2600, easeOut);
	void to("shake", 0, 3000, easeOut);
	void fx("metLit", 0.25, 5200, easeOut);
	void fx("ember", 0.75, 7000, easeOut);
	await wait(2000);
	if (ok("a2:hoard")) void fx("half", 0.52, 3600);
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

async function playRel(st: StageDef, rel: Rel) {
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
	for (const [j, l] of rel.options[i].after.entries()) {
		if (!pass(l)) continue;
		await play(cue(`${st.n}:rel${i}:${j}`, ctx()));
		await say(l);
	}
}

function endingEnv(w: WorldKey) {
	void play(ENDING[w]);
	if (w !== "collapse") return;
	sfx("rumble", 9);
	void to("shake", 0.6, 3000).then(() => to("shake", 0.05, 6000));
}

const linger = (ms: number) => (AUTO ? wait(ms / SPEED) : Promise.race([wait(ms), advance()]));

async function ending() {
	const w = worldOf(lean("a1"), lean("a2"), lean("a3"));
	const W = WORLDS[w];
	await showLine(false);
	void fade(timeline, 0, 800);
	void sound.bgm(W.tone === "light" ? "ending_light" : "ending_dark", 3, false);
	sfx("whoosh", 4);
	void to("dream", 0.9, 2200);
	stage.preload([...S.visited].reverse().slice(0, 3));
	await soon(stage.show(w, 4.6), 14000);
	if (!EN) void wishType();
	void to("dream", 0, 5000);
	endingEnv(w);
	await linger(2400);
	const box = el("div", "world");
	const kicker = el("div", "kicker", box, t("2126年　あなたの世界は", "In 2126, your world is"));
	const name = el("div", "name", box);
	kicker.style.opacity = "0";
	stage.words([0.56, 0.22]);
	await fade(kicker, 1, 1200);
	const r = new Reveal(name, W.name, t(260, 80) / SPEED, 1200, 14);
	await r.done;
	await wait(1400 / SPEED);
	void fade(kicker, 0, 700);
	await tween(
		(v) => {
			box.style.transform = `translateY(${(-v * 26).toFixed(2)}vh) scale(${(1 - v * 0.45).toFixed(4)})`;
		},
		0,
		1,
		1400,
	);
	for (const t of W.lines) await say({ who: "narr", text: t }, "center");
	stage.words(null);
	await fade(box, 0, 900);
	box.remove();
	await linger(3200);
	for (const l of REVEAL) await say(l);
}

async function rewind() {
	void sound.bgm("rewind", 0.8, false);
	sfx("tape", 1.4);
	void to("rewind", 1, 600);
	void to("dream", 0, 600);
	void to("dull", 0, 600);
	void to("shake", 0, 300);
	void fade(timeline, 1, 600);
	setCur(0);
	const epi = el("div", "epi");
	const head = el("div", "head", epi);
	const body = el("div", "body", epi);
	stage.words([0.5, 0.21]);
	for (let i = 9; i >= 0; i--) {
		const st = STAGES[i];
		const o = st.options[S.picks[i]];
		sfx("tape", 0.7);
		setCur(i + 1);
		void setSeason(SEASON_NAME[st.season]);
		const key = S.visited[i] ?? "v2026";
		await soon(stage.load(key), 6000);
		await Promise.all([soon(i === 9 ? stage.show(key, 0.8) : stage.back(key, 0.9), 2500), rollYear(st.year, 800)]);
		stage.preload([...S.visited.slice(0, i).reverse().slice(0, 3), ...(i < 3 ? ["ltoday", "mirror"] : [])]);
		const dot = (slots[i].querySelector(".dot") as HTMLElement).getBoundingClientRect();
		const dx = dot.left + dot.width / 2 - window.innerWidth / 2;
		const dy = dot.top + dot.height / 2 - window.innerHeight / 2;
		slots[i].classList.remove("filled");
		head.textContent = `${st.year}${t("　", " · ")}${o.tag}`;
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
		const r = new Reveal(body, o.epilogue, (26 * pace()) / SPEED, 380, 4);
		await r.done;
		await linger(AUTO ? 900 : 2200);
		await Promise.all([fade(head, 0, 250), fade(body, 0, 250)]);
		body.textContent = "";
		body.style.opacity = "1";
	}
	epi.remove();
	stage.words(null);
	setCur(0);
	void fade(timeline, 0, 600);
	const d = new Date();
	sfx("whoosh", -1.8);
	void sound.bgm(null, 1.5);
	await Promise.all([to("white", 1, 1200, easeIn), rollYear(d.getFullYear(), 1200, true), soon(stage.load("ltoday"), 8000)]);
	await soon(stage.show("ltoday", 0.01, (s) => s.setAir(seasonAir(d))), 1000);
	void setSeason(dayName(d));
	void to("rewind", 0, 500);
	sfx("flash");
	await to("white", 0, 2600, easeOut);
}

const dayName = (d: Date) => t(`${d.getMonth() + 1}月${d.getDate()}日`, d.toLocaleDateString("en-US", { month: "long", day: "numeric" }));

function seasonAir(d: Date): Air[] {
	const m = d.getMonth() + 1;
	if (m === 12 || m <= 2) return [{ kind: "snow", n: 1500 }];
	if (m <= 5) return [{ kind: "petals", n: 260 }];
	if (m <= 8) return [];
	return [{ kind: "leaves", n: 130 }];
}

const TURN = "ー〜～…‥―—-（）()「」『』【】［］[]〈〉《》=＝";
const HANG = "、。，．";
const SMALL = "ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ";

const tall = (p: string[]) => p.length - (/[、。，．\s]/.test(p.at(-1) ?? "") ? 1 : 0);

function pieces(line: string): string[][] {
	return chunks(line.trim())
		.flatMap((c) => (c.phrases.join("\0") + c.sep.slice(0, 1)).match(/[^\0\s]*\s|[^\0\s]+/g) ?? [])
		.map((p) => [...p]);
}

function columns(ps: string[][], rows: number): string[][] {
	const cut = ps.flatMap((p) => {
		const out: string[][] = [];
		for (let k = 0; k < p.length; k += out[out.length - 1].length) out.push(p.slice(k, k + (tall(p.slice(k, k + rows + 1)) <= rows ? rows + 1 : rows)));
		return out;
	});
	const ends = breakLines(cut.map(tall), cut.map((p) => p.length - tall(p)), cut.map((p, i) => breakCost(p.join("").trimEnd(), i === cut.length - 1, false)), rows);
	return [...ends, cut.length - 1].map((k, i) => cut.slice(i ? ends[i - 1] + 1 : 0, k + 1).flat());
}

function across(g: CanvasRenderingContext2D, text: string) {
	const { width, height } = g.canvas;
	const rows = text.split("\n").map((l) => l.match(/\S{1,18}\s*/gu) ?? []).filter((l) => l.length);
	let size = 106;
	let lines: string[];
	do {
		size -= 2;
		g.font = `600 ${size}px ${serif()}, serif`;
		const wide = (s: string) => g.measureText(s).width;
		lines = rows.flatMap((ws) => {
			const w = ws.map((x) => wide(x.trimEnd()));
			const ends = [...breakLines(w, ws.map((x, i) => wide(x) - w[i]), ws.map((x) => wordCost(x.trimEnd())), width * 0.72), ws.length - 1];
			return ends.map((k, i) => ws.slice(i ? ends[i - 1] + 1 : 0, k + 1).join("").trimEnd());
		});
	} while (size > 26 && (lines.length * size * 1.3 > height * 0.76 || lines.some((l) => g.measureText(l).width > width * 0.72)));
	lines.forEach((l, i) => g.fillText(l, width / 2, height / 2 + (i - (lines.length - 1) / 2) * size * 1.3));
}

async function wishPaper(text: string): Promise<HTMLCanvasElement> {
	const W = 640;
	const H = 800;
	const c = document.createElement("canvas");
	c.width = W;
	c.height = H;
	const g = c.getContext("2d") as CanvasRenderingContext2D;
	await soon(isWords(text) ? storyType() : wishType(), 4000);
	g.fillStyle = "#000";
	g.fillRect(0, 0, W, H);
	g.fillStyle = "#fff";
	g.textAlign = "center";
	g.textBaseline = "middle";
	if (isWords(text)) {
		across(g, text);
		return c;
	}
	const lines = text.split("\n").map(pieces).filter((l) => l.length);
	const longest = Math.max(...lines.flat().map(tall));
	let size = 104;
	const rows = () => Math.max(1, Math.floor((H - 40) / (size * 1.08)));
	const wrap = () => lines.flatMap((l) => columns(l, rows()));
	let cols = wrap();
	while (size > 26 && (cols.length * size * 1.42 > W - 60 || (longest <= 12 && longest > rows()))) {
		size -= 2;
		cols = wrap();
	}
	g.font = `600 ${size}px "Shippori Mincho", "Shippori Mincho Full", serif`;
	const most = Math.max(...cols.map(tall));
	const top = (H - most * size * 1.08) / 2 + size * 0.54;
	cols.forEach((col, i) => {
		const x = W / 2 + ((cols.length - 1) / 2 - i) * size * 1.42;
		col.forEach((ch, j) => {
			g.save();
			g.translate(x, top + j * size * 1.08);
			if (TURN.includes(ch)) g.rotate(Math.PI / 2);
			else if (HANG.includes(ch)) g.translate(size * 0.58, -size * 0.56);
			else if (SMALL.includes(ch)) g.translate(size * 0.1, -size * 0.1);
			g.fillText(ch, 0, 0);
			g.restore();
		});
	});
	return c;
}

async function lanternRise(text: string) {
	stage.write(await wishPaper(text));
	await stage.show("mirror", 3.4, (s) => {
		Object.assign(s.fx, { burst: 0.12, ay: 0.13, zoom: 0.2, heroX: 0, heroY: 3.3, heroZ: -0.28, heroS: 0.72, heroA: 0, ink: 1, sky: 0.55 });
	});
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
	stage.words([0.5, 0.34]);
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
	const rise = lanternRise(text);
	const tr = ta.getBoundingClientRect();
	const cs = getComputedStyle(ta);
	const fly = el("div", "fly");
	fly.style.left = `${tr.left}px`;
	fly.style.top = `${tr.top}px`;
	fly.style.width = `${tr.width}px`;
	fly.style.padding = cs.padding;
	fly.style.fontSize = cs.fontSize;
	fly.style.lineHeight = cs.lineHeight;
	const letters = (s: string, to: HTMLElement) => [...s].map((ch) => el("span", "", to, ch === " " ? "&nbsp;" : ch));
	const spans = isWords(text)
		? text.split(/\s+/).flatMap((w, i) => {
				if (i) fly.append(" ");
				return letters(w, el("span", "word", fly));
			})
		: letters(text, fly);
	ta.style.visibility = "hidden";
	void fade(btn, 0, 400);
	for (const c of w.querySelectorAll<HTMLElement>(".note, .lead, .lead2")) void fade(c, 0, 400);
	void fade(w, 0, 2400);
	stage.words(null);
	void to("dream", 1, 5000);
	const home = spans.map((s) => {
		const r = s.getBoundingClientRect();
		return { x: window.innerWidth / 2 - (r.left + r.width / 2), y: window.innerHeight * 0.52 - (r.top + r.height / 2) };
	});
	const gap = Math.min(40, 1600 / spans.length);
	await tween(
		(t) => {
			spans.forEach((s, i) => {
				const p = clamp01((t - 700 - i * gap) / 2100);
				const e = easeInOut(p);
				s.style.transform = `translate(${(home[i].x * e).toFixed(1)}px, ${(home[i].y * e - Math.sin(p * Math.PI) * (18 + ((i * 7) % 5) * 9)).toFixed(1)}px) scale(${(1 - e * 0.62).toFixed(3)})`;
				s.style.opacity = (1 - clamp01((p - 0.55) / 0.45)).toFixed(3);
				s.style.filter = `blur(${(e * 5).toFixed(2)}px)`;
				s.style.textShadow = `0 0 ${(8 + e * 30).toFixed(1)}px rgba(255, 214, 150, ${(0.4 + e * 0.6).toFixed(2)})`;
			});
		},
		0,
		2800 + spans.length * gap,
		2800 + spans.length * gap,
		linear,
	);
	w.remove();
	fly.remove();
	await soon(rise, 9000);
	await fx("heroA", 1, 1500);
	void wait(1500).then(() => {
		void fx("heroY", 74, 15000, easeInOut);
		void fx("heroX", -7, 15000, easeInOut);
		void fx("heroZ", 27, 15000, easeInOut);
		void fx("ink", 0.25, 12000);
		void fx("ay", -0.05, 13000);
		void fx("zoom", 0.02, 13000);
		void fx("sky", 1, 6000);
		void fx("burst", 1, 14000, linear);
	});
	await wait(3400);
	return text;
}

async function credits() {
	void to("fade", 0.5, 2500);
	void fx("prac", 0.3, 3500);
	stage.words([0.5, 3]);
	void fade(hud, 0, 1200);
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
	el("div", "role", sb, t("出典", "Sources"));
	for (const s of SOURCES) {
		el("div", "src-text", sb, s.text);
		el("div", "src", sb, s.src);
	}
	for (const cr of CREDITS_LAST) {
		const b = el("div", "block", inner);
		el("div", "role", b, cr.role);
		for (const n of cr.names) el("div", "name", b, n);
	}
	const end = el("div", "end", inner, t("おわり", "The End"));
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
	await endPanel(end);
}

function shareUrl(): string {
	return `${location.origin}${location.pathname}`;
}

function shareText(): string {
	return SHARE.text.replace("{world}", WORLDS[worldOf(lean("a1"), lean("a2"), lean("a3"))].name);
}

async function shareCard(): Promise<Blob | null> {
	const w = worldOf(lean("a1"), lean("a2"), lean("a3"));
	const img = new Image();
	img.src = `${BASE}scene/${w}/card.jpg`;
	await img.decode().catch(() => undefined);
	await Promise.all([document.fonts.load(`400 160px ${serif()}`), document.fonts.load(`600 96px ${serif()}`)]).catch(() => undefined);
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
	g.font = `400 ${t(150, 180)}px ${serif()}`;
	g.fillText(t([...TITLE.name].join(" "), TITLE.name), W / 2, 330);
	g.font = `600 ${t(40, 44)}px ${serif()}`;
	TITLE.copy.replace(", ", ",\n").split("\n").forEach((l, i) => g.fillText(l, W / 2, 430 + i * 60));
	g.font = `400 ${t(38, 42)}px ${serif()}`;
	g.fillStyle = "rgba(244,240,230,0.85)";
	g.fillText(SHARE.card.kicker, W / 2, 900);
	g.fillStyle = "#f4f0e6";
	const name = t(`「${WORLDS[w].name}」`, WORLDS[w].name);
	g.font = `600 104px ${serif()}`;
	g.font = `600 ${Math.min(104, Math.floor((104 * 960) / g.measureText(name).width))}px ${serif()}`;
	g.fillText(name, W / 2, 1050);
	g.font = `400 ${t(30, 34)}px ${serif()}`;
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

async function endPanel(end: HTMLElement) {
	void to("fade", 0.2, 3000);
	stage.words([0.2, 0.24]);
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
	const up = end.getBoundingClientRect().bottom + 24 - p.getBoundingClientRect().top;
	if (up > 0) void tween((y) => { end.style.transform = `translateY(${-y}px)`; }, 0, up, 1200);
	await fade(p, 1, 1200);
}

let pick = () => {};
let picked = new Promise<boolean>(() => {});
function listen() {
	picked = new Promise((r) => {
		pick = () => r(true);
	});
}

function labelLang(a: HTMLAnchorElement) {
	a.textContent = t("English", "日本語");
	a.href = t("/en/", "/");
	a.lang = a.hreflang = t("en", "ja");
}

function otherLang(): HTMLAnchorElement {
	const a = el("a", "btn lang");
	labelLang(a);
	listen();
	a.addEventListener("click", (e) => {
		if (e.ctrlKey || e.metaKey || e.shiftKey) return;
		e.preventDefault();
		a.blur();
		pick();
	});
	return a;
}

function blur(e: HTMLElement, from: number, to: number, ms: number): Promise<void> {
	return tween((v) => { e.style.filter = v > 0.05 ? `blur(${v.toFixed(2)}px)` : ""; }, from, to, ms, easeInOut);
}

function melt(e: HTMLElement): Promise<unknown> {
	return Promise.all([fade(e, 0, 550), blur(e, 0, 10, 550)]);
}

function form(e: HTMLElement, ms = 1000): Promise<unknown> {
	e.style.opacity = "0";
	return Promise.all([fade(e, 1, ms), blur(e, 10, 0, ms)]);
}

async function changeLang(words: Iterable<HTMLElement>, a: HTMLAnchorElement) {
	await Promise.all([coverType(!EN), ...[...words, a].map(melt)]);
	for (const e of words) e.remove();
	turn(a.href);
	labelLang(a);
	listen();
	void form(a);
	void stage.load("mirror").then(supply);
}

async function gate(ready: Promise<unknown>, other: HTMLAnchorElement | null) {
	let loaded = false;
	void ready.then(() => {
		loaded = true;
	});
	const g = el("div", "gate");
	const write = () => {
		const start = t(`${coarse ? "タップ" : "クリック"}で始める`, `${coarse ? "Tap" : "Click"} to start`);
		g.innerHTML = `<p>${t("音が出ます", "This game has sound")}</p><p class="sub">${start}</p>`;
		return g.querySelectorAll("p");
	};
	let words = write();
	if (!other) await wait(400);
	else while (await Promise.race([advance().then(() => false), picked])) {
		await changeLang(words, other);
		words = write();
		for (const p of words) void form(p);
	}
	sound.resume();
	if (!loaded) {
		(g.querySelector(".sub") as HTMLElement).textContent = t("読み込み中…", "Loading…");
		await Promise.race([ready, wait(15000)]);
	}
	await fade(g, 0, 700);
	g.remove();
}

async function title(other: HTMLAnchorElement | null) {
	stage.g.dream = 0.7;
	const hear = stage.onshot;
	stage.onshot = (s, sec) => {
		stage.onshot = hear;
		void to("fade", 0, 3500);
		void sound.lead("bgm/title").then(() => hear(s, sec));
	};
	await soon(stage.show("mirror", 0.01), 2500);
	void sound.bgm("title", 4);
	stage.words([0.5, 0.3]);
	const box = el("div", "title");
	for (let first = true; ; first = false) {
		const h = el("h1", "", box);
		const copy = el("p", "copy", box, TITLE.copy);
		const b = el("button", "btn", box, t("はじめる", "Begin"));
		copy.style.opacity = "0";
		b.style.opacity = "0";
		const begin = async () => {
			if (first) await wait(800);
			const r = new Reveal(h, TITLE.name, t(420, 250) * (first ? 1 : 0.4), first ? 1800 : 1100, 18);
			await wait(first ? 1600 : 350);
			void (first ? fade(copy, 1, 2000) : form(copy));
			await (first ? r.done : wait(350));
			void (first ? fade(b, 1, 1200) : form(b));
			if (AUTO) {
				await wait(500);
				await cursorTo(b, 800);
				await cursorClick();
			} else {
				await new Promise<void>((res) => b.addEventListener("click", () => res(), { once: true }));
			}
			return false;
		};
		if (!(await Promise.race([begin(), picked])) || !other) break;
		await changeLang([h, copy, b], other);
	}
	sfx("chime", 0.75);
	void cursorShow(false);
	stage.words(null);
	await Promise.all([fade(box, 0, 900), other ? fade(other, 0, 900) : null, soon(storyType(), 5000)]);
	box.remove();
	other?.remove();
}

async function askAttr() {
	const a = el("div", "ask");
	el("p", "lead", a, ATTR.lead);
	el("p", "q", a, ATTR.ask);
	a.style.opacity = "0";
	stage.words([0.66, 0.26]);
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
	stage.words(null);
	await fade(a, 0, 700);
	a.remove();
}

const PAST = (coarse ? [2126, 2061, 2029] : [2126, 2100, 2061, 2036, 2029]).map((y): [number, string] => [y, `v${y}f`]);

async function prologue() {
	for (const l of PROLOGUE) {
		if (l.id === "pro3") {
			sfx("gust");
			void fx("wind", 3.4, 900).then(async () => {
				await wait(700);
				void sound.amb(sound.airName, 0.12, 1.5);
				await fx("wind", 0.02, 1500);
				await wait(5000);
				if (stage.key !== "mirror") return;
				void sound.amb(sound.airName, 1, 3);
				await fx("wind", 0.7, 3000);
			});
		}
		await say(l);
	}
	hud.style.opacity = "0";
	yearShown = 2126;
	yearEl.textContent = "2126";
	seasonEl.textContent = SEASON_NAME.spring;
	fitCorner();
	await fade(hud, 1, 800);
	const T = 6400;
	const when = (y: number) => {
		const p = (2126 - y) / 100;
		return p < 0.5 ? (p / 4) ** (1 / 3) : 1 - (2 * (1 - p)) ** (1 / 3) / 2;
	};
	const past = PAST.filter(([, k]) => stage.ready.has(k));
	const path: [number, string][] = [...(past[0]?.[0] === 2126 ? past : []), [2026, "v2026"]];
	void to("dream", 0, 1200);
	if (path.length > 1) await stage.show(path[0][1], 1.6);
	sfx("lapse", -T / 1000);
	void to("rewind", 0.35, 900);
	void wait(T * 0.72).then(() => setSeason(SEASON_NAME.winter));
	await Promise.all([
		rollYear(2026, T, true),
		soon((async () => {
			for (let i = 1; i < path.length; i++) {
				const s = (when(path[i][0]) - when(path[i - 1][0])) * (T / 1000);
				await stage.back(path[i][1], Math.max(0.5, s));
			}
		})(), T + 4000),
	]);
	if (stage.key !== "v2026") await soon(stage.show("v2026", 1.2), 5000);
	void to("rewind", 0, 900);
	S.visited[0] = "v2026";
	void sound.bgm(musicFor(STAGES[0]));
	for (const l of PROLOGUE_AFTER_REWIND) await say(l);
	void fade(timeline, 1, 1000);
}

async function today() {
	void sound.bgm("wish", 3);
	stage.preload(["mirror"]);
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
		S.visited[i] = valleyOf(st);
		S.picks.push(PICKS[i] ?? 0);
		if (st.rel?.at === "end") {
			applyRel(st.rel, RELP[S.relN] ?? 0);
			S.relN++;
		}
		slots[i].classList.add("filled");
	}
	return n;
}

const voices = (lines: Line[]) => lines.flatMap((l) => (l.id ? [`voice/${voiceId(l.id)}`] : []));
const allVoices = () => voices([...PROLOGUE, ...PROLOGUE_AFTER_REWIND, ...STAGES.flatMap((s) => [...s.lines, ...(s.outcome ?? []).flatMap((o) => o.lines)]), ...REVEAL, ...TODAY, ...WISH.after, WISH.closing]);
const sounds = () => [
	"sfx/gust", "sfx/lapse_down", ...voices(PROLOGUE_AFTER_REWIND), "amb/snow", "bgm/now", "amb/room",
	...allVoices(), "sfx/lapse_up", "amb/spring", "bgm/sato", "bgm/tenso", "amb/city", "amb/autumn", "amb/eaves", "amb/summer", "amb/night", "amb/sky", "sfx/shimmer",
	"bgm/crisis", "sfx/approach", "sfx/impact",
	"bgm/ending_light", "bgm/ending_dark", "sfx/whoosh_up", "sfx/rumble", "amb/fire",
	"bgm/rewind", "bgm/wish", "sfx/tape", "sfx/whoosh_down",
];

const OPENING = ["v2026", ...PAST.map(([, k]) => k), ...(coarse ? [] : ["l2026"])];

async function supply() {
	const lang = EN;
	await Promise.all([stage.stars(), sound.preload(["sfx/chime", "sfx/tick"])]);
	await sound.lead("bgm/title");
	await storyType();
	await sound.hold([...voices(PROLOGUE), "bgm/title"]);
	stage.preload(OPENING);
	for (const path of sounds()) if (lang === EN) await sound.hold([path]);
}

async function main() {
	const look = q.get("look");
	if (look) {
		await stage.show(look, 0.01);
		stage.g.fade = 0;
		(window as unknown as { __ready: boolean }).__ready = true;
		return;
	}
	const n = jump();
	const cover = n ? null : stage.load("mirror");
	await coverType();
	if (CAPTURE) {
		stage.preload(OPENING);
		await Promise.all([storyType(), wishType(), sound.preload(allVoices())]);
		(window as unknown as { __ready: boolean }).__ready = true;
	} else void Promise.resolve(cover).then(supply);
	if (cover) {
		const other = AUTO ? null : otherLang();
		await gate(cover, other);
		await title(other);
		await askAttr();
		await prologue();
	} else {
		await storyType();
		stage.g.fade = 0;
		hud.style.opacity = "1";
		timeline.style.opacity = n <= 10 ? "1" : "0";
		if (n > 1 && n <= 11) {
			const st = STAGES[n - 2];
			yearShown = st.year;
			yearEl.textContent = String(st.year);
			await stage.show(n === 11 ? "mirror" : S.visited[n - 2], 0.01);
		}
		if (n >= 12) {
			yearShown = 2126;
			yearEl.textContent = "2126";
			await stage.show(worldOf(lean("a1"), lean("a2"), lean("a3")), 0.01);
		}
		if (n === 13) {
			const d = new Date();
			yearShown = d.getFullYear();
			yearEl.textContent = String(yearShown);
			seasonEl.textContent = dayName(d);
			await stage.show("ltoday", 0.01, (s) => s.setAir(seasonAir(d)));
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
	w.__frame = (dt: number, draw = true) => {
		step(dt);
		if (draw) stage.render(now() / 1000);
	};
	w.__now = () => now();
	w.__audioLog = () => sound.log;
	w.__renderSfx = (name: SfxName, arg: number) => sound.renderSfx(name, arg);
	w.__resize = (wd: number, ht: number) => stage.resize(wd, ht);
	w.__busy = () => stage.busy > 0;
	w.__stage = stage;
} else {
	let last = performance.now();
	const loop = () => {
		requestAnimationFrame(loop);
		const t = performance.now();
		step(Math.min(t - last, 100));
		last = t;
		stage.render(now() / 1000);
	};
	requestAnimationFrame(loop);
}

void main();
