"""One run as an Excel workbook, in Russian or English, where every figure is a live formula over the numbers the sources print.

`python -m etl.workbook out.xlsx en` writes the latest run. The API serves the same file.
"""

import io
import sys
from collections import defaultdict
from math import isclose
from pathlib import Path

import psycopg
import xlsxwriter
from psycopg.rows import dict_row
from xlsxwriter.utility import xl_rowcol_to_cell

from etl import siat, snapshots, workings
from etl.seed import REGION, database_url, load_factors
from etl.shares import SHARE, drivers
from etl.workbook_words import BUILDER, GUIDE, HEADINGS, NAMES, SHARE_TITLES, Lang, citation, file_title

GASES = {"CO2": "CO₂", "CH4": "CH₄", "CH4_fossil": "CH₄", "N2O": "N₂O", "CO2e": "CO₂e"}
OPS = {"x": "×", "/": "÷", "+": "+", "-": "−", "min": "≤"}
FORMULAS = {"x": "{0}*{1}", "/": "{0}/{1}", "+": "{0}+{1}", "-": "{0}-{1}", "min": "MIN({0},{1})"}

# The column of the Shares sheet that each rule divides, in the order of SHARE_TITLES.
WEIGHT_COLUMNS = {"population": "C", "gas": "I", "lpg": "J", "crops": "E", "orchards": "F", "cows": "G", "herd": "H"}

PASSPORTS = """
SELECT p.*, u.code
FROM passport_values p JOIN spatial_units u ON u.id = p.spatial_unit_id
WHERE inventory_run_id = %s
"""

ROWS = """
SELECT o.year, u.code, trim(replace(u.name_ru, 'Город ', '')) AS ru, u.name_en AS en, p.name AS plant,
       o.subsector, o.scope, o.gas, o.activity_value, o.activity_unit, o.allocation_method, o.emission_factor_id,
       coalesce(o.mass_t, o.emissions_tco2e) AS tonnes, coalesce(g.gwp100, 1) AS gwp
FROM activity_observations o
LEFT JOIN point_source_districts d USING (point_source_id)
LEFT JOIN point_sources p ON p.id = o.point_source_id
JOIN spatial_units u ON u.id = coalesce(o.spatial_unit_id, d.district_id) AND u.unit_type = 'district'
LEFT JOIN gwp_values g ON g.gas = o.gas AND g.gwp_ar_version = %(ar)s
WHERE o.inventory_run_id = %(id)s AND o.missing_reason IS NULL AND o.subsector <> 'annual_cropland'
ORDER BY o.year, u.code, o.scope, o.subsector, o.gas, p.name
"""


Formula = tuple[str, float]  # without its "=", and its result
Cell = str | float | Formula | None


class OutdatedRun(ValueError):
    """The run rests on factors or source files that have been replaced since, so its calculation cannot be written out again."""


class Sheet:
    """Rows written one under the other. A formula is stored with its result, so that viewers which never recalculate show it too."""

    def __init__(self, book: xlsxwriter.Workbook, name: str, columns: dict[str, int], bold, number, text):
        self.sheet, self.name, self.number, self.text = book.add_worksheet(name), name, number, text
        self.row = 1
        self.sheet.write_row(0, 0, columns, bold)
        for i, width in enumerate(columns.values()):
            self.sheet.set_column(i, i, width)
        self.sheet.freeze_panes(1, 0)
        self.last_column = len(columns) - 1

    def add(self, *cells: Cell) -> int:
        for column, cell in enumerate(cells):
            match cell:
                case (formula, result):
                    self.sheet.write_formula(self.row, column, f"={formula}", self.number, result)
                case float():
                    self.sheet.write(self.row, column, cell, self.number)
                case str():
                    self.sheet.write(self.row, column, cell, self.text)
                case int():
                    self.sheet.write(self.row, column, cell)
        self.row += 1
        return self.row - 1

    def limit(self, row: int, column: int, low: float | str, high: float | str, told: str) -> None:
        """Excel refuses a typed number beyond these, each a number or a formula. `told` is what it says then."""
        rule = {
            "validate": "decimal",
            "criteria": "between",
            "minimum": low,
            "maximum": high,
            "ignore_blank": False,
            "error_message": told,
        }
        self.sheet.data_validation(row, column, row, column, rule)

    def ref(self, row: int, column: int) -> str:
        return f"'{self.name}'!{xl_rowcol_to_cell(row, column, row_abs=True, col_abs=True)}"

    def column(self, letter: str) -> str:
        return f"'{self.name}'!${letter}$2:${letter}${self.row}"

    def close(self) -> None:
        self.sheet.autofilter(0, 0, self.row - 1, self.last_column)


