"""The calculation behind one passport, open to change: edit a number and every tonne that rests on it is worked out again.

The site has the same calculation as a page (web/src/Recalculate.tsx). This is it in Python, with the numbers from the API and
the wording that the site and the workbook share. With the API on localhost:8000: `uvx marimo edit notebook/passport.py`.
"""

import marimo

__generated_with = "0.26.1"
app = marimo.App(app_title="Углеродный паспорт · Carbon passport", css_file="passport.css")


@app.cell(hide_code=True)
def _():
    import json
    from html import escape
    from inspect import getsource
    from urllib.request import urlopen

    import marimo as mo

    page = str(mo.notebook_location())  # an address in the browser, a folder elsewhere
    SITE = page.split("/notebook")[0] if page.startswith("http") else "http://localhost:8000"
    asked = mo.query_params()

    def get(path):
        with urlopen(f"{SITE}/api/v1/{path}") as answer:
            return json.load(answer)

    return SITE, asked, escape, get, getsource, mo


@app.cell(hide_code=True)
def _(asked, mo):
    language = mo.ui.dropdown(
        {"Русский": "ru", "English": "en"}, value="English" if asked.get("lang") == "en" else "Русский"
    )
    return (language,)


@app.cell(hide_code=True)
def _(asked, get, language, mo):
    lang = language.value

    def t(ru, en):
        return ru if lang == "ru" else en

    names = get(f"names?lang={lang}")
    areas = {u["unit"][f"name_{lang}"]: u["unit"]["code"] for u in get("passports")["units"]}
    years = [str(y) for y in range(2025, 2014, -1)]
    area = mo.ui.dropdown(
        areas,
        value=next((n for n, code in areas.items() if code == asked.get("area")), next(iter(areas))),
        label=t("Территория", "Area"),
    )
    year = mo.ui.dropdown(
        years, value=asked.get("year") if asked.get("year") in years else years[0], label=t("Год", "Year")
    )
    reset = mo.ui.button(label=t("Вернуть числа", "Reset the numbers"))
    return area, names, reset, t, year


@app.cell(hide_code=True)
def _(SITE, area, language, mo, reset, t, year):
    mo.vstack(
        [
            mo.md(
                t(
                    f"""# Пересчитайте паспорт сами
    Откройте строку и измените любое число: всё пересчитается здесь, в вашем браузере. [На сайте]({SITE}/) ничего не изменится.

    **Количество × доля района × коэффициент × потенциал потепления = тонны CO₂-экв.**""",
                    f"""# Work the passport out yourself
    Open a row and change any number: everything is recalculated here, in your browser. Nothing changes [on the site]({SITE}/).

    **Amount × district’s share × factor × warming potential = tonnes of CO₂e**""",
                )
            ),
            mo.hstack([area, year, language, reset], justify="start", wrap=True),
        ]
    )


@app.cell
def _():
    def result(steps, number):
        """Follow the steps from 1: times, divided by, plus, minus."""
        total = 1.0
        for step in steps:
            value = number(step)
            match step["op"]:
                case "x":
                    total *= value
                case "/":
                    total /= value or float("inf")
                case "+":
                    total += value
                case "-":
                    total = (
                        total - value if step["unit"].startswith("tC") else max(total - value, 0)
                    )  # carbon may be lost, but no fewer than zero animals
                case "min":
                    total = min(total, value)
        return total

    def tonnes(row, number):
        """Amount × district's share × factor × warming potential."""
        return (
            result(row["amount"], number)
            * row["share"]
            * result(row["factor"], number)
            * result(row["warming"], number)
        )

    return result, tonnes


