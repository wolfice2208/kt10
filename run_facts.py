"""Сбор фактических чисел о наборе данных для отчёта."""
from __future__ import annotations

import json
from pathlib import Path

import psycopg

BASE = Path(__file__).resolve().parent
DSN = "host=127.0.0.1 port=55432 user=postgres dbname=shop_test"

QUERIES = {
    "counts": """
        SELECT (SELECT count(*) FROM customers)   AS customers,
               (SELECT count(*) FROM products)    AS products,
               (SELECT count(*) FROM categories)  AS categories,
               (SELECT count(*) FROM orders)      AS orders,
               (SELECT count(*) FROM order_items) AS order_items
    """,
    "orders_by_year": """
        SELECT extract(year FROM order_date)::int AS year, count(*) AS cnt
        FROM orders GROUP BY 1 ORDER BY 1
    """,
    "customers_coverage": """
        SELECT count(DISTINCT customer_id) AS with_orders,
               (SELECT count(*) FROM customers) - count(DISTINCT customer_id) AS without_orders
        FROM orders
    """,
    "month_orders": """
        SELECT count(*) AS current_month_orders,
               (SELECT count(*) FROM orders
                WHERE order_date >= date_trunc('year', current_date) - interval '1 year'
                  AND order_date <  date_trunc('year', current_date)) AS prev_year_orders
        FROM orders
        WHERE order_date >= date_trunc('month', now())
          AND order_date <  date_trunc('month', now()) + interval '1 month'
    """,
    "amounts": """
        SELECT round(avg(total_amount), 2) AS avg_order,
               round(max(total_amount), 2) AS max_order,
               round(sum(total_amount), 2) AS sum_orders
        FROM orders
    """,
    "duplicate_names": """
        SELECT max(cnt) AS max_same_name, count(*) FILTER (WHERE cnt > 1) AS duplicated_names
        FROM (SELECT full_name, count(*) AS cnt FROM customers GROUP BY 1) t
    """,
    "email_case": """
        SELECT count(*) AS distinct_lower, (SELECT count(*) FROM customers) AS total FROM
        (SELECT DISTINCT lower(email) FROM customers) t
    """,
    "db_size": """
        SELECT pg_size_pretty(pg_database_size(current_database())) AS db_size,
               current_setting('server_version') AS version,
               current_setting('TimeZone') AS tz,
               (SELECT datcollate FROM pg_database WHERE datname = current_database()) AS collate
    """,
}


def main() -> None:
    facts = {}
    with psycopg.connect(DSN, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SET TIME ZONE 'Europe/Moscow'")
            for key, sql in QUERIES.items():
                cur.execute(sql)
                headers = [d.name for d in cur.description]
                rows = cur.fetchall()
                facts[key] = {h: str(v) for h, v in zip(headers, rows[0])} if len(rows) == 1 \
                    else [dict(zip(headers, map(str, r))) for r in rows]
    (BASE / "logs" / "facts.json").write_text(
        json.dumps(facts, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(facts, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
