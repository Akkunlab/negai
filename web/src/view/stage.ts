import * as THREE from "three";
import { clamp01, linear, now, smooth, tween, wait } from "../anim";
import { grab, retry } from "../net";
import { AIR_F, AIR_V, COMP, DOWN, FINAL, FRONT, HERO_F, HERO_V, PLATE, QUAD, STAR_F, STAR_V, TRAIL_F, TRAIL_V, UP } from "./glsl";
import scenes from "./manifest.json";
import { type Air, type AirKind, isValley, type Shot, shotOf } from "./shots";

type Meta = {
	fov: number;
	pitch: number;
	az: number;
	zn: number;
	cam: [number, number, number];
	fn?: number;
	near?: number;
	neo?: number;
	b?: 1;
	s?: 1;
	cloud?: 1;
	water?: 1;
	line?: 1;
	wz?: number;
	stars?: string;
};
type TexKey = "a" | "b" | "k" | "m" | "s" | "f" | "g";
type Plate = { key: string; meta: Meta; shot: Shot; tex: Partial<Record<TexKey, THREE.Texture>>; used: number };
type U = Record<string, THREE.IUniform>;

const VILLAGE = 237;
const LIVE = ["key", "fill", "prac", "sky", "day", "shade", "flow", "mist", "wind", "flick", "half", "line", "met", "metLit", "metX", "metY", "metTail", "ember", "burst", "air", "front", "exp", "zoom", "ax", "ay", "heroX", "heroY", "heroZ", "heroS", "heroA", "ink"] as const;
export type Fx = (typeof LIVE)[number];
const GLOBAL = ["fade", "white", "rewind", "shake", "warm", "dream", "dull", "rush"] as const;
export type Fxg = (typeof GLOBAL)[number];

const KIND: Record<AirKind, number> = { snow: 0, petals: 1, leaves: 2, fireflies: 3, lanterns: 4, motes: 5, ash: 6, cars: 7, drones: 7.2, traffic: 8 };
const NIGHT: Record<string, { lst: number; az0: number }> = {
	night_spring: { lst: 16.3, az0: 137 },
	night_winter: { lst: 4.6, az0: 137 },
	night_summer: { lst: 19.2, az0: 137 },
	night_voyage: { lst: 16.3, az0: 165 },
	night_mirror: { lst: 14.7, az0: 137 },
};
const SEEDS = 3000;
const RAD = Math.PI / 180;
export const coarse = matchMedia("(pointer: coarse)").matches;
const KEEP = coarse ? 5 : 9;
const PLATE_W = coarse ? 1920 : 2560;

function rng(seed: number) {
	let a = seed >>> 0;
	return () => {
		a = (a + 0x6d2b79f5) >>> 0;
		let t = a;
		t = Math.imul(t ^ (t >>> 15), t | 1);
		t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

const rank = (x: number[], k: number) => [...x].sort((a, b) => a - b)[Math.floor(x.length * k)];

async function picture(blob: Blob): Promise<HTMLImageElement> {
	const url = URL.createObjectURL(blob);
	const img = new Image();
	img.src = url;
	await img.decode().finally(() => URL.revokeObjectURL(url));
	return img;
}

function pixel(v: number): THREE.DataTexture {
	const t = new THREE.DataTexture(new Uint8Array([v, v, v, 255]), 1, 1);
	t.needsUpdate = true;
	return t;
}

function noiseTex(): THREE.DataTexture {
	const r = rng(7);
	const d = new Uint8Array(256 * 256 * 4);
	for (let i = 0; i < d.length; i++) d[i] = r() * 256;
	const t = new THREE.DataTexture(d, 256, 256);
	t.wrapS = t.wrapT = THREE.RepeatWrapping;
	t.minFilter = t.magFilter = THREE.LinearFilter;
	t.needsUpdate = true;
	return t;
}

function mat(vs: string, fs: string, uniforms: U, blend?: "over" | "add", defines: Record<string, number> = {}): THREE.RawShaderMaterial {
	const m = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: vs, fragmentShader: fs, uniforms, defines, depthTest: false, depthWrite: false });
	if (blend) {
		m.blending = THREE.CustomBlending;
		m.blendSrc = THREE.OneFactor;
		m.blendDst = blend === "add" ? THREE.OneFactor : THREE.OneMinusSrcAlphaFactor;
		m.blendSrcAlpha = THREE.ZeroFactor;
		m.blendDstAlpha = THREE.OneFactor;
		m.transparent = true;
	} else m.blending = THREE.NoBlending;
	return m;
}

const quad = new THREE.PlaneGeometry(2, 2);
const camera = new THREE.Camera();

function seedPoints(): THREE.BufferGeometry {
	const r = rng(42);
	const a = new Float32Array(SEEDS * 4);
	for (let i = 0; i < a.length; i++) a[i] = r();
	const g = new THREE.BufferGeometry();
	g.setAttribute("seed", new THREE.BufferAttribute(a, 4));
	g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(SEEDS * 3), 3));
	return g;
}

function trailStrip(n: number): THREE.InstancedBufferGeometry {
	const r = rng(9);
	const seg = 40;
	const g = new THREE.InstancedBufferGeometry();
	const strip = new Float32Array((seg + 1) * 4);
	const idx: number[] = [];
	for (let i = 0; i <= seg; i++) {
		strip.set([i / seg, -1, i / seg, 1], i * 4);
		if (i < seg) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
	}
	g.setAttribute("strip", new THREE.BufferAttribute(strip, 2));
	g.setAttribute("position", new THREE.BufferAttribute(new Float32Array((seg + 1) * 6), 3));
	g.setIndex(idx);
	const s = new Float32Array(n * 4);
	for (let i = 0; i < s.length; i++) s[i] = r();
	g.setAttribute("seed", new THREE.InstancedBufferAttribute(s, 4));
	return g;
}

