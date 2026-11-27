"""Дополнительные проверки: трактовки условий, граничные случаи, объёмы.

Результат — logs/analysis.txt (UTF-8) и logs/analysis.json с числами,
которые затем используются в отчёте.
"""
from __future__ import annotations

import json
from pathlib import Path

import psycopg

BASE = Path(__file__).resolve().parent
LOG_DIR = BASE / "logs"
DSN = "host=127.0.0.1 port=55432 user=postgres dbname=shop_test"

MONTH = """(SELECT date_trunc('month', now()) AS s,
                   date_trunc('month', now()) + interval '1 month' AS e) b"""

CHECKS = [
    (
        "q1_drift",
        "Задача 1: сумма по позициям против orders.total_amount",
        f"""
        WITH items AS (
            SELECT o.customer_id, sum(oi.quantity * oi.unit_price) AS s
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.order_id
            CROSS JOIN {MONTH}
            WHERE o.order_date >= b.s AND o.order_date < b.e
              AND o.status NOT IN ('cancelled', 'canceled')
            GROUP BY o.customer_id
        ), amounts AS (
            SELECT o.customer_id, sum(o.total_amount) AS s
            FROM orders o CROSS JOIN {MONTH}
            WHERE o.order_date >= b.s AND o.order_date < b.e
              AND o.status NOT IN ('cancelled', 'canceled')
            GROUP BY o.customer_id
        )
        SELECT count(*) AS customers,
               count(*) FILTER (WHERE abs(i.s - a.s) > 0.01) AS customers_with_diff,
               round(sum(i.s), 2) AS sum_by_items,
               round(sum(a.s), 2) AS sum_by_total_amount
        FROM items i JOIN amounts a USING (customer_id)
        """,
    ),
    (
        "q1_rank_change",
        "Задача 1: влияние расчёта по total_amount на топ-10 и топ-100",
        f"""
        WITH items AS (
            SELECT o.customer_id, sum(oi.quantity * oi.unit_price) AS s
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.order_id
            CROSS JOIN {MONTH}
            WHERE o.order_date >= b.s AND o.order_date < b.e
              AND o.status NOT IN ('cancelled', 'canceled')
            GROUP BY o.customer_id
        ), amounts AS (
            SELECT o.customer_id, sum(o.total_amount) AS s
            FROM orders o CROSS JOIN {MONTH}
            WHERE o.order_date >= b.s AND o.order_date < b.e
              AND o.status NOT IN ('cancelled', 'canceled')
            GROUP BY o.customer_id
        ), ranked AS (
            SELECT i.customer_id,
                   rank() OVER (ORDER BY i.s DESC) AS r_items,
                   rank() OVER (ORDER BY a.s DESC) AS r_amount
            FROM items i JOIN amounts a USING (customer_id)
        )
        SELECT count(*) FILTER (WHERE r_items <= 10 AND r_amount > 10)   AS left_top10,
               count(*) FILTER (WHERE r_amount <= 10 AND r_items > 10)   AS entered_top10,
               count(*) FILTER (WHERE r_items <= 100 AND r_amount > 100) AS left_top100,
               count(*) FILTER (WHERE r_amount <= 100 AND r_items > 100) AS entered_top100
        FROM ranked
        """,
    ),
    (
        "q2_inactive",
        "Задача 2: влияние неактивных товаров и товаров без категории",
        """
        SELECT count(*) FILTER (WHERE NOT is_active AND category_id IS NOT NULL)
                   AS inactive_in_categories,
               count(*) FILTER (WHERE category_id IS NULL) AS no_category
        FROM products
        """,
    ),
    (
        "q2_with_inactive",
        "Задача 2: сколько товаров попадут в выборку, если учитывать неактивные",
        """
        WITH stats AS (
            SELECT p.product_id, p.price, p.is_active,
                   avg(p.price) OVER (PARTITION BY p.category_id) AS a
            FROM products p WHERE p.category_id IS NOT NULL
        )
        SELECT count(*) FILTER (WHERE price > a AND is_active)     AS active_only,
               count(*) FILTER (WHERE price > a)                   AS with_inactive
        FROM stats
        """,
    ),
    (
        "q3_no_recursion",
        "Задача 3: без рекурсии (только категория «Электроника», без подкатегорий)",
        """
        SELECT count(DISTINCT o.order_id) AS orders_cnt
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        JOIN products p     ON p.product_id = oi.product_id
        JOIN categories c   ON c.category_id = p.category_id
        WHERE c.name = 'Электроника'
        """,
    ),
    (
        "q3_with_recursion",
        "Задача 3: с подкатегориями (итоговый вариант)",
        """
        WITH RECURSIVE t AS (
            SELECT category_id FROM categories WHERE name = 'Электроника'
            UNION ALL
            SELECT c.category_id FROM categories c JOIN t ON c.parent_id = t.category_id
        )
        SELECT count(DISTINCT o.order_id) AS orders_cnt
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        JOIN products p     ON p.product_id = oi.product_id
        WHERE p.category_id IN (SELECT category_id FROM t)
        """,
    ),
    (
        "q4_variants",
        "Задача 4: варианты трактовки",
        """
        SELECT count(*) FILTER (WHERE no_orders_in_prev_year)                  AS any_status,
               count(*) FILTER (WHERE no_active_orders_in_prev_year)          AS excluding_cancelled,
               count(*) FILTER (WHERE never_ordered)                          AS never_ordered_at_all
        FROM (
            SELECT c.customer_id,
                   NOT EXISTS (SELECT 1 FROM orders o
                               WHERE o.customer_id = c.customer_id
                                 AND o.order_date >= date_trunc('year', current_date) - interval '1 year'
                                 AND o.order_date <  date_trunc('year', current_date)) AS no_orders_in_prev_year,
                   NOT EXISTS (SELECT 1 FROM orders o
                               WHERE o.customer_id = c.customer_id
                                 AND o.order_date >= date_trunc('year', current_date) - interval '1 year'
                                 AND o.order_date <  date_trunc('year', current_date)
                                 AND o.status <> 'cancelled') AS no_active_orders_in_prev_year,
                   NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id) AS never_ordered
            FROM customers c
        ) t
        """,
    ),
    (
        "q5_variants",
        "Задача 5: варианты трактовки",
        """
        SELECT count(*) FILTER (WHERE never_ordered)                AS never_ordered_any_status,
               count(*) FILTER (WHERE no_active_order)             AS no_active_order
        FROM (
            SELECT p.product_id,
                   NOT EXISTS (SELECT 1 FROM order_items oi
                               WHERE oi.product_id = p.product_id) AS never_ordered,
                   NOT EXISTS (SELECT 1 FROM order_items oi
                               JOIN orders o ON o.order_id = oi.order_id
                               WHERE oi.product_id = p.product_id
                                 AND o.status <> 'cancelled') AS no_active_order
            FROM products p
        ) t
        """,
    ),
    (
        "data_quality",
        "Сводка проблем качества данных",
        """
        SELECT (SELECT count(*) FROM orders o
                WHERE NOT EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.order_id))
                   AS orders_without_items,
               (SELECT count(*) FROM orders WHERE status NOT IN
                    ('new','paid','shipped','delivered','cancelled')) AS orders_bad_status,
               (SELECT count(*) FROM products WHERE category_id IS NULL) AS products_without_category,
               (SELECT count(*) FROM customers WHERE phone IS NULL)     AS customers_without_phone,
               (SELECT count(*) FROM customers WHERE city IS NULL)       AS customers_without_city,
               (SELECT count(*) FROM orders o WHERE o.total_amount <>
                    COALESCE((SELECT sum(oi.quantity * oi.unit_price) FROM order_items oi
                              WHERE oi.order_id = o.order_id), 0))       AS orders_amount_mismatch
        """,
    ),
    (
        "volumes",
        "Объёмы таблиц",
        """
        SELECT relname AS table_name,
               n_live_tup AS rows,
               pg_size_pretty(pg_total_relation_size(relid)) AS total_size
        FROM pg_stat_user_tables
        ORDER BY pg_total_relation_size(relid) DESC
        """,
    ),
]


