export let EN = document.documentElement.lang === "en";
export const t = <T>(ja: T, en: T): T => (EN ? en : ja);

export function both<T extends object>(make: () => T): T {
	const made: T[] = [];
	const now = () => (made[Number(EN)] ??= make());
	return new Proxy(now(), { get: (_, key) => Reflect.get(now(), key) });
}

export function turn(url: string) {
	EN = !EN;
	document.documentElement.lang = t("ja", "en");
	history.replaceState(null, "", url);
	void fetch(url)
		.then((r) => r.text())
		.then((html) => {
			const page = new DOMParser().parseFromString(html, "text/html");
			document.title = page.title;
			document.getElementById("about")?.replaceWith(page.getElementById("about") ?? "");
		})
		.catch(() => undefined);
}
