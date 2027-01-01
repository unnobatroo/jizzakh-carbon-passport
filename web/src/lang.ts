/** The page's language: from the address, then the reader's last choice, then their system. Everyone but Russian and Uzbek systems gets English. */
type Lang = "ru" | "en";
const isLang = (value: string | null): value is Lang => value === "ru" || value === "en";
const asked = new URLSearchParams(location.search).get("lang");
let chosen: string | null = null;
try {
  chosen = localStorage.getItem("lang");
} catch {
  // Storage is blocked: the choice then lives in the address alone.
}
export const LANG: Lang = isLang(asked)
  ? asked
  : isLang(chosen)
    ? chosen
    : /^(ru|uz)\b/i.test(navigator.language)
      ? "ru"
      : "en";
export const OTHER: Lang = LANG === "ru" ? "en" : "ru";
export const remember = (lang: Lang) => {
  try {
    localStorage.setItem("lang", lang);
  } catch {
    // Storage is blocked, and the link names the language anyway.
  }
};
/** Keeps a language the address names, so that a shared link opens in it. */
export const langQuery = isLang(asked) ? `&lang=${asked}` : "";

/** Both wordings stand side by side, so neither can be forgotten. */
export const t = <T>(ru: T, en: T): T => (LANG === "ru" ? ru : en);

document.documentElement.lang = LANG;
document.title = t("Углеродный паспорт Джизакской области", "Carbon passport of Jizzakh Region");
