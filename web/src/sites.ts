/** Places on the map that have no figure of their own, and why. */
import { BrickWall, Car, CircleHelp, Factory, Fuel, type LucideIcon, Pickaxe, Sun, Trash2, Wine } from "lucide-react";
import type { SiteKind } from "./api";
import { t } from "./lang";
import { PARTS } from "./parts";

export const KINDS: Record<SiteKind, { icon: LucideIcon; ink?: string; name: string; why: string }> = {
  cement: { icon: Factory, name: t("Цементный завод", "Cement plant"), why: "" },
  lime: {
    icon: Pickaxe,
    name: t("Известковый завод", "Lime plant"),
    why: t(
      "Возможно, не работает: с 2022 года спутник не видит здесь тепла.",
      "It may be closed: satellites have seen no heat here since 2022.",
    ),
  },
  glass: {
    icon: Wine,
    name: t("Стекольный завод", "Glass plant"),
    why: t("Нет данных о топливе и выпуске.", "No data on fuel or output."),
  },
  vehicles: {
    icon: Car,
    name: t("Автозавод", "Car plant"),
    why: t(
      "Нет данных о топливе. Газ из сети учтён в сумме области.",
      "No data on fuel. Gas from the network is in the region’s total.",
    ),
  },
  bricks: {
    icon: BrickWall,
    name: t("Кирпичный завод", "Brick works"),
    why: t("Вероятно, топит углём. Сколько, неизвестно.", "It probably burns coal. How much is unknown."),
  },
  dump: {
    icon: Trash2,
    ink: PARTS.waste!.ink,
    name: t("Свалка", "Dump"),
    why: t(
      "Метан учтён в «Отходах» по району. Доля этой свалки неизвестна.",
      "Its methane is counted in the district’s waste. This dump’s share is unknown.",
    ),
  },
  heat: {
    icon: CircleHelp,
    name: t("Неизвестный источник тепла", "Unknown heat source"),
    why: t(
      "Спутник видит тепло по ночам. Рядом карьеры, вероятно, обжигают известь или гипс.",
      "A satellite sees heat at night. There are quarries nearby, so it is probably a lime or gypsum kiln.",
    ),
  },
  compressor: {
    icon: Fuel,
    name: t("Компрессорная станция", "Compressor station"),
    why: t(
      "Спутники дважды видели здесь утечку метана. Для годовой оценки этого мало.",
      "Satellites saw a methane leak here twice. That is too little for a yearly estimate.",
    ),
  },
  solar: { icon: Sun, ink: PARTS.stationary_energy!.ink, name: t("Солнечная станция", "Solar farm"), why: "" },
};

/** Proper names, by how the API's name starts. The rest are known only by what they are. */
const NAMES: [start: string, name: string][] = [
  ["New Jizzakh Lime", t("New Jizzakh Lime Factory, вероятное место", "New Jizzakh Lime Factory, probable place")],
  ["BYD", "BYD Uzbekistan"],
  ["ADM", "ADM Jizzakh"],
  ["MingYuan", "MingYuan Silu"],
  ["Dump of Jizzakh", t("Город Джизак", "Jizzakh city")],
  ["Bog'don", t("Богдон, 500 МВт", "Bog‘don, 500 MW")],
  ["Gallaorol solar", t("Галляарал, 220 МВт", "Gallaorol, 220 MW")],
];
export const siteName = (name: string) => NAMES.find(([start]) => name.startsWith(start))?.[1];
