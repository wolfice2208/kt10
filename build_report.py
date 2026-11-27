"""Сборка итогового отчёта DOCX по результатам тестового задания."""
from __future__ import annotations

import csv
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = Path(__file__).resolve().parent
LOG = BASE / "logs"
OUT = BASE / "Отчёт_тестирование_SQL.docx"

DARK = RGBColor(0x1F, 0x38, 0x64)
MID = RGBColor(0x2F, 0x55, 0x97)
GRAY = RGBColor(0x59, 0x59, 0x59)
ACCENT_FILL = "1F3864"
LIGHT_FILL = "EDF2F9"
CODE_FILL = "F4F6F9"


# ---------------------------------------------------------------- чтение данных
def jload(name: str):
    return json.loads((LOG / name).read_text(encoding="utf-8"))


facts = jload("facts.json")
ana = jload("analysis.json")
meta_base = jload("meta_base.json")
meta_after = jload("meta_after.json")


def ana_val(key: str, column: str, row: int = 0) -> str:
    block = ana[key]
    return block["rows"][row][block["headers"].index(column)]


def csv_rows(name: str):
    with (LOG / f"{name}.csv").open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh, delimiter=";"))
    return rows[0], rows[1:]


def sql_text(name: str) -> str:
    return (BASE / "sql" / f"{name}.sql").read_text(encoding="utf-8").strip().rstrip(";")


def fmt_money(value: str) -> str:
    d = Decimal(str(value))
    return f"{d:,.2f}".replace(",", " ").replace(".", ",")


def fmt_int(value: str) -> str:
    return f"{int(value):,}".replace(",", " ")


def fmt_date(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return value


# ---------------------------------------------------------------- оформление
def set_style(document: Document) -> None:
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.12
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

    for name, size, color in (("Heading 1", 15, DARK), ("Heading 2", 12, MID), ("Heading 3", 11, MID)):
        style = document.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 10)
        style.paragraph_format.space_after = Pt(6)


def add_footer(document: Document) -> None:
    footer = document.sections[0].footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("Тестовое задание · SQL · стр. ")
    run.font.size = Pt(8)
    run.font.color.rgb = GRAY

    run = paragraph.add_run()
    run.font.size = Pt(8)
    run.font.color.rgb = GRAY
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)


def shade(paragraph_or_cell, fill: str) -> None:
    element = OxmlElement("w:shd")
    element.set(qn("w:val"), "clear")
    element.set(qn("w:color"), "auto")
    element.set(qn("w:fill"), fill)
    if hasattr(paragraph_or_cell, "_p"):
        paragraph_or_cell._p.get_or_add_pPr().append(element)
    else:
        paragraph_or_cell._tc.get_or_add_tcPr().append(element)


