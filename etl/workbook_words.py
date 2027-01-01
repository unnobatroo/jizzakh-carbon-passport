"""What the workbook says, in Russian and English. The site and the notebook take the same names from here."""

import json
import re
from pathlib import Path
from typing import Literal

Lang = Literal["ru", "en"]
NAMES = {
    lang: json.loads((Path(__file__).parents[1] / f"web/src/names.{lang}.json").read_text()) for lang in ("ru", "en")
}
BUILDER = " (AMMC-built)"  # set aside from the plant's name, as on the site
SHARE_TITLES = {  # rule: Russian, English
    "population": ("по жителям", "by population"),
    "gas": ("по жителям с газом", "by people with gas"),
    "lpg": ("по жителям без газа", "by people without gas"),
    "crops": ("по посевам", "by crop area"),
    "orchards": ("по садам", "by orchard area"),
    "cows": ("по молоку", "by milk"),
    "herd": ("по скоту на мясо", "by livestock for meat"),
}

# The factor table cites in English. The workbook is read in Russian.
CITATIONS = [
    (
        "NIR 1990-2022: gas-fuelled road CO2 8,787 Gg (key category table) of 16,710 Gg CO2e from road transport (Table 3.23), 2022",
        "Кадастр Узбекистана 1990–2022, данные за 2022 год: 8787 тыс. т CO₂ от машин на газе из 16 710 тыс. т CO₂-экв. автотранспорта (табл. 3.23)",
    ),
    (
        "p. 182: 29 m3 of wood per hectare of mature conifers; converted with the rates of its Table 6.10, p. 187",
        "с. 182: 29 м³ древесины на гектар спелых хвойных, пересчитано по табл. 6.10, с. 187",
    ),
    ("IPCC default 15.3 tC/TJ x 44/12, as used in ", "МГЭИК: 15,3 т C/ТДж × 44/12, по "),
    (
        "CERR for UNDP, cement baseline (2026), credited there to the IEA's 2024 edition",
        "CERR для ПРООН, цементная отрасль (2026), со ссылкой на МЭА, 2024",
    ),
    ("CERR/UNDP cement baseline 2026", "CERR и ПРООН, цементная отрасль (2026)"),
    ("default for a plant that sent no data", "по умолчанию для завода без данных"),
    (
        "CERR for UNDP, cement baseline (2026), default factor",
        "CERR для ПРООН, цементная отрасль (2026), значение по умолчанию",
    ),
    (
        "CO2 of Uzbek power plants, over Ember yearly generation (CC BY 4.0, file of 1 December 2026)",
        "CO₂ электростанций Узбекистана, делённый на годовую выработку по Ember (CC BY 4.0, файл от 1 декабря 2026)",
    ),
    (", read through the UK emission factor review (Defra, cat07/1501271257)", ", по обзору Defra (cat07/1501271257)"),
    (
        "value from IPCC 2006 Vol. 2 Table 2.5 through the Defra review",
        "значение МГЭИК 2006, т. 2, табл. 2.5, по обзору Defra",
    ),
    ("over herds in Tables 5.9 and 5.10", "делённая на поголовье из табл. 5.9 и 5.10,"),
    ("over nitrogen excreted (Tables", "делённая на азот в навозе (табл."),
    ("over Table", "делённая на табл."),
    ("Uzbekistan inventory", "Кадастр Узбекистана"),
    ("Tashkent", "Ташкент,"),
    ("January", "январь"),
    ("IPCC 2019 Refinement", "МГЭИК 2019,"),
    ("IPCC 2006", "МГЭИК 2006,"),
    (" Vol.", " т."),
    (" Ch.", ", гл."),
    ("2 Table", "2, табл."),
    ("4 Table", "4, табл."),
    ("5 Table", "5, табл."),
    ("10 Table", "10, табл."),
    ("11 Table", "11, табл."),
    ("developing countries", "развивающиеся страны"),
    ("Asia", "Азия"),
    ("temperate perennial crops", "многолетние культуры умеренного пояса"),
    ("dry climates", "сухой климат"),
    ("combined range", "диапазон"),
    ("and range", "диапазон"),
    ("range", "диапазон"),
    ("section", "раздел"),
    ("Table", "табл."),
    ("pp.", "с."),
    ("p.", "с."),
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
    return (
        names["files"][stem]
        if stem in names["files"]
        else f"SIAT, {'таблица' if lang == 'ru' else 'table'} {table}: {names['tables'][table]}"
    )


GUIDE = {
    "ru": """Как читать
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
Диапазоны неопределённости здесь не считаются, они есть в паспорте.""",
    "en": """How to read this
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
Uncertainty ranges are not calculated here. They are in the passport.""",
}
HEADINGS = {"Как читать", "Листы", "Что важно помнить", "How to read this", "Sheets", "Keep in mind"}