@app.cell(hide_code=True)
def _(area, get, names, t, year):
    passport = get(f"passports/{area.value}?year={year.value}")
    GASES = {
        "CO2": "CO₂",
        "CH4": "CH₄",
        "CH4_fossil": t("CH₄ из топлива", "CH₄ from fuel"),
        "N2O": "N₂O",
        "CO2e": "CO₂e",
    }
    COUNTED = {
        "people": ("residents", names["steps"]["residents"]),
        "private cars": ("cars", t("Машины в области", "Cars in the region")),
    }
    FACTORS = {
        ("grid_electricity", "CO2"): "grid_factor",
        ("natural_gas", "CO2"): "gas_factor",
    }  # the names the plants' rows use for the same numbers

    def given(name, title, value, unit, source=""):
        """A number that enters as it is, written like a step."""
        return {"op": "x", "name": name, "title": title, "value": value, "unit": unit, "source_ref": source}

    def herd(subject):
        """Rows about the same animals count the same heads."""
        animal = "_".join(subject.split("_")[-2:]) if "cattle" in subject else subject.split("_")[-1]
        title = names["components"].get(f"enteric_{animal}", names["components"][subject]).split(":")[0]
        return ("cows", names["steps"]["cows"]) if animal == "dairy_cattle" else (animal, title)

    def plan(component, row):
        """One row of the passport as chains of steps and a share."""
        subject, factor = component["subsector"], row["factor"]
        title = names["components"][subject] + (f", {row['plant']}" if row["plant"] else "")
        amount, rate, warming = row["quantity"], row["rate"], []
        if not rate and not factor:  # stated tonnes, already in CO2e and already this district's
            stated = (
                t("По опросу завода", "Stated in the plant survey")
                if row["plant"]
                else t("Как в паспорте", "As in the passport")
            )
            amount = [given(title, stated, row["tco2e"], "t CO2e")]
        elif not amount and row["activity_unit"] == "t cement":  # the three rows of a plant count the same cement
            amount = [
                given(
                    f"cement {row['plant']}",
                    t("Выпуск цемента", "Cement output"),
                    row["activity_value"],
                    row["activity_unit"],
                    names["files"]["cement_kiln_history"],
                )
            ]
        elif not amount:
            counted = COUNTED.get(row["activity_unit"]) or herd(subject)
            amount = [given(*counted, row["region_activity"] or row["activity_value"], row["activity_unit"])]
        if not rate and factor:
            name = FACTORS.get((subject, row["gas"]), f"{subject} {row['gas']}")
            rate = [
                given(
                    name,
                    names["steps"].get(name, t("Коэффициент", "Factor")),
                    factor["value"],
                    factor["unit"],
                    factor["source_ref"],
                )
            ]
        if rate and (row["gwp100"] or 1) != 1 and all(s["unit"] != "t CO2e" for s in rate):
            warming = [
                given(
                    f"warming {row['gas']}",
                    t("Потенциал потепления", "Warming potential"),
                    row["gwp100"],
                    "",
                    f"{t('МГЭИК', 'IPCC')}, {passport['run']['gwp_ar_version']}",
                )
            ]
        is_direct = component["scope"] == "scope_1"
        return {
            "title": title,
            "gas": GASES[row["gas"]],
            "scope": component["scope"],
            "before": row["tco2e"],
            "part": "cement"
            if is_direct and subject.startswith("cement")
            else component["gpc_sector"]
            if is_direct
            else component["scope"],
            "amount": amount,
            "factor": rate,
            "warming": warming,
            "share": row["activity_value"] / row["region_activity"]
            if rate and row["region_activity"] and passport["unit"]["unit_type"] != "region"
            else 1.0,
        }

    rows = [plan(c, row) for c in passport["components"] for row in c["calculations"] if row["tco2e"]]
    return passport, rows


@app.cell(hide_code=True)
def _(mo, reset, rows):
    reset

    def key(step):
        """A number used by many rows is one number."""
        return f"{step['name']} {step['value']}"

    def shown(value):
        return float(f"{value:.6g}")

    # These follow from other rows or bring in another number (lost forest frees its carbon), so changing one alone would mislead.
    FIXED = {"kiln_gas", "plant_electricity", "forest_lost", "carbon_released"}
    # The survey states a plant's electricity as a total: its cement is multiplied in and divided out again, so changing it would change nothing.
    cancelled = {
        key(s) for row in rows for s in row["amount"] if s in row["factor"] or {**s, "op": "/"} in row["factor"]
    }
    first = {
        key(s): s["value"]
        for row in rows
        for s in row["amount"] + row["factor"] + row["warming"]
        if s["name"] not in FIXED
        and key(s) not in cancelled
        and (s["unit"] or s["name"] not in ("n_to_n2o", "carbon_to_co2"))
    }
    # A number may be up to ten times the passport's and a share at most the whole. Nothing is divided by zero.
    SHARES, divisors = (
        {"share_of_year", "young_share", "clinker_ratio"},
        {key(s) for row in rows for s in row["amount"] + row["factor"] if s["op"] == "/"},
    )
    boxes = mo.ui.dictionary(
        {
            k: mo.ui.number(
                start=shown(v / 10) if k in divisors else 0,
                stop=1 if k.split()[0] in SHARES else shown(10 * v),
                value=shown(v),
                full_width=True,
            )
            for k, v in first.items()
        }
    )
    return boxes, first, key, shown


@app.cell
def _(boxes, first, key, rows, shown, tonnes):
    mine = {k: v if boxes.value[k] == shown(v) else boxes.value[k] or 0 for k, v in first.items()}
    after = [tonnes(row, lambda step: mine.get(key(step), step["value"])) for row in rows]
    return (after,)