def add_code(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(8)
    paragraph.paragraph_format.left_indent = Cm(0.15)
    paragraph.paragraph_format.line_spacing = 1.0
    paragraph.paragraph_format.keep_together = True
    shade(paragraph, CODE_FILL)
    lines = text.splitlines()
    for index, line in enumerate(lines):
        run = paragraph.add_run(line)
        run.font.name = "Consolas"
        run.font.size = Pt(8)
        run.element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        if index < len(lines) - 1:
            run.add_break()


def add_caption(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(8)
    run = paragraph.add_run(text)
    run.font.size = Pt(8.5)
    run.italic = True
    run.font.color.rgb = GRAY


def add_table(document: Document, headers, rows, widths=None, size=8.5, align_right=()):
    if document.paragraphs:
        previous = document.paragraphs[-1]
        previous.paragraph_format.keep_with_next = True
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    if widths:
        for column, width in zip(table.columns, widths):
            column.width = Cm(width)

    def keep_row(row, last: bool) -> None:
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        cant_split.set(qn("w:val"), "true")
        tr_pr.append(cant_split)
        if not last:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True

    header = table.rows[0]
    tr_pr = header._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)

    for index, title in enumerate(headers):
        cell = header.cells[index]
        cell.text = ""
        paragraph = cell.paragraphs[0]
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.space_before = Pt(0)
        run = paragraph.add_run(str(title))
        run.bold = True
        run.font.size = Pt(size)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(cell, ACCENT_FILL)
        if widths:
            cell.width = Cm(widths[index])

    for row_index, row in enumerate(rows):
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cell = cells[index]
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.space_before = Pt(0)
            run = paragraph.add_run(str(value))
            run.font.size = Pt(size)
            if index in align_right:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if widths:
                cell.width = Cm(widths[index])
            if row_index % 2 == 1:
                shade(cell, LIGHT_FILL)

    for index, row in enumerate(table.rows):
        keep_row(row, last=(index == len(table.rows) - 1))

    document.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_bullets(document: Document, items, style="List Bullet") -> None:
    for item in items:
        paragraph = document.add_paragraph(style=style)
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.paragraph_format.left_indent = Cm(0.6)
        if isinstance(item, tuple):
            run = paragraph.add_run(item[0])
            run.bold = True
            paragraph.add_run(item[1])
        else:
            paragraph.add_run(item)


def add_lead(document: Document, label: str, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(5)
    run = paragraph.add_run(label)
    run.bold = True
    paragraph.add_run(text)


def body(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(text)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def note_box(document: Document, title: str, text: str) -> None:
    table = document.add_table(rows=1, cols=1)
    table.autofit = False
    cell = table.rows[0].cells[0]
    cell.width = Cm(16.8)
    shade(cell, LIGHT_FILL)
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(2)
    run = paragraph.add_run(title + " ")
    run.bold = True
    run.font.size = Pt(9)
    run.font.color.rgb = DARK
    run = paragraph.add_run(text)
    run.font.size = Pt(9)
    document.add_paragraph().paragraph_format.space_after = Pt(2)


# ---------------------------------------------------------------- документ
doc = Document()
set_style(doc)
add_footer(doc)

section = doc.sections[0]
section.page_width = Cm(21)
section.page_height = Cm(29.7)
section.top_margin = Cm(1.9)
section.bottom_margin = Cm(1.8)
section.left_margin = Cm(2.1)
section.right_margin = Cm(1.9)

doc.core_properties.title = "Тестовое задание: SQL-запросы и отчёт о тестировании"
doc.core_properties.subject = "PostgreSQL 16.4, интернет-магазин"
doc.core_properties.author = "Кандидат"

# --- титул
title = doc.add_paragraph()
title.paragraph_format.space_before = Pt(90)
title.paragraph_format.space_after = Pt(6)
run = title.add_run("ТЕСТОВОЕ ЗАДАНИЕ")
run.font.size = Pt(11)
run.bold = True
run.font.color.rgb = GRAY

title = doc.add_paragraph()
title.paragraph_format.space_after = Pt(10)
run = title.add_run("SQL-запросы к базе данных\nинтернет-магазина и отчёт о тестировании")
run.font.size = Pt(26)
run.bold = True
run.font.color.rgb = DARK

line = doc.add_paragraph()
line.paragraph_format.space_after = Pt(12)
run = line.add_run("_" * 74)
run.font.color.rgb = MID

subtitle = doc.add_paragraph()
run = subtitle.add_run("PostgreSQL 16.4  ·  5 связанных таблиц  ·  50 000 заказов  ·  26.11.2026")
run.font.size = Pt(10.5)
run.font.color.rgb = GRAY

doc.add_paragraph().paragraph_format.space_after = Pt(24)

add_table(
    doc,
    ["Раздел отчёта", "Что внутри"],
    [
        ["1. Краткое резюме", "главные результаты и выводы"],
        ["2. Постановка и объём работ", "что проверялось и как"],
        ["3. Стенд и данные", "схема, объёмы, граничные случаи"],
        ["4. Запросы и результаты", "5 запросов с допущениями и выборками"],
        ["5. Ошибки и предупреждения", "сообщения СУБД, дефекты данных, неоднозначности"],
        ["6. Производительность", "планы и эффект индексов"],
        ["7. Рекомендации", "схема, индексы, качество данных, процессы"],
        ["8. Приложение", "файлы, воспроизведение, ограничения"],
    ],
    widths=[6.2, 10.6],
    size=9,
)

doc.add_page_break()

# --- 1. Резюме
doc.add_heading("1. Краткое резюме", level=1)
body(
    doc,
    "Задание выполнено на собранном с нуля стенде PostgreSQL 16.4: спроектирована схема "
    "из пяти связанных таблиц, подготовлен набор данных, приближенный по объёму и составу "
    "к рабочей базе интернет-магазина, написаны и проверены все пять требуемых запросов, "
    "проведена диагностика данных и замеры производительности до и после оптимизации.",
)

add_bullets(
    doc,
    [
        ("Запросы. ", "Все пять запросов выполняются и возвращают осмысленный результат: "
         "3 366 клиентов с заказами в текущем месяце, 153 товара дороже средней по категории, "
         "33 107 заказов с товарами категории «Электроника», 432 клиента без заказов в прошлом году, "
         "4 товара, которые не заказывали ни разу."),
        ("Дефекты данных. ", "Найдено 10 классов проблем: опечатка в статусе заказа (416 записей), "
         "расхождение денормализованной суммы заказа с суммой позиций (516 заказов на 205 091,10 ₽), "
         "126 заказов без позиций, e-mail-дубль, различающийся только регистром, 7 товаров без категории, "
         "161 клиент без телефона, 51 без города."),
        ("Ошибки СУБД. ", "При написании запросов воспроизведены и разобраны две реальные ошибки: "
         "42702 «column reference is ambiguous» и 42703 «column does not exist»; отдельно показана "
         "«тихая» ошибка NOT IN с NULL, которая возвращает 0 строк вместо 267."),
        ("Неоднозначность постановки. ", "Для двух задач формулировка допускает разные трактовки. "
         "Для задачи 4 результаты различаются в 12 раз (432 / 512 / 40 клиентов), для задачи 5 совпадают (4 / 4). "
         "Требуется уточнение у заказчика — это зафиксировано в разделе 5.3."),
        ("Производительность. ", "Добавление индексов ускорило запрос 4 в 3,1 раза (16,0 → 5,1 мс), "
         "запрос 5 — в 7,4 раза (5,2 → 0,7 мс), запрос 1 — на 15 % (32,9 → 28,1 мс). "
         "Запросам 2 и 3 индексы не нужны: таблица товаров мала, а категория «Электроника» "
         "покрывает 66 % заказов, поэтому последовательное чтение дешевле."),
        ("Сортировка по алфавиту. ", "При локали базы C строка «Ёлкин» сортируется раньше «Андреев»; "
         "в запросах 4 и 5 использована ICU-коллация ru-RU, что даёт правильный русский порядок."),
    ],
)

note_box(
    doc,
    "Главный вывод.",
    "Схема работоспособна, но не защищает данные от типовых ошибок: нет CHECK-ограничений и справочника "
    "статусов, нет индексов по внешним ключам, денормализованная сумма заказа не поддерживается "
    "согласованно. Перед промышленной эксплуатацией нужны ограничения целостности, исправление данных "
    "и регламент проверок качества.",
)

# --- 2. Постановка
doc.add_heading("2. Постановка задачи и объём работ", level=1)
doc.add_heading("2.1. Формулировка задания", level=2)
body(
    doc,
    "Требовалось написать SQL-запросы к базе PostgreSQL с таблицами клиентов, заказов и продуктов, "
    "связанными первичными и внешними ключами, и подготовить тестовый отчёт: какие запросы написаны, "
    "какие результаты получены, какие ошибки и предупреждения обнаружены, какие рекомендации можно дать "
    "для улучшения качества базы данных.",
)
body(doc, "Пять требуемых выборок:")
add_bullets(
    doc,
    [
        "клиенты, сделавшие заказы в текущем месяце, — по убыванию общей суммы заказов;",
        "товары с ценой выше средней по категории — по возрастанию цены;",
        "заказы, содержащие товары категории «Электроника», — по дате заказа;",
        "клиенты, не сделавшие ни одного заказа в прошлом году, — по алфавиту;",
        "товары, которые не были заказаны ни разу, — по названию.",
    ],
)

doc.add_heading("2.2. Что было сделано", level=2)
add_bullets(
    doc,
    [
        "спроектирована схема из пяти таблиц (клиенты, категории, товары, заказы, позиции заказов) "
        "с первичными и внешними ключами;",
        "подготовлен генератор данных: 5 000 клиентов, 300 товаров, 11 категорий, 50 000 заказов "
        "и 123 745 позиций; в данные намеренно заложены граничные случаи (раздел 3.4);",
        "написаны пять запросов; для каждого сформулированы допущения и проверены альтернативные "
        "трактовки условия;",
        "выполнена диагностика: 12 проверок качества данных, ограничений и коллаций;",
        "сняты планы EXPLAIN (ANALYZE, BUFFERS) до и после добавления индексов, замерено время;",
        "подготовлены рекомендации по схеме, индексам, качеству данных и процессам;",
        "все шаги автоматизированы скриптами, отчёт воспроизводится одной командой (раздел 8).",
    ],
)

body(
    doc,
    "Каждый запрос проверялся тремя способами: контроль количества строк, сравнение с альтернативной "
    "формулировкой (например, NOT IN против NOT EXISTS, рекурсивный обход категорий против фильтра "
    "по имени) и анализ плана выполнения. Это позволило отделить ошибки синтаксиса от ошибок логики.",
)

# --- 3. Стенд
doc.add_heading("3. Стенд и данные", level=1)
doc.add_heading("3.1. Окружение", level=2)
add_table(
    doc,
    ["Параметр", "Значение"],
    [
        ["СУБД", f"PostgreSQL {facts['db_size']['version']} (Windows x64)"],
        ["Кластер", "локальный, порт 55432, один узел"],
        ["Кодировка и локаль", f"UTF8, локаль {facts['db_size']['collate']}"],
        ["Часовой пояс сервера", facts["db_size"]["tz"]],
        ["Размер базы", facts["db_size"]["db_size"]],
        ["Клиенты", "psql 16.4, psycopg 3.2.1"],
        ["Платформа", "Windows, локальный SSD, данные в кеше страниц"],
    ],
    widths=[5.4, 11.4],
)

doc.add_heading("3.2. Схема данных", level=2)
body(
    doc,
    "Схема повторяет типовую модель интернет-магазина. Связи: клиент 1—N заказы, заказ 1—N позиции, "
    "товар 1—N позиции, категория 1—N товары; категории поддерживают иерархию через parent_id "
    "(«Электроника» → «Смартфоны», «Ноутбуки»).",
)
add_table(
    doc,
    ["Таблица", "Ключевые столбцы", "Связи и ограничения", "Строк"],
    [
        ["customers", "customer_id, full_name, email, phone, city, created_at",
         "PK customer_id; UNIQUE(email)", fmt_int(facts["counts"]["customers"])],
        ["categories", "category_id, name, parent_id",
         "PK category_id; FK parent_id → categories", fmt_int(facts["counts"]["categories"])],
        ["products", "product_id, category_id, name, price, sku, is_active",
         "PK product_id; FK category_id → categories; UNIQUE(sku)", fmt_int(facts["counts"]["products"])],
        ["orders", "order_id, customer_id, order_date, status, total_amount",
         "PK order_id; FK customer_id → customers", fmt_int(facts["counts"]["orders"])],
        ["order_items", "order_id, product_id, quantity, unit_price",
         "PK (order_id, product_id); FK → orders, products", fmt_int(facts["counts"]["order_items"])],
    ],
    widths=[2.6, 5.4, 5.9, 2.3],
    size=8,
    align_right=(3,),
)

doc.add_heading("3.3. Объём и состав данных", level=2)
add_table(
    doc,
    ["Показатель", "Значение", "Комментарий"],
    [
        ["Заказы по годам", "2024: 12 545 · 2025: 12 758 · 2026: 24 697",
         "текущий месяц — ноябрь 2026, в нём 6 171 заказ"],
        ["Клиенты с заказами", f"{fmt_int(facts['customers_coverage']['with_orders'])} из 5 000",
         "40 клиентов не заказывали ни разу"],
        ["Позиций в заказе", "1–4", "123 745 позиций, таблица 13 MB"],
        ["Средний и максимальный заказ", f"{fmt_money(facts['amounts']['avg_order'])} ₽ / "
         f"{fmt_money(facts['amounts']['max_order'])} ₽", "по полю total_amount"],
        ["Сумма всех заказов", f"{fmt_money(facts['amounts']['sum_orders'])} ₽", "50 000 заказов"],
    ],
    widths=[4.6, 6.6, 5.6],
    size=8.5,
)

doc.add_heading("3.4. Граничные случаи, заложенные в данные", level=2)
body(
    doc,
    "Чтобы проверить запросы не только на «ровных» данных, набор сознательно содержит записи, "
    "которые ломают наивные реализации. Эти же случаи потом использовались как тест-кейсы.",
)
add_table(
    doc,
    ["Случай", "Кол-во", "Что проверяет"],
    [
        ["Клиенты без единого заказа", "40", "задача 4: «не заказывали вообще» против «не заказывали в прошлом году»"],
        ["Клиенты только с заказами 2025 года", "40", "задача 4: правильный отбор по границам года"],
        ["Клиенты только с заказами 2024 года", "20", "задача 4: клиент активен, но не в прошлом году"],
        ["Заказы без позиций", "126", "INNER JOIN против LEFT JOIN, суммы заказа"],
        ["Товары без единого заказа", "4", "задача 5"],
        ["Товары без категории (NULL)", "7", "задача 2: средняя по категории; NOT IN с NULL"],
        ["Товары с ценой, равной средней по категории", "3", "задача 2: строгое «выше»"],
        ["Неактивные товары", "13", "задача 2: включать ли в расчёт средней"],
        ["Заказы со статусом-опечаткой canceled", "416", "фильтры по статусу, CHECK-ограничение"],
        ["Заказы с расхождением total_amount", "516", "выбор источника суммы в задаче 1"],
        ["E-mail, различающийся только регистром", "1 пара", "UNIQUE(email), регистронезависимость"],
        ["Клиенты без телефона / без города", "161 / 51", "NULL-значения в отчётности"],
        ["Совпадающие ФИО", "168 групп, до 30 человек", "устойчивая сортировка по алфавиту"],
        ["Корневые категории с parent_id = NULL", "9", "рекурсивный обход дерева категорий"],
    ],
    widths=[6.6, 3.1, 7.1],
    size=8,
    align_right=(1,),
)

# --- 4. Запросы
doc.add_heading("4. Запросы и результаты", level=1)
body(
    doc,
    "Ниже для каждой задачи приведены принятые допущения, итоговый SQL, результат и наблюдения. "
    "Полные выгрузки сохранены в logs/q1.csv … logs/q5.csv, тексты запросов — в sql/q1.sql … sql/q5.sql.",
)


def query_section(number, title, assumptions, sql_name, result_note, headers, rows, widths,
                  align_right=(), observations=(), caption=None):
    heading = doc.add_heading(f"4.{number}. {title}", level=2)
    if number > 1 and False:
        heading.paragraph_format.page_break_before = True
    doc.add_heading("Принятые допущения", level=3)
    add_bullets(doc, assumptions)
    doc.add_heading("SQL", level=3)
    add_code(doc, sql_text(sql_name))
    doc.add_heading("Результат", level=3)
    body(doc, result_note)
    add_table(doc, headers, rows, widths=widths, size=8, align_right=align_right)
    if caption:
        add_caption(doc, caption)
    doc.add_heading("Наблюдения", level=3)
    add_bullets(doc, observations)


# 4.1
q1_headers, q1_rows = csv_rows("q1")
add_obs_q1 = [
    ("Сумма по позициям, а не по total_amount. ",
     "Поле orders.total_amount денормализовано и в 516 заказах расходится с суммой позиций. "
     "Если считать по нему, у 59 клиентов сумма изменится, а состав топ-100 — на одну позицию "
     "(раздел 5.2)."),
    ("Месяц. ", "В текущем месяце 6 171 заказ; при часовом поясе UTC граница месяца сдвигается "
     "и в выборку попадает на 82 заказа меньше."),
    ("Отменённые заказы. ",
     "Исключены и корректный статус cancelled, и ошибочный canceled; иначе суммы выросли бы "
     "на стоимость отменённых заказов."),
]
query_section(
    1,
    "Клиенты с заказами в текущем месяце",
    [
        "«Текущий месяц» — календарный месяц в часовом поясе сессии (Europe/Moscow); границы "
        "вычисляются один раз: [date_trunc('month', now()); + 1 month).",
        "«Общая сумма заказов» — сумма фактических позиций (quantity × unit_price), а не "
        "денормализованное поле orders.total_amount.",
        "Отменённые заказы (cancelled и ошибочный canceled) не учитываются.",
        "Клиенты без заказов в текущем месяце в выборку не попадают.",
        "Сортировка детерминирована: сумма по убыванию, при равенстве — ФИО.",
    ],
    "q1",
    f"Возвращено {fmt_int(len(q1_rows))} строк. Суммарная выручка за текущий месяц — "
    f"5 679 930,70 ₽. В таблице — первые 10 строк.",
    ["ID", "Клиент", "Заказов", "Сумма, ₽"],
    [[r[0], r[1], r[2], fmt_money(r[3])] for r in q1_rows[:10]],
    widths=[2.0, 8.6, 2.4, 3.8],
    align_right=(0, 2, 3),
    observations=add_obs_q1,
    caption="Источник: logs/q1.csv (3 366 строк).",
)

# 4.2
q2_headers, q2_rows = csv_rows("q2")
query_section(
    2,
    "Товары дороже средней цены по категории",
    [
        "Средняя цена категории считается по всем товарам категории, включая неактивные: это "
        "характеристика категории, а не активной витрины. Вариант «только активные» даёт 148 строк "
        "вместо 153.",
        "Товары без категории (7 шт.) исключены: средней для них не существует.",
        "«Выше средней» понимается строго: три товара с ценой, ровно равной средней по категории, "
        "в выборку не попадают.",
        "Средняя вычисляется оконной функцией avg() OVER (PARTITION BY category_id) за один проход "
        "по таблице товаров.",
        "Сортировка: цена по возрастанию, при равенстве — название.",
    ],
    "q2",
    f"Возвращено {fmt_int(len(q2_rows))} строк из 293 товаров, у которых задана категория. "
    "В таблице — первые 10 строк.",
    ["ID", "Товар", "Категория", "Цена, ₽", "Средняя, ₽"],
    [[r[0], r[1], r[2], fmt_money(r[3]), fmt_money(r[4])] for r in q2_rows[:10]],
    widths=[1.8, 4.4, 4.4, 3.0, 3.0],
    align_right=(0, 3, 4),
    observations=[
        ("Влияние неактивных товаров. ", "Если считать среднюю только по активным товарам, "
         "в выборку попадают 148 товаров вместо 153 — расхождение 5 позиций."),
        ("Товары без категории. ", "Семь товаров вообще не участвуют в сравнении: их цена "
         "не с чем сравнивать. Это дефект данных, а не свойство запроса."),
        ("Граница «выше». ", "Три товара имеют цену, равную средней по категории, и корректно "
         "исключены строгим сравнением; при нестрогом «>=» выборка выросла бы на 3 строки."),
        ("Размер таблицы. ", "300 строк читаются последовательно за 0,27 мс — индекс по категории "
         "здесь не нужен и не используется планировщиком."),
    ],
    caption="Источник: logs/q2.csv (153 строки).",
)

# 4.3
q3_headers, q3_rows = csv_rows("q3")
query_section(
    3,
    "Заказы с товарами категории «Электроника»",
    [
        "«Содержат продукты категории» — в заказе есть хотя бы одна позиция такого товара; "
        "DISTINCT гарантирует, что заказ попадёт в выборку один раз.",
        "Категория раскрывается рекурсивно: учитываются подкатегории «Смартфоны» и «Ноутбуки». "
        "Без рекурсии выборка составила бы 13 380 заказов вместо 33 107.",
        "Статус заказа не фильтруется: заказ существует независимо от статуса. При необходимости "
        "отменённые исключаются одним условием.",
        "Сортировка по order_date; для устойчивости при равных датах добавлен order_id.",
    ],
    "q3",
    f"Возвращено {fmt_int(len(q3_rows))} заказов (66 % всех заказов базы). В таблице — первые 8 строк "
    "по дате.",
    ["ID заказа", "Дата и время", "Статус", "Сумма, ₽"],
    [[r[0], fmt_date(r[1]), r[2], fmt_money(r[3])] for r in q3_rows[:8]],
    widths=[2.4, 5.4, 3.0, 4.0],
    align_right=(0, 3),
    observations=[
        ("Подкатегории решают. ", "Товары из «Смартфонов» и «Ноутбуков» дают 19 727 заказов сверх "
         "прямого совпадения по имени категории — почти в 2,5 раза больше. Запрос без рекурсии "
         "дал бы заведомо неполный ответ."),
        ("Индекс не помогает. ", "Категория покрывает 66 % заказов, поэтому планировщик оставляет "
         "последовательное чтение orders и order_items; это правильный выбор, а не ошибка настройки."),
        ("Передача данных. ", "Серверная часть выполняется за 58 мс, но клиент получает 33 107 строк, "
         "и полное время в клиенте — около 375 мс. Для интерактивных отчётов нужна пагинация."),
        ("Отменённые заказы. ", "В выборке присутствуют заказы со статусами cancelled и canceled — "
         "это следствие выбранной трактовки условия."),
    ],
    caption="Источник: logs/q3.csv (33 107 строк).",
)

# 4.4
q4_headers, q4_rows = csv_rows("q4")
query_section(
    4,
    "Клиенты без заказов в прошлом году",
    [
        "«Прошлый год» — предыдущий календарный год: [2025-01-01; 2026-01-01) в часовом поясе сессии. "
        "Границы вычисляются от current_date, поэтому условие использует индекс по order_date.",
        "Используется NOT EXISTS, а не NOT IN: NOT IN с NULL в подзапросе молча возвращает пустой "
        "результат.",
        "Учитываются заказы в любом статусе. Если исключить отменённые, клиентов станет 512 вместо 432.",
        "«Не заказывали в прошлом году» не равно «не заказывали никогда»: таких клиентов 40.",
        "Сортировка по алфавиту с ICU-коллацией ru-RU; при локали C «Ёлкин» оказался бы первым, "
        "перед «Андреевым». Дополнительно сортируем по customer_id для устойчивости.",
    ],
    "q4",
    f"Возвращено {fmt_int(len(q4_rows))} клиентов: 40 не заказывали никогда, 24 последний раз "
    "заказывали в 2024 году, остальные 368 — в 2026-м, но не в 2025-м. В таблице — первые 10 строк.",
    ["ID", "Клиент", "E-mail", "Город"],
    [[r[0], r[1], r[2], r[3] if r[3] else "—"] for r in q4_rows[:10]],
    widths=[1.8, 5.0, 5.6, 3.6],
    align_right=(0,),
    observations=[
        ("Трактовки расходятся в 12 раз. ", "432 клиента — «не заказывали в прошлом году» (любой статус); "
         "512 — если отменённые заказы не считать заказами; 40 — «не заказывали никогда». "
         "Без уточнения требования результат можно оспорить."),
        ("Сортировка кириллицы. ", "В локали C символ «Ё» имеет код меньше «А», поэтому «Ёлкин» "
         "попадает в начало списка. ICU-коллация ru-RU ставит «Ё» после «Е», как принято в русском алфавите."),
        ("Производительность. ", "Запрос использует индекс orders_order_date_idx и hash anti join; "
         "после оптимизации — 5,1 мс вместо 16,0 мс."),
    ],
    caption="Источник: logs/q4.csv (432 строки).",
)

# 4.5
q5_headers, q5_rows = csv_rows("q5")
query_section(
    5,
    "Товары, которые не заказывали ни разу",
    [
        "«Не были заказаны ни разу» — нет ни одной записи в order_items, в том числе в отменённых "
        "заказах. Вариант «не заказывали в неотменённых заказах» даёт те же 4 товара.",
        "Используется NOT EXISTS: он безопасен при NULL и позволяет применить индекс "
        "order_items(product_id) как anti join.",
        "Товары без категории не исключаются — LEFT JOIN сохраняет их в выборке.",
        "Сортировка по названию с ICU-коллацией ru-RU.",
    ],
    "q5",
    "Возвращено 4 товара: 007, 107, 207 и 300.",
    ["ID", "Товар", "Цена, ₽", "Категория", "Активен"],
    [[r[0], r[1], fmt_money(r[2]), r[3], "да" if r[4] == "True" else "нет"] for r in q5_rows],
    widths=[1.8, 4.6, 3.2, 4.8, 2.4],
    align_right=(0, 2),
    observations=[
        ("Устойчивость к NULL. ", "Замена NOT EXISTS на NOT IN (SELECT product_id FROM order_items) "
         "в этой схеме безопасна, потому что product_id объявлен NOT NULL. Но если бы столбец допускал "
         "NULL, запрос молча вернул бы 0 строк — как в проверке 6 раздела 5.1."),
        ("Стоимость. ", "Anti join по индексу order_items(product_id) выполняется за 0,7 мс; "
         "без индекса — 5,2 мс, потому что каждая из 300 строк товара требует чтения 123 745 позиций."),
        ("Неактивный товар. ", "Товар 207 не только никогда не заказывали, но и снят с продажи "
         "(is_active = false). Такие записи полезно помечать как архив, а не хранить в общей витрине."),
    ],
    caption="Источник: logs/q5.csv (4 строки).",
)

# --- 5. Ошибки
doc.add_heading("5. Ошибки и предупреждения", level=1)
doc.add_heading("5.1. Ошибки, возникавшие при написании запросов", level=2)
add_table(
    doc,
    ["Код", "Сообщение СУБД", "Причина", "Как исправлено"],
    [
        ["42702", 'column reference "name" is ambiguous',
         "в JOIN products и categories есть одноимённые столбцы, ссылка без алиаса",
         "квалификация столбцов: p.name, c.name"],
        ["42703", 'column "name" does not exist',
         "при соединении customers и orders столбец name отсутствует вовсе",
         "заменено на c.full_name"],
        ["—", "NOT IN вернул 0 строк вместо 267",
         "в подзапросе NOT IN (SELECT parent_id FROM categories) есть NULL, сравнение с NULL даёт NULL",
         "NOT EXISTS; проверка 267 строк"],
        ["—", "7 / 2 = 3 вместо 3,5",
         "целочисленное деление при расчёте средних и долей",
         "приведение к numeric или деление на 2.0"],
        ["23505", 'could not create unique index: Key (lower(email)) is duplicated',
         "уникальный индекс по lower(email) не создаётся из-за дубля, различающегося регистром",
         "сначала дедупликация, затем индекс; временно — неуникальный"],
    ],
    widths=[1.5, 5.6, 5.4, 4.3],
    size=8,
)
body(
    doc,
    "Первые две ошибки — учебные, но встречаются в реальной работе постоянно: они возникают, когда "
    "запрос пишется по памяти, без сверки со схемой. Ловушка NOT IN опаснее: она не выдаёт ошибку, "
    "а возвращает правдоподобный пустой результат.",
)

doc.add_heading("5.2. Предупреждения по качеству данных", level=2)
add_table(
    doc,
    ["Проблема", "Метрика", "Последствия", "Рекомендация"],
    [
        ["Опечатка в статусе заказа", "416 заказов со статусом canceled",
         "фильтры status = 'cancelled' не учитывают такие заказы; отчётность расходится",
         "справочник статусов и CHECK-ограничение"],
        ["Расхождение total_amount", "516 заказов, |Δ| = 205 091,10 ₽, максимум 2 837,93 ₽",
         "суммы в отчётах зависят от выбранного источника данных",
         "пересчёт по позициям, триггер или отказ от денормализации"],
        ["Заказы без позиций", "126 заказов (0,25 %)",
         "выпадают из INNER JOIN, искажают конверсию и средний чек",
         "запрет пустых заказов на уровне приложения и проверки"],
        ["E-mail дублируется по регистру", "2 записи, 4 999 уникальных lower(email) из 5 000",
         "возможны дубли клиентов и слияние истории заказов при смене регистра",
         "citext или уникальный индекс lower(email) после дедупликации"],
        ["Товары без категории", "7 товаров (2,3 %)",
         "выпадают из сравнения со средней ценой категории",
         "NOT NULL + категория «Без категории»"],
        ["Неактивные товары", "13 товаров (4,3 %)",
         "искажают среднюю цену категории, если не фильтровать",
         "фильтр is_active в отчётных запросах"],
        ["Пустые контакты", "161 клиент без телефона, 51 без города",
         "невозможны сегментация и связь; средние по городам смещены",
         "NOT NULL для ключевых полей или контроль полноты"],
        ["Совпадающие ФИО", "168 групп, до 30 человек с одинаковым ФИО",
         "алфавитная сортировка без дополнительного ключа нестабильна",
         "сортировка по (full_name, customer_id)"],
        ["Зависимость от часового пояса", "6 171 заказ в текущем месяце по Москве против 6 089 по UTC",
         "«текущий месяц» в отчёте зависит от настроек сессии",
         "явно задавать зону отчёта, хранить UTC"],
        ["Сортировка кириллицы в локали C", "«Ёлкин» раньше «Андреев»",
         "алфавитные списки выглядят неверно для русского языка",
         "ICU-коллация ru-RU на уровне БД или в ORDER BY"],
    ],
    widths=[3.9, 4.6, 4.6, 3.7],
    size=7.5,
)

doc.add_heading("5.3. Неоднозначности постановки", level=2)
body(
    doc,
    "Формулировки задания допускают несколько прочтений. Это не ошибка исполнителя, а риск "
    "неверной трактовки требований — такие места нужно согласовывать до разработки.",
)
add_table(
    doc,
    ["Задача", "Трактовки", "Результат", "Что уточнить"],
    [
        ["1", "сумма по позициям / по orders.total_amount; отменённые учитывать или нет",
         "59 клиентов с другой суммой; топ-100 меняется на 1 позицию",
         "источник суммы и перечень статусов"],
        ["2", "средняя по всем товарам / только по активным",
         "153 против 148 товаров", "учитывать ли снятые с продажи товары"],
        ["3", "только категория «Электроника» / вместе с подкатегориями",
         "13 380 против 33 107 заказов", "включать ли подкатегории"],
        ["4", "не заказывали в прошлом году / вообще; отменённые считать заказом или нет",
         "432 / 512 / 40 клиентов", "определение «заказа» и границы года"],
        ["5", "учитывать отменённые заказы или нет",
         "4 / 4 товара (различий нет на этих данных)", "нужен ли фильтр по статусу"],
    ],
    widths=[1.6, 6.4, 5.0, 3.8],
    size=8,
)

body(
    doc,
    "Дополнительно: формулировки в исходном документе продублированы — блок «Напишите несколько "
    "SQL-запросов…» и пять отдельных пунктов повторяют друг друга. Это не влияет на результат, "
    "но в требованиях стоит оставлять один источник истины.",
)

# --- 6. Производительность
doc.add_heading("6. Производительность и индексы", level=1)
doc.add_heading("6.1. Методика", level=2)
body(
    doc,
    "Замеры выполнены на одном узле, данные предварительно прогреты в кеше страниц. Для каждого "
    "запроса сделано три прогона, взято минимальное время; дополнительно снят план "
    "EXPLAIN (ANALYZE, BUFFERS, VERBOSE). Базовый замер сделан на схеме без дополнительных индексов "
    "(в ней были только первичные ключи и UNIQUE-ограничения), затем созданы индексы из "
    "sql/20_indexes.sql и замер повторён.",
)

doc.add_heading("6.2. Результаты", level=2)
add_table(
    doc,
    ["Запрос", "Строк", "До, мс", "После, мс", "Ускорение", "Изменение плана"],
    [
        ["1", "3 366", f"{meta_base['q1']['plan_exec_ms']:.1f}".replace(".", ","),
         f"{meta_after['q1']['plan_exec_ms']:.1f}".replace(".", ","), "1,17×",
         "Seq Scan orders → Bitmap Index Scan orders_active_date_idx"],
        ["2", "153", f"{meta_base['q2']['plan_exec_ms']:.1f}".replace(".", ","),
         f"{meta_after['q2']['plan_exec_ms']:.1f}".replace(".", ","), "1,0×",
         "Seq Scan по 300 строкам — индекс не нужен"],
        ["3", "33 107", f"{meta_base['q3']['plan_exec_ms']:.1f}".replace(".", ","),
         f"{meta_after['q3']['plan_exec_ms']:.1f}".replace(".", ","), "0,8×",
         "Seq Scan сохранён: селективность 66 %, разница в пределах шума"],
        ["4", "432", f"{meta_base['q4']['plan_exec_ms']:.1f}".replace(".", ","),
         f"{meta_after['q4']['plan_exec_ms']:.1f}".replace(".", ","), "3,1×",
         "Bitmap Index Scan orders_order_date_idx + Hash Anti Join"],
        ["5", "4", f"{meta_base['q5']['plan_exec_ms']:.1f}".replace(".", ","),
         f"{meta_after['q5']['plan_exec_ms']:.1f}".replace(".", ","), "7,4×",
         "Anti Join по индексу order_items(product_id)"],
    ],
    widths=[1.7, 1.9, 1.9, 2.1, 2.1, 7.1],
    size=8,
    align_right=(1, 2, 3, 4),
)
add_caption(doc, "Время — Execution Time из EXPLAIN ANALYZE; источник: logs/meta_base.json, logs/meta_after.json.")

doc.add_heading("6.3. Фрагменты планов", level=2)
body(doc, "Запрос 1, до индексов — последовательное чтение 50 000 заказов:")
add_code(
    doc,
    "->  Seq Scan on public.orders o  (cost=0.00..2338.00 rows=5744 width=16)\n"
    "      (actual time=0.022..10.648 rows=5637 loops=1)\n"
    "Execution Time: 32.885 ms",
)
body(doc, "Запрос 1, после индексов — чтение только нужного диапазона дат:")
add_code(
    doc,
    "->  Bitmap Heap Scan on public.orders o  (cost=85.94..1092.63 rows=5623 width=16)\n"
    "      (actual time=0.250..1.278 rows=5637 loops=1)\n"
    "      ->  Bitmap Index Scan on orders_active_date_idx\n"
    "Execution Time: 28.070 ms",
)
body(doc, "Запрос 4, после индексов — anti join по индексированному диапазону года:")
add_code(
    doc,
    "->  Hash Right Anti Join  (cost=387.85..1820.12 rows=53 width=104)\n"
    "      ->  Bitmap Heap Scan on public.orders o  (cost=196.35..1453.01 rows=12882 width=8)\n"
    "            ->  Bitmap Index Scan on orders_order_date_idx\n"
    "Execution Time: 5.145 ms",
)

doc.add_heading("6.4. Выводы", level=2)
add_bullets(
    doc,
    [
        ("Внешние ключи не индексируются автоматически. ",
         "В исходной схеме было 7 индексов, и все — по первичным или уникальным ключам. "
         "Для orders(customer_id), order_items(product_id) и products(category_id) индексов не было."),
        ("Эффект зависит от селективности. ",
         "Индекс по дате ускоряет отбор 13 тысяч заказов из 50 тысяч, но бесполезен, когда условие "
         "покрывает две трети таблицы: для запроса 3 планировщик обоснованно оставляет Seq Scan."),
        ("Частичный индекс дешевле полного. ",
         "orders_active_date_idx строится только по «живым» статусам и меньше по размеру, "
         "но применим лишь к запросам с таким же условием по статусу."),
        ("Узкое место запроса 3 — не чтение, а объём результата. ",
         "Серверная часть занимает 58 мс, клиент получает 33 107 строк и тратит на это ещё около 300 мс. "
         "Для отчёта нужна пагинация или агрегация на сервере."),
        ("Порядок величины. ",
         "На 50 тысячах заказов выигрыш от индексов измеряется единицами миллисекунд; на промышленных "
         "объёмах (миллионы заказов) разница между Seq Scan и Index Scan становится решающей."),
    ],
)

# --- 7. Рекомендации
doc.add_heading("7. Рекомендации", level=1)
body(
    doc,
    "Рекомендации сгруппированы по приоритету. Пункты 7.1 и 7.2 обязательны до промышленной "
    "эксплуатации, 7.3 — для устойчивой работы отчётности, 7.4 — организационные меры.",
)

doc.add_heading("7.1. Целостность и схема (высокий приоритет)", level=2)
add_bullets(
    doc,
    [
        ("Справочник статусов и CHECK. ", "Таблица order_statuses (code, name) и внешний ключ "
         "orders.status → order_statuses.code; на переходном этапе — CHECK (status IN (...)). "
         "Это исключает появление 416 записей со статусом canceled."),
        ("Согласованность суммы заказа. ", "Либо отказаться от total_amount и считать сумму по позициям, "
         "либо поддерживать её триггером и сверять ежедневной проверкой. Сейчас 516 заказов "
         "расходятся с позициями на 205 091,10 ₽."),
        ("Ограничения на пустые заказы. ", "Запретить заказ без позиций (проверка в транзакции "
         "или отложенный триггер). 126 таких заказов искажают конверсию."),
        ("NOT NULL и значения по умолчанию. ", "products.category_id, orders.status, "
         "order_items.quantity > 0, products.price >= 0, orders.total_amount >= 0."),
        ("Уникальность e-mail без учёта регистра. ", "Сначала дедупликация, затем "
         "CREATE UNIQUE INDEX ... ON customers (lower(email)) или тип citext. Сейчас такой индекс "
         "не создаётся (ошибка 23505)."),
        ("Индексы по внешним ключам. ", "orders(customer_id), order_items(product_id), "
         "products(category_id) — обязательный минимум; они также ускоряют каскадные проверки "
         "при удалении."),
    ],
)

doc.add_heading("7.2. Производительность и эксплуатация (высокий приоритет)", level=2)
add_bullets(
    doc,
    [
        ("Партиционирование заказов. ", "таблицу orders разбить по диапазону order_date "
         "(помесячно или по кварталам) при росте до миллионов строк: это ускоряет отчётные "
         "запросы и упрощает архивирование."),
        ("Составные индексы под отчёты. ", "Для выручки по клиенту за период: "
         "orders (customer_id, order_date) INCLUDE (total_amount); для отчётов по дате — "
         "BRIN-индекс по order_date на больших объёмах."),
        ("Пагинация и агрегация на сервере. ", "Не отдавать клиенту 33 тысячи строк: LIMIT/OFFSET "
         "по индексированному порядку или агрегирующий запрос; для регулярных отчётов — "
         "материализованное представление."),
        ("Мониторинг запросов. ", "pg_stat_statements, лог медленных запросов, регулярный ANALYZE "
         "после массовых загрузок."),
        ("Версионируемые миграции. ", "Flyway или Liquibase; ограничения вводить как NOT VALID "
         "и затем VALIDATE, чтобы не блокировать таблицы."),
    ],
)

doc.add_heading("7.3. Качество данных и отчётность", level=2)
add_bullets(
    doc,
    [
        ("Политика часовых поясов. ", "Хранить timestamptz в UTC, в отчётах явно задавать зону "
         "(SET TIME ZONE или AT TIME ZONE 'Europe/Moscow'). Сейчас «текущий месяц» зависит от сессии: "
         "6 171 или 6 089 заказов."),
        ("Коллация. ", "Создать базу с ICU-локалью ru-RU или указывать COLLATE в запросах сортировки; "
         "иначе «Ёлкин» попадает в начало алфавитного списка."),
        ("Профилирование данных при загрузке. ", "Проверки на дубли, пустые значения, сиротские записи "
         "и расхождения сумм — как автотесты (dbt tests, pgTAP) в конвейере загрузки."),
        ("Нормализация контактов. ", "Телефон в формате E.164, город — справочник, e-mail — "
         "подтверждённый и уникальный; 161 клиент без телефона и 51 без города — это пробелы, "
         "которые мешают сегментации."),
        ("Словарь метрик. ", "Зафиксировать, что считается заказом, выручкой и активным клиентом; "
         "для задач 4 и 5 это напрямую меняет результат в 12 раз."),
    ],
)

doc.add_heading("7.4. Работа с запросами", level=2)
add_bullets(
    doc,
    [
        ("NOT EXISTS вместо NOT IN. ", "Устойчиво к NULL и обычно выполняется как anti join."),
        ("Диапазоны вместо date_trunc в условии. ", "order_date >= начало AND order_date < конец "
         "позволяет использовать индекс; функция над столбцом — нет."),
        ("Рекурсивный обход категорий. ", "WITH RECURSIVE для дерева; при частых запросах — "
         "closure table или ltree с индексом."),
        ("Детерминированная сортировка. ", "Всегда добавлять уникальный ключ вторым полем, "
         "иначе порядок строк с одинаковыми значениями не определён."),
        ("Явные приведения типов. ", "Делить на numeric, а не на целое; проверять типы в расчётах "
         "средних и долей."),
    ],
)

# --- 8. Приложение
doc.add_heading("8. Приложение", level=1)
doc.add_heading("8.1. Состав файлов", level=2)
add_table(
    doc,
    ["Файл", "Назначение"],
    [
        ["sql/00_schema.sql", "DDL схемы: 5 таблиц, первичные и внешние ключи"],
        ["sql/01_seed.sql", "генерация данных с граничными случаями"],
        ["sql/q1.sql … q5.sql", "итоговые запросы по задачам 1–5"],
        ["sql/10_diagnostics.sql", "12 диагностических проверок (ошибки, NULL, коллации, индексы)"],
        ["sql/19_attempt_unique_email.sql", "проверка уникального индекса по lower(email) — падает на дубле"],
        ["sql/20_indexes.sql", "рекомендуемые индексы (идемпотентный скрипт)"],
        ["run_all.ps1", "полный цикл: пересоздание БД, данные, замеры, диагностика"],
        ["run_queries.py", "прогон запросов, замеры, EXPLAIN, выгрузка CSV"],
        ["run_diagnostics.py, run_analysis.py, run_facts.py", "диагностика, альтернативные трактовки, факты"],
        ["logs/*.csv, logs/explain_*.txt, logs/meta_*.json", "сырые результаты замеров"],
    ],
    widths=[6.2, 10.6],
    size=8,
)

doc.add_heading("8.2. Как воспроизвести", level=2)
body(
    doc,
    "Кластер развёрнут локально на порту 55432, каталог данных — db-test/data, вход по trust "
    "для пользователя postgres. Последовательность команд:",
)
add_code(
    doc,
    "cd db-test\n"
    "pg\\pgsql\\bin\\pg_ctl -D data -l pg.log -o \"-p 55432\" start\n"
    "pg\\pgsql\\bin\\dropdb  -h 127.0.0.1 -p 55432 -U postgres --if-exists shop_test\n"
    "pg\\pgsql\\bin\\createdb -h 127.0.0.1 -p 55432 -U postgres shop_test\n"
    "pg\\pgsql\\bin\\psql -h 127.0.0.1 -p 55432 -U postgres -d shop_test -f sql\\00_schema.sql\n"
    "pg\\pgsql\\bin\\psql -h 127.0.0.1 -p 55432 -U postgres -d shop_test -f sql\\01_seed.sql\n"
    "python run_queries.py base          # замеры до индексов\n"
    "pg\\pgsql\\bin\\psql -h 127.0.0.1 -p 55432 -U postgres -d shop_test -f sql\\20_indexes.sql\n"
    "python run_queries.py after         # замеры после индексов\n"
    "python run_diagnostics.py ; python run_analysis.py",
)

doc.add_heading("8.3. Ограничения отчёта", level=2)
add_bullets(
    doc,
    [
        "данные синтетические: распределения цен и дат заданы генератором, а не реальным трафиком;",
        "стенд одноузловой, без конкурентной нагрузки, реплик и вакуума под нагрузкой — "
        "абсолютные значения времени не переносятся на промышленную систему;",
        "замеры выполнены на прогретом кеше; первый прогон после старта может быть медленнее;",
        "проверялась PostgreSQL 16.4; поведение планировщика и синтаксис могут отличаться "
        "в других мажорных версиях;",
        "вопросы трактовки условий (раздел 5.3) требуют подтверждения заказчика — "
        "приведённые результаты соответствуют явно указанным допущениям.",
    ],
)

doc.save(OUT)
print(f"saved: {OUT}")
