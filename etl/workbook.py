"""One run as an Excel workbook in Russian, where every figure is a live formula over the numbers the sources print.

`python -m etl.workbook out.xlsx` writes the latest run. The API serves the same file.
"""

import io
import json
import os
import sys
from pathlib import Path

import psycopg
import xlsxwriter
from psycopg.rows import dict_row
from xlsxwriter.utility import xl_rowcol_to_cell

from etl import siat, snapshots, workings
from etl.run import SHARE, drivers
from etl.seed import DEFAULT_DATABASE_URL, REGION, load_factors

NAMES = json.loads((Path(__file__).parents[1] / "web/src/names.json").read_text())
SCOPES = {"scope_1": "Прямые", "scope_2": "Электричество", "lulucf": "Деревья"}
GASES = {"CO2": "CO₂", "CH4": "CH₄", "CH4_fossil": "CH₄ (из топлива)", "N2O": "N₂O", "CO2e": "CO₂-экв."}
OPS = {"x": "×", "/": "÷", "+": "+", "-": "−", "min": "не больше"}
FORMULAS = {"x": "{0}*{1}", "/": "{0}/{1}", "+": "{0}+{1}", "-": "{0}-{1}", "min": "MIN({0},{1})"}
SHARE_TITLES = {"population": "по жителям", "gas": "по жителям с газом", "lpg": "по жителям без газа", "crops": "по посевам",
                "orchards": "по садам", "cows": "по молоку", "herd": "по скоту на мясо"}

GUIDE = """Как читать
Это расчёт всех цифр углеродного паспорта Джизакской области за 2015–2025 годы. Каждый итог здесь — формула. Числа из источников можно менять, и всё пересчитается.
Каждая строка листа «Расчёт» устроена одинаково: количество в области × доля района × коэффициент × потенциал потепления = тонны CO₂-экв.

Листы
Итоги: суммы по районам и годам. Справа те же цифры из базы паспорта и разница, она должна быть около нуля.
Расчёт: одна строка на каждый показатель, газ, район и год.
Шаги: откуда берутся количество в области и сложные коэффициенты. Последняя ячейка столбца «Результат» идёт в расчёт.
Доли: чем делили цифру области между районами.
Коэффициенты: сколько газа даёт единица топлива или одно животное. Отмечены стандартные значения МГЭИК, которые ждут замены на национальные.
Источники: файлы, из которых взяты числа, с датой загрузки и контрольной суммой SHA-256.

Что важно помнить
Это черновик. Почти все цифры районов, кроме цемента, — доли от цифры области.
Электричество не входит в баланс. Баланс = прямые выбросы + деревья. Минус у деревьев значит поглощение.
Площадь зелени никогда не вычитается из выбросов.
Диапазоны неопределённости здесь не считаются, они есть в паспорте."""

ROWS = """
SELECT o.year, u.code, trim(replace(u.name_ru, 'Город ', '')) AS area, p.name AS plant, o.subsector, o.scope, o.gas, o.activity_value, o.activity_unit,
       coalesce(o.mass_t, o.emissions_tco2e) AS tonnes, coalesce(g.gwp100, 1) AS gwp, o.allocation_method, o.emission_factor_id
FROM activity_observations o
LEFT JOIN point_source_districts d USING (point_source_id) LEFT JOIN point_sources p ON p.id = o.point_source_id
JOIN spatial_units u ON u.id = coalesce(o.spatial_unit_id, d.district_id) AND u.unit_type = 'district'
LEFT JOIN gwp_values g ON g.gas = o.gas AND g.gwp_ar_version = %(ar)s
WHERE o.inventory_run_id = %(id)s AND o.missing_reason IS NULL AND o.subsector <> 'annual_cropland'
ORDER BY o.year, u.code, o.scope, o.subsector, o.gas
"""


class Sheet:
    """Rows written one under the other. A formula is stored with its result, so that viewers which never recalculate show it too."""

    def __init__(self, book: xlsxwriter.Workbook, name: str, columns: dict[str, int], bold, number):
        self.sheet, self.name, self.number, self.row = book.add_worksheet(name), name, number, 1
        self.sheet.write_row(0, 0, columns, bold)
        for i, width in enumerate(columns.values()):
            self.sheet.set_column(i, i, width)
        self.sheet.freeze_panes(1, 0)
        self.last_column = len(columns) - 1

    def add(self, *cells) -> int:
        for column, cell in enumerate(cells):
            if isinstance(cell, tuple):
                self.sheet.write_formula(self.row, column, "=" + cell[0], self.number, cell[1])
            elif cell is not None:
                self.sheet.write(self.row, column, cell, self.number if isinstance(cell, float) else None)
        self.row += 1
        return self.row - 1

    def ref(self, row: int, column: int) -> str:
        return f"'{self.name}'!{xl_rowcol_to_cell(row, column, row_abs=True, col_abs=True)}"

    def close(self) -> None:
        self.sheet.autofilter(0, 0, self.row - 1, self.last_column)


