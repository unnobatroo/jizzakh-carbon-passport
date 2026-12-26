"""One run as an Excel workbook, in Russian or English, where every figure is a live formula over the numbers the sources print.

`python -m etl.workbook out.xlsx en` writes the latest run. The API serves the same file.
"""

import io
import json
import os
import re
import sys
from math import isclose
from pathlib import Path
from typing import Literal

import psycopg
import xlsxwriter
from psycopg.rows import dict_row
from xlsxwriter.utility import xl_rowcol_to_cell

from etl import siat, snapshots, workings
from etl.run import SHARE, drivers
from etl.seed import DEFAULT_DATABASE_URL, REGION, load_factors

Lang = Literal["ru", "en"]
NAMES = {lang: json.loads((Path(__file__).parents[1] / f"web/src/names.{lang}.json").read_text()) for lang in ("ru", "en")}
BUILDER = " (AMMC-built)"  # set aside from the plant's name, as on the site
GASES = {"CO2": "CO₂", "CH4": "CH₄", "CH4_fossil": "CH₄", "N2O": "N₂O", "CO2e": "CO₂e"}
OPS = {"x": "×", "/": "÷", "+": "+", "-": "−", "min": "≤"}
FORMULAS = {"x": "{0}*{1}", "/": "{0}/{1}", "+": "{0}+{1}", "-": "{0}-{1}", "min": "MIN({0},{1})"}
SHARE_TITLES = {  # rule: Russian, English
    "population": ("по жителям", "by population"), "gas": ("по жителям с газом", "by people with gas"), "lpg": ("по жителям без газа", "by people without gas"),
    "crops": ("по посевам", "by crop area"), "orchards": ("по садам", "by orchard area"), "cows": ("по молоку", "by milk"), "herd": ("по скоту на мясо", "by livestock for meat"),
}

# The factor table cites in English. The workbook is read in Russian.
CITATIONS = [
    ("NIR 1990-2022: gas-fuelled road CO2 8,787 Gg (key category table) of 16,710 Gg CO2e from road transport (Table 3.23), 2022",
     "Кадастр Узбекистана 1990–2022, данные за 2022 год: 8787 тыс. т CO₂ от машин на газе из 16 710 тыс. т CO₂-экв. автотранспорта (табл. 3.23)"),
    ("p. 182: 29 m3 of wood per hectare of mature conifers; converted with the rates of its Table 6.10, p. 187",
     "с. 182: 29 м³ древесины на гектар спелых хвойных, пересчитано по табл. 6.10, с. 187"),
    ("IPCC default 15.3 tC/TJ x 44/12, as used in ", "МГЭИК: 15,3 т C/ТДж × 44/12, по "),
    ("CERR for UNDP, cement baseline (2026), credited there to the IEA's 2024 edition", "CERR для ПРООН, цементная отрасль (2026), со ссылкой на МЭА, 2024"),
    ("CERR/UNDP cement baseline 2026", "CERR и ПРООН, цементная отрасль (2026)"), ("default for a plant that sent no data", "по умолчанию для завода без данных"),
    ("CERR for UNDP, cement baseline (2026), default factor", "CERR для ПРООН, цементная отрасль (2026), значение по умолчанию"),
    ("CO2 of Uzbek power plants, over Ember yearly generation (CC BY 4.0, file of 1 December 2026)",
     "CO₂ электростанций Узбекистана, делённый на годовую выработку по Ember (CC BY 4.0, файл от 1 декабря 2026)"),
    (", read through the UK emission factor review (Defra, cat07/1501271257)", ", по обзору Defra (cat07/1501271257)"),
    ("value from IPCC 2006 Vol. 2 Table 2.5 through the Defra review", "значение МГЭИК 2006, т. 2, табл. 2.5, по обзору Defra"),
    ("over herds in Tables 5.9 and 5.10", "делённая на поголовье из табл. 5.9 и 5.10,"), ("over nitrogen excreted (Tables", "делённая на азот в навозе (табл."), ("over Table", "делённая на табл."),
    ("Uzbekistan inventory", "Кадастр Узбекистана"), ("Tashkent", "Ташкент,"), ("January", "январь"),
    ("IPCC 2019 Refinement", "МГЭИК 2019,"), ("IPCC 2006", "МГЭИК 2006,"), (" Vol.", " т."), (" Ch.", ", гл."), ("2 Table", "2, табл."), ("4 Table", "4, табл."), ("5 Table", "5, табл."), ("10 Table", "10, табл."), ("11 Table", "11, табл."),
    ("developing countries", "развивающиеся страны"), ("Asia", "Азия"), ("temperate perennial crops", "многолетние культуры умеренного пояса"), ("dry climates", "сухой климат"),
    ("combined range", "диапазон"), ("and range", "диапазон"), ("range", "диапазон"), ("section", "раздел"), ("Table", "табл."), ("pp.", "с."), ("p.", "с."),
]


