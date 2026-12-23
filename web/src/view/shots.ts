import type { AmbName } from "../sound";

export type AirKind = "snow" | "petals" | "leaves" | "fireflies" | "lanterns" | "motes" | "ash" | "cars" | "drones" | "traffic";
export type Air = { kind: AirKind; n: number; amt?: number; reflect?: boolean };
export type Cam = [cx: number, cy: number, zoom: number, tx: number, ty: number, tz: number];
export type RGB = [number, number, number];

export type Shot = {
	from: Cam;
	to: Cam;
	dur: number;
	px: number;
	pan: number;
	light: RGB;
	key: number;
	keyC: RGB;
	fill: RGB;
	prac: number;
	pracC: RGB;
	sky: RGB;
	air: Air[];
	speed: number;
	wind: number;
	shade: number;
	flow: number;
	flick: number;
	mist: number;
	mistC: RGB;
	mistH: [base: number, height: number, first: number];
	exp: number;
	front: number;
	stars: number;
	unit?: number;
	trails?: "ships" | "meteors";
	trailN: number;
	amb: [name: AmbName, gain: number] | null;
};

const BASE: Shot = {
	from: [0.49, 0.5, 1.0, -0.03, 0, 0],
	to: [0.51, 0.5, 1.06, 0.03, 0, 0.03],
	dur: 52,
	px: 0.5,
	pan: 0.1,
	light: [0.8, 0.8, 0.8],
	key: 1,
	keyC: [1, 1, 1],
	fill: [1, 1, 1],
	prac: 1,
	pracC: [1, 1, 1],
	sky: [1, 1, 1],
	air: [],
	speed: 1,
	wind: 1,
	shade: 0,
	flow: 0,
	flick: 1,
	mist: 0,
	mistC: [0.5, 0.5, 0.5],
	mistH: [230, 14, 90],
	exp: 1,
	front: 0,
	stars: 0,
	trailN: 0,
	amb: null,
};

const s = (o: Partial<Shot>): Shot => ({ ...BASE, ...o });
const V1: Partial<Shot> = { from: [0.485, 0.49, 1.0, -0.035, 0, 0], to: [0.515, 0.5, 1.07, 0.035, 0.01, 0.04], dur: 58, px: 0.5, pan: 0.16, unit: 14 };
const NIGHT_MIST: RGB = [0.055, 0.075, 0.125];
const DUSK: RGB = [1.12, 0.84, 0.58];
const v = (o: Partial<Shot>): Shot => s({ ...V1, ...o });
const nightV = (o: Partial<Shot>): Shot => v({ exp: 1.2, prac: 1.25, stars: 1, light: [0.1, 0.13, 0.2], mist: 0.42, mistC: NIGHT_MIST, mistH: [226, 13, 150], ...o });

const snow: Air = { kind: "snow", n: 2600 };
const petals: Air = { kind: "petals", n: 340 };
const leaves: Air = { kind: "leaves", n: 170 };
const cars = (n: number, amt = 1): Air => ({ kind: "cars", n, amt });
const flies = (n: number): Air => ({ kind: "fireflies", n });

