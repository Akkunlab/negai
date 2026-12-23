import { now, wait } from "./anim";

type Track = { name: string; src: AudioBufferSourceNode; gain: GainNode };
type SfxFn = (c: BaseAudioContext, out: AudioNode, t: number, noise: AudioBuffer, arg: number) => number;
export type SfxName = "chime" | "tick" | "whoosh" | "tape" | "rumble" | "flash" | "impact" | "approach" | "shimmer" | "lapse" | "gust";
export type AmbName = "snow" | "spring" | "summer" | "eaves" | "autumn" | "night" | "city" | "sky" | "lake" | "fire" | "room";
type SfxFile = { file: string; rate: number; dur: number | null };

function sfxFile(name: SfxName, arg: number): SfxFile {
	switch (name) {
		case "chime":
			return { file: "chime", rate: arg, dur: null };
		case "whoosh":
			return { file: arg >= 0 ? "whoosh_up" : "whoosh_down", rate: 1, dur: Math.abs(arg) };
		case "lapse":
			return { file: arg >= 0 ? "lapse_up" : "lapse_down", rate: 1, dur: Math.abs(arg) };
		case "tape":
			return { file: "tape", rate: 1, dur: arg };
		case "rumble":
			return { file: "rumble", rate: 1, dur: null };
		case "flash":
			return { file: "shimmer", rate: 1, dur: null };
		default:
			return { file: name, rate: 1, dur: null };
	}
}

export const SFX_FILES = ["chime", "tick", "whoosh_up", "whoosh_down", "tape", "rumble", "shimmer", "impact", "approach", "lapse_up", "lapse_down", "gust"];
export type AudioEvent =
	| { t: number; kind: "bgm"; name: string | null; fade: number; loop: boolean }
	| { t: number; kind: "amb"; name: AmbName | null; gain: number; fade: number }
	| { t: number; kind: "voice"; id: string; dur: number }
	| { t: number; kind: "sfx"; name: SfxName; arg: number };

function env(g: GainNode, t: number, peak: number, a: number, r: number) {
	g.gain.setValueAtTime(0, t);
	g.gain.linearRampToValueAtTime(peak, t + a);
	g.gain.exponentialRampToValueAtTime(0.0001, t + a + r);
}

function noiseSrc(c: BaseAudioContext, noise: AudioBuffer): AudioBufferSourceNode {
	const n = c.createBufferSource();
	n.buffer = noise;
	n.loop = true;
	return n;
}

