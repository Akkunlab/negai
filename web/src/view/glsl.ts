export const NOISE = /* glsl */ `
precision highp float;
precision highp sampler2D;
uniform sampler2D tN;
vec4 vn4(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return textureLod(tN, (i + f + 0.5) / 256.0, 0.0);
}
float vn(vec2 p) { return vn4(p).r; }
float fbm(vec2 p) { return (vn(p) * 0.5 + vn(p * 2.03 + 17.1) * 0.27 + vn(p * 4.1 + 31.7) * 0.15 + vn(p * 8.3 + 5.3) * 0.08); }
vec3 dec(vec3 e) { vec3 y = pow(e, vec3(2.2)); return y / (1.0 - min(y, 0.996)); }
`;

export const QUAD = /* glsl */ `
in vec3 position;
out vec2 vP;
void main() { vP = position.xy; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

const VIEW = /* glsl */ `
uniform mat3 uR;
uniform vec3 uT;
uniform vec2 uTan, uPT;
uniform float uTime;
void ray(vec2 p, out vec2 uv0, out vec2 du) {
	vec3 d = uR * vec3(p * uTan, 1.0);
	vec2 b = d.xy / d.z;
	uv0 = vec2(0.5 + b.x / (2.0 * uPT.x), 0.5 - b.y / (2.0 * uPT.y));
	vec2 k = uT.xy - uT.z * b;
	du = vec2(k.x / (2.0 * uPT.x), -k.y / (2.0 * uPT.y));
}
`;

const MARCH = /* glsl */ `
const float EDGE = 6.0;
float march(vec2 u0, vec2 du) {
	float span = abs(du.x) * 2560.0 + abs(du.y) * 1600.0;
	if (span < 0.5) return dep(u0);
	float q0 = 1.0, s0 = dep(u0 + du), q1 = 1.0, s1 = 0.0;
	if (s0 >= 1.0) return 1.0;
	for (int i = 1; i <= STEPS; i++) {
		q1 = 1.0 - float(i) / float(STEPS);
		s1 = dep(u0 + du * q1 * q1);
		if (s1 >= q1) {
			if (s1 - s0 > 0.03) {
				for (int k = 0; k < 6; k++) {
					float qm = 0.5 * (q0 + q1), sm = dep(u0 + du * qm * qm);
					if (sm >= qm) {
						q1 = qm;
						s1 = sm;
					} else {
						q0 = qm;
						s0 = sm;
					}
				}
				float qb = sqrt(q0 * q0 + EDGE / span);
				if (s1 - dep(u0 + du * qb * qb) > 0.03) return qb;
			}
			float a = q0 - s0, c = s1 - q1;
			return mix(q0, q1, a / max(a + c, 1e-4));
		}
		q0 = q1;
		s0 = s1;
	}
	return q1;
}
`;

export const PLATE = /* glsl */ `
${NOISE}
${VIEW}
uniform sampler2D tA, tB, tK, tM, tS;
uniform vec4 uCam;
uniform vec3 uKeyC, uFillC, uSkyC, uPracC, uMistC, uMetC;
uniform float uZn, uLod, uHasB, uHasS, uVol, uWater, uGrow, uRise;
uniform float uShade, uShadeT, uFlow, uFlowT, uMist, uMistZ, uMistH, uMistD, uMistT, uThin, uWind, uWindT, uFlick, uHalf, uLine, uMetL, uEmber;
uniform vec4 uMet;
uniform vec2 uMetDir;
in vec2 vP;
layout(location = 0) out vec4 o;

const float RIDGE[17] = float[17](0.072, 0.072, 0.078, 0.086, 0.102, 0.105, 0.108, 0.110, 0.099, 0.086, 0.078, 0.071, 0.059, 0.063, 0.059, 0.057, 0.057);

vec2 inTile(vec2 p) { return clamp(p, vec2(0.0006, 0.0009), vec2(0.9994, 0.9991)) * 0.5; }
float dep(vec2 p) { return textureLod(tM, inTile(p), 0.0).r; }
float tile(vec2 p, vec2 t) { return textureLod(tM, inTile(p) + t * 0.5, 0.0).r; }
${MARCH}

float ripple(vec2 p, float per, vec2 v) {
	float l = log2(max(per / 0.22, 1.0)), s = exp2(floor(l));
	return mix(vn(p / s + uTime * v), vn(p / (2.0 * s) + uTime * v), fract(l)) - 0.5;
}

vec3 skyAt(vec2 uv) {
	if (uHasS < 0.5) return vec3(0.0);
	if (uFlow <= 0.0) return dec(textureLod(tS, uv, 0.0).rgb);
	float a = uFlow * (0.18 + max(0.0, 0.62 - uv.y));
	vec2 dir = vec2(1.0, 0.10 * (0.5 - uv.y)) * a;
	float f1 = fract(uFlowT), f2 = fract(uFlowT + 0.5);
	vec3 s1 = dec(textureLod(tS, uv - dir * (f1 - 0.5), 0.0).rgb);
	vec3 s2 = dec(textureLod(tS, uv - dir * (f2 - 0.5), 0.0).rgb);
	return mix(s1, s2, abs(2.0 * f1 - 1.0));
}

