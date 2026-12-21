type Tween = { t0: number; dur: number; from: number; to: number; set: (v: number) => void; ease: (x: number) => number; done: () => void };
type Waiter = { at: number; done: () => void };
type Ticker = (t: number, dt: number) => void;

let time = 0;
let tweens: Tween[] = [];
let waiters: Waiter[] = [];
const tickers = new Set<Ticker>();

export const now = () => time;
export const smooth = (x: number) => x * x * (3 - 2 * x);
export const easeOut = (x: number) => 1 - (1 - x) ** 3;
export const easeIn = (x: number) => x * x * x;
export const easeInOut = (x: number) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2);
export const linear = (x: number) => x;
export const clamp01 = (x: number) => Math.min(1, Math.max(0, x));

export function tween(set: (v: number) => void, from: number, to: number, ms: number, ease: (x: number) => number = smooth): Promise<void> {
	if (ms <= 0) {
		set(to);
		return Promise.resolve();
	}
	set(from);
	return new Promise((done) => tweens.push({ t0: time, dur: ms, from, to, set, ease, done }));
}

export function wait(ms: number): Promise<void> {
	if (ms <= 0) return Promise.resolve();
	return new Promise((done) => waiters.push({ at: time + ms, done }));
}

export function onTick(fn: Ticker): () => void {
	tickers.add(fn);
	return () => tickers.delete(fn);
}

export function step(dt: number) {
	time += dt;
	const live: Tween[] = [];
	const finished: Tween[] = [];
	for (const tw of tweens) {
		const x = clamp01((time - tw.t0) / tw.dur);
		tw.set(tw.from + (tw.to - tw.from) * tw.ease(x));
		(x >= 1 ? finished : live).push(tw);
	}
	tweens = live;
	for (const tw of finished) tw.done();
	const ready = waiters.filter((w) => w.at <= time);
	waiters = waiters.filter((w) => w.at > time);
	for (const w of ready) w.done();
	for (const fn of tickers) fn(time, dt);
}