const SFX: Record<SfxName, SfxFn> = {
	chime: (c, out, t, _n, pitch) => {
		for (const [f, d, p] of [
			[880, 0, 0.16],
			[1318.5, 0.08, 0.11],
			[1760, 0.16, 0.07],
			[2637, 0.24, 0.04],
		] as const) {
			const o = c.createOscillator();
			o.type = "sine";
			o.frequency.value = f * pitch;
			const g = c.createGain();
			env(g, t + d, p, 0.008, 2.2);
			o.connect(g).connect(out);
			o.start(t + d);
			o.stop(t + d + 2.4);
		}
		return 2.8;
	},
	tick: (c, out, t) => {
		const o = c.createOscillator();
		o.type = "triangle";
		o.frequency.value = 2400;
		const g = c.createGain();
		env(g, t, 0.04, 0.002, 0.05);
		o.connect(g).connect(out);
		o.start(t);
		o.stop(t + 0.08);
		return 0.1;
	},
	whoosh: (c, out, t, noise, arg) => {
		const dur = Math.abs(arg);
		const rising = arg > 0;
		const n = noiseSrc(c, noise);
		const f = c.createBiquadFilter();
		f.type = "bandpass";
		f.Q.value = 1.2;
		f.frequency.setValueAtTime(rising ? 250 : 3200, t);
		f.frequency.exponentialRampToValueAtTime(rising ? 3400 : 220, t + dur);
		const g = c.createGain();
		g.gain.setValueAtTime(0, t);
		g.gain.linearRampToValueAtTime(0.32, t + dur * 0.65);
		g.gain.linearRampToValueAtTime(0, t + dur);
		n.connect(f).connect(g).connect(out);
		n.start(t);
		n.stop(t + dur + 0.05);
		return dur + 0.1;
	},
	tape: (c, out, t, noise, dur) => {
		const n = noiseSrc(c, noise);
		n.playbackRate.setValueAtTime(0.4, t);
		n.playbackRate.linearRampToValueAtTime(2.5, t + dur);
		const f = c.createBiquadFilter();
		f.type = "highpass";
		f.frequency.value = 1500;
		const g = c.createGain();
		g.gain.setValueAtTime(0, t);
		g.gain.linearRampToValueAtTime(0.1, t + 0.08);
		g.gain.linearRampToValueAtTime(0, t + dur);
		const o = c.createOscillator();
		o.type = "sawtooth";
		o.frequency.setValueAtTime(700, t);
		o.frequency.exponentialRampToValueAtTime(80, t + dur);
		const lp = c.createBiquadFilter();
		lp.type = "lowpass";
		lp.frequency.value = 1800;
		const og = c.createGain();
		og.gain.setValueAtTime(0.025, t);
		og.gain.linearRampToValueAtTime(0, t + dur);
		n.connect(f).connect(g).connect(out);
		o.connect(lp).connect(og).connect(out);
		n.start(t);
		n.stop(t + dur + 0.05);
		o.start(t);
		o.stop(t + dur + 0.05);
		return dur + 0.1;
	},
	rumble: (c, out, t, noise, dur) => {
		const n = noiseSrc(c, noise);
		n.playbackRate.value = 0.25;
		const f = c.createBiquadFilter();
		f.type = "lowpass";
		f.frequency.value = 140;
		const g = c.createGain();
		g.gain.setValueAtTime(0, t);
		g.gain.linearRampToValueAtTime(0.9, t + dur * 0.3);
		g.gain.linearRampToValueAtTime(0, t + dur);
		n.connect(f).connect(g).connect(out);
		n.start(t);
		n.stop(t + dur + 0.05);
		return dur + 0.1;
	},
	flash: (c, out, t, noise) => {
		const n = noiseSrc(c, noise);
		const f = c.createBiquadFilter();
		f.type = "lowpass";
		f.frequency.setValueAtTime(6000, t);
		f.frequency.exponentialRampToValueAtTime(200, t + 2.5);
		const g = c.createGain();
		env(g, t, 0.5, 0.01, 2.6);
		n.connect(f).connect(g).connect(out);
		n.start(t);
		n.stop(t + 2.8);
		const o = c.createOscillator();
		o.type = "sine";
		o.frequency.setValueAtTime(90, t);
		o.frequency.exponentialRampToValueAtTime(35, t + 2);
		const og = c.createGain();
		env(og, t, 0.6, 0.01, 2.2);
		o.connect(og).connect(out);
		o.start(t);
		o.stop(t + 2.4);
		return 3;
	},
	impact: (c, out, t, noise) => SFX.flash(c, out, t, noise, 1),
	approach: (c, out, t, noise) => SFX.whoosh(c, out, t, noise, 2.4),
	shimmer: (c, out, t, _n) => SFX.chime(c, out, t, _n, 0.75),
	lapse: (c, out, t, noise, arg) => SFX.whoosh(c, out, t, noise, arg),
	gust: (c, out, t, noise) => SFX.whoosh(c, out, t, noise, 3.6),
};

function playFile(c: BaseAudioContext, out: AudioNode, t: number, buf: AudioBuffer, f: SfxFile): number {
	const src = c.createBufferSource();
	src.buffer = buf;
	src.playbackRate.value = f.rate;
	const g = c.createGain();
	const full = buf.duration / f.rate;
	const dur = f.dur === null ? full : Math.min(full, f.dur);
	g.gain.setValueAtTime(1, t);
	if (dur < full) {
		g.gain.setValueAtTime(1, t + dur * 0.7);
		g.gain.linearRampToValueAtTime(0, t + dur);
	}
	src.connect(g).connect(out);
	src.start(t);
	src.stop(t + dur + 0.02);
	return dur + 0.05;
}

function makeNoise(c: BaseAudioContext): AudioBuffer {
	const len = c.sampleRate * 2;
	const b = c.createBuffer(1, len, c.sampleRate);
	const d = b.getChannelData(0);
	let s = 12345;
	for (let i = 0; i < len; i++) {
		s = (s * 1103515245 + 12345) >>> 0;
		d[i] = (s / 4294967296) * 2 - 1;
	}
	return b;
}

const AMB_LOOP = { start: 0.1, end: 28.1 };
const AMB_KEEP = 3;
const grab = (url: string) => fetch(url).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(String(r.status)))));
const EXT = new Audio().canPlayType('audio/ogg; codecs="vorbis"') ? "ogg" : "mp3";

export class Sound {
	ctx: AudioContext;
	master: GainNode;
	bgmBus: GainNode;
	sfxBus: GainNode;
	voiceBus: GainNode;
	current: Track | null = null;
	currentName: string | null = null;
	private tune = 0;
	air: Track | null = null;
	airName: AmbName | null = null;
	airGain = 0;
	airs: AmbName[] = [];
	files = new Map<string, Promise<ArrayBuffer>>();
	buffers = new Map<string, Promise<AudioBuffer | null>>();
	voiceNode: AudioBufferSourceNode | null = null;
	noise: AudioBuffer;
	verb: ConvolverNode;
	log: AudioEvent[] = [];