const AIRS = 4;

class Slot {
	scene = new THREE.Scene();
	rt: THREE.WebGLRenderTarget;
	plate: Plate | null = null;
	fx = {} as Record<Fx, number>;
	mark: Partial<Record<Fx, number>> = {};
	born = 0;
	mid = [0.5, 0];
	airT = 0;
	gust = 0;
	windT = 0;
	flowT = 0;
	view: U;
	plateU: U;
	frontU: U;
	starU: U;
	trailU: U;
	airU: U[] = [];
	front: THREE.Mesh;
	hero: THREE.Mesh[] = [];
	heroU: U[] = [];
	stars: THREE.Points;
	trail: THREE.Mesh;
	airs: THREE.Points[] = [];

	constructor(noise: THREE.Texture, seeds: THREE.BufferGeometry, starG: THREE.BufferGeometry, readonly lit: { value: number }) {
		this.rt = target(4, 4);
		const v3 = () => ({ value: new THREE.Vector3(1, 1, 1) });
		const v2 = () => ({ value: new THREE.Vector2(1, 1) });
		const f = (x = 0) => ({ value: x });
		const dark = pixel(0);
		this.view = {
			uR: { value: new THREE.Matrix3() }, uT: { value: new THREE.Vector3() }, uTan: v2(), uPT: v2(), uTime: f(), tN: { value: noise },
			tK: { value: dark }, tM: { value: dark }, uCam: { value: new THREE.Vector4() }, uZn: f(1), uLod: f(), uH: f(1), uPx: f(1), uAirT: f(),
		};
		this.plateU = {
			...this.view, tA: { value: dark }, tB: { value: dark }, tS: { value: dark },
			uKeyC: v3(), uFillC: v3(), uSkyC: v3(), uPracC: v3(), uMistC: v3(), uMetC: { value: new THREE.Vector3(1.0, 0.72, 0.5) },
			uHasB: f(), uHasS: f(), uVol: f(), uWater: f(), uGrow: f(), uRise: f(1), uShade: f(), uShadeT: f(), uFlow: f(), uFlowT: f(),
			uMist: f(), uMistZ: f(), uMistH: f(1), uMistD: f(1), uMistT: f(), uThin: f(), uWind: f(), uWindT: f(), uFlick: f(), uHalf: f(), uLine: f(), uMetL: f(), uEmber: f(),
			uMet: { value: new THREE.Vector4() }, uMetDir: { value: new THREE.Vector2(0.86, -0.51) },
		};
		this.frontU = { ...this.view, tF: { value: dark }, tG: { value: dark }, uFrontC: v3(), uFn: f(1), uWave: f(0), uFlat: f(0) };
		this.starU = { ...this.view, uLst: f(), uAz0: f(), uAz: f(), uGain: f(1) };
		this.trailU = { ...this.view, uMode: f(), uAmt: f(1), uFrom: v3() };
		const add = (o: THREE.Mesh | THREE.Points, order: number) => {
			o.frustumCulled = false;
			o.renderOrder = order;
			this.scene.add(o);
			return o;
		};
		add(new THREE.Mesh(quad, mat(QUAD, PLATE, this.plateU, undefined, { STEPS: 14, SOFT: 1 })), 0);
		this.stars = add(new THREE.Points(starG, mat(STAR_V, STAR_F, this.starU, "add")), 1) as THREE.Points;
		this.trail = add(new THREE.Mesh(trailStrip(30), mat(TRAIL_V, TRAIL_F, this.trailU, "add")), 2) as THREE.Mesh;
		for (let i = 0; i < AIRS * 2; i++) {
			const u: U = { ...this.view, uKind: f(), uGust: f(), uAmt: f(1), uReflect: f(i < AIRS ? 1 : 0), uWz: f(), uBurst: f(1), uFront: f(), uLight: v3() };
			this.airU.push(u);
			const g = seeds.clone();
			const p = add(new THREE.Points(g, mat(AIR_V, AIR_F, u, "over")), 3 + i) as THREE.Points;
			this.airs.push(p);
		}
		for (const flip of [1, 0]) {
			const u: U = { ...this.view, uHero: { value: new THREE.Vector4() }, uFlip: f(flip), uWz: f(), uHeroA: f(), uInk: f(1), tW: { value: dark } };
			this.heroU.push(u);
			const m = add(new THREE.Mesh(quad, mat(HERO_V, HERO_F, u, "over")), 30 - flip) as THREE.Mesh;
			m.visible = false;
			this.hero.push(m);
		}
		this.front = add(new THREE.Mesh(quad, mat(QUAD, FRONT, this.frontU, "over", { STEPS: 14 })), 40) as THREE.Mesh;
	}

	bind(p: Plate) {
		const { tex } = p;
		this.plate = p;
		this.view.tM.value = tex.m;
		this.view.tK.value = tex.k ?? WHITE;
		const u = this.plateU;
		u.tA.value = tex.a;
		u.tB.value = tex.b ?? BLACK;
		u.tS.value = tex.s ?? BLACK;
		u.uHasB.value = tex.b ? 1 : 0;
		u.uHasS.value = tex.s ? 1 : 0;
		this.front.visible = Boolean(tex.f && tex.g);
		if (this.front.visible) {
			this.frontU.tF.value = tex.f;
			this.frontU.tG.value = tex.g;
			this.frontU.uFn.value = p.meta.fn ?? 1;
		}
	}

