export async function retry<T>(job: () => Promise<T>, times: number): Promise<T> {
	for (let i = 1; ; i++)
		try {
			return await job();
		} catch (e) {
			if (i >= times) throw e;
			await new Promise((r) => setTimeout(r, 400 * i * i));
		}
}
