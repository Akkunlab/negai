import type { SfxName } from "../sound";
import type { WorldKey } from "../story";
import type { Fx, Fxg } from "./stage";

export type Ctx = { f: boolean; share: boolean };
export type Cue = { scene?: string; sec?: number; fx?: [Fx, number, number][]; g?: [Fxg, number, number][]; hold?: number; sfx?: SfxName; amb?: [gain: number, ms: number] };

export const valley = (year: number, f: boolean) => (year <= 2026 ? "v2026" : `v${year}${f ? "f" : "r"}`);
const side = (k: string, c: Ctx) => `${k}${c.f ? "f" : "r"}`;

const CUES: Record<string, (c: Ctx) => Cue> = {
	"1:0": () => ({ scene: "l2026", sec: 2.4 }),
	"1:4": () => ({ scene: "v2026", sec: 2.0 }),
	"1:6": () => ({ scene: "l2026", sec: 2.0 }),
	"1:after1:0": () => ({ scene: "v2026", sec: 2.2 }),
	"2:rel0:0": () => ({ scene: "r2027", sec: 2.6 }),
	"2:rel1:0": () => ({ scene: "f2027", sec: 2.6 }),
	"3:1": () => ({ scene: "c2029", sec: 2.4 }),
	"3:2": () => ({ scene: "h2029", sec: 2.4 }),
	"3:4": () => ({ scene: "c2029", sec: 2.4 }),
	"3:choice": (c) => ({ scene: side("v2029", c), sec: 2.0 }),
	"3:after0:0": () => ({ scene: "c2029", sec: 2.4 }),
	"3:after1:0": () => ({ fx: [["prac", 2.4, 3500], ["day", 0.5, 4200]] }),
	"4:0": (c) => ({ scene: side("e2031", c), sec: 2.6 }),
	"4:after1:0": () => ({ scene: "n2031", sec: 3.4 }),
	"5:after0:1": () => ({ scene: "k2036", sec: 3.2 }),
	"5:after0:2": () => ({ scene: "k2036", sec: 3.2 }),
	"5:after1:1": () => ({ scene: "e2036", sec: 2.8 }),
	"5:after1:2": () => ({ scene: "e2036", sec: 2.8 }),
	"6:1": () => ({ sfx: "shimmer", fx: [["line", 1, 4200], ["mist", 0.35, 3000], ["fill", 0.72, 3000], ["key", 0.72, 3000]] }),
	"6:after0:0": () => ({ scene: "v2046n", sec: 3.6 }),
	"6:after1:0": () => ({ fx: [["line", 0, 2200], ["key", 1, 2000], ["fill", 1, 2000], ["day", 0, 5200], ["prac", 2.1, 5200], ["mist", 0.7, 4000]] }),
	"7:0": () => ({ fx: [["met", 0.42, 3800]] }),
	"7:1": () => ({ fx: [["met", 0.8, 5000]] }),
	"8:1": () => ({ sfx: "gust", fx: [["wind", 3.6, 1600], ["prac", 1.35, 2600]] }),
	"8:2": () => ({ amb: [0.22, 1500], fx: [["wind", 0.12, 1500]] }),
	"8:after0:0": () => ({ fx: [["wind", 0.35, 3000]], g: [["dull", 0.35, 5000]] }),
	"8:after1:0": () => ({ sfx: "gust", amb: [0.9, 2500], fx: [["wind", 2.8, 4200]] }),
	"9:1": (c) => ({ scene: side("e2100", c), sec: 3.2 }),
	"9:after0:1": () => ({ amb: [0.2, 9000], fx: [["exp", 0.34, 9000], ["wind", 0.1, 6000]], g: [["dull", 0.55, 9000]] }),
	"9:after1:2": () => ({ amb: [0.3, 9000], fx: [["exp", 0.42, 9000], ["wind", 0.1, 6000]], g: [["dull", 0.4, 9000]] }),
	"10:2": () => ({ scene: "mirror", sec: 4.2, hold: 1500 }),
};

export const cue = (id: string, c: Ctx): Cue | null => CUES[id]?.(c) ?? null;

export function scenesFor(n: number, c: Ctx): string[] {
	const out: string[] = [];
	for (const [id, f] of Object.entries(CUES)) {
		const [st, at] = id.split(":");
		if (Number(st) !== n) continue;
		if (n === 3 && (at === "1" && !c.f || at === "2" && c.f)) continue;
		const s = f(c).scene;
		if (s && !out.includes(s)) out.push(s);
	}
	return out;
}

export const ENDING: Record<WorldKey, Cue> = {
	voyage: { g: [["dream", 0.7, 5000]] },
	cage: { g: [["dream", 0.35, 5000]] },
	castle: { g: [["dream", 0.3, 5000]] },
	collapse: { fx: [["prac", 1.3, 4000]] },
	lantern: { g: [["dream", 0.45, 5000]] },
	sleep: { g: [["dream", 0.2, 5000]] },
	lasthouse: {},
	ruin: { g: [["dull", 0.25, 6000]] },
};
