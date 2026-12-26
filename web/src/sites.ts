/** Places on the map that have no figure of their own, and why. */
import { BrickWall, Car, CircleHelp, Factory, Fuel, type LucideIcon, Pickaxe, Sun, Trash2, Wine } from "lucide-react";
import type { SiteKind } from "./api";

export const KINDS: Record<SiteKind, { icon: LucideIcon; name: string; why: string }> = {
  cement: { icon: Factory, name: "Цементный завод", why: "" },
  lime: { icon: Pickaxe, name: "Известковый завод", why: "Возможно, не работает: с 2022 года спутник не видит здесь тепла." },
  glass: { icon: Wine, name: "Стекольный завод", why: "Нет данных о топливе и выпуске." },
  vehicles: { icon: Car, name: "Автозавод", why: "Нет данных о топливе. Газ из сети учтён в сумме области." },
  bricks: { icon: BrickWall, name: "Кирпичный завод", why: "Вероятно, топит углём. Сколько, неизвестно." },
  dump: { icon: Trash2, name: "Свалка", why: "Метан учтён в «Отходах» по району. Доля этой свалки неизвестна." },
  heat: { icon: CircleHelp, name: "Неизвестный источник тепла", why: "Спутник видит тепло по ночам. Рядом карьеры, вероятно, обжигают известь или гипс." },
  compressor: { icon: Fuel, name: "Компрессорная станция", why: "Спутники дважды видели здесь утечку метана. Для годовой оценки этого мало." },
  solar: { icon: Sun, name: "Солнечная станция", why: "" },
};

/** Proper names, by how the API's name starts. The rest are known only by what they are. */
const NAMES: [start: string, name: string][] = [
  ["New Jizzakh Lime", "New Jizzakh Lime Factory, вероятное место"],
  ["BYD", "BYD Uzbekistan"],
  ["ADM", "ADM Jizzakh"],
  ["MingYuan", "MingYuan Silu"],
  ["Dump of Jizzakh", "Город Джизак"],
  ["Bog'don", "Богдон, 500 МВт"],
  ["Gallaorol solar", "Галляарал, 220 МВт"],
];
export const siteName = (name: string) => NAMES.find(([start]) => name.startsWith(start))?.[1];