export const SHOTS: Record<string, Shot> = {
	mirror: s({
		amb: ["lake", 1],
		from: [0.49, 0.53, 1.0, -0.03, 0, 0],
		to: [0.51, 0.51, 1.05, 0.03, 0.01, 0.045],
		dur: 64,
		px: 0.73,
		pan: 0.11,
		stars: 2.4,
		prac: 1.7,
		pracC: [1.06, 0.88, 0.80],
		fill: [1.38, 1.26, 1.36],
		light: [0.42, 0.36, 0.42],
		air: [{ kind: "lanterns", n: 230, reflect: true }, { ...petals, n: 300 }, { kind: "motes", n: 220 }, flies(40)],
		wind: 0.7,
		mist: 0.5,
		mistC: [0.085, 0.105, 0.17],
		mistH: [0, 1.1, 22],
		trails: "meteors",
		trailN: 3,
	}),
	v2026: v({ amb: ["snow", 0.9], light: [0.12, 0.15, 0.225], fill: [0.46, 0.56, 0.80], sky: [0.42, 0.50, 0.70], prac: 1.7, air: [snow], mist: 0.5, mistC: [0.05, 0.065, 0.105], mistH: [226, 16, 130] }),
	v2027: v({ amb: ["spring", 0.9], light: [1.0, 0.95, 0.95], air: [petals], shade: 0.75, flow: 0.05 }),
	v2029: v({ amb: ["autumn", 0.9], pracC: DUSK, light: [1.0, 0.72, 0.5], air: [leaves, { kind: "drones", n: 90, amt: 0.85 }], shade: 0.35, flow: 0.06, mist: 0.3, mistC: [0.62, 0.42, 0.3], mistH: [226, 12, 140] }),
	v2031: v({ amb: ["summer", 0.9], light: [1, 1, 1], air: [{ kind: "drones", n: 80, amt: 0.3 }], shade: 0.8, flow: 0.06, wind: 1.4 }),
	v2036: v({ amb: ["night", 0.55], px: 0.44, pan: 0.03, pracC: DUSK, light: [0.75, 0.6, 0.6], air: [cars(150)], flow: 0.05, mist: 0.7, mistC: [0.6, 0.48, 0.5], mistH: [226, 11, 110] }),
	v2046: v({ amb: ["city", 0.6], light: [0.7, 0.62, 0.55], air: [{ ...leaves, n: 120 }, cars(130, 0.55)], flow: 0.04, mist: 0.85, mistC: [0.62, 0.64, 0.68], mistH: [232, 22, 90] }),
	v2046n: nightV({ amb: ["city", 0.8], stars: 0, air: [cars(200)], mist: 0.7, mistH: [230, 20, 110], mistC: [0.075, 0.1, 0.15] }),
	v2061f: nightV({ amb: ["snow", 0.8], air: [{ ...snow, n: 500 }, cars(170)] }),
	v2061r: nightV({ amb: ["snow", 0.8], air: [{ ...snow, n: 500 }, cars(90)] }),
	v2080f: nightV({ amb: ["night", 0.9], air: [flies(110), cars(230)], wind: 1 }),
	v2080r: nightV({ amb: ["night", 1], air: [flies(420), cars(120)], wind: 1 }),
	v2100f: v({ amb: ["autumn", 0.75], pracC: DUSK, light: [1.0, 0.62, 0.36], air: [leaves, cars(220)], shade: 0.25, flow: 0.05, mist: 0.35, mistC: [0.7, 0.45, 0.3], mistH: [226, 13, 130] }),
	v2100r: v({ amb: ["autumn", 0.85], pracC: DUSK, light: [1.0, 0.62, 0.36], air: [leaves, cars(110)], shade: 0.25, flow: 0.05, mist: 0.4, mistC: [0.7, 0.45, 0.3], mistH: [226, 13, 130] }),
	v2126f: nightV({ amb: ["sky", 0.7], air: [{ ...petals, n: 240 }, cars(260), { kind: "motes", n: 120 }], light: [0.3, 0.3, 0.42], trails: "meteors", trailN: 2 }),
	v2126r: nightV({ amb: ["night", 0.7], air: [{ ...petals, n: 240 }, cars(130)], light: [0.3, 0.3, 0.42], trails: "meteors", trailN: 2 }),
	f2027: s({ amb: ["spring", 1], from: [0.48, 0.49, 1.0, -0.016, 0, 0], to: [0.52, 0.48, 1.07, 0.016, 0.008, 0.045], px: 0.73, pan: 0.11, exp: 1.6, fill: [1.12, 1.0, 1.03], light: [1.05, 0.98, 1.0], air: [{ ...petals, n: 420 }], flow: 0.05, wind: 0.8 }),
	r2027: s({ amb: ["spring", 0.9], from: [0.48, 0.5, 1.0, -0.016, 0, 0], to: [0.52, 0.5, 1.07, 0.016, 0, 0.05], exp: 1.6, fill: [1.12, 1.0, 1.03], light: [1.0, 0.94, 0.96], air: [{ ...petals, n: 460 }], flow: 0.05, wind: 0.8 }),
	c2029: s({ amb: ["city", 1], from: [0.49, 0.5, 1.0, -0.02, 0, 0], to: [0.51, 0.49, 1.07, 0.02, 0, 0.09], px: 0.51, pan: 0.06, light: [1, 0.8, 0.6], air: [{ kind: "traffic", n: 420 }], flow: 0.04 }),
	h2029: s({ exp: 1.25, amb: ["autumn", 0.8], from: [0.485, 0.52, 1.0, -0.016, 0, 0], to: [0.515, 0.51, 1.07, 0.016, 0, 0.05], px: 0.42, light: [0.7, 0.55, 0.45], air: [{ ...leaves, n: 120 }], flow: 0.05, wind: 0.7 }),
	e2031: s({ amb: ["eaves", 1], from: [0.49, 0.5, 1.0, -0.018, 0, 0], to: [0.51, 0.505, 1.06, 0.018, 0, 0.05], px: 0.215, pan: 0.06, shade: 0.7, flow: 0.06, wind: 1.3, front: 4.6 }),
	n2031: s({ amb: ["night", 1], from: [0.5, 0.56, 1.0, -0.02, 0, 0], to: [0.54, 0.46, 1.06, 0.02, 0, 0.02], px: 0.6, stars: 1.25, light: [0.1, 0.12, 0.2], air: [flies(46)], trails: "meteors", trailN: 6, wind: 0.6 }),
	k2036: s({ amb: ["sky", 0.8], from: [0.48, 0.5, 1.0, -0.018, 0, 0], to: [0.52, 0.5, 1.06, 0.018, 0, 0.07], px: 0.56, flow: 0.03 }),
	e2036: s({ amb: ["night", 0.6], from: [0.49, 0.5, 1.0, -0.018, 0, 0], to: [0.51, 0.505, 1.06, 0.018, 0, 0.05], px: 0.49, pan: 0.05, flow: 0.05, mist: 0.6, mistC: [0.6, 0.48, 0.5], mistH: [226, 9, 90], front: 4.6 }),
	e2100: s({ amb: ["autumn", 0.8], from: [0.49, 0.5, 1.0, -0.018, 0, 0], to: [0.52, 0.52, 1.14, 0.018, 0, 0.07], dur: 70, px: 0.5, pan: 0.06, light: [1.0, 0.62, 0.36], air: [{ ...leaves, n: 90 }], flow: 0.05, wind: 0.8, front: 4.8 }),
	voyage: s({ amb: ["sky", 1], from: [0.48, 0.53, 1.0, -0.02, 0, 0], to: [0.53, 0.45, 1.09, 0.02, 0, 0.03], dur: 60, px: 0.62, pan: 0.14, stars: 1.1, air: [{ kind: "motes", n: 120 }], trails: "ships", trailN: 26 }),
	cage: s({ amb: ["spring", 0.55], from: [0.5, 0.5, 1.0, 0, 0, 0], to: [0.5, 0.48, 1.09, 0, 0, 0.03], light: [1.05, 0.98, 1.0], exp: 1.25, keyC: [1.08, 1.02, 0.95], sky: [1.05, 1.12, 1.2], air: [{ ...petals, n: 260 }, cars(150)], shade: 0, flow: 0, wind: 0.35, speed: 0.6 }),
	castle: s({ amb: ["sky", 0.9], from: [0.48, 0.5, 1.0, -0.018, 0, 0], to: [0.52, 0.5, 1.06, 0.018, 0, 0.07], px: 0.5, flow: 0.03 }),
	collapse: s({ amb: ["fire", 1], from: [0.51, 0.5, 1.05, -0.007, 0, 0], to: [0.49, 0.48, 1.0, 0.007, 0, -0.01], px: 0.6, air: [{ kind: "ash", n: 620 }], flow: 0.05, flick: 3.2, mist: 0.3, mistC: [0.3, 0.22, 0.17], mistH: [240, 60, 260] }),
	lantern: s({ amb: ["night", 1], from: [0.49, 0.54, 1.0, -0.013, 0, 0], to: [0.51, 0.51, 1.06, 0.013, 0, 0.05], px: 0.45, stars: 1, light: [0.4, 0.28, 0.18], air: [flies(110), { kind: "motes", n: 120 }], flick: 1.6, wind: 0.7 }),
	sleep: s({ from: [0.49, 0.53, 1.0, -0.016, 0, 0], to: [0.51, 0.52, 1.06, 0.016, 0, 0.05], px: 0.35, pan: 0.1, exp: 1.12, fill: [1.3, 1.3, 1.3], light: [1.05, 0.85, 0.62], air: [{ ...leaves, n: 90 }], speed: 0, wind: 0 }),
	lasthouse: s({ amb: ["autumn", 0.7], from: [0.495, 0.55, 1.07, -0.013, 0, 0.03], to: [0.505, 0.54, 1.0, 0.013, 0, 0], px: 0.38, exp: 1.2, fill: [0.86, 0.94, 1.12], pracC: [1.2, 0.86, 0.54], light: [0.5, 0.36, 0.24], air: [{ ...leaves, n: 90 }], wind: 0.7 }),
	ruin: s({ amb: ["spring", 0.35], from: [0.485, 0.52, 1.0, -0.018, 0, 0], to: [0.515, 0.51, 1.07, 0.018, 0, 0.05], px: 0.44, pan: 0.08, light: [0.9, 0.8, 0.62], air: [{ kind: "motes", n: 160, amt: 0.5 }], exp: 1.72, keyC: [1.7, 1.48, 1.14], fill: [0.88, 0.94, 0.98], mist: 0.8, mistC: [0.66, 0.64, 0.54], mistH: [0, 5, 44], flow: 0.03, wind: 0.8 }),
	l2026: s({ amb: ["room", 1], from: [0.49, 0.57, 1.0, -0.016, 0, 0], to: [0.51, 0.55, 1.05, 0.016, 0, 0.05], px: 0.36, pan: 0.12, exp: 1.3, light: [0.3, 0.34, 0.44], air: [snow], front: 3 }),
	ltoday: s({ amb: ["room", 1], from: [0.49, 0.57, 1.0, -0.016, 0, 0], to: [0.51, 0.56, 1.03, 0.016, 0, 0.03], px: 0.44, pan: 0.14, flow: 0.05, light: [0.6, 0.6, 0.66], air: [], front: 3 }),
};

const alias = (k: string) => (SHOTS[k] ? k : k.replace(/[fr]$/, ""));
export const shotOf = (key: string): Shot => SHOTS[alias(key)] ?? BASE;
export const isValley = (key: string) => /^v\d{4}/.test(key);
