const HEAD = 384 * 1024;

export async function grab(url: string, first?: (head: ArrayBuffer) => void): Promise<ArrayBuffer> {
	const r = await fetch(url);
	if (!r.ok) throw new Error(`${r.status} ${url}`);
	if (!first || !r.body) return r.arrayBuffer();
	const got: Uint8Array[] = [];
	let size = 0;
	for (const body = r.body.getReader(); ; ) {
		const { done, value } = await body.read();
		if (done) return new Blob(got).arrayBuffer();
		got.push(value);
		size += value.length;
		if (size >= HEAD && size - value.length < HEAD) first(await new Blob(got).arrayBuffer());
	}
}

export async function retry<T>(job: () => Promise<T>, times: number): Promise<T> {
	for (let i = 1; ; i++)
		try {
			return await job();
		} catch (e) {
			if (i >= times) throw e;
			await new Promise((r) => setTimeout(r, 400 * i * i));
		}
}