@app.cell(hide_code=True)
def _(after, mo, passport, rows, t):
    def number(value):
        text = f"{value:,.0f}".replace("-", "−")
        return "0" if text == "−0" else text.replace(",", t("\u00a0", ","))

    def mass(value, was):
        """The tonnes now, and how far they moved from the passport."""
        moved = value - was
        note = (
            f' <small class="{"more" if moved > 0 else "less"}">{"+" if moved > 0 else ""}{number(moved)}</small>'
            if abs(moved) >= 1
            else ""
        )
        return f"{number(value)} {t('т', 't')}{note}"

    def total(title, scopes, figure):
        now = sum(v for row, v in zip(rows, after) if row["scope"] in scopes)
        plus = "+" if scopes == ["lulucf"] and now >= 0.5 else ""  # cleared orchards can outweigh what grew
        return f"<div><small>{title}</small><b>{plus}{mass(now, passport[figure]['value'] or 0)}</b></div>"

    mo.Html(
        '<div class="totals">'
        + "".join(
            [
                total(t("Прямые выбросы", "Direct emissions"), ["scope_1"], "gross_scope1_tco2e"),
                total(t("Поглощение", "Uptake"), ["lulucf"], "lulucf_net_flux_tco2e"),
                total(t("Чистый баланс", "Net balance"), ["scope_1", "lulucf"], "net_territorial_tco2e"),
                total(
                    t("Электричество, не в сумме", "Electricity, not in the total"), ["scope_2"], "gross_scope2_tco2e"
                ),
            ]
        )
        + "</div>"
    )
    return (mass,)


@app.cell(hide_code=True)
def _(after, boxes, escape, key, mass, mo, names, rows, t):
    PARTS = {  # the names, icons and icon colours of web/src/parts.ts
        "cement": (t("Цемент", "Cement"), "factory", "#3a3f47"),
        "afolu": (t("Скот и поля", "Livestock and fields"), "sprout", "#8a5a2b"),
        "stationary_energy": (t("Газ", "Gas"), "flame", "#9a6700"),
        "transportation": (t("Транспорт", "Transport"), "car", "#a92c47"),
        "waste": (t("Отходы и стоки", "Waste and wastewater"), "trash-2", "#26718a"),
        "lulucf": (t("Поглощение", "Uptake"), "tree-pine", "#208368"),
        "scope_2": (t("Электричество", "Electricity"), "zap", "#6550b9"),
    }
    SIGNS = {"x": "×", "/": "÷", "+": "+", "-": "−", "min": "≤"}

    def source(step):
        if step["name"] in ("kiln_gas", "plant_electricity"):
            return t(
                "из расчёта заводов, правки там сюда не переносятся",
                "from the plants’ own rows, does not follow changes made there",
            )
        if stem := (step.get("file") or "").split(".")[0]:
            return (
                names["files"].get(stem)
                or f"{t('Агентство статистики', 'Statistics Agency')}: {names['tables'][stem.removeprefix('siat_')]}"
            )
        return names["citations"].get(step["source_ref"], step["source_ref"] or "")

    def line(sign, title, value, note):
        return f'<div class="step"><span>{sign}</span><span>{escape(title)}</span><span>{value}</span><span><small>{escape(note)}</small></span></div>'

    def chain(steps, sign):
        return "".join(
            line(
                SIGNS[s["op"]] if i else sign,
                s.get("title") or names["steps"][s["name"]],
                boxes[key(s)] if key(s) in boxes else f"{s['value']:.4g}".replace("-", "−"),
                " · ".join(filter(None, [names["units"][s["unit"]], source(s)])),
            )
            for i, s in enumerate(steps)
        )

    def details(row, now):
        share = line("×", t("Доля района", "District’s share"), f"{row['share']:.4%}", "") if row["share"] != 1 else ""
        return (
            f'<details name="row"><summary><span>{escape(row["title"])} <small>{row["gas"]}</small></span><b>{mass(now, row["before"])}</b></summary>'
            f"{chain(row['amount'], '')}{share}{chain(row['factor'], '×')}{chain(row['warming'], '×')}</details>"
        )

    def card(part):
        title, icon, colour = PARTS[part]
        mine_ = sorted(
            ((row, now) for row, now in zip(rows, after) if row["part"] == part), key=lambda x: -abs(x[0]["before"])
        )
        if not mine_:
            return ""
        whole = mass(sum(now for _, now in mine_), sum(row["before"] for row, _ in mine_))
        return f'<section class="part"><h2><i style="background:{colour};mask-image:url(https://cdn.jsdelivr.net/npm/lucide-static@1.96.0/icons/{icon}.svg)"></i>{title}<b>{whole}</b></h2>{"".join(details(*x) for x in mine_)}</section>'

    mo.Html("".join(map(card, PARTS)))


@app.cell(hide_code=True)
def _(getsource, mo, names, result, t, tonnes):
    def about(m):
        return mo.md(m["basis"] + (f"\n\n**{t('Наш шаг.', 'Own step.')}** {m['own']}" if m["own"] else ""))

    mo.vstack(
        [
            mo.md(t("## Формулы и код", "## Formulas and code")),
            mo.accordion({f"**{m['name']}**: {m['formula']}": about(m) for m in names["method"]}),
            mo.accordion(
                {
                    t("Код этого расчёта", "The code of this calculation"): mo.md(
                        f"```python\n{getsource(result)}\n{getsource(tonnes)}\n```"
                    )
                }
            ),
        ]
    )


if __name__ == "__main__":
    app.run()