	set(p: Plate) {
		const { meta: m, shot: s } = p;
		this.bind(p);
		this.mark = {};
		this.born = now();
		this.mid = [s.px, s.pan];
		this.airT = 40 + (p.key.length * 7.3) % 20;
		this.gust = this.windT = 0;
		this.flowT = 0;
		this.fx = {
			key: 1, fill: 1, prac: 1, sky: 1, day: 1, shade: s.shade, flow: s.flow, mist: s.mist, wind: s.wind, flick: s.flick, half: 0, line: 0,
			met: 0, metLit: 0, metX: 0.8, metY: 0.12, metTail: 0, ember: 0, burst: 1, air: 1, front: 1, exp: s.exp, zoom: 0,
			ax: 0, ay: 0, heroX: 0, heroY: 5, heroZ: 0, heroS: 0.5, heroA: 0, ink: 1,
		};
		const v = this.view;
		const tx = Math.tan((m.fov / 2) * RAD);
		(v.uPT.value as THREE.Vector2).set(tx, tx / 1.6);
		(v.uCam.value as THREE.Vector4).set(m.cam[0], m.cam[1], m.cam[2], m.pitch * RAD);
		v.uZn.value = m.zn;
		const u = this.plateU;
		u.uVol.value = m.cloud ? 1 : 0;
		u.uWater.value = m.water ? 1 : 0;
		u.uGrow.value = /^v\d/.test(p.key) ? 1 : 0;
		u.uRise.value = 1;
		(u.uMistC.value as THREE.Vector3).set(...s.mistC);
		u.uMistZ.value = s.mistH[0] || (m.wz ?? m.cam[2] - 1.6);
		u.uMistH.value = s.mistH[1];
		u.uMistD.value = s.mistH[2];
		const n = m.stars ? NIGHT[m.stars] : undefined;
		this.stars.visible = Boolean(n && s.stars > 0);
		if (n) {
			this.starU.uLst.value = (n.lst / 24) * Math.PI * 2;
			this.starU.uAz0.value = n.az0 * RAD;
			this.starU.uAz.value = m.az * RAD;
			this.starU.uGain.value = s.stars;
		}
		this.trail.visible = Boolean(s.trails);
		if (s.trails) {
			this.trailU.uMode.value = s.trails === "ships" ? 0 : 1;
			(this.trailU.uFrom.value as THREE.Vector3).set(1500, 6400, 640);
			(this.trail.geometry as THREE.InstancedBufferGeometry).instanceCount = s.trailN;
		}
		this.setAir(s.air);
	}

	setAir(list: Air[]) {
		const p = this.plate;
		if (!p) return;
		for (let i = 0; i < AIRS; i++) {
			const a = list[i];
			for (const j of [i, i + AIRS]) {
				const mesh = this.airs[j];
				mesh.visible = Boolean(a) && (j >= AIRS || Boolean(a?.reflect));
				if (!a) continue;
				mesh.geometry.setDrawRange(0, Math.round(a.n * (coarse && a.n > 600 ? 0.6 : 1)));
				const u = this.airU[j];
				u.uKind.value = KIND[a.kind];
				u.uAmt.value = a.amt ?? 1;
				u.uWz.value = p.meta.wz ?? (isValley(p.key) ? VILLAGE : p.meta.cam[2] - 1.7);
				u.uFront.value = p.shot.front;
				(u.uLight.value as THREE.Vector3).set(...p.shot.light);
			}
		}
	}

