import * as THREE from "three";
import { linear, tween } from "./anim";

export type BgSet = { color: THREE.Texture; depth: THREE.Texture; emit: THREE.Texture; sky: THREE.Texture; aspect: number };
export type Particles = "none" | "snow" | "petals" | "fireflies" | "leaves" | "rain" | "glow";

const VERT = /* glsl */ `
varying vec2 vUv;
void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

const NOISE = /* glsl */ `
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p);
	float a = hash(i), b = hash(i + vec2(1, 0)), c = hash(i + vec2(0, 1)), d = hash(i + vec2(1, 1));
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}
float fbm(vec2 p) { float v = 0.0; float a = 0.5; for (int i = 0; i < 5; i++) { v += a * noise(p); p *= 2.03; a *= 0.5; } return v; }
`;

const FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;
uniform sampler2D cA, dA, eA, sA, cB, dB, eB, sB;
uniform float uMix, uTime, uZoom, uFlicker, uRewind, uFade, uCollapse, uMeteor, uWarm, uGlow, uShake, uWhite;
uniform vec2 uMouse, uRes, uDrift;
uniform float uAspect;
${NOISE}

vec2 cover(vec2 uv) {
	float sa = uRes.x / uRes.y;
	vec2 s = sa > uAspect ? vec2(1.0, uAspect / sa) : vec2(sa / uAspect, 1.0);
	return (uv - 0.5) * s + 0.5;
}

vec2 look(sampler2D d, vec2 uv) {
	vec2 p = uv;
	for (int i = 0; i < 3; i++) {
		float z = texture2D(d, p).r;
		p = uv - (uMouse * 0.02 + uDrift) * (z - 0.3);
	}
	return p;
}

vec3 shade(sampler2D c, sampler2D d, sampler2D e, sampler2D s, vec2 uv, out float depth, out float sky) {
	vec2 p = look(d, uv);
	vec3 col = texture2D(c, p).rgb;
	vec3 em = texture2D(e, p).rgb;
	depth = texture2D(d, p).r;
	sky = texture2D(s, p).r;
	float far = smoothstep(0.45, 0.15, depth);
	float twinkle = smoothstep(0.55, 0.95, noise(floor(p * vec2(420.0, 240.0)) + floor(uTime * 2.0 + hash(floor(p * vec2(420.0, 240.0))) * 7.0)));
	float candle = 0.5 + 0.5 * sin(uTime * 2.3 + p.x * 11.0) * sin(uTime * 3.7 + p.y * 7.0);
	float dying = smoothstep(uCollapse - 0.15, uCollapse, noise(p * 23.0));
	col += em * mix((candle - 0.5) * 0.12, (twinkle - 0.5) * 0.18, far);
	col -= em * (1.0 - dying) * step(0.001, uCollapse) * 1.2;
	float cloud = fbm(p * vec2(3.0, 6.0) + vec2(uTime * 0.012, 0.0));
	col = mix(col, col + vec3(0.55, 0.6, 0.7) * (cloud - 0.45), sky * 0.22);
	float mist = fbm(p * vec2(2.5, 9.0) + vec2(uTime * 0.02, uTime * 0.004));
	col = mix(col, col + vec3(0.6, 0.62, 0.7) * mist * 0.18, smoothstep(0.55, 0.15, depth) * (1.0 - sky));
	return col;
}

void main() {
	vec2 uv = vUv;
	if (uRewind > 0.0) {
		float band = step(0.95, noise(vec2(uv.y * 24.0, uTime * 12.0)));
		uv.x += (noise(vec2(uv.y * 300.0, uTime * 40.0)) - 0.5) * 0.004 * uRewind + band * 0.025 * uRewind;
	}
	vec2 shake = vec2(noise(vec2(uTime * 30.0, 1.0)) - 0.5, noise(vec2(1.0, uTime * 30.0)) - 0.5) * 0.012 * uShake;
	vec2 tuv = cover((uv - 0.5) / (1.0 + uZoom) + 0.5) + shake;

	float zA, skA, zB, skB;
	vec3 a = shade(cA, dA, eA, sA, tuv, zA, skA);
	vec3 b = shade(cB, dB, eB, sB, tuv, zB, skB);

	float grow = (1.0 - skB) * skA;
	float shrink = (1.0 - skA) * skB;
	float rev = 0.25 + 0.5 * noise(tuv * 9.0);
	rev = mix(rev, 0.1 + 0.8 * tuv.y, grow);
	rev = mix(rev, 0.1 + 0.8 * (1.0 - tuv.y), shrink);
	float k = smoothstep(rev - 0.1, rev + 0.1, uMix * 1.2 - 0.1);
	vec3 col = mix(a, b, k);
	float sky = mix(skA, skB, k);

	col *= 1.0 + uFlicker;
	col = mix(col, col * vec3(1.06, 0.98, 0.9), uWarm);

	if (uMeteor > 0.0) {
		vec2 head = vec2(0.9 - uMeteor * 0.5, 0.985 - uMeteor * 0.1);
		vec2 dir = normalize(vec2(1.0, 0.2));
		vec2 q = tuv - head;
		float along = dot(q, dir);
		float across = abs(q.x * dir.y - q.y * dir.x);
		float tail = smoothstep(0.45, 0.0, along) * step(0.0, along);
		float g = exp(-across * 600.0) * tail * 1.3 + exp(-length(q * vec2(1.0, 1.6)) * 90.0) * 2.2 + exp(-length(q) * 18.0) * 0.25;
		col += vec3(1.0, 0.8, 0.6) * g * mix(0.5, 1.0, sky) * min(uMeteor * 3.0, 1.0);
	}

	col += vec3(1.0, 0.85, 0.55) * uGlow * 0.08 * (1.0 - sky) * fbm(tuv * 6.0 + uTime * 0.05);

	if (uRewind > 0.0) {
		col = mix(col, vec3(dot(col, vec3(0.3, 0.59, 0.11))) * vec3(0.85, 0.95, 1.1), 0.45 * uRewind);
		col += (hash(uv * uRes + uTime) - 0.5) * 0.05 * uRewind;
	}

	float vig = smoothstep(1.25, 0.35, length((vUv - 0.5) * vec2(1.25, 1.0)));
	col *= mix(0.72, 1.0, vig);
	col += (hash(vUv * uRes + fract(uTime) * 91.0) - 0.5) * 0.025;
	col *= 1.0 - uFade;
	col = mix(col, vec3(1.0, 0.98, 0.95), uWhite);
	gl_FragColor = vec4(col, 1.0);
}
`;