	constructor(readonly capture: boolean) {
		this.ctx = new AudioContext({ sampleRate: 48000 });
		this.master = this.ctx.createGain();
		this.master.connect(this.ctx.destination);
		this.bgmBus = this.ctx.createGain();
		this.sfxBus = this.ctx.createGain();
		this.voiceBus = this.ctx.createGain();
		this.bgmBus.gain.value = 0.8;
		this.sfxBus.gain.value = 0.55;
		for (const b of [this.bgmBus, this.sfxBus, this.voiceBus]) b.connect(this.master);
		this.noise = makeNoise(this.ctx);
		this.verb = this.ctx.createConvolver();
		this.verb.buffer = this.impulse(this.ctx, 2.4);
		const wet = this.ctx.createGain();
		wet.gain.value = 0.2;
		this.verb.connect(wet).connect(this.voiceBus);
	}

	resume() {
		if (this.capture || this.ctx.state === "running") return;
		const session = (navigator as Navigator & { audioSession?: { type: string } }).audioSession;
		if (session) session.type = "playback";
		void this.ctx.resume();
		const s = this.ctx.createBufferSource();
		s.buffer = this.ctx.createBuffer(1, 1, this.ctx.sampleRate);
		s.connect(this.ctx.destination);
		s.start();
	}

	fetchDecode(url: string): Promise<AudioBuffer> {
		return (this.files.get(url) ?? grab(url)).then((a) => this.ctx.decodeAudioData(a.slice(0)));
	}

	buffer(url: string): Promise<AudioBuffer | null> {
		let p = this.buffers.get(url);
		if (!p) {
			p = this.fetchDecode(url)
				.catch(() => (url.endsWith(".ogg") ? this.fetchDecode(url.replace(/\.ogg$/, ".mp3")) : Promise.reject(new Error("decode"))))
				.catch(() => null);
			this.buffers.set(url, p);
		}
		return p;
	}

	bgmUrl(name: string) {
		return `${import.meta.env.BASE_URL}audio/bgm/${name}.${EXT}`;
	}

	ambUrl(name: AmbName) {
		return `${import.meta.env.BASE_URL}audio/amb/${name}.${EXT}`;
	}

	sfxUrl(file: string) {
		return `${import.meta.env.BASE_URL}audio/sfx/${file}.${EXT}`;
	}

	voiceUrl(id: string) {
		return `${import.meta.env.BASE_URL}audio/voice/${id}.${EXT}`;
	}

	hold(urls: string[]): Promise<unknown> {
		return Promise.all(
			urls.map((u) => {
				if (!this.files.has(u)) this.files.set(u, grab(u));
				return this.files.get(u)?.catch(() => this.files.delete(u));
			}),
		);
	}

	preload(urls: string[]): Promise<unknown> {
		return Promise.all(urls.map((u) => this.buffer(u)));
	}

	async bgm(name: string | null, fade = 2.5, loop = true) {
		if (this.currentName === name) return;
		this.currentName = name;
		const n = ++this.tune;
		if (this.capture) {
			this.log.push({ t: now(), kind: "bgm", name, fade, loop });
			return;
		}
		const t0 = this.ctx.currentTime;
		const old = this.current;
		this.current = null;
		if (old) {
			old.gain.gain.cancelScheduledValues(t0);
			old.gain.gain.setValueAtTime(old.gain.gain.value, t0);
			old.gain.gain.linearRampToValueAtTime(0, t0 + fade);
			old.src.stop(t0 + fade + 0.1);
			this.buffers.delete(this.bgmUrl(old.name));
		}
		if (!name) return;
		const url = this.bgmUrl(name);
		const buf = await this.buffer(url);
		if (this.currentName !== name) this.buffers.delete(url);
		if (!buf || n !== this.tune) return;
		const src = this.ctx.createBufferSource();
		src.buffer = buf;
		src.loop = loop;
		const gain = this.ctx.createGain();
		gain.gain.value = 0;
		src.connect(gain).connect(this.bgmBus);
		const t = this.ctx.currentTime;
		gain.gain.linearRampToValueAtTime(1, t + fade);
		src.start(t);
		this.current = { name, src, gain };
	}

	private glide(g: GainNode, to: number, sec: number) {
		const t = this.ctx.currentTime;
		g.gain.cancelScheduledValues(t);
		g.gain.setValueAtTime(g.gain.value, t);
		g.gain.linearRampToValueAtTime(to, t + sec);
	}

