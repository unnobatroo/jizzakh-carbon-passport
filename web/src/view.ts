import { useEffect, useState } from "react";
import { type Area, REGION } from "./api";
import { langQuery } from "./lang";

export type View = { code: string; year: number };

function viewFromAddress(areas: Area[]): View {
  const query = new URLSearchParams(location.search);
  const years = areas[0]!.years.map((y) => y.year);
  return {
    code: areas.find((a) => a.unit.code === query.get("area"))?.unit.code ?? REGION,
    year: years.find((y) => y === Number(query.get("year"))) ?? years.at(-1)!,
  };
}

/** The area and year on the page. The address holds them, so a link opens the same place. `page` comes before them in it. */
export function useView(areas: Area[], page = "") {
  const [{ code, year }, setView] = useState(() => viewFromAddress(areas));
  useEffect(() => {
    if (!window.SNAPSHOT)
      history.replaceState(null, "", `?${page}area=${code}&year=${year}${langQuery}${location.hash}`);
  }, [page, code, year]);
  return {
    area: areas.find((a) => a.unit.code === code)!,
    code,
    year,
    setCode: (next: string) => setView((v) => ({ ...v, code: next })),
    setYear: (next: number) => setView((v) => ({ ...v, year: next })),
  };
}