void main() {
	vec2 uv0, du, px = vec2(dFdx(vP.x), dFdy(vP.y));
	ray(vP, uv0, du);
	du /= uZn;
	float q = march(uv0, du);
	vec2 uv = uv0 + du * q * q;
	vec2 uvm = uv;
	float qd = dep(uv);
	float rim = fwidth(qd);
	float w = max(qd * qd / uZn, 1.6e-5);
	float z = 1.0 / w;
	vec2 pc = vec2((uv.x - 0.5) * 2.0 * uPT.x, (0.5 - uv.y) * 2.0 * uPT.y);
	float cs = cos(uCam.w), sn = sin(uCam.w);
	vec3 D = vec3(pc.x, cs - sn * pc.y, sn + cs * pc.y);
	vec3 P = D * z + uCam.xyz;
	float third = tile(uv, vec2(0.0, 1.0)), fourth = tile(uv, vec2(1.0, 1.0));
	float sway = uVol > 0.5 ? 0.0 : third;
	float wave = 0.0;
	if (sway > 0.02 && uWind > 0.0) {
		float g = vn(P.xy * 0.13 - uWindT * vec2(1.5, 0.5));
		float g2 = vn(P.xy * 0.031 - uWindT * vec2(0.55, 0.2));
		float fl = sin(uTime * 2.3 + P.x * 1.9 + P.y * 1.1) * 0.4 + sin(uTime * 3.7 + P.x * 0.7 - P.y * 1.3) * 0.22;
		wave = (g * 0.6 + g2 * 0.7 - 0.62) * sway * uWind;
		vec2 so = vec2(wave * 2.2 + fl * (0.25 + g) * sway * uWind, -abs(wave) * 0.35) * 0.05 * w;
		uv += so / (2.0 * uPT);
	}
	float water = uWater * fourth;
	if (water > 0.05) {
		vec2 e = vec2(0.0040, 0.0060);
		float shore = 0.25 * (tile(uv + vec2(e.x, 0.0), vec2(1.0, 1.0)) + tile(uv - vec2(e.x, 0.0), vec2(1.0, 1.0)) + tile(uv + vec2(0.0, e.y), vec2(1.0, 1.0)) + tile(uv - vec2(0.0, e.y), vec2(1.0, 1.0)));
		float fy = z * z * uTan.y * abs(px.y) / max(uCam.z - P.z, 0.5);
		float r1 = ripple(P.xy * vec2(1.1, 2.6), fy * 2.6, vec2(0.22, 0.75));
		float r2 = ripple(P.xy * vec2(3.3, 8.0), fy * 8.0, vec2(-0.5, -1.3));
		float calm = smoothstep(0.35, 0.62, vn(P.xy * 0.055 - uTime * 0.03));
		vec2 u2 = uv + vec2(r1 * 0.5 + r2 * 0.4, r1 + r2 * 0.8) * vec2(0.0018, 0.0042) * mix(0.35, 1.25, calm) * (0.5 + 0.5 * uWind) * smoothstep(0.6, 1.0, shore);
		if (tile(u2, vec2(1.0, 1.0)) > 0.5) uv = mix(uv, u2, water);
	}
	float kk = textureLod(tK, uv, uLod).r;
	float kr = tile(uv, vec2(1.0, 0.0));
	vec3 A;
	if (uVol > 0.5 && third > 0.03) {
		float f1 = fract(uTime / 34.0), f2 = fract(uTime / 34.0 + 0.5);
		vec2 dir = vec2(1.0, 0.12) * 26.0 * w / (2.0 * uPT);
		vec2 a1 = uv - dir * (f1 - 0.5), a2 = uv - dir * (f2 - 0.5);
		float m1 = tile(a1, vec2(0.0, 1.0)), m2 = tile(a2, vec2(0.0, 1.0));
		vec3 c0 = dec(textureLod(tA, uv, uLod).rgb);
		vec3 c1 = mix(c0, dec(textureLod(tA, a1, uLod).rgb), smoothstep(0.5, 0.98, m1));
		vec3 c2 = mix(c0, dec(textureLod(tA, a2, uLod).rgb), smoothstep(0.5, 0.98, m2));
		A = mix(c0, mix(c1, c2, abs(2.0 * f1 - 1.0)), smoothstep(0.5, 0.98, third));
	} else A = dec(textureLod(tA, uv, uLod).rgb);
	vec3 B = uHasB > 0.5 ? dec(textureLod(tB, uv, uLod).rgb) : vec3(0.0);
#ifdef SOFT
	if (rim > 0.02) {
		for (int i = 0; i < 4; i++) {
			vec2 j = i == 0 ? vec2(0.125, 0.375) : i == 1 ? vec2(-0.375, 0.125) : i == 2 ? vec2(-0.125, -0.375) : vec2(0.375, -0.125);
			vec2 a, b;
			ray(vP + j * px, a, b);
			b /= uZn;
			float h = march(a, b);
			a += b * h * h + (uv - uvm);
			kk += textureLod(tK, a, uLod).r;
			kr += tile(a, vec2(1.0, 0.0));
			A += dec(textureLod(tA, a, uLod).rgb);
			if (uHasB > 0.5) B += dec(textureLod(tB, a, uLod).rgb);
		}
		kk *= 0.2;
		kr *= 0.2;
		A *= 0.2;
		B *= 0.2;
	}
#endif
	float sh = 0.0;
	if (uShade > 0.0) {
		float fw = smoothstep(1500.0, 2600.0, z);
		float c = 0.0;
		if (fw < 1.0) c = fbm(P.xy / 1500.0 + uShadeT * vec2(1.0, 0.35)) * (1.0 - fw);
		if (fw > 0.0) c += fbm(vec2(pc.x * 4.2, pc.y * 13.0) + uShadeT * vec2(1.35, -0.5) + 3.7) * fw;
		sh = smoothstep(0.46, 0.66, c) * uShade;
	}
	vec3 lit = A * mix(uFillC, uKeyC * (1.0 - sh), kr);
	lit *= 1.0 + wave * 0.9;
	lit *= 1.0 + uMetC * uMetL;
	float far = smoothstep(500.0, 2600.0, z);
	float tw = vn(uv * vec2(610.0, 380.0) + uTime * vec2(1.9, -1.3));
	float cd = sin(uTime * 2.3 + P.x * 0.6) * sin(uTime * 3.7 + P.y * 0.4);
	float point = 0.0;
	if (uHasB > 0.5 && uFlick * far > 0.0) {
		vec3 b0 = textureLod(tB, uv, 0.0).rgb, b1 = textureLod(tB, uv, 5.0).rgb;
		point = smoothstep(0.05, 0.22, max(b0.r, max(b0.g, b0.b)) - max(b1.r, max(b1.g, b1.b)));
	}
	B *= 1.0 + uFlick * mix(0.10 * cd, (tw - 0.5) * 0.7, far * point);
	if (uHalf > 0.0 && P.y < 1400.0) B *= mix(0.04, 1.0, smoothstep(uHalf - 0.03, uHalf + 0.03, vn(P.xy / 26.0 + 3.7)));
	vec3 S = skyAt(uv0) * uSkyC;
	float rise = 1.0;
	if (uGrow > 0.9 && uRise < 1.0) {
		float el = D.z / length(D.xy);
		float x = clamp(uv.x, 0.0, 0.999) * 16.0;
		float top = mix(RIDGE[int(x)], RIDGE[int(x) + 1], fract(x));
		rise = mix(1.0, smoothstep(0.0, 1.0, uRise * 1.5 - 0.5 * vn(uv * vec2(14.0, 26.0))), smoothstep(top, top + 0.002, el) * step(2000.0, P.y));
	}
	vec3 C = mix(S, lit, kk * rise) + B * uPracC * rise * rise;
	if (uMet.z > 0.0) {
		vec2 e = (uv0 - uMet.xy) * vec2(1.0, uPT.y / uPT.x);
		float al = dot(e, uMetDir);
		float ac = length(e - al * uMetDir);
		float r = length(e);
		float tail = uMet.w > 0.0 ? (1.0 - smoothstep(0.0, uMet.w, al)) * step(0.0, al) : 0.0;
		float wd = 0.0012 + 0.010 * max(al, 0.0);
		vec3 g = vec3(1.0, 0.92, 0.82) * (exp(-r * r * 9.0e5 / (1.0 + uMet.z)) * 26.0 + exp(-r * 210.0) * 1.6);
		g += vec3(1.0, 0.62, 0.34) * tail * exp(-ac * ac / (wd * wd)) * 9.0 * (0.6 + 0.4 * vn(vec2(al * 260.0 - uTime * 30.0, ac * 900.0)));
		C += g * uMet.z * (1.0 - kk);
		C += vec3(1.0, 0.72, 0.46) * exp(-r * 9.0) * uMet.z * uMet.w * 0.9;
	}
	if (uEmber > 0.0) {
		vec2 e = (uv0 - uMet.xy) * vec2(1.0, uPT.y / uPT.x);
		float r = length(e * vec2(0.8, 1.5));
		float bil = 0.7 + 0.6 * fbm(e * vec2(16.0, 22.0) + vec2(0.0, uTime * 0.06));
		C += vec3(1.0, 0.36, 0.12) * (exp(-r * 13.0) * 1.5 + exp(-r * 4.0) * 0.16) * bil * uEmber * (1.0 - kk * 0.94);
	}
	if (uLine > 0.0) {
		float dm = abs(fourth - 0.502) * 48.0;
		vec4 near = vec4(tile(uv + vec2(0.0010, 0.0), vec2(1.0, 1.0)), tile(uv - vec2(0.0010, 0.0), vec2(1.0, 1.0)), tile(uv + vec2(0.0, 0.0015), vec2(1.0, 1.0)), tile(uv - vec2(0.0, 0.0015), vec2(1.0, 1.0))) - fourth;
		float flatness = 1.0 - smoothstep(0.10, 0.18, max(max(abs(near.x), abs(near.y)), max(abs(near.z), abs(near.w))));
		float at = clamp((P.x + 270.0) / 580.0, 0.0, 1.0);
		float on = smoothstep(0.0, 0.03, uLine * 1.05 - at);
		float ahead = (uLine * 1.05 - at) * 26.0;
		float head = exp(-ahead * ahead) * step(uLine, 0.999);
		float core = exp(-dm * dm * 1.6), halo = exp(-dm * 0.30) * (1.0 - smoothstep(12.0, 23.0, dm));
		C += kk * vec3(0.30, 0.78, 1.0) * (core * (3.4 + head * 14.0) + halo * (0.30 + head)) * on * flatness * (0.82 + 0.18 * sin(P.x * 0.30 - uTime * 4.0));
	}
	if (uMist > 0.0) {
		vec3 W = D / length(D);
		vec2 e2 = vec2(0.0, uThin), e1 = 0.5 * e2;
		float qm = min(qd, max(min(dep(uvm + e1), dep(uvm + e2)), min(dep(uvm - e1), dep(uvm - e2))));
		float zz = kk > 0.5 ? uZn / max(qm * qm, uZn * 1.6e-5) * length(D) : 1.0e6;
		float dd = uMistD;
		for (int i = 0; i < 3; i++) {
			vec3 Q = uCam.xyz + W * dd;
			float h = exp(-max(Q.z - uMistZ, 0.0) / uMistH);
			float n = fbm(vec2(Q.x + Q.z * 0.6, Q.y) / (dd * 0.42) + float(i) * 7.3 + uMistT * vec2(0.05, 0.012) * (1.6 - 0.4 * float(i)));
			float m = smoothstep(0.34, 0.80, n) * h * smoothstep(dd * 0.92, dd * 1.35, zz) * uMist;
			C = mix(C, uMistC, clamp(m, 0.0, 0.92));
			dd *= 3.4;
		}
	}
	float rv = 0.34 + 0.32 * vn(uv * vec2(7.0, 5.0));
	if (uGrow > 0.5 && kk > 0.4) {
		float inC = (1.0 - smoothstep(1700.0, 2100.0, abs(P.x - 260.0))) * smoothstep(2500.0, 2900.0, P.y) * (1.0 - smoothstep(6400.0, 6900.0, P.y)) * step(12.0, P.z);
		rv = mix(rv, mix(0.16, rv, clamp(P.z / 640.0, 0.0, 1.0)), inC);
	}
	o = vec4(min(C, vec3(120.0)), rv);
}
`;

export const FRONT = /* glsl */ `
${NOISE}
${VIEW}
uniform sampler2D tF, tG;
uniform vec3 uFrontC;
uniform float uFn, uLod, uWave, uFlat;
in vec2 vP;
layout(location = 0) out vec4 o;
float dep(vec2 p) { p = clamp(p, vec2(0.0006, 0.0009), vec2(0.9994, 0.9991)); return textureLod(tG, vec2(p.x * 0.5, (2.0 + p.y) / 3.0), 0.0).r; }
${MARCH}
void main() {
	vec2 uv0, du;
	ray(vP, uv0, du);
	du /= uFn;
	float q = uFlat > 0.0 ? uFlat : march(uv0, du);
	vec2 uv = uv0 + du * q * q;
	if (uWave > 0.0) {
		float up = max(1.04 - uv.y, 0.0);
		float gust = vn(vec2(uv.x * 2.6 - uTime * 0.42, uTime * 0.16)) - 0.5;
		uv.x += (gust * 0.030 + sin(uTime * 2.1 + uv.x * 31.0 + uv.y * 9.0) * 0.0022) * up * uWave;
	}
	float a = textureLod(tG, vec2(uv.x, min(uv.y, 0.9993) * 2.0 / 3.0), uLod).r;
	o = vec4(dec(textureLod(tF, uv, uLod).rgb) * uFrontC * a, a);
}
`;

export const STAR_V = /* glsl */ `
${NOISE}
${VIEW}
uniform sampler2D tK;
uniform vec4 uCam;
uniform float uLst, uAz0, uAz, uGain, uPx;
in vec3 dir;
in vec4 info;
out vec3 vC;
void main() {
	float cl = cos(uLst), sl = sin(uLst);
	float ch = dir.x * cl + dir.y * sl;
	float sh = dir.x * sl - dir.y * cl;
	float cp = 0.79789, sp = 0.60279;
	float up = sp * dir.z + cp * ch, no = cp * dir.z - sp * ch, ea = -sh;
	float a = uAz0 + uAz;
	vec3 W = vec3(ea * cos(a) - no * sin(a), ea * sin(a) + no * cos(a), up);
	float cs = cos(uCam.w), sn = sin(uCam.w);
	vec3 c = vec3(W.x, cs * W.z - sn * W.y, cs * W.y + sn * W.z);
	vec3 v = c * uR;
	gl_Position = vec4(v.xy / uTan, 0.0, v.z);
	vec2 uv = vec2(0.5 + c.x / c.z / (2.0 * uPT.x), 0.5 - c.y / c.z / (2.0 * uPT.y));
	float vis = c.z > 0.05 ? 1.0 - textureLod(tK, uv, 0.0).r : 0.0;
	float m = info.x;
	float ext = smoothstep(0.02, 0.30, up);
	float s = fract(dot(dir, vec3(127.1, 311.7, 74.7)));
	float tw = 1.0 + mix(0.55, 0.20, ext) * sin(uTime * (3.0 + 5.0 * s) + s * 40.0) * sin(uTime * (1.7 + 2.0 * s));
	vC = mix(vec3(dot(info.yzw, vec3(0.333))), info.yzw, 1.7) * (0.10 + 0.55 * m + 5.2 * m * m * m) * uGain * ext * vis * tw;
	gl_PointSize = (1.9 + 3.4 * m * m) * uPx;
	if (vis < 0.02) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
}
`;

export const STAR_F = /* glsl */ `
precision highp float;
in vec3 vC;
layout(location = 0) out vec4 o;
void main() {
	vec2 c = gl_PointCoord - 0.5;
	float r = dot(c, c) * 4.0;
	o = vec4(vC * exp(-r * 4.2), 0.0);
}
`;

export const AIR_V = /* glsl */ `
${NOISE}
${VIEW}
uniform sampler2D tK, tM;
uniform vec4 uCam;
uniform float uZn, uKind, uAirT, uGust, uPx, uH, uAmt, uReflect, uWz, uBurst, uFront;
uniform vec3 uLight;
in vec4 seed;
flat out vec4 vA;
flat out vec4 vB;
flat out vec3 vC;
flat out vec4 vE;
const float TAU = 6.2831853;
void main() {
	vec4 s = seed;
	float t = uAirT;
	vec3 p = vec3(0.0);
	float size = 0.02, al = 1.0, near = 0.35;
	vec3 col = uLight;
	vB = vec4(0.0);
	float s5 = fract(s.x * 91.7 + s.y * 37.3), s6 = fract(s.z * 71.1 + s.w * 53.9);
	if (uKind < 0.5) {
		float y = 1.5 + 62.0 * pow(s.y, 1.9);
		float W = 2.0 + y * 0.95, H = 2.4 + y * 0.62;
		float v = 0.75 + 0.5 * s.w;
		p.x = (fract(s.x + (t * (0.16 + 0.10 * s5) + uGust * 0.8 + 0.25 * sin(t * 0.7 + s.z * 40.0)) / W) - 0.5) * W;
		p.z = (0.5 - fract(s.z + t * v / H)) * H;
		p.y = y;
		size = 0.007 + 0.010 * s.w * s.w;
		vB = vec4(s.x * 6.28, s5, s6, 0.0);
		col *= 1.15;
	} else if (uKind < 1.5) {
		float y = 2.4 + 34.0 * pow(s.y, 1.25);
		float W = 3.0 + y * 1.05, H = 2.6 + y * 0.66;
		float v = 0.42 + 0.30 * s.w;
		float sw = sin(t * (0.9 + s5) + s.z * 40.0);
		p.x = (fract(s.x + (t * 0.42 + uGust * 2.2 + 0.32 * sw) / W) - 0.5) * W;
		p.z = (0.5 - fract(s.z + (t * v + 0.10 * cos(t * 1.7 + s.x * 30.0) - uGust * 0.3) / H)) * H;
		p.y = y;
		size = 0.017 + 0.007 * s.w;
		vB = vec4(t * (1.6 + 2.4 * s5) + s.x * 60.0, t * (1.1 + 1.9 * s6) + s.y * 60.0, s5, s6);
		col *= mix(vec3(1.0, 0.72, 0.80), vec3(1.0, 0.90, 0.93), s5);
	} else if (uKind < 2.5) {
		float y = 2.6 + 30.0 * pow(s.y, 1.1);
		float W = 3.0 + y * 1.05, H = 2.8 + y * 0.66;
		float v = 0.55 + 0.4 * s.w;
		p.x = (fract(s.x + (t * 0.55 + uGust * 2.0 + 0.5 * sin(t * 0.8 + s.z * 40.0)) / W) - 0.5) * W;
		p.z = (0.5 - fract(s.z + t * v / H)) * H;
		p.y = y;
		size = 0.030 + 0.016 * s.w;
		vB = vec4(t * (1.3 + 1.8 * s5) + s.x * 60.0, t * (0.8 + 1.5 * s6) + s.y * 60.0, s5, s6);
		col *= mix(vec3(0.22, 0.050, 0.014), vec3(0.34, 0.150, 0.030), s5);
	} else if (uKind < 3.5) {
		bool high = uCam.z - uWz > 8.0, close = s5 < 0.09;
		float y = !high ? 2.2 + 34.0 * s.y : close ? 4.0 + 60.0 * s.y : 140.0 + 290.0 * s.y;
		float m = high ? 1.0 + y * 0.012 : 1.0;
		p.y = y + 1.2 * m * sin(t * 0.21 + s.x * 50.0);
		p.x = (s.x - 0.5) * (3.0 + y * 1.05) + m * (1.1 * sin(t * (0.17 + 0.2 * s5) + s.z * 40.0) + 0.4 * sin(t * 0.63 + s.w * 30.0));
		p.z = high && close ? -y * (0.13 + 0.19 * s.z) : -uCam.z + uWz + 0.25 + (high ? 1.5 + 13.0 * s.z : 2.4 * s.z * s.z);
		p.z += 0.35 * m * sin(t * (0.3 + 0.3 * s6) + s.y * 40.0);
		size = 0.035;
		float b = fract(t * (0.16 + 0.10 * s5) + s.w * 7.0);
		al = smoothstep(0.0, 0.18, b) * (1.0 - smoothstep(0.22, 0.62, b));
		col = vec3(0.62, 1.0, 0.16) * 3.2;
	} else if (uKind < 4.5) {
		float far = pow(s.y, 1.7);
		p.y = 15.0 + 700.0 * far;
		float top = 6.0 + p.y * 0.62;
		float v = (0.42 + 0.30 * s.w) * (1.0 + 0.004 * p.y);
		float h = fract(s.z + t * v / (top + 4.0));
		p.z = -uCam.z + uWz - 0.5 + h * (top + 4.0);
		p.x = (s.x - 0.5) * (5.0 + p.y * 1.25) + sin(t * 0.22 + s.w * 50.0) * (0.35 + 0.02 * p.y) + h * top * 0.10;
		size = 0.62 + 0.10 * s5;
		al = smoothstep(0.0, 0.05, h) * (1.0 - smoothstep(0.86, 1.0, h)) * step(s5, uBurst);
		vB = vec4(sin(t * 0.6 + s.x * 50.0) * 0.16, s5, s6, 1.0);
		float fl = 0.86 + 0.14 * sin(t * (5.0 + 3.0 * s6) + s.x * 90.0) * sin(t * 2.1 + s.y * 60.0);
		col = vec3(1.0, 0.47, 0.15) * 2.6 * fl;
		near = 2.0;
	} else if (uKind < 5.5) {
		float y = 1.0 + 16.0 * s.y;
		float W = 2.0 + y, H = 2.0 + y * 0.66;
		p.x = (s.x - 0.5) * W + 0.5 * sin(t * 0.13 + s.w * 50.0);
		p.z = (fract(s.z + t * (0.05 + 0.05 * s.w) / H) - 0.5) * H;
		p.y = y;
		size = 0.005 + 0.006 * s.w;
		al = 0.25 + 0.75 * pow(max(0.5 + 0.5 * sin(t * (0.6 + s5) + s.x * 50.0), 0.0), 3.0);
		col = vec3(1.0, 0.76, 0.42) * 1.5;
	} else if (uKind < 6.5) {
		float y = 1.2 + 24.0 * pow(s.y, 1.4);
		float W = 3.0 + y * 1.05, H = 2.6 + y * 0.66;
		p.x = (fract(s.x + (t * 0.8 + 0.4 * sin(t * 0.9 + s.z * 40.0)) / W) - 0.5) * W;
		p.z = (0.5 - fract(s.z + t * (0.16 + 0.2 * s.w) * (s5 < 0.28 ? -1.0 : 1.0) / H)) * H;
		p.y = y;
		size = 0.012 + 0.018 * s.w;
		if (s5 < 0.28) {
			col = vec3(1.0, 0.30, 0.06) * (2.0 + 2.0 * sin(t * 7.0 + s.x * 90.0));
			size *= 0.6;
		} else col = vec3(0.035, 0.032, 0.030);
	} else {
		bool sky = uKind < 7.5;
		float ln = floor(s.x * (sky ? uKind > 7.1 ? 5.0 : 7.0 : 6.0)), slots = sky ? 26.0 : 24.0;
		float slot = floor(s.y * slots);
		float jit = fract(sin(ln * 12.9898 + slot * 78.233) * 43758.5453);
		float dirn = (sky ? mod(ln, 2.0) < 1.0 : ln < 3.0) ? 1.0 : -1.0;
		float g = fract((slot + 0.62 * jit) / slots + dirn * t * (sky ? 0.0085 + 0.003 * fract(ln * 0.53) : 0.012 + 0.002 * mod(ln, 3.0)));
		if (sky) {
			float mid = 260.0 + 300.0 * sin(ln * 2.4), wide = 1250.0 + 260.0 * ln;
			p = vec3(mid + wide * (2.0 * g - 1.0), 3700.0 + ln * 420.0 + 240.0 * sin(g * 4.0 + ln), 70.0 + ln * 52.0 + 34.0 * sin(g * TAU + ln)) - uCam.xyz;
			if (ln > 4.5) {
				float k = ln - 5.0;
				p = mix(vec3(330.0 + 160.0 * k, 4600.0, 110.0), vec3(-500.0 + 2300.0 * k, 6300.0, 1330.0), g) - uCam.xyz;
				p.x += 190.0 * sin(g * 3.1 + k * 2.0);
			}
			size = 5.5;
		} else {
			float row = mod(ln, 3.0);
			p = vec3(-dirn * (5.5 + row * 6.5) + (s5 < 0.5 ? -0.95 : 0.95), 150.0 + 2820.0 * g * g, 58.0 + row * 17.0 + 3.0 * sin(g * 17.0 + ln)) - uCam.xyz;
			size = 0.30;
		}
		al *= smoothstep(0.0, 0.04, g) * (1.0 - smoothstep(0.96, 1.0, g));
		col = dirn > 0.0 == sky ? vec3(1.0, 0.90, 0.74) * 5.0 : vec3(1.0, 0.10, 0.05) * 4.2;
		if (sky && jit > 0.86) col = vec3(0.35, 0.75, 1.0) * 4.5;
	}
	if (uReflect > 0.5 && uKind > 3.5 && uKind < 4.5) al *= smoothstep(0.1, 0.9, p.z - (uWz - uCam.z));
	if (uReflect > 0.5) p.z = 2.0 * (uWz - uCam.z) - p.z;
	float cs = cos(uCam.w), sn = sin(uCam.w);
	vec3 c = vec3(p.x, cs * p.z - sn * p.y, cs * p.y + sn * p.z);
	vec3 v = (c - uT) * uR;
	if (v.z < near) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
	gl_Position = vec4(v.xy / (v.z * uTan), 0.0, 1.0);
	float f = 0.5 * uH / uTan.y;
	float px = size * f / v.z;
	float coc = 0.0085 * f * abs(1.0 / v.z - 1.0 / 14.0) * (uKind < 3.0 || uKind > 4.5 && uKind < 6.6 ? 1.0 : 0.12);
	float mn = 1.35 * uPx;
	float r = sqrt(px * px + coc * coc);
	float rr = max(r, mn);
	al *= pow((px * px) / max(rr * rr, 1e-3), uKind < 0.5 ? 0.72 : 0.86);
	if (uKind > 6.5) { rr = max(px * 0.8, 1.7 * uPx); al = al > 0.0 ? smoothstep(0.0, 0.01, al) * mix(0.55, 1.0, clamp(px / (3.0 * uPx), 0.0, 1.0)) : 0.0; }
	if (uKind > 2.5 && uKind < 3.5) { rr = max(px * 2.3, 2.6 * uPx); al = smoothstep(0.0, 0.4, max(al, 0.0)); }
	if (uKind > 3.5 && uKind < 4.5) { rr = max(px * 1.5, 2.2 * uPx); al = step(0.001, al) * smoothstep(0.0, 0.02, al) * mix(0.42, 1.0, clamp(px / (4.0 * uPx), 0.0, 1.0)); }
	vec2 uv = vec2(0.5 + c.x / c.z / (2.0 * uPT.x), 0.5 - c.y / c.z / (2.0 * uPT.y));
	vec2 ti = clamp(uv, vec2(0.001), vec2(0.999)) * 0.5;
	float ds = textureLod(tM, ti, 0.0).r;
	float k = textureLod(tK, clamp(uv, 0.0, 1.0), 0.0).r;
	float zs = uZn / max(ds * ds, 1e-4);
	float hid = c.z > zs * 1.03 ? k : 0.0;
	if (uReflect > 0.5) {
		float wm = textureLod(tM, ti + 0.5, 0.0).r;
		hid = 1.0 - wm;
		float gz = clamp(-c.y / length(c) + sn, 0.0, 1.0);
		al *= mix(0.55, 0.10, smoothstep(0.02, 0.35, gz));
	}
	if (uFront > 0.5 && c.z < uFront) hid = 1.0;
	al *= (1.0 - hid) * uAmt;
	gl_PointSize = min(rr * 2.0, 640.0);
	if (al <= 0.0015) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
	vA = vec4(al, rr, coc / max(px, 1e-3), uKind);
	vC = col;
	vE = vec4(uv, vec2(min(rr * 2.0, 640.0) * uTan.y / uH) / uPT);
}
`;

export const AIR_F = /* glsl */ `
precision highp float;
precision highp sampler2D;
flat in vec4 vA;
flat in vec4 vB;
flat in vec3 vC;
flat in vec4 vE;
uniform float uReflect;
uniform sampler2D tM;
layout(location = 0) out vec4 o;
void main() {
	vec2 c = gl_PointCoord * 2.0 - 1.0;
	float kind = vA.w, aa = 1.5 / vA.y;
	float blur = clamp(vA.z, 0.0, 1.0);
	float a = 0.0;
	vec3 col = vC;
	float onWater = 1.0;
	if (uReflect > 0.5) onWater = smoothstep(0.35, 0.65, textureLod(tM, clamp(vE.xy + (gl_PointCoord - 0.5) * vE.zw, vec2(0.001), vec2(0.999)) * 0.5 + 0.5, 0.0).r);
	if (kind < 0.5) {
		float th = atan(c.y, abs(c.x) < 1e-5 ? 1e-5 : c.x);
		float r = length(c) * (1.0 + (0.06 * sin(th * 3.0 + vB.x) + 0.05 * sin(th * 5.0 - vB.x * 2.0)) * (1.0 - blur));
		a = exp(-r * r * 2.6) * (1.0 - smoothstep(0.55, 1.0, r)) * 1.15;
	} else if (kind < 2.5) {
		float ca = cos(vB.x), sa = sin(vB.x);
		vec2 q = vec2(c.x * ca + c.y * sa, -c.x * sa + c.y * ca);
		float th = mix(0.16, 1.0, abs(cos(vB.y)));
		q.y /= mix(th, 1.0, blur);
		float d;
		if (kind < 1.5) {
			q *= mix(1.12, 1.0, blur);
			d = length(vec2(q.x * (1.72 - 0.44 * q.y), q.y)) + (0.12 * (1.0 - smoothstep(0.0, 0.14, abs(q.x))) * smoothstep(0.62, 1.0, q.y)) * (1.0 - blur);
			float bow = q.x * 0.55 + (q.y - 0.2) * 0.35 * sin(vB.y);
			col *= 0.80 + 0.34 * bow + 0.10 * cos(q.x * 9.0) * (1.0 - blur);
			col *= mix(vec3(1.0, 0.72, 0.80), vec3(1.0), smoothstep(-1.0, 0.1, q.y));
		} else {
			q.x += 0.10 * sin(q.y * 2.4 + vB.z * 6.0);
			float tip = clamp((q.y + 1.0) * 0.5, 0.0, 1.0);
			float hw = 0.50 * pow(max(sin(3.1416 * pow(tip, 0.72)), 0.0), 0.85) + 0.02;
			hw *= 1.0 - 0.10 * (1.0 - blur) * abs(sin(q.y * 15.0));
			d = abs(q.y) > 1.0 ? 2.0 : 0.5 + 0.5 * abs(q.x) / max(hw, 0.02);
			d = mix(d, length(vec2(q.x * 1.6, q.y)), blur);
			float vein = exp(-abs(q.x) * 26.0) + 0.5 * exp(-abs(abs(q.x) - 0.22 * fract(q.y * 3.0 + abs(q.x) * 2.0)) * 30.0);
			col *= 1.0 - 0.22 * vein * (1.0 - blur);
			col *= 0.72 + 0.50 * smoothstep(-0.7, 0.8, q.x * sin(vB.y) + 0.4 * q.y);
		}
		float e = max(aa * 1.6, blur * 0.75);
		a = 1.0 - smoothstep(1.0 - e, 1.0, d);
		col *= 0.62 + 0.55 * abs(cos(vB.y)) * (0.7 + 0.3 * sin(vB.x));
	} else if (kind < 3.5) {
		float r = dot(c, c);
		a = exp(-r * 16.0) + 0.16 * exp(-r * 3.6) * (1.0 - r);
		a = max(a, 0.0);
	} else if (kind < 4.5) {
		if (vA.y < 4.0) a = exp(-dot(c, c) * 3.2) * 1.5;
		else {
			float ca = cos(vB.x), sa = sin(vB.x);
			vec2 q = vec2(c.x * ca + c.y * sa, -c.x * sa + c.y * ca) * 1.6;
			if (uReflect > 0.5) q.y = -q.y;
			float y = -q.y;
			float hw = mix(0.42, 0.64, smoothstep(-0.90, 0.42, y)) * sqrt(max(0.0, 1.0 - pow(max(y - 0.12, 0.0) / 0.84, 3.2)));
			float e = max(aa * 2.2, 0.035);
			a = (1.0 - smoothstep(hw - e, hw + e, abs(q.x))) * smoothstep(-0.88 - e, -0.88 + e, y) * step(y, 0.97);
			float u = clamp(q.x / max(hw, 0.05), -1.0, 1.0);
			vec2 fq = vec2(q.x * 1.25, y + 0.66);
			float fl = exp(-dot(fq, fq) * 1.9);
			float bone = (abs(asin(u)) / 1.5708 - 0.36) * 16.0;
			float rib = 1.0 - 0.13 * exp(-bone * bone);
			float edge = 1.0 - 0.55 * pow(abs(u), 3.0);
			float mott = 0.93 + 0.07 * sin(q.x * 9.0 + vB.y * 40.0) * sin(q.y * 7.0 + vB.z * 40.0);
			vec3 body = mix(vec3(0.72, 0.17, 0.035), vec3(1.0, 0.56, 0.20), clamp(fl * 1.5, 0.0, 1.0)) * (0.26 + 2.1 * fl) * rib * edge * mott;
			vec2 fk = vec2(q.x * 5.4, (y + 0.80) * 6.0);
			body += vec3(1.0, 0.76, 0.42) * 5.0 * exp(-dot(fk, fk));
			col = body * dot(vC, vec3(0.36)) * a + vec3(1.0, 0.45, 0.14) * max(exp(-dot(c, c) * 3.0) - 0.05, 0.0) * 0.07 * vC.r;
			o = vec4(col * vA.x, a * vA.x) * onWater;
			return;
		}
	} else if (kind < 6.5) {
		float r = length(c);
		a = exp(-r * r * 2.4) * (1.0 - smoothstep(0.6, 1.0, r));
	} else {
		a = exp(-dot(c, c) * 4.5);
	}
	a *= vA.x * onWater;
	bool add = kind > 2.5 && kind < 6.0 || kind > 6.6;
	o = vec4(col * a, add ? 0.0 : a);
}
`;

export const HERO_V = /* glsl */ `
${VIEW}
uniform vec4 uCam;
uniform vec4 uHero;
uniform float uFlip, uWz;
in vec3 position;
out vec2 vQ;
void main() {
	vec3 p = uHero.xyz;
	if (uFlip > 0.5) p.z = 2.0 * (uWz - uCam.z) - p.z;
	float cs = cos(uCam.w), sn = sin(uCam.w);
	vec3 c = vec3(p.x, cs * p.z - sn * p.y, cs * p.y + sn * p.z);
	vec3 v = (c - uT) * uR;
	vQ = position.xy * vec2(1.0, uFlip > 0.5 ? -1.0 : 1.0);
	gl_Position = v.z < 0.2 ? vec4(2.0, 2.0, 2.0, 1.0) : vec4((v.xy + position.xy * uHero.w) / (v.z * uTan), 0.0, 1.0);
}
`;

export const HERO_F = /* glsl */ `
${NOISE}
uniform sampler2D tW;
uniform float uHeroA, uFlip, uTime, uInk;
in vec2 vQ;
layout(location = 0) out vec4 o;
void main() {
	float an = sin(uTime * 0.55) * 0.045;
	float ca = cos(an), sa = sin(an);
	vec2 q = vec2(vQ.x * ca + vQ.y * sa, -vQ.x * sa + vQ.y * ca) * 1.55;
	if (uFlip > 0.5) q.x += (vn(vec2(q.y * 5.0, uTime * 1.3)) - 0.5) * 0.10;
	float y = q.y;
	float top = pow(max(y - 0.12, 0.0) / 0.84, 3.2);
	float hw = mix(0.44, 0.66, smoothstep(-0.90, 0.40, y)) * sqrt(max(0.0, 1.0 - top));
	float e = max(fwidth(q.x) * 1.4, 0.006);
	float a = (1.0 - smoothstep(hw - e, hw + e, abs(q.x))) * smoothstep(-0.90 - e, -0.90 + e, y) * step(y, 0.97);
	float u = clamp(q.x / max(hw, 0.05), -1.0, 1.0);
	float arc = asin(u) / 1.5708;
	float fl = 0.93 + 0.07 * sin(uTime * 7.3) * sin(uTime * 3.1 + 1.0);
	float fire = exp(-dot(vec2(q.x * 1.25, y + 0.66), vec2(q.x * 1.25, y + 0.66)) * 1.75) * fl;
	float paper = 0.90 + 0.16 * (fbm(vec2(arc * 9.0, y * 13.0)) - 0.5) + 0.05 * (vn(vec2(arc * 70.0, y * 9.0)) - 0.5);
	vec2 bone = vec2((abs(arc) - 0.36) * 34.0, (y + 0.86) * 24.0);
	float rib = 1.0 - 0.22 * exp(-bone.x * bone.x) - 0.30 * exp(-bone.y * bone.y);
	float edge = 1.0 - 0.52 * pow(abs(u), 3.0);
	vec3 body = mix(vec3(0.78, 0.23, 0.055), vec3(1.0, 0.63, 0.27), clamp(fire * 1.5, 0.0, 1.0)) * (0.42 + 2.5 * fire) * paper * rib * edge;
	vec2 fq = vec2(q.x * 5.6, (y + 0.80) * 6.0);
	body += vec3(1.0, 0.78, 0.44) * 4.2 * exp(-dot(fq, fq)) * fl;
	vec2 tuv = vec2(0.5 + arc * 0.60, 0.5 + (y - 0.06) * 0.62);
	float ink = tuv.x > 0.0 && tuv.x < 1.0 && tuv.y > 0.0 && tuv.y < 1.0 ? texture(tW, tuv).r : 0.0;
	body *= 1.0 - ink * uInk * vec3(0.86, 0.93, 0.97);
	float gl = exp(-dot(vQ, vQ) * 2.6) - 0.074;
	vec3 halo = vec3(1.0, 0.46, 0.15) * max(gl, 0.0) * 0.16;
	float k = uHeroA * (uFlip > 0.5 ? 0.38 : 1.0);
	o = vec4((body * a * 1.35 + halo) * k, a * k);
}
`;

export const TRAIL_V = /* glsl */ `
${NOISE}
${VIEW}
uniform sampler2D tK;
uniform vec4 uCam;
uniform float uMode, uAirT, uAmt, uH, uPx;
uniform vec3 uFrom;
in vec2 strip;
in vec4 seed;
out vec2 vS;
flat out vec4 vI;
vec3 at(float u) {
	if (uMode < 0.5) {
		float r = 420.0 * sqrt(seed.x), an = seed.y * 6.2831853;
		vec3 a = uFrom + vec3(cos(an) * r, 0.0, sin(an) * r);
		vec3 b = vec3((seed.z - 0.30) * 26000.0, 24000.0 + 14000.0 * seed.w, 9000.0 + 9000.0 * fract(seed.x * 17.3));
		float e = u * u;
		return a + vec3(0.0, u * 900.0, 0.0) + (b - a) * e;
	}
	float az = (seed.x - 0.5) * 1.5, el = 0.30 + 0.55 * seed.y;
	vec2 d = vec2(seed.z < 0.5 ? -1.0 : 1.0, -0.42 - 0.5 * seed.w) * 0.34;
	float A = az + d.x * u, E = el + d.y * u;
	return vec3(sin(A) * cos(E), cos(A) * cos(E), sin(E)) * 9000.0;
}
vec4 proj(vec3 p, out vec3 c) {
	float cs = cos(uCam.w), sn = sin(uCam.w);
	c = vec3(p.x, cs * p.z - sn * p.y, cs * p.y + sn * p.z);
	vec3 v = (c - uT) * uR;
	return vec4(v.xy / uTan, 0.0, max(v.z, 0.001));
}
void main() {
	float T, len, w, life;
	if (uMode < 0.5) {
		float per = 13.0 + 9.0 * seed.w;
		T = fract(uAirT / per + seed.y * 3.7);
		len = 0.16;
		w = 1.5;
	} else {
		float per = 9.0 + 16.0 * seed.w;
		float g = uAirT / per + seed.x * 5.1;
		float f = fract(g) * per;
		T = f / 0.85;
		len = 0.42;
		w = 1.2;
		if (T > 1.6) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
	}
	float u = T - (1.0 - strip.x) * len;
	life = uMode < 0.5 ? smoothstep(0.0, 0.03, u) * (1.0 - smoothstep(0.55, 1.0, T)) : smoothstep(0.0, 0.1, u) * (1.0 - smoothstep(0.7, 1.0, u)) * step(u, 1.0);
	u = clamp(u, 0.0, 1.0);
	vec3 c, c2;
	vec4 a = proj(at(u), c), b = proj(at(u + 0.004), c2);
	vec2 res = vec2(uH * uTan.x / uTan.y, uH);
	vec2 d = (b.xy / b.w - a.xy / a.w) * res;
	vec2 n = length(d) > 1e-6 ? normalize(vec2(-d.y, d.x)) : vec2(0.0, 1.0);
	float wd = w * uPx * mix(0.4, 1.0, strip.x) * 2.2;
	a.xy = a.xy / a.w + n * strip.y * wd / res * 2.0;
	gl_Position = vec4(a.xy, 0.0, 1.0);
	vec2 uv = vec2(0.5 + c.x / c.z / (2.0 * uPT.x), 0.5 - c.y / c.z / (2.0 * uPT.y));
	float k = textureLod(tK, clamp(uv, 0.0, 1.0), 0.0).r;
	vS = strip;
	vI = vec4(life * uAmt * (1.0 - k), seed.w, T, uMode);
	vI.x = uMode < 0.5 ? life * uAmt * mix(1.0, 1.0 - k, step(0.10, T)) : vI.x;
}
`;

export const TRAIL_F = /* glsl */ `
precision highp float;
in vec2 vS;
flat in vec4 vI;
layout(location = 0) out vec4 o;
void main() {
	float g = exp(-vS.y * vS.y * 5.0) * pow(max(vS.x, 0.0), 2.6);
	float hd = smoothstep(0.985, 1.0, vS.x) * exp(-vS.y * vS.y * 5.0);
	vec3 c = vI.w < 0.5 ? mix(vec3(0.42, 0.70, 1.0), vec3(1.0, 0.76, 0.50), step(0.62, vI.y)) : vec3(0.80, 0.90, 1.0);
	o = vec4(c * (g * 1.7 + hd * 7.0) * vI.x, 0.0);
}
`;

export const COMP = /* glsl */ `
precision highp float;
precision highp sampler2D;
uniform sampler2D t0, t1;
uniform float uMix, uDir;
in vec2 vP;
layout(location = 0) out vec4 o;
void main() {
	vec2 uv = vP * 0.5 + 0.5;
	vec4 a = texture(t0, uv), b = texture(t1, uv);
	float k = uMix;
	if (uDir > 0.5) k = smoothstep(b.a - 0.09, b.a + 0.09, uMix * 1.2 - 0.1);
	else if (uDir < -0.5) k = 1.0 - smoothstep(a.a - 0.09, a.a + 0.09, (1.0 - uMix) * 1.2 - 0.1);
	else k = k * k * (3.0 - 2.0 * k);
	o = mix(a, b, k);
}
`;

export const DOWN = /* glsl */ `
precision highp float;
precision highp sampler2D;
uniform sampler2D tI;
uniform vec2 uPix;
uniform float uFirst;
in vec2 vP;
layout(location = 0) out vec4 o;
vec4 g(vec2 p) {
	vec4 c = texture(tI, p);
	if (uFirst > 0.5) {
		c.rgb = min(c.rgb, vec3(60.0));
		float l = max(c.r, max(c.g, c.b));
		c = vec4(c.rgb * smoothstep(0.55, 1.6, l) * max(l - 0.55, 0.0) / max(l, 1e-4), min(l, 3.0));
	}
	return c;
}
void main() {
	vec2 uv = vP * 0.5 + 0.5;
	vec4 a = g(uv + uPix * vec2(-1.0, -1.0)) + g(uv + uPix * vec2(1.0, -1.0)) + g(uv + uPix * vec2(-1.0, 1.0)) + g(uv + uPix * vec2(1.0, 1.0));
	vec4 b = g(uv + uPix * vec2(-2.0, 0.0)) + g(uv + uPix * vec2(2.0, 0.0)) + g(uv + uPix * vec2(0.0, -2.0)) + g(uv + uPix * vec2(0.0, 2.0));
	o = a * 0.155 + b * 0.065 + g(uv) * 0.12;
}
`;

export const UP = /* glsl */ `
precision highp float;
precision highp sampler2D;
uniform sampler2D tI, tJ;
uniform vec2 uPix;
uniform float uW;
uniform vec3 uTint;
in vec2 vP;
layout(location = 0) out vec4 o;
void main() {
	vec2 uv = vP * 0.5 + 0.5;
	vec4 s = texture(tI, uv) * 4.0;
	for (int i = 0; i < 4; i++) {
		vec2 d = vec2(i < 2 ? -1.0 : 1.0, (i & 1) == 0 ? -1.0 : 1.0);
		s += texture(tI, uv + d * uPix);
		s += texture(tI, uv + (i < 2 ? vec2(d.y, 0.0) : vec2(0.0, d.y)) * uPix) * 2.0;
	}
	o = vec4(s.rgb / 16.0 * uTint * uW + texture(tJ, uv).rgb, s.a / 16.0);
}
`;

export const FINAL = /* glsl */ `
${NOISE}
uniform sampler2D tI, tG;
uniform vec2 uRes;
uniform float uTime, uExp, uFade, uWhite, uRewind, uWarm, uDream, uDull, uGrain;
uniform vec2 uCorner;
uniform vec3 uWords;
uniform vec4 uVeil;
uniform float uBurn;
in vec2 vP;
layout(location = 0) out vec4 o;
float tame(vec3 c, float hi, float lo, float v) { return mix(1.0, min(1.0, hi / (lo + max(c.r, max(c.g, c.b)))), v); }
const mat3 IN = mat3(0.842479062253094, 0.0423282422610123, 0.0423756549057051, 0.0784335999999992, 0.878468636469772, 0.0784336, 0.0792237451477643, 0.0791661274605434, 0.879142973793104);
const mat3 OUT = mat3(1.19687900512017, -0.0528968517574562, -0.0529716355144438, -0.0980208811401368, 1.15190312990417, -0.0980434501171241, -0.0990297440797205, -0.0989611768448433, 1.15107367264116);
vec3 agx(vec3 c) {
	c = IN * max(c, 0.0);
	c = clamp((log2(max(c, 1e-10)) + 12.47393) / 16.5, 0.0, 1.0);
	vec3 x2 = c * c, x4 = x2 * x2;
	c = 15.5 * x4 * x2 - 40.14 * x4 * c + 31.96 * x4 - 6.868 * x2 * c + 0.4298 * x2 + 0.1191 * c - 0.00232;
	float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
	c = l + (c - l) * (1.26 - 0.75 * uDull);
	c = pow(max(c, 0.0), vec3(1.24));
	return clamp(OUT * c, 0.0, 1.0);
}
vec3 hdr(vec2 uv) { return texture(tI, uv).rgb; }
void main() {
	vec2 uv = vP * 0.5 + 0.5;
	vec2 px = 1.0 / uRes;
	if (uRewind > 0.0) {
		float band = smoothstep(0.90, 0.97, vn(vec2(uv.y * 14.0, uTime * 9.0)));
		uv.x += ((vn(vec2(uv.y * 170.0, uTime * 37.0)) - 0.5) * 0.0035 + band * 0.010) * uRewind;
	}
	vec2 rd = vP * uRes / max(uRes.x, uRes.y);
	float r2 = dot(rd, rd);
	vec2 ca = vP * r2 * (0.00035 + 0.0035 * uRewind);
	vec3 c = hdr(uv);
	c.r = hdr(uv + ca).r;
	c.b = hdr(uv - ca).b;
	vec3 nb = hdr(uv + vec2(px.x, 0.0)) + hdr(uv - vec2(px.x, 0.0)) + hdr(uv + vec2(0.0, px.y)) + hdr(uv - vec2(0.0, px.y));
	vec3 sharp = c + (c - nb * 0.25) * 0.28;
	c = clamp(sharp, min(c, nb * 0.25) * 0.72, max(c, nb * 0.25) * 1.28 + 0.002);
	vec2 q = vP * 0.5 + 0.5;
	float under = uVeil.z * (1.0 - smoothstep(uVeil.w - 0.05, uVeil.w + 0.18, q.y));
	if (under > 0.01) {
		vec3 s = vec3(0.0);
		float turn = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) * 6.2832;
		for (int i = 0; i < 18; i++) {
			float t = float(i) * 2.39996 + turn;
			s += min(hdr(uv + vec2(cos(t), sin(t)) * px * sqrt((float(i) + 0.5) / 18.0) * under * uRes.y * 0.0085), vec3(4.0));
		}
		c = mix(c, s / 18.0, smoothstep(0.0, 0.45, under));
	}
	vec4 g = texture(tG, uv);
	c += g.rgb * (0.030 + 0.050 * uDream);
	c *= uExp;
	c *= mix(vec3(1.0), vec3(1.10, 0.98, 0.86), uWarm);
	float vig = 1.0 - 0.40 * smoothstep(0.18, 1.15, r2);
	c *= vig;
	vec2 off = vec2((q.x - 0.5) / 0.52, (q.y - uWords.x) / uWords.y);
	off *= off;
	float w = uWords.z * mix(0.62, 1.0, exp(-off.y - off.x * off.x));
	w = max(w, uVeil.x * 0.95 * (1.0 - smoothstep(0.0, 1.0, length(vec2(q.x, 1.0 - q.y) / uCorner))));
	w = max(w, uVeil.y * 0.8 * (1.0 - smoothstep(0.03, 0.17, q.y)));
	float lit = max(g.a * uExp * vig, 1e-4);
	c *= min(mix(1.0, pow(min(1.0, uBurn / lit), 0.85), w), mix(1.0, pow(min(1.0, uBurn * 0.55 / lit), 0.9), under));
	float inv = max(1.0 - uFade, 0.0);
	c *= inv * inv;
	c += vec3(1.0, 0.93, 0.82) * uWhite * uWhite * 9.0;
	c = agx(c);
	if (uRewind > 0.0) {
		float l = dot(c, vec3(0.3, 0.59, 0.11));
		c = mix(c, vec3(l) * vec3(0.90, 0.97, 1.08), 0.38 * uRewind);
	}
	c *= tame(c, 0.62, 0.42, w * 0.7 * (1.0 - uWhite));
	c *= tame(c, 0.46, 0.36, under);
	float l = dot(c, vec3(0.3, 0.59, 0.11));
	float ft = floor(uTime * 24.0);
	vec4 n = textureLod(tN, gl_FragCoord.xy / 256.0 / max(1.0, uRes.y / 1100.0) + fract(ft * vec2(0.7548, 0.5698)), 0.0);
	float gr = (n.g + n.b - 1.0);
	c += gr * uGrain * mix(0.020, 0.014, l) * (1.0 + 3.0 * uRewind);
	c = mix(c, vec3(1.0, 0.985, 0.955), smoothstep(0.55, 1.0, uWhite));
	c *= smoothstep(0.0, 0.12, inv);
	o = vec4(c, 1.0);
}
`;