const P_VERT = /* glsl */ `
attribute vec4 seed;
uniform float uTime, uKind, uScale;
uniform vec2 uMouse;
varying float vDepth, vAlpha, vKind;
varying vec2 vScreen;
${NOISE}
void main() {
	float t = uTime;
	vec2 p;
	float z = seed.z;
	float speed = 0.02 + seed.w * 0.04;
	float size = 2.0;
	vAlpha = 1.0;
	if (uKind < 0.5) {
		p = vec2(fract(seed.x + sin(t * 0.3 + seed.y * 30.0) * 0.02), fract(seed.y - t * speed));
		size = 2.0 + 5.0 * z;
	} else if (uKind < 1.5) {
		p = vec2(fract(seed.x + t * speed * 0.6 + sin(t + seed.y * 10.0) * 0.03), fract(seed.y - t * speed * 0.8));
		size = 3.0 + 7.0 * z;
	} else if (uKind < 2.5) {
		p = vec2(seed.x + sin(t * 0.4 + seed.y * 40.0) * 0.04, 0.05 + seed.y * 0.5 + sin(t * 0.3 + seed.x * 20.0) * 0.03);
		size = 3.0 + 5.0 * z;
		vAlpha = smoothstep(0.2, 0.9, sin(t * (0.8 + seed.w) + seed.x * 50.0));
	} else if (uKind < 3.5) {
		p = vec2(fract(seed.x + t * speed * 0.9), fract(seed.y - t * speed * 0.7 + sin(t * 2.0 + seed.x * 9.0) * 0.01));
		size = 3.0 + 6.0 * z;
	} else if (uKind < 4.5) {
		p = vec2(fract(seed.x + t * 0.08), fract(seed.y - t * (0.9 + seed.w)));
		size = 1.5 + 2.0 * z;
	} else if (uKind < 5.5) {
		p = vec2(seed.x + sin(t * 0.2 + seed.y * 20.0) * 0.02, fract(seed.y + t * speed * 0.5));
		size = 2.0 + 6.0 * z;
		vAlpha = smoothstep(0.0, 0.2, p.y) * smoothstep(1.0, 0.6, p.y) * (0.5 + 0.5 * sin(t * 2.0 + seed.x * 40.0));
	} else {
		float lane = floor(seed.x * 4.0);
		float dir = mod(lane, 2.0) < 1.0 ? 1.0 : -1.0;
		p = vec2(fract(seed.y + dir * t * (0.012 + seed.w * 0.018)), 0.67 + lane * 0.05 + seed.z * 0.025 + sin(t * 0.5 + seed.y * 30.0) * 0.004);
		size = 2.0 + 2.5 * seed.w;
		z = 0.2 + (3.0 - lane) * 0.025 + seed.z * 0.02;
	}
	vDepth = z;
	vKind = uKind;
	vec2 par = p - uMouse * 0.02 * (z - 0.3);
	vScreen = par;
	gl_Position = vec4(par * 2.0 - 1.0, 0.0, 1.0);
	gl_PointSize = size * uScale;
}
`;