	async amb(name: AmbName | null, gain = 1, fade = 2.5) {
		if (this.airName === name && this.airGain === gain) return;
		const same = this.airName === name;
		this.airName = name;
		this.airGain = gain;
		if (this.capture) {
			this.log.push({ t: now(), kind: "amb", name, gain, fade });
			return;
		}
		if (same) {
			if (this.air) this.glide(this.air.gain, gain, fade);
			return;
		}
		const old = this.air;
		this.air = null;
		if (old) {
			this.glide(old.gain, 0, fade);
			old.src.stop(this.ctx.currentTime + fade + 0.1);
		}
		if (!name) return;
		this.airs = [name, ...this.airs.filter((a) => a !== name)];
		for (const a of this.airs.splice(AMB_KEEP)) this.buffers.delete(this.ambUrl(a));
		const buf = await this.buffer(this.ambUrl(name));
		if (!buf || this.airName !== name || this.air) return;
		const src = this.ctx.createBufferSource();
		src.buffer = buf;
		src.loop = true;
		src.loopStart = AMB_LOOP.start;
		src.loopEnd = AMB_LOOP.end;
		const g = this.ctx.createGain();
		g.gain.value = 0;
		src.connect(g).connect(this.bgmBus);
		src.start(0, AMB_LOOP.start);
		this.air = { name, src, gain: g };
		this.glide(g, this.airGain, fade);
	}

	duck(on: boolean) {
		const t = this.ctx.currentTime;
		this.bgmBus.gain.cancelScheduledValues(t);
		this.bgmBus.gain.setValueAtTime(this.bgmBus.gain.value, t);
		this.bgmBus.gain.linearRampToValueAtTime(on ? 0.45 : 0.8, t + (on ? 0.25 : 1.2));
	}

	async voice(id: string): Promise<void> {
		const buf = await this.buffer(this.voiceUrl(id));
		if (!buf) return;
		if (this.capture) {
			this.log.push({ t: now(), kind: "voice", id, dur: buf.duration });
			return wait(buf.duration * 1000);
		}
		this.stopVoice();
		const src = this.ctx.createBufferSource();
		src.buffer = buf;
		src.connect(this.voiceBus);
		src.connect(this.verb);
		this.voiceNode = src;
		this.duck(true);
		src.onended = () => {
			if (this.voiceNode === src) {
				this.voiceNode = null;
				this.duck(false);
			}
		};
		src.start();
		return wait(buf.duration * 1000);
	}

	stopVoice() {
		const n = this.voiceNode;
		if (!n) return;
		this.voiceNode = null;
		n.stop();
		this.duck(false);
	}

	sfx(name: SfxName, arg = 1) {
		if (this.capture) {
			this.log.push({ t: now(), kind: "sfx", name, arg });
			return;
		}
		const f = sfxFile(name, arg);
		void this.buffer(this.sfxUrl(f.file)).then((buf) => {
			if (buf) playFile(this.ctx, this.sfxBus, this.ctx.currentTime, buf, f);
			else SFX[name](this.ctx, this.sfxBus, this.ctx.currentTime, this.noise, arg);
		});
	}

	impulse(c: BaseAudioContext, sec: number): AudioBuffer {
		const len = Math.floor(c.sampleRate * sec);
		const b = c.createBuffer(2, len, c.sampleRate);
		let s = 777;
		for (let ch = 0; ch < 2; ch++) {
			const d = b.getChannelData(ch);
			for (let i = 0; i < len; i++) {
				s = (s * 1103515245 + 12345) >>> 0;
				d[i] = ((s / 4294967296) * 2 - 1) * (1 - i / len) ** 3;
			}
		}
		return b;
	}

	async renderSfx(name: SfxName, arg: number): Promise<number[][]> {
		const f = sfxFile(name, arg);
		const raw = await fetch(this.sfxUrl(f.file))
			.then((r) => (r.ok ? r.arrayBuffer() : null))
			.catch(() => null);
		if (raw) {
			const probe = new OfflineAudioContext(2, 48000, 48000);
			const buf = await probe.decodeAudioData(raw);
			const len = Math.min(buf.duration / f.rate, f.dur ?? Number.POSITIVE_INFINITY) + 0.05;
			const c = new OfflineAudioContext(2, Math.ceil(48000 * len), 48000);
			const out = c.createGain();
			out.gain.value = 0.55;
			out.connect(c.destination);
			playFile(c, out, 0, buf, f);
			const r = await c.startRendering();
			return [Array.from(r.getChannelData(0)), Array.from(r.getChannelData(1))];
		}
		const probe = new OfflineAudioContext(2, 48000, 48000);
		const dur = SFX[name](probe, probe.destination, 0, makeNoise(probe), arg);
		const c = new OfflineAudioContext(2, Math.ceil(48000 * dur), 48000);
		const out = c.createGain();
		out.gain.value = 0.55;
		out.connect(c.destination);
		SFX[name](c, out, 0, makeNoise(c), arg);
		const r = await c.startRendering();
		return [Array.from(r.getChannelData(0)), Array.from(r.getChannelData(1))];
	}
}