def citation(reference: str, lang: Lang = "ru") -> str:
    if lang == "en":
        return reference
    for english, russian in CITATIONS:
        reference = reference.replace(english, russian)
    return re.sub(r"(?<=\d)-(?=\d)", "–", re.sub(r"(?<=\d) (?=с\. |диапазон|делённая)", ", ", reference))


def file_title(name: str, lang: Lang = "ru") -> str:
    names, stem = NAMES[lang], name.split(".")[0]
    table = stem.removeprefix("siat_")
    return names["files"][stem] if stem in names["files"] else f"SIAT, {'таблица' if lang == 'ru' else 'table'} {table}: {names['tables'][table]}"


GUIDE = {"ru": """Как читать
Это расчёт всех цифр углеродного паспорта Джизакской области за 2015–2025 годы. Каждый итог здесь — формула. Числа из источников можно менять, и всё пересчитается.
Каждая строка листа «Расчёт» устроена одинаково: количество в области × доля района × коэффициент × потенциал потепления = тонны CO₂-экв.

Листы
Формулы: общий вид расчёта, стандарт и наши собственные шаги по каждой теме.
Итоги: суммы по районам и годам. Справа те же цифры из базы паспорта и разница, она должна быть около нуля.
Расчёт: одна строка на каждый показатель, газ, район и год.
Шаги: откуда берутся количество в области и сложные коэффициенты. Последняя ячейка столбца «Результат» идёт в расчёт.
Доли: чем делили цифру области между районами.
Коэффициенты: сколько газа даёт единица топлива или одно животное. Отмечены временные значения: их заменят, когда появятся национальные.
Источники: откуда взяты числа, дата загрузки и контрольная сумма SHA-256 каждого файла.

Что важно помнить
Это черновик. Почти все цифры районов, кроме цемента, — доли от цифры области.
Электричество не входит в баланс. Чистый баланс = прямые выбросы + поглощение. Поглощение записано со знаком минус.
Площадь зелени никогда не вычитается из выбросов.
Диапазоны неопределённости здесь не считаются, они есть в паспорте.""", "en": """How to read this
This is the calculation of every figure in the carbon passport of Jizzakh Region for 2015–2025. Every total here is a formula. Change a number from a source and everything is recalculated.
Every row of the Calculation sheet has the same form: amount in the region × district’s share × factor × warming potential = tonnes of CO₂e.

Sheets
Formulas: the general form of each calculation, the standard behind it, and the steps of our own.
Totals: sums by district and year. On the right, the same figures from the passport’s database and the difference, which should be near zero.
Calculation: one row for each item, gas, district and year.
Steps: how the regional amounts and the longer factors are made. The last cell of the Result column goes into the calculation.
Shares: what a regional figure was shared between districts by.
Factors: how much gas one unit of fuel or one animal gives. Temporary values are marked: they will be replaced when national ones appear.
Sources: where the numbers come from, the date each file was downloaded, and its SHA-256 checksum. Page numbers of the national inventory are those of its Russian edition.

Keep in mind
This is a draft. Almost all district figures, except cement, are shares of a regional figure.
Electricity is not in the balance. Net balance = direct emissions + uptake. Uptake is written with a minus sign.
Green area is never subtracted from emissions.
Uncertainty ranges are not calculated here. They are in the passport."""}
HEADINGS = {"Как читать", "Листы", "Что важно помнить", "How to read this", "Sheets", "Keep in mind"}