def render(headers, rows) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], len(str(val)))
    sep = "+".join("-" * (w + 2) for w in widths)
    out = [sep, "| " + " | ".join(h.ljust(w) for h, w in zip(headers, widths)) + " |", sep]
    for row in rows:
        out.append("| " + " | ".join(str(v).ljust(w) for v, w in zip(row, widths)) + " |")
    out.append(sep)
    return "\n".join(out)


def main() -> None:
    out = []
    data = {}
    with psycopg.connect(DSN, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SET TIME ZONE 'Europe/Moscow'")
            cur.execute("SET lc_messages = 'C'")

        for key, title, sql in CHECKS:
            with conn.cursor() as cur:
                cur.execute(sql)
                headers = [d.name for d in cur.description]
                rows = cur.fetchall()
            # значения приводим к JSON-совместимому виду
            data[key] = {"headers": headers, "rows": [[str(v) for v in r] for r in rows]}
            out.append(f"\n===== {title} =====")
            out.append(render(headers, rows))

        # попытка создать уникальный индекс: фиксируем точную ошибку
        with conn.cursor() as cur:
            try:
                cur.execute("CREATE UNIQUE INDEX customers_email_lower_uniq "
                            "ON customers (lower(email))")
                out.append("\n===== Уникальный индекс по lower(email) =====")
                out.append("индекс создан")
                data["unique_email_error"] = None
            except psycopg.Error as exc:
                out.append("\n===== Уникальный индекс по lower(email) =====")
                out.append(f"ОШИБКА [{exc.sqlstate}]: {str(exc).strip()}")
                data["unique_email_error"] = {"sqlstate": exc.sqlstate, "message": str(exc).strip()}
                conn.rollback()

    (LOG_DIR / "analysis.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    (LOG_DIR / "analysis.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("analysis written")


if __name__ == "__main__":
    main()