const P_FRAG = /* glsl */ `
precision highp float;
uniform sampler2D dA, dB;
uniform float uMix, uOpacity, uAspect;
uniform vec2 uRes;
varying float vDepth, vAlpha, vKind;
varying vec2 vScreen;
vec2 cover(vec2 uv) {
	float sa = uRes.x / uRes.y;
	vec2 s = sa > uAspect ? vec2(1.0, uAspect / sa) : vec2(sa / uAspect, 1.0);
	return (uv - 0.5) * s + 0.5;
}
void main() {
	vec2 c = gl_PointCoord - 0.5;
	float r = length(c);
	vec2 suv = cover(vScreen);
	float scene = mix(texture2D(dA, suv).r, texture2D(dB, suv).r, uMix);
	if (scene > vDepth + 0.04 && vKind > 5.5) discard;
	float a;
	vec3 col;
	if (vKind < 0.5) { a = smoothstep(0.5, 0.1, r); col = vec3(1.0); }
	else if (vKind < 1.5) { a = smoothstep(0.5, 0.2, length(c * vec2(1.0, 1.8))); col = vec3(1.0, 0.82, 0.88); }
	else if (vKind < 2.5) { a = exp(-r * 9.0); col = vec3(0.85, 1.0, 0.5); }
	else if (vKind < 3.5) { a = smoothstep(0.5, 0.15, length(c * vec2(1.6, 1.0))); col = vec3(0.85, 0.45, 0.18); }
	else if (vKind < 4.5) { a = smoothstep(0.08, 0.0, abs(c.x)) * smoothstep(0.5, 0.0, abs(c.y)) * 0.6; col = vec3(0.8, 0.85, 0.95); }
	else if (vKind < 5.5) { a = exp(-r * 7.0); col = vec3(1.0, 0.85, 0.55); }
	else { a = exp(-r * 8.0); col = vec3(1.0, 0.95, 0.85); }
	gl_FragColor = vec4(col, a * vAlpha * uOpacity);
}
`;

const KINDS: Record<Particles, number> = { snow: 0, petals: 1, fireflies: 2, leaves: 3, rain: 4, glow: 5, none: -1 };

function blank(color: number): THREE.Texture {
	const d = new Uint8Array([color, color, color, 255]);
	const t = new THREE.DataTexture(d, 1, 1);
	t.needsUpdate = true;
	return t;
}

export class Stage {
	renderer: THREE.WebGLRenderer;
	scene = new THREE.Scene();
	camera = new THREE.Camera();
	mat: THREE.ShaderMaterial;
	pMat: THREE.ShaderMaterial;
	carMat: THREE.ShaderMaterial;
	particles: THREE.Points;
	cars: THREE.Points;
	cur: BgSet;
	mouse = new THREE.Vector2();
	mouseTarget = new THREE.Vector2();
	cache = new Map<string, Promise<BgSet>>();
	loader = new THREE.TextureLoader();
	push = 0;
	zoomFx = 0;
	ext = ".jpg";

