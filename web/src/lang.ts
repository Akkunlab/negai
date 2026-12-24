export const EN = document.documentElement.lang === "en";
export const t = <T>(ja: T, en: T): T => (EN ? en : ja);