	update(dt: number, t: number, w: number, h: number, px: number, mouse: THREE.Vector2, shake: number, rush: number) {
		const p = this.plate;
		if (!p) return;
		const { meta: m, shot: s } = p;
		const f = this.fx;
		const el = (now() - this.born) / 1000;
		this.airT += dt * s.speed * (1 + rush * 2);
		this.gust += dt * (f.wind - s.wind) * 1.6;
		this.windT += dt * (0.4 + f.wind * 0.8);
		this.flowT += dt * (1 / 46 + rush * 0.42);
		const k = 0.5 - 0.5 * Math.cos(Math.PI * (el / s.dur + 0.12));
		const c = s.from.map((a, i) => a + (s.to[i] - a) * k);
		const v = this.view;
		const pt = v.uPT.value as THREE.Vector2;
		const asp = w / h;
		const near = Math.min(m.zn, m.fn ?? m.zn);
		const unit = s.unit ?? near;
		const shift = ((Math.max(Math.abs(s.from[3]), Math.abs(s.to[3])) + 0.012) * unit) / (2 * pt.x * near);
		const room = 1.012 / (1 - 2 * Math.min(shift, 0.2));
		const zoom = Math.max(1.035, asp > 1.2 ? room : 1.02) * c[2] * (1 + f.zoom);
		let ty = pt.y / zoom;
		let tx = ty * asp;
		if (tx > pt.x / zoom) {
			tx = pt.x / zoom;
			ty = tx / asp;
		}
		const hx = tx / (2 * pt.x);
		const hy = ty / (2 * pt.y);
		const tall = clamp01((1.15 - asp) / 0.5);
		const hand = (a: number, b: number) => Math.sin(t * a) * 0.6 + Math.sin(t * b + 1.3) * 0.4;
		const sk = shake * 0.006;
		let cx = c[0] + (this.mid[0] + this.mid[1] * Math.sin((el * Math.PI * 2) / 84 + 0.4) - c[0]) * tall;
		let cy = c[1];
		cx += f.ax + mouse.x * 0.007 + hand(0.41, 0.93) * 0.0009 + hand(29, 41) * sk;
		cy += f.ay - mouse.y * 0.005 + hand(0.37, 0.81) * 0.0008 + hand(33, 47) * sk;
		const lim = (x: number, e: number) => (e >= 0.497 ? 0.5 : Math.min(1 - e - 0.003, Math.max(e + 0.003, x)));
		cx = lim(cx, hx + shift);
		cy = lim(cy, hy + 0.004);
		const yaw = Math.atan((cx - 0.5) * 2 * pt.x);
		const pit = Math.atan((0.5 - cy) * 2 * pt.y);
		const rol = hand(0.23, 0.57) * 0.0011 + hand(23, 37) * sk * 0.5;
		const [cw, sw, cp, sp, cr, sr] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pit), Math.sin(pit), Math.cos(rol), Math.sin(rol)];
		(v.uR.value as THREE.Matrix3).set(
			cw * cr - sw * sp * sr, -cw * sr - sw * sp * cr, sw * cp,
			cp * sr, cp * cr, sp,
			-sw * cr - cw * sp * sr, sw * sr - cw * sp * cr, cw * cp,
		);
		const r = (v.uR.value as THREE.Matrix3).elements;
		let over = 0.99;
		for (const [x, y] of [[tx, ty], [-tx, ty], [tx, -ty], [-tx, -ty]]) over = Math.max(over, Math.abs((r[1] * x + r[4] * y + r[7]) / (r[2] * x + r[5] * y + r[8])) / pt.y);
		(v.uTan.value as THREE.Vector2).set(tx, ty).multiplyScalar(0.99 / over);
		(v.uT.value as THREE.Vector3).set((c[3] + mouse.x * 0.012) * unit, (c[4] + mouse.y * 0.005) * unit, c[5] * unit);
		v.uTime.value = t;
		v.uLod.value = Math.max(0, Math.log2((PLATE_W * 2 * hx) / w) - 0.4);
		v.uH.value = h;
		v.uPx.value = px;
		v.uAirT.value = this.airT;
		const u = this.plateU;
		const d = f.day;
		const e = f.exp;
		const mixc = (a: number, b: number) => a + (b - a) * d;
		(u.uKeyC.value as THREE.Vector3).set(s.keyC[0] * mixc(0.035, 1), s.keyC[1] * mixc(0.05, 1), s.keyC[2] * mixc(0.095, 1)).multiplyScalar(s.key * f.key * e);
		(u.uFillC.value as THREE.Vector3).set(s.fill[0] * mixc(0.1, 1), s.fill[1] * mixc(0.14, 1), s.fill[2] * mixc(0.25, 1)).multiplyScalar(f.fill * e);
		(u.uSkyC.value as THREE.Vector3).set(s.sky[0] * mixc(0.05, 1), s.sky[1] * mixc(0.075, 1), s.sky[2] * mixc(0.16, 1)).multiplyScalar(f.sky * e);
		(u.uPracC.value as THREE.Vector3).fromArray(s.pracC).multiplyScalar(s.prac * f.prac * e * mixc(1.7, 1));
		if (m.near) (this.frontU.uFrontC.value as THREE.Vector3).addVectors(u.uKeyC.value, u.uFillC.value).multiplyScalar(0.5 * f.front);
		else (this.frontU.uFrontC.value as THREE.Vector3).setScalar(f.front * e * mixc(0.16, 1));
		this.frontU.uWave.value = m.near ? f.wind : 0;
		this.frontU.uFlat.value = m.near ? 0.7 : 0;
		(u.uMistC.value as THREE.Vector3).set(...s.mistC).multiplyScalar(e * mixc(0.16, 1) * (0.35 + 0.65 * f.fill));
		u.uShade.value = f.shade;
		u.uShadeT.value = (el * 0.01 + this.flowT * 0.32) % 200;
		u.uFlow.value = f.flow + rush * 0.22 * (s.flow > 0 ? 1 : 0);
		u.uFlowT.value = this.flowT;
		u.uMist.value = f.mist;
		u.uMistT.value = this.windT;
		u.uThin.value = m.neo ? 0.0044 : 0.0105;
		u.uWind.value = f.wind * (s.speed > 0 ? 1 : 0);
		u.uWindT.value = this.windT;
		u.uFlick.value = f.flick;
		u.uHalf.value = f.half;
		u.uLine.value = m.line ? f.line : 0;
		u.uMetL.value = f.metLit;
		u.uEmber.value = f.ember;
		(u.uMet.value as THREE.Vector4).set(f.metX, f.metY, f.met, f.metTail);
		this.starU.uGain.value = s.stars * e * f.sky * d * this.lit.value;
		this.trailU.uAmt.value = e * f.air;
		for (const [i, h] of this.hero.entries()) {
			h.visible = f.heroA > 0.001;
			const x = this.heroU[i];
			(x.uHero.value as THREE.Vector4).set(f.heroX * (1 - 0.7 * tall) + (cx - 0.5) * 2 * pt.x * tall * f.heroY + (v.uT.value as THREE.Vector3).x + Math.sin(t * 0.47) * 0.012 * f.heroY, f.heroY, f.heroZ + Math.sin(t * 0.71) * 0.008 * f.heroY, f.heroS);
			x.uWz.value = m.wz ?? m.cam[2] - 1.7;
			x.uHeroA.value = f.heroA;
			x.uInk.value = f.ink;
		}
		for (const [i, a] of this.airU.entries()) {
			if (!this.airs[i].visible) continue;
			a.uGust.value = this.gust;
			a.uBurst.value = f.burst;
			a.uAmt.value = (s.air[i % AIRS]?.amt ?? 1) * f.air * (i < AIRS ? 0.9 : 1);
		}
	}
}

const WHITE = pixel(255);
const BLACK = pixel(0);

function target(w: number, h: number): THREE.WebGLRenderTarget {
	return new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false, generateMipmaps: false });
}

const LEVELS = 6;
const hasSky = (key: string) => isValley(key) && Number(key.slice(1, 5)) >= 2036;