	constructor(canvas: HTMLCanvasElement, capture: boolean) {
		this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance", preserveDrawingBuffer: capture });
		this.renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
		this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
		const empty: BgSet = { color: blank(0), depth: blank(0), emit: blank(0), sky: blank(0), aspect: 16 / 9 };
		this.cur = empty;
		this.mat = new THREE.ShaderMaterial({
			vertexShader: VERT,
			fragmentShader: FRAG,
			uniforms: {
				cA: { value: empty.color }, dA: { value: empty.depth }, eA: { value: empty.emit }, sA: { value: empty.sky },
				cB: { value: empty.color }, dB: { value: empty.depth }, eB: { value: empty.emit }, sB: { value: empty.sky },
				uMix: { value: 0 }, uTime: { value: 0 }, uZoom: { value: 0 }, uFlicker: { value: 0 }, uRewind: { value: 0 },
				uFade: { value: 1 }, uCollapse: { value: 0 }, uMeteor: { value: 0 }, uWarm: { value: 0 }, uGlow: { value: 0 }, uShake: { value: 0 }, uWhite: { value: 0 },
				uMouse: { value: this.mouse }, uRes: { value: new THREE.Vector2(1, 1) }, uDrift: { value: new THREE.Vector2() },
				uAspect: { value: 16 / 9 },
			},
			depthTest: false,
			depthWrite: false,
		});
		this.scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.mat));

		const shared = {
			dA: this.mat.uniforms.dA, dB: this.mat.uniforms.dB, uMix: this.mat.uniforms.uMix, uTime: this.mat.uniforms.uTime,
			uMouse: this.mat.uniforms.uMouse, uRes: this.mat.uniforms.uRes, uAspect: this.mat.uniforms.uAspect,
			uScale: { value: this.renderer.getPixelRatio() },
		};
		this.pMat = new THREE.ShaderMaterial({
			vertexShader: P_VERT, fragmentShader: P_FRAG, transparent: true, depthTest: false, depthWrite: false,
			blending: THREE.AdditiveBlending,
			uniforms: { ...shared, uKind: { value: -1 }, uOpacity: { value: 0 } },
		});
		this.carMat = new THREE.ShaderMaterial({
			vertexShader: P_VERT, fragmentShader: P_FRAG, transparent: true, depthTest: false, depthWrite: false,
			blending: THREE.AdditiveBlending,
			uniforms: { ...shared, uKind: { value: 6 }, uOpacity: { value: 0 } },
		});
		this.particles = new THREE.Points(this.seeds(520), this.pMat);
		this.cars = new THREE.Points(this.seeds(60), this.carMat);
		this.particles.frustumCulled = false;
		this.cars.frustumCulled = false;
		this.scene.add(this.particles, this.cars);

		window.addEventListener("pointermove", (e) => {
			this.mouseTarget.set((e.clientX / window.innerWidth) * 2 - 1, -((e.clientY / window.innerHeight) * 2 - 1));
		});
		window.addEventListener("resize", () => this.resize());
		this.resize();
	}

	seeds(n: number): THREE.BufferGeometry {
		const g = new THREE.BufferGeometry();
		const a = new Float32Array(n * 4);
		for (let i = 0; i < a.length; i++) a[i] = Math.random();
		g.setAttribute("seed", new THREE.BufferAttribute(a, 4));
		g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
		return g;
	}

	resize(w = window.innerWidth, h = window.innerHeight) {
		this.renderer.setSize(w, h, false);
		(this.mat.uniforms.uRes.value as THREE.Vector2).set(w, h);
	}

	tex(url: string, color: boolean): Promise<THREE.Texture> {
		return new Promise((res) => {
			this.loader.load(
				url,
				(t) => {
					t.colorSpace = THREE.NoColorSpace;
					t.minFilter = THREE.LinearFilter;
					t.generateMipmaps = false;
					res(t);
				},
				undefined,
				() => res(blank(color ? 0 : 0)),
			);
		});
	}

	load(key: string): Promise<BgSet> {
		let p = this.cache.get(key);
		if (!p) {
			const base = `${import.meta.env.BASE_URL}bg/${key}`;
			p = Promise.all([this.tex(`${base}${this.ext}`, true), this.tex(`${base}_depth.png`, false), this.tex(`${base}_emit${this.ext}`, true), this.tex(`${base}_sky.png`, false)]).then(
				([color, depth, emit, sky]) => {
					const img = color.image as HTMLImageElement | undefined;
					return { color, depth, emit, sky, aspect: img?.width ? img.width / img.height : 16 / 9 };
				},
			);
			this.cache.set(key, p);
		}
		return p;
	}

	private setSlot(slot: "A" | "B", s: BgSet) {
		const u = this.mat.uniforms;
		u[`c${slot}`].value = s.color;
		u[`d${slot}`].value = s.depth;
		u[`e${slot}`].value = s.emit;
		u[`s${slot}`].value = s.sky;
		u.uAspect.value = s.aspect;
	}

	u(name: string): (v: number) => void {
		return (v) => {
			this.mat.uniforms[name].value = v;
		};
	}

	async show(key: string, dur = 1.6) {
		const next = await this.load(key);
		this.setSlot("A", this.cur);
		this.setSlot("B", next);
		this.mat.uniforms.uMix.value = 0;
		await tween(this.u("uMix"), 0, 1, dur * 1000);
		this.cur = next;
		this.setSlot("A", next);
		this.mat.uniforms.uMix.value = 0;
	}

	async timelapse(key: string, years: number, dur = 3.2) {
		const next = await this.load(key);
		this.setSlot("A", this.cur);
		this.setSlot("B", next);
		const days = Math.min(6 + years * 1.5, 40);
		const flick = (v: number) => {
			this.mat.uniforms.uFlicker.value = Math.sin(v * Math.PI * 2 * days) * 0.22 * Math.sin(v * Math.PI);
			this.mat.uniforms.uMix.value = v;
		};
		void tween((v) => {
			this.zoomFx = 0.04 * Math.sin(v * Math.PI);
		}, 0, 1, dur * 1000);
		await tween(flick, 0, 1, dur * 1000, linear);
		this.mat.uniforms.uFlicker.value = 0;
		this.cur = next;
		this.setSlot("A", next);
		this.mat.uniforms.uMix.value = 0;
	}

	async rewindTo(key: string, dur = 0.9) {
		const next = await this.load(key);
		this.setSlot("A", this.cur);
		this.setSlot("B", next);
		await tween(
			(v) => {
				this.mat.uniforms.uMix.value = v;
				this.mat.uniforms.uFlicker.value = Math.sin(v * Math.PI * 14) * 0.15;
			},
			0,
			1,
			dur * 1000,
			linear,
		);
		this.mat.uniforms.uFlicker.value = 0;
		this.cur = next;
		this.setSlot("A", next);
		this.mat.uniforms.uMix.value = 0;
	}

	preload(keys: string[]) {
		for (const k of keys) void this.load(k);
	}

	setParticles(kind: Particles, opacity = 0.85) {
		const k = KINDS[kind];
		const cur = this.pMat.uniforms.uOpacity.value as number;
		const set = (v: number) => {
			this.pMat.uniforms.uOpacity.value = v;
		};
		void tween(set, cur, 0, 500).then(() => {
			this.pMat.uniforms.uKind.value = k;
			this.pMat.blending = k === 1 || k === 3 || k === 4 ? THREE.NormalBlending : THREE.AdditiveBlending;
			this.pMat.needsUpdate = true;
			if (k >= 0) void tween(set, 0, opacity, 1200);
		});
	}

	setCars(opacity: number) {
		const cur = this.carMat.uniforms.uOpacity.value as number;
		void tween(
			(v) => {
				this.carMat.uniforms.uOpacity.value = v;
			},
			cur,
			opacity,
			1500,
		);
	}

	render(t: number) {
		this.mat.uniforms.uTime.value = t;
		this.mat.uniforms.uZoom.value = this.push + this.zoomFx;
		this.mouse.lerp(this.mouseTarget, 0.04);
		(this.mat.uniforms.uDrift.value as THREE.Vector2).set(Math.sin(t * 0.07) * 0.006, Math.sin(t * 0.05) * 0.003);
		this.renderer.render(this.scene, this.camera);
	}
}
