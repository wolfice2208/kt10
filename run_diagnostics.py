"""Выполнение диагностического скрипта и сохранение отчёта в UTF-8.

Скрипт разбирает sql/10_diagnostics.sql по маркерам \qecho, выполняет
операторы по одному и фиксирует результаты и ошибки с SQLSTATE.
"""
from __future__ import annotations

import re
from pathlib import Path

import psycopg

BASE = Path(__file__).resolve().parent
SQL_FILE = BASE / "sql" / "10_diagnostics.sql"
OUT_FILE = BASE / "logs" / "diagnostics.txt"
DSN = "host=127.0.0.1 port=55432 user=postgres dbname=shop_test"


def render(headers, rows) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], len(str(val)))
    sep = "+".join("-" * (w + 2) for w in widths)
    lines = [sep, "| " + " | ".join(h.ljust(w) for h, w in zip(headers, widths)) + " |", sep]
    for row in rows:
        lines.append("| " + " | ".join(str(v).ljust(w) for v, w in zip(row, widths)) + " |")
    lines.append(sep)
    lines.append(f"({len(rows)} строк)")
    return "\n".join(lines)


def main() -> None:
    text = SQL_FILE.read_text(encoding="utf-8")
    parts = re.split(r"\\qecho '([^']*)'", text)
    preamble = parts[0]
    sections = [(parts[i], parts[i + 1]) for i in range(1, len(parts), 2)]

    chunks = []
    if preamble.strip():
        chunks.append(("", preamble))
    chunks.extend(sections)

    out = []
    with psycopg.connect(DSN, autocommit=True) as conn:
        for title, body in chunks:
            if title:
                out.append(f"\n===== {title} =====")
            for raw in body.split(";"):
                stmt = "\n".join(
                    line for line in raw.splitlines() if not line.strip().startswith("--")
                ).strip()
                if not stmt:
                    continue
                with conn.cursor() as cur:
                    try:
                        cur.execute(stmt)
                        if cur.description:
                            headers = [d.name for d in cur.description]
                            out.append(render(headers, cur.fetchall()))
                        else:
                            out.append(cur.statusmessage or "OK")
                    except psycopg.Error as exc:
                        out.append(f"ОШИБКА [{exc.sqlstate}]: {str(exc).strip()}")
                        conn.rollback()
                if stmt.upper().startswith("SET TIME ZONE"):
                    out.append(stmt)

    OUT_FILE.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"written {OUT_FILE}")


if __name__ == "__main__":
    main()
