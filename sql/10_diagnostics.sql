-- Диагностические запросы: поиск проблем в данных и типовых ошибок
\qecho '=== 0. Версия и настройки ==='
SELECT version(), current_setting('TimeZone') AS tz, current_setting('DateStyle') AS datestyle;

\qecho '=== 1a. Типовая ошибка: неоднозначное имя столбца ==='
SELECT name
FROM products p
JOIN categories c ON c.category_id = p.category_id
LIMIT 1;

\qecho '=== 1b. Типовая ошибка: столбца нет в соединённых таблицах ==='
SELECT name
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
LIMIT 1;

\qecho '=== 2. Справочник статусов заказов (фактические значения) ==='
SELECT status, count(*) AS cnt
FROM orders
GROUP BY status
ORDER BY cnt DESC;

\qecho '=== 3. Расхождение orders.total_amount с суммой позиций ==='
SELECT count(*) FILTER (WHERE diff <> 0)                          AS orders_with_diff,
       count(*)                                                  AS orders_total,
       round(max(abs(diff)), 2)                                  AS max_abs_diff,
       round(sum(abs(diff)), 2)                                  AS sum_abs_diff
FROM (
    SELECT o.order_id,
           o.total_amount - COALESCE(sum(oi.quantity * oi.unit_price), 0) AS diff
    FROM orders o
    LEFT JOIN order_items oi ON oi.order_id = o.order_id
    GROUP BY o.order_id, o.total_amount
) t;

\qecho '=== 4. E-mail, различающиеся только регистром ==='
SELECT lower(email) AS email_lower, count(*) AS cnt, array_agg(email) AS variants
FROM customers
GROUP BY lower(email)
HAVING count(*) > 1;

\qecho '=== 5. Товары без категории и неактивные товары ==='
SELECT count(*) FILTER (WHERE category_id IS NULL) AS no_category,
       count(*) FILTER (WHERE NOT is_active)       AS inactive,
       count(*)                                    AS total
FROM products;

\qecho '=== 6. Ловушка NOT IN при NULL в подзапросе ==='
SELECT count(*) AS not_in_result
FROM products p
WHERE p.category_id NOT IN (SELECT parent_id FROM categories);

\qecho '=== 6b. Корректный вариант NOT EXISTS ==='
SELECT count(*) AS not_exists_result
FROM products p
WHERE NOT EXISTS (SELECT 1 FROM categories c
                  WHERE c.parent_id = p.category_id);

\qecho '=== 7. Заказы без позиций ==='
SELECT count(*) AS empty_orders
FROM orders o
WHERE NOT EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.order_id);

\qecho '=== 8. Целочисленное деление (пример ошибки в расчётах) ==='
SELECT 7 / 2 AS int_division, round(7 / 2.0, 2) AS numeric_division;

\qecho '=== 9. Зависимость «текущего месяца» от таймзоны сессии ==='
SET TIME ZONE 'Europe/Moscow';
SELECT count(*) AS orders_current_month_msk
FROM orders
WHERE order_date >= date_trunc('month', now())
  AND order_date <  date_trunc('month', now()) + interval '1 month';
SET TIME ZONE 'UTC';
SELECT count(*) AS orders_current_month_utc
FROM orders
WHERE order_date >= date_trunc('month', now())
  AND order_date <  date_trunc('month', now()) + interval '1 month';
SET TIME ZONE 'Europe/Moscow';

\qecho '=== 10. Товары с ценой ровно равной средней по категории (граница «выше средней») ==='
WITH avg_p AS (
    SELECT category_id, avg(price) AS ap FROM products
    WHERE category_id IS NOT NULL GROUP BY category_id
)
SELECT count(*) AS products_equal_to_avg
FROM products p JOIN avg_p USING (category_id)
WHERE p.price = round(avg_p.ap, 2);

\qecho '=== 11. Индексы, существующие в схеме ==='
SELECT tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
ORDER BY tablename, indexname;

\qecho '=== 12. Сортировка кириллицы: C-локализация против ICU ru-RU ==='
SELECT full_name
FROM customers
WHERE full_name LIKE 'Ёлкин%' OR full_name LIKE 'Елкин%' OR full_name LIKE 'Егоров%'
ORDER BY full_name
LIMIT 4;
SELECT full_name
FROM customers
WHERE full_name LIKE 'Ёлкин%' OR full_name LIKE 'Елкин%' OR full_name LIKE 'Егоров%'
ORDER BY full_name COLLATE "ru-RU-x-icu"
LIMIT 4;
