import full400 from "@fontsource/shippori-mincho/files/shippori-mincho-japanese-400-normal.woff2";
import full600 from "@fontsource/shippori-mincho/files/shippori-mincho-japanese-600-normal.woff2";
import coverMincho400 from "./fonts/cover-shippori-mincho-400.woff2?inline";
import coverMincho600 from "./fonts/cover-shippori-mincho-600.woff2?inline";
import coverGothic400 from "./fonts/cover-zen-kaku-gothic-new-400.woff2?inline";
import mincho400 from "./fonts/shippori-mincho-400.woff2";
import mincho600 from "./fonts/shippori-mincho-600.woff2";
import gothic400 from "./fonts/zen-kaku-gothic-new-400.woff2";
import gothic500 from "./fonts/zen-kaku-gothic-new-500.woff2";
import { retry } from "./net";

type Face = [family: string, weight: string, url: string];

function pack(faces: Face[]): () => Promise<unknown> {
	let job: Promise<unknown> | null = null;
	return () => {
		job ??= Promise.allSettled(
			faces.map(([family, weight, url]) => retry(async () => document.fonts.add(await new FontFace(family, `url("${url}")`, { weight }).load()), 4)),
		);
		return job;
	};
}

export const coverType = pack([
	["Cover Mincho", "400", coverMincho400],
	["Cover Mincho", "600", coverMincho600],
	["Cover Gothic", "400", coverGothic400],
]);
export const storyType = pack([
	["Shippori Mincho", "400", mincho400],
	["Shippori Mincho", "600", mincho600],
	["Zen Kaku Gothic New", "400", gothic400],
	["Zen Kaku Gothic New", "500", gothic500],
]);
export const wishType = pack([
	["Shippori Mincho Full", "400", full400],
	["Shippori Mincho Full", "600", full600],
]);
