import { model } from "../node_modules/budoux/module/data/models/ja.js";
import { Parser } from "../node_modules/budoux/module/parser.js";
import { EN } from "./lang";

const parser = new Parser(model);

const JA = "\\p{Script=Han}\\p{Script=Hiragana}\\p{Script=Katakana}ー々、。「」『』（）！？…";
const SEP = new RegExp(`([${JA}])([ 　]+)|([ 　]+)(?=[${JA}])|(　+)`, "gu");
const CLOSE = /^[、。，．！？!?）」』】〕〉》…‥]+/;
const OPEN = /[「『（【〔〈《]+$/;

export type Chunk = { phrases: string[]; sep: string; box: boolean };

export const isWords = (text: string) => EN && !/[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}]/u.test(text);

function tidy(ps: string[]): string[] {
	const out: string[] = [];
	let carry = "";
	for (let p of ps) {
		p = carry + p;
		carry = "";
		const c = out.length ? p.match(CLOSE) : null;
		if (c) {
			out[out.length - 1] += c[0];
			p = p.slice(c[0].length);
		}
		const o = p.match(OPEN);
		if (o && o[0] !== p) {
			carry = o[0];
			p = p.slice(0, -o[0].length);
		}
		if (p) out.push(p);
	}
	if (carry) out.push(carry);
	return out.flatMap((p) => (p.match(/[^/]*\/|[^/]+/g) ?? []));
}

export function chunks(text: string): Chunk[] {
	if (isWords(text)) return (text.match(/\S+\s*/g) ?? []).map((w) => ({ phrases: [w.trimEnd()], sep: w.slice(w.trimEnd().length), box: false }));
	const parts = text.replace(SEP, (_, ja = "", a, b, c) => `${ja}\0${a ?? b ?? c}\0`).split("\0");
	const out: Chunk[] = [];
	if (parts.length > 1) {
		let acc = "";
		for (let i = 0; i < parts.length; i += 2) {
			const sep = parts[i + 1] ?? "";
			acc += parts[i];
			if ([...parts[i]].length <= 2 && i + 2 < parts.length) {
				acc += sep;
				continue;
			}
			if (acc) out.push({ phrases: tidy(parser.parse(acc)), sep, box: true });
			acc = "";
		}
		return out;
	}
	const clauses = text.match(/.*?[、。！？](?![、。！？」』）])|.+/gs) ?? [];
	for (const c of clauses) out.push({ phrases: tidy(parser.parse(c)), sep: "", box: clauses.length > 1 });
	return out;
}

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

export function phraseHtml(text: string): string {
	if (isWords(text)) return /[.?!]$/.test(text) ? text.replace(/[^,]+,?/g, (c) => `<span class="ph">${esc(c.trim())}</span> `) : esc(text);
	return chunks(text)
		.map((c) => {
			const inner = c.phrases.map(esc).join("<wbr>");
			return (c.box ? `<span class="ph">${inner}</span>` : inner) + (c.sep ? esc(c.sep) : "<wbr>");
		})
		.join("");
}

const SOFT = /[、。！？…」』）]$/;

export function breakCost(phrase: string, last: boolean, headline: boolean): number {
	if (last || SOFT.test(phrase)) return 0;
	return (headline ? 3 : 0) + (phrase.endsWith("の") ? 4 : 1.2);
}

const WEAK = /^[\p{Pi}(]?(an?|the|this|that|these|those|no|not|every|each|another|of|to|in|on|at|by|for|from|with|into|and|or|but|as|if|than|when|who|my|your|our|their|his|her|its|i|you|we|he|she|it|they|is|are|was|were|be|have|has|had|can|can\u2019t|will|would|could)$/iu;

export function wordCost(word: string): number {
	if (/[.!?…][\p{Pf})]*$/u.test(word)) return 0;
	if (/[,;:\p{Pd}][\p{Pf})]*$/u.test(word)) return 0.3;
	return WEAK.test(word) ? 2.2 : 1.1;
}

export function breakLines(w: number[], gap: number[], cost: number[], W: number): number[] {
	const n = w.length;
	const best = new Array<number>(n + 1).fill(Number.POSITIVE_INFINITY);
	const from = new Array<number>(n + 1).fill(0);
	best[0] = 0;
	for (let j = 0; j < n; j++) {
		let width = 0;
		for (let i = j; i >= 0; i--) {
			width += w[i] + (i < j ? gap[i] : 0);
			const single = i === j;
			if (width > W + 0.5 && !single) break;
			const last = j === n - 1;
			const slack = Math.max(0, W - width) / W;
			let c = best[i] + 1 + (width > W + 0.5 ? 1000 : 0);
			if (!last) c += 3 * slack * slack + cost[j];
			else if (i > 0 && width < W * 0.35) c += 1;
			if (c < best[j + 1]) {
				best[j + 1] = c;
				from[j + 1] = i;
			}
		}
	}
	const out: number[] = [];
	for (let k = n; k > 0; k = from[k]) if (from[k] > 0) out.push(from[k] - 1);
	return out.reverse();
}
