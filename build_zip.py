"""Сборка архива КТ10.zip со всеми материалами задания (UTF-8 имена)."""
from __future__ import annotations

import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
ZIP_PATH = ROOT / "КТ10.zip"
PREFIX = "КТ10/"

README = """ТЕСТОВОЕ ЗАДАНИЕ: SQL-ЗАПРОСЫ И ОТЧЁТ О ТЕСТИРОВАНИИ
=====================================================

Основной документ
-----------------
Отчёт_тестирование_SQL.docx  — тестовый отчёт (13 страниц, 8 разделов)
Отчёт_тестирование_SQL.pdf   — та же версия в PDF
Задание_исходное.docx        — исходный файл с формулировкой задания

Содержание отчёта
-----------------
1. Краткое резюме
2. Постановка задачи и объём работ
3. Стенд и данные (схема, объёмы, граничные случаи)
4. Запросы и результаты — 5 задач: допущения, SQL, результат, наблюдения
5. Ошибки и предупреждения (сообщения СУБД, дефекты данных, неоднозначности)
6. Производительность и индексы (планы до/после, замеры)
7. Рекомендации по схеме, индексам, качеству данных и процессам
8. Приложение: состав файлов, воспроизведение, ограничения

SQL
---
sql/00_schema.sql                  — DDL: 5 таблиц, первичные и внешние ключи
sql/01_seed.sql                    — генерация данных с граничными случаями
sql/q1.sql … q5.sql                — итоговые запросы по задачам 1–5
sql/all_queries.sql                — все пять запросов одним файлом
sql/10_diagnostics.sql             — 12 диагностических проверок
sql/19_attempt_unique_email.sql    — проверка уникального индекса по lower(email)
sql/20_indexes.sql                 — рекомендуемые индексы (идемпотентный скрипт)

Скрипты
-------
run_all.ps1        — полный цикл: пересоздание БД, данные, замеры, диагностика
run_queries.py     — прогон запросов, замеры, EXPLAIN, выгрузка CSV
run_diagnostics.py — диагностика схемы и данных
run_analysis.py    — альтернативные трактовки условий, проверки
run_facts.py       — сбор фактических чисел о наборе данных
build_report.py    — сборка DOCX-отчёта
make_queries_file.py — сборка sql/all_queries.sql
build_zip.py       — сборка этого архива

Результаты замеров (logs/)
--------------------------
q1.csv … q5.csv              — полные результаты запросов
q*.out                       — читаемые таблицы результатов
explain_base_*.txt           — планы EXPLAIN (ANALYZE, BUFFERS) до индексов
explain_after_*.txt          — планы после создания индексов
meta_base.json, meta_after.json — время выполнения до/после
diagnostics.txt              — вывод диагностических проверок
analysis.txt, analysis.json  — альтернативные трактовки и ключевые числа
facts.json                   — характеристики набора данных

Как воспроизвести
-----------------
Требуется PostgreSQL 16.x (проверялось на 16.4, Windows x64).
Пример для локального кластера на порту 55432:

    createdb  -h 127.0.0.1 -p 55432 -U postgres shop_test
    psql -h 127.0.0.1 -p 55432 -U postgres -d shop_test -f sql/00_schema.sql
    psql -h 127.0.0.1 -p 55432 -U postgres -d shop_test -f sql/01_seed.sql
    python run_queries.py base
    psql -h 127.0.0.1 -p 55432 -U postgres -d shop_test -f sql/20_indexes.sql
    python run_queries.py after
    python run_diagnostics.py
    python run_analysis.py

Для запросов нужен драйвер psycopg 3 (python -m pip install "psycopg[binary]").
Для сборки отчёта — python-docx.

Примечание
----------
Бинарные файлы PostgreSQL и каталог данных в архив не включены: это окружение
стенда, а не результат работы. Отчёт и SQL-файлы самодостаточны.
"""

FILES = [
    (BASE / "Отчёт_тестирование_SQL.docx", PREFIX + "Отчёт_тестирование_SQL.docx"),
    (BASE / "Отчёт_тестирование_SQL.pdf", PREFIX + "Отчёт_тестирование_SQL.pdf"),
    (Path.home() / "Downloads" / "Zj59fH79qLfrVSKi2iOlTtyzYPgoM5uP9mPCCYDn.docx", PREFIX + "Задание_исходное.docx"),
    (BASE / "run_all.ps1", PREFIX + "run_all.ps1"),
    (BASE / "run_queries.py", PREFIX + "run_queries.py"),
    (BASE / "run_diagnostics.py", PREFIX + "run_diagnostics.py"),
    (BASE / "run_analysis.py", PREFIX + "run_analysis.py"),
    (BASE / "run_facts.py", PREFIX + "run_facts.py"),
    (BASE / "build_report.py", PREFIX + "build_report.py"),
    (BASE / "make_queries_file.py", PREFIX + "make_queries_file.py"),
    (BASE / "build_zip.py", PREFIX + "build_zip.py"),
]

for source in sorted((BASE / "sql").glob("*.sql")):
    FILES.append((source, PREFIX + "sql/" + source.name))

LOG_NAMES = [
    "q1.csv", "q2.csv", "q3.csv", "q4.csv", "q5.csv",
    "q1.out", "q2.out", "q3.out", "q4.out", "q5.out",
    "diagnostics.txt", "analysis.txt", "analysis.json", "facts.json",
    "meta_base.json", "meta_after.json",
    "explain_base_q1.txt", "explain_base_q2.txt", "explain_base_q3.txt",
    "explain_base_q4.txt", "explain_base_q5.txt",
    "explain_after_q1.txt", "explain_after_q2.txt", "explain_after_q3.txt",
    "explain_after_q4.txt", "explain_after_q5.txt",
]
for name in LOG_NAMES:
    FILES.append((BASE / "logs" / name, PREFIX + "logs/" + name))


def main() -> None:
    missing = [str(src) for src, _ in FILES if not src.exists()]
    if missing:
        raise SystemExit("нет файлов: " + ", ".join(missing))

    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr(PREFIX + "README.txt", README.encode("utf-8"))
        for source, arcname in FILES:
            archive.write(source, arcname)

    with zipfile.ZipFile(ZIP_PATH) as archive:
        names = archive.namelist()
        bad = [n for n in names if any(ord(ch) > 127 for ch in n) and not all(ord(ch) < 0x250 for ch in n)]
        print(f"entries={len(names)} size={ZIP_PATH.stat().st_size} bytes")
        print("первый файл:", names[1])
        print("последний:", names[-1])
        print("подозрительные имена:", bad)


if __name__ == "__main__":
    main()
