import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

/** Russian typesetting: a short word stays with the next one, a number with its unit, a dash with the word before it. */
const russian: Plugin = {
  name: "russian-line-breaks",
  enforce: "pre",
  transform: (code, id) =>
    /\/src\/[^?]+\.tsx?$/.test(id)
      ? code
          .replace(/(?<=[\s(«>"`])([А-Яа-яЁё]{1,2}) (?=[\d«А-Яа-яЁёA-Z$])/g, "$1\u00a0")
          .replace(/(?<=[\d}]) (?=(т|кг|км|тыс|млн|год|года|годах|году)(?![а-яё]))/g, "\u00a0")
          .replace(/(?<=тыс\.|млн) (?=т\s)/g, "\u00a0")
          .replace(/ (?=—)/g, "\u00a0")
      : undefined,
};

export default defineConfig({
  plugins: [russian, react()],
  server: { proxy: { "/api": "http://localhost:8000" } },
  build: { chunkSizeWarningLimit: 1500 }, // MapLibre is needed on the first screen
});