export class Stage {
	renderer: THREE.WebGLRenderer;
	base: string;
	manifest = scenes as unknown as Record<string, Meta>;
	cache = new Map<string, Promise<Plate | null>>();
	ready = new Map<string, Plate>();
	a: Slot;
	b: Slot;
	hold = target(4, 4);
	comp = target(4, 4);
	private frozen = false;
	private fresh = false;
	mixing = false;
	mix = { value: 0 };
	dir = { value: 0 };
	goal = "";
	private asked = 0;
	private gen = 0;
	private seq = 0;
	private mark: Partial<Record<Fxg, number>> = {};
	busy = 0;
	private desk: Promise<unknown> = Promise.resolve();
	private weak = false;
	private lost = false;
	private life = 0;
	private dome = new THREE.BufferGeometry();
	private sky: Promise<void> | null = null;
	private lit = { value: 0 };
	g: Record<Fxg, number> = { fade: 1, white: 0, rewind: 0, shake: 0, warm: 0, dream: 0, dull: 0, rush: 0 };
	shade = { words: 0, line: 0, hud: 0, rail: 0 };
	lineTop = 0.32;
	corner = new THREE.Vector2(0.45, 0.5);
	private spot: [y: number, h: number] = [0.5, 0.2];
	private spotTo: [y: number, h: number] = [0.5, 0.2];
	private turn = { words: 0, line: 0 };
	mouse = new THREE.Vector2();
	mouseTarget = new THREE.Vector2();
	down: THREE.WebGLRenderTarget[] = [];
	up: THREE.WebGLRenderTarget[] = [];
	fs = new THREE.Scene();
	fsq: THREE.Mesh;
	mComp: THREE.RawShaderMaterial;
	mDown: THREE.RawShaderMaterial;
	mUp: THREE.RawShaderMaterial;
	mFinal: THREE.RawShaderMaterial;
	w = 4;
	h = 4;
	px = 1;
	scale = 1;
	lastT = -1;
	private frames: number[] = [];
	private span = 0;
	private lastFrame = 0;
	private slow = 0;
	private free = 0;
	private freeAt = Number.NEGATIVE_INFINITY;
	private probing = false;