def build(conn: psycopg.Connection, run: dict) -> bytes:
    cur = conn.cursor(row_factory=dict_row)
    rows = cur.execute(ROWS, {"id": run["id"], "ar": run["gwp_ar_version"]}).fetchall()
    years, codes = sorted({r["year"] for r in rows}), sorted({r["code"] for r in rows})
    area = {r["code"]: r["area"] for r in rows}
    factors = {year: load_factors(conn, year) for year in years}

    out = io.BytesIO()
    book = xlsxwriter.Workbook(out, {"in_memory": True})
    bold = book.add_format({"bold": True, "text_wrap": True, "valign": "top", "bottom": 1})
    number = book.add_format({"num_format": "#,##0.######"})
    guide = book.add_worksheet("Как читать")
    guide.set_column(0, 0, 120, book.add_format({"text_wrap": True, "valign": "top"}))
    heading = book.add_format({"bold": True, "font_size": 14})
    for i, line in enumerate(GUIDE.split("\n")):
        guide.write(i, 0, line, heading if line in ("Как читать", "Листы", "Что важно помнить") else None)
    guide.write(len(GUIDE.split("\n")) + 1, 0, f"Расчёт {run['version_tag']} от {run['created_at']:%d.%m.%Y}")

    def sheet(name, **columns): return Sheet(book, name, {k.replace("_", " "): v for k, v in columns.items()}, bold, number)
    totals = sheet("Итоги", Год=7, Территория=26, Прямые_выбросы=16, Электричество=16, Деревья=16, Баланс=16, Прямые_в_паспорте=16,
                   Электричество_в_паспорте=16, Деревья_в_паспорте=16, Наибольшая_разница=16)
    calc = sheet("Расчёт", Год=7, Район=24, Показатель=38, Газ=12, Раздел=14, Количество_в_области=20, Доля_района=14, Количество_здесь=18, Единица=14,
                 Тонн_газа_на_единицу=18, Сильнее_CO2=12, Тонн_CO2экв=18)
    steps = sheet("Шаги", Показатель=38, Газ=12, Год=7, Где=26, Для_чего=22, Действие=12, Что=46, Число=18, Единица=18, Год_числа=10, Источник=70, Результат=20)
    shares = sheet("Доли", Год=7, Район=24, **{"Жители,_тыс.": 14, "Жильё_с_газом,_%": 14, "Посевы,_га": 14, "Сады,_га": 14, "Молоко,_тыс._т": 14,
                   "Скот_на_мясо,_тыс._т": 14, "Жители_с_газом": 14, "Жители_без_газа": 14}, **{f"Доля_{title}": 14 for title in SHARE_TITLES.values()})
    rates = sheet("Коэффициенты", Код=32, Газ=16, Число=14, Единица=18, С_года=8, Стандартное_значение_МГЭИК=16, Источник=110)
    files = sheet("Источники", Файл=28, Ссылка=80, Лицензия=60, Загружен=22, **{"SHA-256": 68})

    # ---------------------------------------------------------------- the shares of districts
    by = drivers({name: siat.load(name) for name in siat.TABLES})
    weight_column = {"population": 2, "gas": 8, "lpg": 9, "crops": 4, "orchards": 5, "cows": 6, "herd": 7}  # in the order of SHARE_TITLES
    share_at = {}
    for year in years:
        first = shares.row
        of = [by[k](year) for k in ("people", "gas_access", "crops", "fruit", "milk", "meat")]
        columns = {c: [w[c] for w in of] + [of[0][c] * of[1][c] / 100, of[0][c] * (100 - of[1][c]) / 100] for c in codes}
        for c in codes:
            row, cells = shares.row + 1, columns[c]
            share_cells = []
            for i, (rule, column) in enumerate(weight_column.items()):
                letter = xl_rowcol_to_cell(0, column)[:-1]
                share = cells[column - 2] / sum(v[column - 2] for v in columns.values())
                share_cells.append((f"{letter}{row}/SUM({letter}${first + 1}:{letter}${first + len(codes)})", share))
                share_at[SHARE[rule][1], year, c] = (shares.ref(shares.row, 10 + i), share)
            shares.add(year, area[c], *map(float, cells[:6]), (f"C{row}*D{row}/100", cells[6]), (f"C{row}*(100-D{row})/100", cells[7]), *share_cells)

    # ---------------------------------------------------------------- factors and warming potentials
    rate_at = {}
    for (activity, gas), f in sorted({f["id"]: (key, f) for of_year in factors.values() for key, f in of_year.items()}.values(), key=lambda x: x[1]["id"]):
        rate_at[f["id"]] = (rates.ref(rates.add(activity, GASES.get(gas, ""), float(f["value"]), f["unit"], f["valid_from"], "да" if f["is_placeholder_default"] else "", f["source_ref"]), 2), f["value"])
    warming_at = {}
    for g in cur.execute("SELECT gas, gwp100 FROM gwp_values WHERE gwp_ar_version = %s ORDER BY gas", [run["gwp_ar_version"]]).fetchall():
        warming_at[g["gas"]] = (rates.ref(rates.add("Потенциал глобального потепления, 100 лет", GASES[g["gas"]], float(g["gwp100"]), "раз сильнее CO₂", None, "", f"МГЭИК, {run['gwp_ar_version']}"), 2), g["gwp100"])

    # ---------------------------------------------------------------- the steps, once for every total
    step_at = {}

    def worked(part: str, items: list[workings.Step], subsector: str, gas: str, year: int, where: str) -> tuple[str, float]:
        """Writes a chain of steps the first time it is needed. Returns the cell of its result, and the result."""
        key = part, subsector, gas, year, where
        if key not in step_at:
            for i, s in enumerate(items):
                row, value = steps.row + 1, workings.result(items[: i + 1])
                formula = f"H{row}" if i == 0 else FORMULAS[s.op].format(f"L{row - 1}", f"H{row}")
                steps.add(NAMES["components"][subsector], GASES[gas], year, where, part, OPS[s.op] if i else "", NAMES["steps"][s.name], float(s.value),
                          NAMES["units"][s.unit], s.year, s.file or s.source_ref or "посчитано из других строк", (formula, value))
            step_at[key] = steps.ref(steps.row - 1, 11), workings.result(items)
        return step_at[key]

    regional = {}
    for r in rows:
        regional[r["year"], r["subsector"], r["gas"]] = regional.get((r["year"], r["subsector"], r["gas"]), 0) + (r["activity_value"] or 0)

    for r in rows:
        year, subsector, gas = r["year"], r["subsector"], r["gas"]
        w = workings.working(factors[year], subsector, gas, year, r["code"], r["plant"])
        where = r["plant"] or (area[r["code"]] if subsector == "forest" else "вся область")
        share = share_at[r["allocation_method"], year, r["code"]] if r["allocation_method"] else 1.0
        gwp = 1.0 if gas in ("CO2", "CO2e") else warming_at[gas]
        unit = r["activity_unit"]
        if w is None:  # the plant's survey prints the tonnes, or the kiln did not exist yet
            amount, rate, unit = float(r["tonnes"]), 1.0, "t CO2"
        else:
            amount = worked("количество", w.quantity, subsector, gas, year, where) if w.quantity else float(r["activity_value"] if r["plant"] else regional[year, subsector, gas])
            rate = worked("тонн на единицу", w.rate, subsector, gas, year, where) if w.rate else rate_at[r["emission_factor_id"]]
            if w.is_co2e:
                gwp = 1.0
            if subsector == "forest":
                unit = "tC"
        row = calc.row + 1
        value = {k: v[1] if isinstance(v, tuple) else v for k, v in (("amount", amount), ("share", share), ("rate", rate), ("gwp", gwp))}
        here = value["amount"] * value["share"]
        calc.add(year, area[r["code"]], NAMES["components"][subsector] + (f", {r['plant']}" if r["plant"] else ""), GASES[gas], SCOPES[r["scope"]], amount, share,
                 (f"F{row}*G{row}", here), NAMES["units"][unit], rate, gwp, (f"H{row}*J{row}*K{row}", here * value["rate"] * value["gwp"]))

    # ---------------------------------------------------------------- totals against the passport
    passports = {(p["year"], p["code"]): p for p in cur.execute(
        "SELECT p.*, u.code FROM passport_values p JOIN spatial_units u ON u.id = p.spatial_unit_id WHERE inventory_run_id = %s", [run["id"]]).fetchall()}

    def column(letter): return f"'Расчёт'!${letter}$2:${letter}${calc.row}"
    for code in (REGION, *codes):
        for year in years:
            row, p = totals.row + 1, passports[year, code]
            stored = [float(p[k]) for k in ("gross_scope1_tco2e", "gross_scope2_tco2e", "lulucf_net_flux_tco2e")]
            here = "" if code == REGION else f",{column('B')},$B{row}"
            sums = [(f"SUMIFS({column('L')},{column('A')},$A{row},{column('E')},\"{scope}\"{here})", v) for scope, v in zip(SCOPES.values(), stored, strict=True)]
            totals.add(year, area.get(code, "Джизакская область"), *sums, (f"C{row}+E{row}", stored[0] + stored[2]), *stored,
                       (f"MAX(ABS(C{row}-G{row}),ABS(D{row}-H{row}),ABS(E{row}-I{row}))", 0.0))

    for name, meta in snapshots.index().items():
        files.add(name, meta["url"], meta["licence"], meta["retrieved_at"][:10], meta["sha256"])
    for s in (totals, calc, steps, shares, rates, files):
        s.close()
    book.close()
    return out.getvalue()


if __name__ == "__main__":
    with psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL), row_factory=dict_row) as connection:
        latest = connection.execute("SELECT * FROM inventory_runs ORDER BY id DESC LIMIT 1").fetchone()
        Path(sys.argv[1]).write_bytes(build(connection, latest))