class RunBook:
    """The workbook of one run. Each method fills one sheet and keeps the cells that later sheets point to."""

    def __init__(self, conn: psycopg.Connection, run: dict, lang: Lang):
        self.run, self.lang, self.names = run, lang, NAMES[lang]
        t = self.t
        self.gases = GASES | {"CH4_fossil": t("CH₄ (из топлива)", "CH₄ (from fuel)"), "CO2e": t("CO₂-экв.", "CO₂e")}
        self.scopes = {
            "scope_1": t("Прямые", "Direct"),
            "scope_2": t("Электричество", "Electricity"),
            "lulucf": t("Поглощение", "Uptake"),
        }
        self.too_far = t(
            "Число от нуля до десятикратного значения паспорта. Доля не больше целого, часть не больше того, из чего её вычитают.",
            "A number from zero to ten times the passport’s. A share is at most the whole, a part at most what it is taken from.",
        )

        cur = conn.cursor(row_factory=dict_row)
        ar = run["gwp_ar_version"]
        self.rows = cur.execute(ROWS, {"id": run["id"], "ar": ar}).fetchall()
        self.passports = {(p["year"], p["code"]): p for p in cur.execute(PASSPORTS, [run["id"]])}
        self.warming_potentials = cur.execute(
            "SELECT gas, gwp100 FROM gwp_values WHERE gwp_ar_version = %s ORDER BY gas", [ar]
        ).fetchall()
        self.years = sorted({r["year"] for r in self.rows})
        self.area = dict(sorted((r["code"], r[lang]) for r in self.rows))
        self.factors = {year: load_factors(conn, year) for year in self.years}

        self.out = io.BytesIO()
        self.book = xlsxwriter.Workbook(self.out, {"in_memory": True})
        self.bold = self.book.add_format({"bold": True, "text_wrap": True, "valign": "top", "bottom": 1, "indent": 1})
        self.number = self.book.add_format({"num_format": "#,##0.######"})
        self.whole = self.book.add_format({"num_format": "#,##0"})
        self.text = self.book.add_format({"indent": 1})  # keeps a unit off the number before it

        # cells that the calculation points to, each with its value
        self.share_at: dict[tuple[str, int, str], Formula] = {}
        self.factor_at: dict[int, Formula] = {}
        self.warming_at: dict[str, Formula] = {}
        self.steps_at: dict[tuple, Formula] = {}

    def t(self, ru: str, en: str) -> str:
        return ru if self.lang == "ru" else en

    def sheet(self, name: str, columns: dict[str, int], number=None) -> Sheet:
        return Sheet(self.book, name, columns, self.bold, number or self.number, self.text)

    def save(self) -> bytes:
        self.add_guide()
        self.add_sheets()
        self.fill_formulas()
        self.fill_shares()
        self.fill_factors()
        self.fill_warming_potentials()
        self.fill_calculation()
        self.fill_totals()
        self.fill_sources()
        for s in (self.formulas, self.totals, self.calc, self.steps, self.shares, self.rates, self.files):
            s.close()
        self.book.close()
        return self.out.getvalue()

    def add_guide(self) -> None:
        sheet = self.book.add_worksheet(self.t("Как читать", "Read me"))
        sheet.set_column(0, 0, 120, self.book.add_format({"text_wrap": True, "valign": "top"}))
        heading = self.book.add_format({"bold": True, "font_size": 14})
        lines = GUIDE[self.lang].split("\n")
        for i, line in enumerate(lines):
            sheet.write(i, 0, line, heading if line in HEADINGS else None)
        made = f"{self.run['version_tag']}, {self.run['created_at']:%d.%m.%Y}"
        sheet.write(len(lines) + 1, 0, f"{self.t('Расчёт', 'Run')} {made}")

    def add_sheets(self) -> None:
        """The sheets in the order a reader sees them, which is not the order they are filled in."""
        t = self.t
        year, district, item, gas = t("Год", "Year"), t("Район", "District"), t("Показатель", "Item"), t("Газ", "Gas")
        number, unit, source = t("Число", "Number"), t("Единица", "Unit"), t("Источник", "Source")
        in_tonnes = t(", т CO₂-экв.", ", t CO₂e")

        self.formulas = self.sheet(
            t("Формулы", "Formulas"),
            {
                t("Тема", "Subject"): 26,
                t("Формула", "Formula"): 66,
                t("Стандарт", "Standard"): 90,
                t("Наш шаг", "Own step"): 110,
            },
        )
        results = (
            t("Прямые выбросы", "Direct emissions"),
            t("Электричество", "Electricity"),
            t("Поглощение", "Uptake"),
            t("Чистый баланс", "Net balance"),
            t("Прямые выбросы в паспорте", "Direct emissions in the passport"),
            t("Электричество в паспорте", "Electricity in the passport"),
            t("Поглощение в паспорте", "Uptake in the passport"),
        )
        self.totals = self.sheet(
            t("Итоги", "Totals"),
            {
                year: 7,
                t("Территория", "Area"): 26,
                **{name + in_tonnes: 18 for name in results},
                t("Наибольшая разница, т", "Largest difference, t"): 14,
            },
            self.whole,
        )
        self.calc = self.sheet(
            t("Расчёт", "Calculation"),
            {
                year: 7,
                district: 26,
                item: 48,
                gas: 18,
                t("Раздел", "Section"): 16,
                t("Количество в области", "Amount in the region"): 20,
                t("Доля района", "District’s share"): 14,
                t("Количество здесь", "Amount here"): 18,
                unit: 18,
                t("Тонн газа на единицу", "Tonnes of gas per unit"): 18,
                t("Потенциал потепления", "Warming potential"): 14,
                t("Тонн CO₂-экв.", "Tonnes of CO₂e"): 18,
            },
        )
        self.steps = self.sheet(
            t("Шаги", "Steps"),
            {
                item: 38,
                gas: 18,
                year: 7,
                t("Где", "Where"): 30,
                t("Для чего", "Used for"): 20,
                t("Действие", "Operation"): 12,
                t("Что", "What"): 36,
                number: 18,
                unit: 26,
                t("Год числа", "Year of the number"): 10,
                source: 90,
                t("Результат", "Result"): 20,
            },
        )
        weights = (
            t("Жители, тыс.", "People, thousand"),
            t("Жильё с газом, %", "Homes with gas, %"),
            t("Посевы, га", "Crops, ha"),
            t("Сады, га", "Orchards, ha"),
            t("Молоко, тыс. т", "Milk, kt"),
            t("Скот на мясо, тыс. т", "Livestock for meat, kt"),
            t("Жители с газом, тыс.", "People with gas, thousand"),
            t("Жители без газа, тыс.", "People without gas, thousand"),
        )
        rules = (f"{t('Доля', 'Share')} {t(*title)}" for title in SHARE_TITLES.values())
        self.shares = self.sheet(
            t("Доли", "Shares"), {year: 7, district: 26, **dict.fromkeys(weights, 14), **dict.fromkeys(rules, 14)}
        )
        self.rates = self.sheet(
            t("Коэффициенты", "Factors"),
            {
                t("Название", "Name"): 46,
                gas: 18,
                number: 14,
                unit: 26,
                t("С года", "From year"): 8,
                t("Временное значение", "Temporary value"): 14,
                source: 120,
            },
        )
        self.files = self.sheet(
            t("Источники", "Sources"),
            {
                t("Что", "What"): 64,
                t("Файл", "File"): 26,
                t("Ссылка", "Link"): 80,
                t("Лицензия, в оригинале", "Licence"): 60,
                t("Загружен", "Downloaded"): 14,
                "SHA-256": 70,
            },
        )

    def fill_formulas(self) -> None:
        for m in self.names["method"]:
            self.formulas.add(m["name"], m["formula"], m["basis"], m["own"])

    def fill_shares(self) -> None:
        by = drivers({name: siat.load(name) for name in siat.TABLES})
        for year in self.years:
            first, last = self.shares.row + 1, self.shares.row + len(self.area)
            people, with_gas, *others = (
                by[k](year) for k in ("people", "gas_access", "crops", "fruit", "milk", "meat")
            )
            weights = {  # columns C to J
                c: [people[c], with_gas[c], *(w[c] for w in others)]
                + [people[c] * with_gas[c] / 100, people[c] * (100 - with_gas[c]) / 100]
                for c in self.area
            }
            sums = [sum(column) for column in zip(*weights.values(), strict=True)]
            for c, values in weights.items():
                index, row = self.shares.row, self.shares.row + 1
                shares = []
                for i, (rule, letter) in enumerate(WEIGHT_COLUMNS.items()):
                    column = "CDEFGHIJ".index(letter)
                    share = values[column] / sums[column]
                    shares.append((f"{letter}{row}/SUM({letter}${first}:{letter}${last})", share))
                    self.share_at[SHARE[rule][1], year, c] = self.shares.ref(index, 10 + i), share
                *numbers, gas, no_gas = values
                for i, value in enumerate(numbers, 2):
                    self.shares.limit(index, i, 0, 100 if i == 3 else 10 * value, self.too_far)
                self.shares.add(
                    year,
                    self.area[c],
                    *map(float, numbers),
                    (f"C{row}*D{row}/100", gas),
                    (f"C{row}*(100-D{row})/100", no_gas),
                    *shares,
                )

    def fill_factors(self) -> None:
        unique = {f["id"]: (key, f) for of_year in self.factors.values() for key, f in of_year.items()}
        for factor_id, ((activity, gas), f) in sorted(unique.items()):
            value = float(f["value"])
            row = self.rates.add(
                self.names["factors"][activity],
                self.gases.get(gas, ""),
                value,
                self.names["units"][f["unit"]],
                f["valid_from"],
                self.t("да", "yes") if f["is_placeholder_default"] else "",
                citation(f["source_ref"], self.lang),
            )
            self.factor_at[factor_id] = self.rates.ref(row, 2), f["value"]
            self.rates.limit(row, 2, 0, 1 if f["unit"] == "share" else 10 * value, self.too_far)

    def fill_warming_potentials(self) -> None:
        t = self.t
        for g in self.warming_potentials:
            value = float(g["gwp100"])
            row = self.rates.add(
                t("Потенциал глобального потепления, 100 лет", "Global warming potential, 100 years"),
                self.gases[g["gas"]],
                value,
                t("раз сильнее CO₂", "times CO₂"),
                None,
                "",
                f"{t('МГЭИК', 'IPCC')}, {self.run['gwp_ar_version']}",
            )
            self.warming_at[g["gas"]] = self.rates.ref(row, 2), g["gwp100"]
            self.rates.limit(row, 2, 0, 10 * value, self.too_far)

    def worked(self, part: str, items: list[workings.Step], subsector: str, gas: str, year: int, where: str) -> Formula:
        """The cell where a chain of steps ends, and its result. The chain is written the first time it is needed."""
        key = part, subsector, gas, year, where
        if key not in self.steps_at:
            for i, step in enumerate(items):
                self.add_step(part, items, i, (self.names["components"][subsector], self.gases[gas], year, where), step)
            self.steps_at[key] = self.steps.ref(self.steps.row - 1, 11), workings.result(items)
        return self.steps_at[key]

    def add_step(self, part: str, items: list[workings.Step], i: int, about: tuple, step: workings.Step) -> None:
        t, row = self.t, self.steps.row + 1
        low, high = workings.limits(items, i)
        if workings.is_part(items, i):
            high = f"=L{row - 1}"
        if workings.is_part(items, i + 1):
            low = f"=H{row + 1}"
        self.steps.limit(row - 1, 7, low, high, self.too_far)
        if step.file:
            source = file_title(step.file, self.lang)
        elif step.source_ref:
            source = citation(step.source_ref, self.lang)
        else:
            source = t("посчитано из других строк", "calculated from other rows")
        self.steps.add(
            *about,
            part,
            OPS[step.op] if i else "",
            self.names["steps"][step.name],
            float(step.value),
            self.names["units"][step.unit],
            step.year,
            source,
            (FORMULAS[step.op].format(f"L{row - 1}", f"H{row}") if i else f"H{row}", workings.result(items[: i + 1])),
        )

    def fill_calculation(self) -> None:
        regional = defaultdict(float)
        for r in self.rows:
            regional[r["year"], r["subsector"], r["gas"]] += r["activity_value"] or 0
        for r in self.rows:
            self.add_calculation(r, regional[r["year"], r["subsector"], r["gas"]])

    def add_calculation(self, r: dict, regional: float) -> None:
        """One row: amount in the region x the district's share x factor x warming potential."""
        t, year, subsector, gas = self.t, r["year"], r["subsector"], r["gas"]
        plant = r["plant"] and r["plant"].replace(BUILDER, "")
        where = plant or (self.area[r["code"]] if subsector == "forest" else t("вся область", "whole region"))
        w = workings.working(self.factors[year], subsector, gas, year, r["code"], r["plant"])
        rule, factor_id = r["allocation_method"], r["emission_factor_id"]
        if rule and (rule, year, r["code"]) not in self.share_at:
            raise OutdatedRun(self.run["version_tag"])
        if w and not w.rate and factor_id not in self.factor_at:
            raise OutdatedRun(self.run["version_tag"])

        share = self.share_at[rule, year, r["code"]] if rule else 1.0
        unit = "tC" if subsector == "forest" else r["activity_unit"]
        if w is None:  # the plant's survey prints the tonnes, or the kiln did not exist yet
            amount, rate, unit = float(r["tonnes"]), 1.0, "t CO2"
        else:
            amount, rate = float(r["activity_value"] if plant else regional), self.factor_at.get(factor_id)
            chain = subsector, gas, year, where
            if w.quantity:
                amount = self.worked(t("количество", "amount"), w.quantity, *chain)
            if w.rate:
                rate = self.worked(t("тонн на единицу", "tonnes per unit"), w.rate, *chain)
        is_co2e = gas in ("CO2", "CO2e") or (w and w.is_co2e)
        gwp = 1.0 if is_co2e else self.warming_at[gas]

        here = value_of(amount) * value_of(share)
        tonnes = here * value_of(rate) * value_of(gwp)
        if not isclose(tonnes, r["tonnes"] * r["gwp"], rel_tol=1e-6, abs_tol=1e-3):
            raise OutdatedRun(self.run["version_tag"])
        row = self.calc.row + 1
        if isinstance(amount, float):
            self.calc.limit(row - 1, 5, 0, 10 * amount, self.too_far)
        self.calc.add(
            year,
            self.area[r["code"]],
            self.names["components"][subsector] + (f", {plant}" if plant else ""),
            self.gases[gas],
            self.scopes[r["scope"]],
            amount,
            share,
            (f"F{row}*G{row}", here),
            self.names["units"][unit],
            rate,
            gwp,
            (f"H{row}*J{row}*K{row}", tonnes),
        )

    def fill_totals(self) -> None:
        """The sums of the calculation beside the passport's own figures."""
        areas = {REGION: self.t("Джизакская область", "Jizzakh Region")} | self.area
        tonnes, of_year, of_area, of_scope = (self.calc.column(letter) for letter in "LABE")
        for code, name in areas.items():
            for year in self.years:
                row, p = self.totals.row + 1, self.passports[year, code]
                stored = [float(p[k]) for k in ("gross_scope1_tco2e", "gross_scope2_tco2e", "lulucf_net_flux_tco2e")]
                here = "" if code == REGION else f",{of_area},$B{row}"
                sums = [
                    (f'SUMIFS({tonnes},{of_year},$A{row},{of_scope},"{scope}"{here})', value)
                    for scope, value in zip(self.scopes.values(), stored, strict=True)
                ]
                net = f"C{row}+E{row}", stored[0] + stored[2]
                difference = f"MAX(ABS(C{row}-G{row}),ABS(D{row}-H{row}),ABS(E{row}-I{row}))", 0.0
                self.totals.add(year, name, *sums, net, *stored, difference)

    def fill_sources(self) -> None:
        for name, meta in snapshots.index().items():
            about = meta["url"], meta["licence"], meta["retrieved_at"][:10], meta["sha256"]
            self.files.add(file_title(name, self.lang), name, *about)


def value_of(cell: float | Formula) -> float:
    return cell[1] if isinstance(cell, tuple) else cell


def build(conn: psycopg.Connection, run: dict, lang: Lang = "ru") -> bytes:
    return RunBook(conn, run, lang).save()


if __name__ == "__main__":
    with psycopg.connect(database_url(), row_factory=dict_row) as connection:
        latest = connection.execute("SELECT * FROM inventory_runs ORDER BY id DESC LIMIT 1").fetchone()
        Path(sys.argv[1]).write_bytes(build(connection, latest, "en" if "en" in sys.argv[2:] else "ru"))