	constructor(
		canvas: HTMLCanvasElement,
		readonly capture: boolean,
	) {
		this.base = `${import.meta.env.BASE_URL}scene/`;
		this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, depth: false, stencil: false, alpha: false, powerPreference: "high-performance", preserveDrawingBuffer: capture });
		this.renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
		this.renderer.toneMapping = THREE.NoToneMapping;
		this.renderer.autoClear = false;
		const noise = noiseTex();
		const seeds = seedPoints();
		this.dome.setAttribute("position", new THREE.BufferAttribute(new Float32Array(3), 3));
		this.dome.setAttribute("dir", new THREE.BufferAttribute(new Float32Array(3), 3));
		this.dome.setAttribute("info", new THREE.BufferAttribute(new Uint8Array(4), 4, true));
		this.a = new Slot(noise, seeds, this.dome, this.lit);
		this.b = new Slot(noise, seeds, this.dome, this.lit);
		const t = () => ({ value: null as THREE.Texture | null });
		this.mComp = mat(QUAD, COMP, { t0: t(), t1: t(), uMix: this.mix, uDir: this.dir });
		this.mDown = mat(QUAD, DOWN, { tI: t(), uPix: { value: new THREE.Vector2() }, uFirst: { value: 0 } });
		this.mUp = mat(QUAD, UP, { tI: t(), tJ: t(), uPix: { value: new THREE.Vector2() }, uW: { value: 1 }, uTint: { value: new THREE.Vector3(1, 1, 1) } });
		const z = () => ({ value: 0 });
		this.mFinal = mat(QUAD, FINAL, {
			tI: t(), tG: t(), tN: { value: noise }, uRes: { value: new THREE.Vector2(1, 1) }, uTime: z(), uExp: { value: 1.12 },
			uFade: z(), uWhite: z(), uRewind: z(), uWarm: z(), uDream: z(), uDull: z(), uGrain: { value: 1 },
			uWords: { value: new THREE.Vector3() }, uCorner: { value: this.corner }, uVeil: { value: new THREE.Vector4() }, uBurn: { value: 0.085 },
		});
		this.fsq = new THREE.Mesh(quad, this.mComp);
		this.fsq.frustumCulled = false;
		this.fs.add(this.fsq);
		window.addEventListener("pointermove", (e) => {
			if (e.pointerType !== "touch") this.mouseTarget.set((e.clientX / window.innerWidth) * 2 - 1, -((e.clientY / window.innerHeight) * 2 - 1));
		});
		window.addEventListener("resize", () => this.resize());
		canvas.addEventListener("webglcontextlost", () => {
			this.lost = true;
		});
		canvas.addEventListener("webglcontextrestored", () => void this.revive());
		this.resize();
	}

	private async revive() {
		const life = ++this.life;
		this.cache.clear();
		this.ready.clear();
		this.frozen = this.fresh = false;
		for (const s of [this.a, this.b])
			for (let key = s.plate?.key; key && life === this.life; key = s.plate?.key) {
				const p = await this.load(key);
				if (p && s.plate?.key === key) {
					s.bind(p);
					break;
				}
				if (!p) await new Promise((r) => setTimeout(r, 3000));
			}
		if (life === this.life) this.lost = false;
	}

	stars(): Promise<void> {
		if (!this.sky) {
			this.busy++;
			this.sky = this.loadStars().finally(() => {
				this.busy--;
			});
		}
		return this.sky;
	}

	private async loadStars() {
		const buf = await retry(() => grab(`${this.base}stars.bin`), 4).catch(() => null);
		if (!buf) {
			this.sky = null;
			return;
		}
		const n = buf.byteLength / 10;
		const v = new DataView(buf);
		const dir = new Float32Array(n * 3);
		const info = new Uint8Array(n * 4);
		for (let i = 0; i < n; i++) {
			for (let j = 0; j < 3; j++) dir[i * 3 + j] = v.getInt16(i * 10 + j * 2, true) / 32767;
			for (let j = 0; j < 4; j++) info[i * 4 + j] = v.getUint8(i * 10 + 6 + j);
		}
		this.dome.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
		this.dome.setAttribute("dir", new THREE.BufferAttribute(dir, 3));
		this.dome.setAttribute("info", new THREE.BufferAttribute(info, 4, true));
		void tween(
			(v) => {
				this.lit.value = v;
			},
			0,
			1,
			this.capture ? 0 : 2400,
		);
	}

	resize(w = window.innerWidth, h = window.innerHeight) {
		const dpr = this.capture ? 1 : Math.min(window.devicePixelRatio, 2);
		const most = Math.min(1, Math.sqrt(4.2e6 / (w * h * dpr * dpr)));
		this.px = dpr * most * this.scale;
		this.renderer.setPixelRatio(this.px);
		this.renderer.setSize(w, h, false);
		this.w = Math.max(2, Math.floor(w * this.px));
		this.h = Math.max(2, Math.floor(h * this.px));
		for (const t of [this.a.rt, this.b.rt, this.comp]) t.setSize(this.w, this.h);
		if (!this.frozen) this.hold.setSize(this.w, this.h);
		this.fresh = false;
		for (const t of [...this.down, ...this.up]) t.dispose();
		this.down = [];
		this.up = [];
		for (let i = 1; i <= LEVELS; i++) {
			const size = [Math.max(2, this.w >> i), Math.max(2, this.h >> i)] as const;
			this.down.push(target(...size));
			if (i < LEVELS) this.up.push(target(...size));
		}
		(this.mFinal.uniforms.uRes.value as THREE.Vector2).set(this.w, this.h);
		this.probing = false;
		this.frames = [];
		this.span = 0;
	}

	has(key: string) {
		return key in this.manifest;
	}

	private inTurn<T>(job: () => Promise<T>): Promise<T> {
		if (!coarse) return job();
		const p = this.desk.then(job);
		this.desk = p.catch(() => undefined);
		return p;
	}

	private async texture(url: string, gray: boolean, mips: boolean): Promise<THREE.Texture> {
		const small: ImageBitmapOptions = coarse && mips ? { resizeWidth: 1920, resizeHeight: 1200, resizeQuality: "high" } : {};
		const bmp = await retry(async () => {
			const r = await fetch(url);
			if (!r.ok) throw new Error(`${r.status} ${url}`);
			const blob = await r.blob();
			return this.inTurn(() => createImageBitmap(blob, { colorSpaceConversion: "none", premultiplyAlpha: "none", ...small }).catch(() => picture(blob)));
		}, this.weak ? 2 : 4);
		const t = new THREE.Texture(bmp);
		t.colorSpace = THREE.NoColorSpace;
		t.flipY = false;
		t.generateMipmaps = mips;
		t.minFilter = mips ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter;
		t.magFilter = THREE.LinearFilter;
		if (gray) t.format = THREE.RedFormat;
		t.needsUpdate = true;
		if (!this.capture) await new Promise((res) => requestAnimationFrame(res));
		this.renderer.initTexture(t);
		if ("close" in bmp) bmp.close();
		return t;
	}

	load(key: string): Promise<Plate | null> {
		let p = this.cache.get(key);
		if (!p) {
			const m = this.manifest[key];
			if (!m) return Promise.resolve(null);
			this.busy++;
			const life = this.life;
			const job = (async () => {
				const url = (f: TexKey) => `${this.base}${key}/${f}.avif`;
				const want: [TexKey, boolean, boolean][] = [["a", false, true], ["m", true, false]];
				if (m.b) want.push(["b", false, true]);
				if (m.s) want.push(["s", false, false], ["k", true, true]);
				if (m.fn) want.push(["f", false, true], ["g", true, false]);
				const got = await Promise.allSettled(want.map(([f, gray, mips]) => this.texture(url(f), gray, mips)));
				const tex: Plate["tex"] = {};
				got.forEach((r, i) => {
					if (r.status === "fulfilled") tex[want[i][0]] = r.value;
				});
				const bad = got.find((r) => r.status === "rejected");
				if (bad || life !== this.life) {
					for (const t of Object.values(tex)) t.dispose();
					if (bad) throw bad.reason;
					return this.load(key);
				}
				this.weak = false;
				const plate: Plate = { key, meta: m, shot: shotOf(key), tex, used: performance.now() };
				this.ready.set(key, plate);
				this.trim();
				if (m.stars) void this.stars();
				return plate;
			})()
				.catch((e: unknown) => {
					console.warn("scene", key, e);
					this.weak = true;
					if (this.cache.get(key) === job) this.cache.delete(key);
					return null;
				})
				.finally(() => {
					this.busy--;
				});
			p = job;
			this.cache.set(key, p);
		}
		void p.then((x) => {
			if (x) x.used = performance.now();
		});
		return p;
	}

	private trim() {
		const live = new Set([this.a.plate?.key, this.b.plate?.key]);
		const old = [...this.ready.values()].filter((p) => !live.has(p.key)).sort((x, y) => x.used - y.used);
		while (this.ready.size > KEEP && old.length) {
			const p = old.shift();
			if (!p || performance.now() - p.used < 4000) break;
			for (const t of Object.values(p.tex)) t?.dispose();
			this.ready.delete(p.key);
			this.cache.delete(p.key);
		}
	}

	preload(keys: string[]) {
		void (async () => {
			for (const k of keys) if (this.has(k)) await this.load(k);
		})();
	}

	get key(): string {
		return (this.mixing ? this.b : this.a).plate?.key ?? "";
	}

	get live(): Slot {
		return this.mixing ? this.b : this.a;
	}

	fx(name: Fx, to: number, ms = 0, ease = smooth): Promise<void> {
		const s = this.live;
		const n = ++this.seq;
		s.mark[name] = n;
		return tween(
			(v) => {
				if (s.mark[name] === n) s.fx[name] = v;
			},
			s.fx[name],
			to,
			ms,
			ease,
		);
	}

	to(name: Fxg, to: number, ms = 0, ease = smooth): Promise<void> {
		const n = ++this.seq;
		this.mark[name] = n;
		return tween(
			(v) => {
				if (this.mark[name] === n) this.g[name] = v;
			},
			this.g[name],
			to,
			ms,
			ease,
		);
	}

	private veil(name: "words" | "line", v: number, ms: number) {
		const n = ++this.turn[name];
		void tween(
			(x) => {
				if (n === this.turn[name]) this.shade[name] = x;
			},
			this.shade[name],
			v,
			ms,
		);
	}

	words(at: [y: number, h: number] | null, after = 0) {
		if (at) {
			this.spotTo = at;
			if (this.shade.words < 0.02) this.spot = [...at];
			this.veil("words", 1, 600);
			return;
		}
		const n = this.turn.words;
		void wait(after).then(() => {
			if (n === this.turn.words) this.veil("words", 0, 900);
		});
	}

	line(on: boolean) {
		this.veil("line", on ? 1 : 0, on ? 450 : 500);
	}

	onshot: (s: Shot, sec: number) => void = () => {};

	private async change(key: string, sec: number, dir: number, ease: (x: number) => number, step?: (p: number, a: Slot, b: Slot) => void, begin?: (b: Slot) => void) {
		const n = ++this.asked;
		this.goal = key;
		const p = await this.load(key);
		if (n !== this.asked) return;
		if (!p) {
			this.goal = this.key;
			void this.chase(key, n, begin);
			return;
		}
		if (this.key === key && sec > 0.05 && dir === 0) return;
		const g = ++this.gen;
		this.g.rush = 0;
		this.frozen = this.mixing && this.fresh;
		if (this.frozen) {
			[this.hold, this.comp] = [this.comp, this.hold];
			this.comp.setSize(this.w, this.h);
		}
		if (this.mixing) [this.a, this.b] = [this.b, this.a];
		this.mixing = false;
		this.b.set(p);
		if (this.a.plate && isValley(this.a.plate.key) && isValley(key)) this.b.born = this.a.born;
		const top = dir > 0 ? this.b : this.a;
		if (dir && this.a.plate) {
			const under = dir > 0 ? this.a : this.b;
			if (isValley(top.plate?.key ?? "")) top.plateU.uGrow.value = hasSky(under.plate?.key ?? "") ? 0.7 : 1;
			if (dir > 0) top.plateU.uRise.value = 0;
		}
		const pan = dir && isValley(this.a.plate?.key ?? "") && isValley(key) ? [this.a.mid, this.b.mid] : null;
		begin?.(this.b);
		this.onshot(p.shot, sec);
		if (sec <= 0.05 || !this.a.plate) {
			this.swap();
			return;
		}
		this.dir.value = this.frozen ? 0 : dir;
		this.mix.value = 0;
		this.mixing = true;
		this.fresh = false;
		const [a, b] = [this.a, this.b];
		await tween(
			(v) => {
				if (g !== this.gen) return;
				this.mix.value = ease(v);
				if (pan) a.mid = b.mid = pan[0].map((x, i) => x + (pan[1][i] - x) * smooth(this.mix.value));
				if (dir) top.plateU.uRise.value = smooth(clamp01(((dir > 0 ? this.mix.value : 1 - this.mix.value) - 0.35) / 0.5));
				step?.(v, a, b);
			},
			0,
			1,
			sec * 1000,
			linear,
		);
		if (g === this.gen) {
			step?.(1, a, b);
			this.swap();
		}
	}

	private async chase(key: string, n: number, begin?: (s: Slot) => void) {
		for (let ms = 4000; ms < 60000 && this.has(key); ms *= 1.5) {
			await new Promise((r) => setTimeout(r, ms));
			if (n !== this.asked) return;
			if (!(await this.load(key))) continue;
			if (n === this.asked) void this.show(key, 1.8, begin);
			return;
		}
	}

	private swap() {
		[this.a, this.b] = [this.b, this.a];
		this.b.plate = null;
		this.mixing = false;
		this.frozen = false;
		this.mix.value = 0;
	}

	show(key: string, sec = 1.8, begin?: (s: Slot) => void): Promise<void> {
		return this.change(key, sec, 0, (x) => x, (p, _a, b) => {
			b.fx.exp = b.plate ? b.plate.shot.exp * (1 + 0.22 * (1 - p) ** 2) : 1;
		}, begin);
	}

	lapse(key: string, sec: number, begin?: (s: Slot) => void): Promise<void> {
		const n = Math.max(2, Math.round(sec * 1.05));
		const was = { day: 1, zoom: 0 };
		return this.change(
			key,
			sec,
			1,
			(x) => smooth(clamp01((x - 0.06) / 0.86)),
			(p, a, b) => {
				const env = Math.sin(Math.PI * clamp01(p)) ** 0.6;
				const day = 1 - 0.80 * env * (0.5 - 0.5 * Math.cos(Math.PI * 2 * n * p)) ** 1.2;
				if (p === 0) Object.assign(was, { day: a.fx.day, zoom: a.fx.zoom });
				b.fx.day = day;
				a.fx.day = was.day + (day - was.day) * smooth(clamp01(p * 6));
				this.g.rush = env;
				a.fx.zoom = b.fx.zoom = 0.035 * Math.sin(Math.PI * p) ** 2;
				a.fx.air = 1 - clamp01(p * 6);
				b.fx.air = clamp01((p - 0.86) * 8);
			},
			(b) => {
				b.fx.air = 0;
				begin?.(b);
			},
		);
	}

	back(key: string, sec: number, begin?: (s: Slot) => void): Promise<void> {
		return this.change(
			key,
			sec,
			-1,
			(x) => smooth(x),
			(p, a, b) => {
				const env = Math.sin(Math.PI * clamp01(p));
				a.fx.day = b.fx.day = 1 - 0.55 * env * env;
				this.g.rush = env * 0.8;
				a.fx.air = 1 - clamp01(p * 5);
				b.fx.air = clamp01((p - 0.7) * 4);
			},
			begin,
		);
	}

	write(image: HTMLCanvasElement) {
		const t = new THREE.CanvasTexture(image);
		t.colorSpace = THREE.NoColorSpace;
		for (const s of [this.a, this.b]) for (const u of s.heroU) u.tW.value = t;
	}

	private pass(m: THREE.RawShaderMaterial, to: THREE.WebGLRenderTarget | null) {
		this.fsq.material = m;
		this.renderer.setRenderTarget(to);
		this.renderer.render(this.fs, camera);
	}

	private pace(): boolean {
		if (this.capture || document.hidden) return false;
		const n = performance.now();
		const d = Math.min(n - this.lastFrame, 1000);
		this.lastFrame = n;
		this.frames.push(d);
		this.span += d;
		if (this.mixing) this.probing = false;
		if (this.probing) {
			if (this.frames.length < 12) return true;
			this.free = rank(this.frames.slice(4), 0.5);
			this.freeAt = n;
			this.lower();
			return false;
		}
		if (this.frames.length >= 80 || (this.span > 2500 && this.frames.length > 5)) {
			const s = rank(this.frames, 0.65);
			this.frames = [];
			this.span = 0;
			this.free = Math.min(this.free, s);
			this.slow = s > Math.max(25, this.free * 1.3) && this.scale > 0.5 ? s : 0;
			if (this.slow > 45) this.lower();
		}
		if (!this.slow || this.mixing) return false;
		if (n - this.freeAt < 10000) {
			this.lower();
			return false;
		}
		this.probing = true;
		this.frames = [];
		return true;
	}

	private lower() {
		const s = this.slow;
		this.slow = 0;
		this.probing = false;
		this.frames = [];
		this.span = 0;
		if (s <= Math.max(25, this.free * 1.3)) return;
		this.scale = Math.max(0.5, this.scale * Math.min(0.84, Math.max(0.6, Math.sqrt(24 / s))));
		this.resize();
	}

	render(t: number) {
		if (this.lost || this.pace()) return;
		const dt = this.lastT < 0 ? 0 : Math.min(0.1, Math.max(0, t - this.lastT));
		this.lastT = t;
		this.mouse.lerp(this.mouseTarget, 1 - Math.exp(-dt * 2.2));
		const r = this.renderer;
		const g = this.g;
		for (const s of this.mixing ? [this.frozen ? null : this.a, this.b] : [this.a]) {
			if (!s?.plate) continue;
			s.update(dt, t, this.w, this.h, this.px, this.mouse, g.shake, g.rush);
			r.setRenderTarget(s.rt);
			r.render(s.scene, camera);
		}
		let src = this.a.rt;
		if (this.mixing) {
			this.mComp.uniforms.t0.value = (this.frozen ? this.hold : this.a.rt).texture;
			this.mComp.uniforms.t1.value = this.b.rt.texture;
			this.pass(this.mComp, this.comp);
			this.fresh = true;
			src = this.comp;
		}
		if (!this.a.plate && !this.mixing) {
			r.setRenderTarget(null);
			r.setClearColor(0x000000, 1);
			r.clear();
			return;
		}
		let from: THREE.WebGLRenderTarget = src;
		for (let i = 0; i < LEVELS; i++) {
			const u = this.mDown.uniforms;
			u.tI.value = from.texture;
			(u.uPix.value as THREE.Vector2).set(1 / from.width, 1 / from.height);
			u.uFirst.value = i === 0 ? 1 : 0;
			this.pass(this.mDown, this.down[i]);
			from = this.down[i];
		}
		for (let i = LEVELS - 2; i >= 0; i--) {
			const u = this.mUp.uniforms;
			u.tI.value = from.texture;
			u.tJ.value = this.down[i].texture;
			(u.uPix.value as THREE.Vector2).set(1 / from.width, 1 / from.height);
			u.uW.value = 0.92;
			(u.uTint.value as THREE.Vector3).set(1, 0.95 - i * 0.004, 0.89 - i * 0.004);
			this.pass(this.mUp, this.up[i]);
			from = this.up[i];
		}
		const f = this.mFinal.uniforms;
		f.tI.value = src.texture;
		f.tG.value = from.texture;
		f.uTime.value = t;
		f.uFade.value = g.fade;
		f.uWhite.value = g.white;
		f.uRewind.value = g.rewind;
		f.uWarm.value = g.warm;
		f.uDream.value = g.dream;
		f.uDull.value = g.dull;
		const near = 1 - Math.exp(-dt * 5);
		this.spot = this.spot.map((x, i) => x + (this.spotTo[i] - x) * near) as [number, number];
		(f.uWords.value as THREE.Vector3).set(this.spot[0], this.spot[1], this.shade.words);
		(f.uVeil.value as THREE.Vector4).set(this.shade.hud, this.shade.rail, this.shade.line, this.lineTop);
		this.pass(this.mFinal, null);
	}
}