ROWS = """
SELECT o.year, u.code, trim(replace(u.name_ru, 'Город ', '')) AS ru, u.name_en AS en, p.name AS plant, o.subsector, o.scope, o.gas, o.activity_value, o.activity_unit,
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

    def __init__(self, book: xlsxwriter.Workbook, name: str, columns: dict[str, int], bold, number, text):
        self.sheet, self.name, self.number, self.row = book.add_worksheet(name), name, number, 1
        self.text = text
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
                self.sheet.write(self.row, column, cell, self.number if isinstance(cell, float) else self.text if isinstance(cell, str) else None)
        self.row += 1
        return self.row - 1

    def ref(self, row: int, column: int) -> str:
        return f"'{self.name}'!{xl_rowcol_to_cell(row, column, row_abs=True, col_abs=True)}"

    def close(self) -> None:
        self.sheet.autofilter(0, 0, self.row - 1, self.last_column)


class OutdatedRun(ValueError):
    """The run rests on factors or source files that have been replaced since, so its calculation cannot be written out again."""


def build(conn: psycopg.Connection, run: dict, lang: Lang = "ru") -> bytes:
    def t(ru: str, en: str) -> str: return ru if lang == "ru" else en
    names = NAMES[lang]
    gases = GASES | {"CH4_fossil": t("CH₄ (из топлива)", "CH₄ (from fuel)"), "CO2e": t("CO₂-экв.", "CO₂e")}
    scopes = {"scope_1": t("Прямые", "Direct"), "scope_2": t("Электричество", "Electricity"), "lulucf": t("Поглощение", "Uptake")}
    share_titles = [t(*title) for title in SHARE_TITLES.values()]
    cur = conn.cursor(row_factory=dict_row)
    rows = cur.execute(ROWS, {"id": run["id"], "ar": run["gwp_ar_version"]}).fetchall()
    years, codes = sorted({r["year"] for r in rows}), sorted({r["code"] for r in rows})
    area = {r["code"]: r[lang] for r in rows}
    factors = {year: load_factors(conn, year) for year in years}

    out = io.BytesIO()
    book = xlsxwriter.Workbook(out, {"in_memory": True})
    bold = book.add_format({"bold": True, "text_wrap": True, "valign": "top", "bottom": 1, "indent": 1})
    number = book.add_format({"num_format": "#,##0.######"})
    whole = book.add_format({"num_format": "#,##0"})
    text = book.add_format({"indent": 1})  # keeps a unit off the number before it
    guide = book.add_worksheet(t("Как читать", "Read me"))
    guide.set_column(0, 0, 120, book.add_format({"text_wrap": True, "valign": "top"}))
    heading = book.add_format({"bold": True, "font_size": 14})
    for i, line in enumerate(GUIDE[lang].split("\n")):
        guide.write(i, 0, line, heading if line in HEADINGS else None)
    guide.write(len(GUIDE[lang].split("\n")) + 1, 0, f"{t('Расчёт', 'Run')} {run['version_tag']}, {run['created_at']:%d.%m.%Y}")

    def sheet(name, columns, number=number): return Sheet(book, name, columns, bold, number, text)
    unit = t(", т CO₂-экв.", ", t CO₂e")
    formulas = sheet(t("Формулы", "Formulas"), {t("Тема", "Subject"): 26, t("Формула", "Formula"): 66, t("Стандарт", "Standard"): 90, t("Наш шаг", "Own step"): 110})
    for m in names["method"]:
        formulas.add(m["name"], m["formula"], m["basis"], m["own"])
    totals = sheet(t("Итоги", "Totals"), {t("Год", "Year"): 7, t("Территория", "Area"): 26, **{name + unit: 18 for name in (
        t("Прямые выбросы", "Direct emissions"), t("Электричество", "Electricity"), t("Поглощение", "Uptake"), t("Чистый баланс", "Net balance"),
        t("Прямые выбросы в паспорте", "Direct emissions in the passport"), t("Электричество в паспорте", "Electricity in the passport"),
        t("Поглощение в паспорте", "Uptake in the passport"))}, t("Наибольшая разница, т", "Largest difference, t"): 14}, whole)
    calc = sheet(t("Расчёт", "Calculation"), {
        t("Год", "Year"): 7, t("Район", "District"): 26, t("Показатель", "Item"): 48, t("Газ", "Gas"): 18, t("Раздел", "Section"): 16,
        t("Количество в области", "Amount in the region"): 20, t("Доля района", "District’s share"): 14, t("Количество здесь", "Amount here"): 18,
        t("Единица", "Unit"): 18, t("Тонн газа на единицу", "Tonnes of gas per unit"): 18, t("Потенциал потепления", "Warming potential"): 14,
        t("Тонн CO₂-экв.", "Tonnes of CO₂e"): 18})
    steps = sheet(t("Шаги", "Steps"), {
        t("Показатель", "Item"): 38, t("Газ", "Gas"): 18, t("Год", "Year"): 7, t("Где", "Where"): 30, t("Для чего", "Used for"): 20, t("Действие", "Operation"): 12,
        t("Что", "What"): 36, t("Число", "Number"): 18, t("Единица", "Unit"): 26, t("Год числа", "Year of the number"): 10, t("Источник", "Source"): 90,
        t("Результат", "Result"): 20})
    shares = sheet(t("Доли", "Shares"), {title: 14 for title in (
        t("Год", "Year"), t("Район", "District"), t("Жители, тыс.", "People, thousand"), t("Жильё с газом, %", "Homes with gas, %"), t("Посевы, га", "Crops, ha"),
        t("Сады, га", "Orchards, ha"), t("Молоко, тыс. т", "Milk, kt"), t("Скот на мясо, тыс. т", "Livestock for meat, kt"),
        t("Жители с газом, тыс.", "People with gas, thousand"), t("Жители без газа, тыс.", "People without gas, thousand"),
        *(f"{t('Доля', 'Share')} {title}" for title in share_titles))} | {t("Год", "Year"): 7, t("Район", "District"): 26})
    rates = sheet(t("Коэффициенты", "Factors"), {t("Название", "Name"): 46, t("Газ", "Gas"): 18, t("Число", "Number"): 14, t("Единица", "Unit"): 26, t("С года", "From year"): 8,
                                                 t("Временное значение", "Temporary value"): 14, t("Источник", "Source"): 120})
    files = sheet(t("Источники", "Sources"), {t("Что", "What"): 64, t("Файл", "File"): 26, t("Ссылка", "Link"): 80, t("Лицензия, в оригинале", "Licence"): 60,
                                              t("Загружен", "Downloaded"): 14, "SHA-256": 70})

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
        rate_at[f["id"]] = (rates.ref(rates.add(names["factors"][activity], gases.get(gas, ""), float(f["value"]), names["units"][f["unit"]], f["valid_from"], t("да", "yes") if f["is_placeholder_default"] else "", citation(f["source_ref"], lang)), 2), f["value"])
    warming_at = {}
    for g in cur.execute("SELECT gas, gwp100 FROM gwp_values WHERE gwp_ar_version = %s ORDER BY gas", [run["gwp_ar_version"]]).fetchall():
        warming_at[g["gas"]] = (rates.ref(rates.add(t("Потенциал глобального потепления, 100 лет", "Global warming potential, 100 years"), gases[g["gas"]], float(g["gwp100"]),
                                                      t("раз сильнее CO₂", "times CO₂"), None, "", f"{t('МГЭИК', 'IPCC')}, {run['gwp_ar_version']}"), 2), g["gwp100"])

    # ---------------------------------------------------------------- the steps, once for every total
    step_at = {}

    def worked(part: str, items: list[workings.Step], subsector: str, gas: str, year: int, where: str) -> tuple[str, float]:
        """Writes a chain of steps the first time it is needed. Returns the cell of its result, and the result."""
        key = part, subsector, gas, year, where
        if key not in step_at:
            for i, s in enumerate(items):
                row, value = steps.row + 1, workings.result(items[: i + 1])
                formula = f"H{row}" if i == 0 else FORMULAS[s.op].format(f"L{row - 1}", f"H{row}")
                steps.add(names["components"][subsector], gases[gas], year, where.replace(BUILDER, ""), part, OPS[s.op] if i else "", names["steps"][s.name], float(s.value),
                          names["units"][s.unit], s.year, file_title(s.file, lang) if s.file else citation(s.source_ref, lang) if s.source_ref else t("посчитано из других строк", "calculated from other rows"), (formula, value))
            step_at[key] = steps.ref(steps.row - 1, 11), workings.result(items)
        return step_at[key]

    regional = {}
    for r in rows:
        regional[r["year"], r["subsector"], r["gas"]] = regional.get((r["year"], r["subsector"], r["gas"]), 0) + (r["activity_value"] or 0)

    for r in rows:
        year, subsector, gas = r["year"], r["subsector"], r["gas"]
        w = workings.working(factors[year], subsector, gas, year, r["code"], r["plant"])
        where = r["plant"] or (area[r["code"]] if subsector == "forest" else t("вся область", "whole region"))
        if r["allocation_method"] and (r["allocation_method"], year, r["code"]) not in share_at:
            raise OutdatedRun(run["version_tag"])
        share = share_at[r["allocation_method"], year, r["code"]] if r["allocation_method"] else 1.0
        gwp = 1.0 if gas in ("CO2", "CO2e") else warming_at[gas]
        unit = r["activity_unit"]
        if w is None:  # the plant's survey prints the tonnes, or the kiln did not exist yet
            amount, rate, unit = float(r["tonnes"]), 1.0, "t CO2"
        else:
            amount = worked(t("количество", "amount"), w.quantity, subsector, gas, year, where) if w.quantity else float(r["activity_value"] if r["plant"] else regional[year, subsector, gas])
            if not w.rate and r["emission_factor_id"] not in rate_at:
                raise OutdatedRun(run["version_tag"])
            rate = worked(t("тонн на единицу", "tonnes per unit"), w.rate, subsector, gas, year, where) if w.rate else rate_at[r["emission_factor_id"]]
            if w.is_co2e:
                gwp = 1.0
            if subsector == "forest":
                unit = "tC"
        row = calc.row + 1
        value = {k: v[1] if isinstance(v, tuple) else v for k, v in (("amount", amount), ("share", share), ("rate", rate), ("gwp", gwp))}
        here = value["amount"] * value["share"]
        if not isclose(here * value["rate"] * value["gwp"], r["tonnes"] * r["gwp"], rel_tol=1e-6, abs_tol=1e-3):
            raise OutdatedRun(run["version_tag"])
        calc.add(year, area[r["code"]], names["components"][subsector] + (f", {r['plant'].replace(BUILDER, '')}" if r["plant"] else ""), gases[gas], scopes[r["scope"]], amount, share,
                 (f"F{row}*G{row}", here), names["units"][unit], rate, gwp, (f"H{row}*J{row}*K{row}", here * value["rate"] * value["gwp"]))

    # ---------------------------------------------------------------- totals against the passport
    passports = {(p["year"], p["code"]): p for p in cur.execute(
        "SELECT p.*, u.code FROM passport_values p JOIN spatial_units u ON u.id = p.spatial_unit_id WHERE inventory_run_id = %s", [run["id"]]).fetchall()}

    def column(letter): return f"'{calc.name}'!${letter}$2:${letter}${calc.row}"
    for code in (REGION, *codes):
        for year in years:
            row, p = totals.row + 1, passports[year, code]
            stored = [float(p[k]) for k in ("gross_scope1_tco2e", "gross_scope2_tco2e", "lulucf_net_flux_tco2e")]
            here = "" if code == REGION else f",{column('B')},$B{row}"
            sums = [(f"SUMIFS({column('L')},{column('A')},$A{row},{column('E')},\"{scope}\"{here})", v) for scope, v in zip(scopes.values(), stored, strict=True)]
            totals.add(year, area.get(code, t("Джизакская область", "Jizzakh Region")), *sums, (f"C{row}+E{row}", stored[0] + stored[2]), *stored,
                       (f"MAX(ABS(C{row}-G{row}),ABS(D{row}-H{row}),ABS(E{row}-I{row}))", 0.0))

    for name, meta in snapshots.index().items():
        files.add(file_title(name, lang), name, meta["url"], meta["licence"], meta["retrieved_at"][:10], meta["sha256"])
    for s in (formulas, totals, calc, steps, shares, rates, files):
        s.close()
    book.close()
    return out.getvalue()


if __name__ == "__main__":
    with psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL), row_factory=dict_row) as connection:
        latest = connection.execute("SELECT * FROM inventory_runs ORDER BY id DESC LIMIT 1").fetchone()
        Path(sys.argv[1]).write_bytes(build(connection, latest, "en" if "en" in sys.argv[2:] else "ru"))
