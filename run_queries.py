"""Запуск SQL-запросов тестового задания и сохранение результатов.

Замеры: 3 прогона после прогрева, берётся минимум; дополнительно
сохраняется EXPLAIN (ANALYZE, BUFFERS) и время выполнения из плана.
"""
from __future__ import annotations

import csv
import json
import re
import sys
import time
from pathlib import Path

import psycopg

BASE = Path(__file__).resolve().parent
SQL_DIR = BASE / "sql"
LOG_DIR = BASE / "logs"
LOG_DIR.mkdir(exist_ok=True)

DSN = "host=127.0.0.1 port=55432 user=postgres dbname=shop_test"
QUERIES = ["q1", "q2", "q3", "q4", "q5"]
STAGE = sys.argv[1] if len(sys.argv) > 1 else "base"


def render(headers, rows, limit=25) -> str:
    widths = [len(h) for h in headers]
    for row in rows[:limit]:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], len(str(val)))
    sep = "+".join("-" * (w + 2) for w in widths)
    out = [sep, "| " + " | ".join(h.ljust(w) for h, w in zip(headers, widths)) + " |", sep]
    for row in rows[:limit]:
        out.append("| " + " | ".join(str(v).ljust(w) for v, w in zip(row, widths)) + " |")
    out.append(sep)
    out.append(f"строк: {len(rows)} (показано {min(limit, len(rows))})")
    return "\n".join(out)


def load(name: str) -> str:
    return (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8").strip().rstrip(";")


def main() -> None:
    meta = {}
    with psycopg.connect(DSN, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SET TIME ZONE 'Europe/Moscow'")
            cur.execute("SET lc_messages = 'C'")

        for name in QUERIES:
            sql = load(name)
            best = None
            rows = headers = None
            for _ in range(3):
                with conn.cursor() as cur:
                    t0 = time.perf_counter()
                    cur.execute(sql)
                    headers = [d.name for d in cur.description]
                    rows = cur.fetchall()
                    elapsed = (time.perf_counter() - t0) * 1000
                best = elapsed if best is None else min(best, elapsed)

            (LOG_DIR / f"{name}.out").write_text(render(headers, rows), encoding="utf-8")
            with (LOG_DIR / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.writer(fh, delimiter=";")
                writer.writerow(headers)
                writer.writerows(rows)

            with conn.cursor() as cur:
                cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, VERBOSE, FORMAT TEXT) {sql}")
                plan = "\n".join(r[0] for r in cur.fetchall())
            (LOG_DIR / f"explain_{STAGE}_{name}.txt").write_text(plan, encoding="utf-8")

            exec_time = re.search(r"Execution Time: ([\d.]+) ms", plan)
            plan_time = re.search(r"Planning Time: ([\d.]+) ms", plan)
            meta[name] = {
                "rows": len(rows),
                "client_ms_min": round(best, 1),
                "plan_exec_ms": float(exec_time.group(1)) if exec_time else None,
                "plan_planning_ms": float(plan_time.group(1)) if plan_time else None,
            }
            print(f"{name}: rows={len(rows)} min={best:.1f}ms plan={meta[name]['plan_exec_ms']}ms")

    (LOG_DIR / f"meta_{STAGE}.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
