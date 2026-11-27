-- =====================================================================
-- Тестовое задание: 5 SQL-запросов (PostgreSQL 16)
-- База: shop_test, схема public. 26.11.2026
-- =====================================================================


-- ---------------------------------------------------------------------
-- Задача 1. Клиенты с заказами в текущем месяце, по убыванию суммы
-- ---------------------------------------------------------------------
-- Задача 1. Клиенты, сделавшие заказы в текущем календарном месяце,
-- отсортированные по убыванию общей суммы заказов.
-- Сумма считается по позициям заказов (quantity * unit_price), отменённые
-- заказы исключены, границы месяца берутся от date_trunc('month', now()).
WITH bounds AS (
    SELECT date_trunc('month', now())                        AS month_start,
           date_trunc('month', now()) + interval '1 month'   AS month_end
)
SELECT c.customer_id,
       c.full_name,
       count(DISTINCT o.order_id)        AS orders_cnt,
       sum(oi.quantity * oi.unit_price)  AS total_sum
FROM customers c
JOIN orders o        ON o.customer_id = c.customer_id
JOIN order_items oi  ON oi.order_id   = o.order_id
CROSS JOIN bounds b
WHERE o.order_date >= b.month_start
  AND o.order_date <  b.month_end
  AND o.status NOT IN ('cancelled', 'canceled')
GROUP BY c.customer_id, c.full_name
ORDER BY total_sum DESC, c.full_name


-- ---------------------------------------------------------------------
-- Задача 2. Товары дороже средней цены по категории, по возрастанию цены
-- ---------------------------------------------------------------------
-- Задача 2. Товары с ценой выше средней по своей категории,
-- отсортированные по возрастанию цены.
-- Средняя цена считается окном по категории; товары без категории
-- исключены, так как средней для них не существует.
WITH cat_stats AS (
    SELECT p.product_id,
           p.name,
           p.category_id,
           p.price,
           avg(p.price) OVER (PARTITION BY p.category_id) AS cat_avg_price
    FROM products p
    WHERE p.category_id IS NOT NULL
)
SELECT s.product_id,
       s.name,
       c.name                        AS category_name,
       s.price,
       round(s.cat_avg_price, 2)     AS category_avg_price
FROM cat_stats s
JOIN categories c ON c.category_id = s.category_id
WHERE s.price > s.cat_avg_price
ORDER BY s.price, s.name


-- ---------------------------------------------------------------------
-- Задача 3. Заказы с товарами категории «Электроника», по дате заказа
-- ---------------------------------------------------------------------
-- Задача 3. Заказы, содержащие товары категории «Электроника»,
-- отсортированные по дате заказа.
-- Категория раскрывается рекурсивно, чтобы включить подкатегории
-- (Смартфоны, Ноутбуки), а DISTINCT убирает дубли по нескольким позициям.
WITH RECURSIVE cat_tree AS (
    SELECT category_id
    FROM categories
    WHERE name = 'Электроника'
    UNION ALL
    SELECT c.category_id
    FROM categories c
    JOIN cat_tree t ON c.parent_id = t.category_id
)
SELECT DISTINCT
       o.order_id,
       o.order_date,
       o.status,
       o.total_amount
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p     ON p.product_id = oi.product_id
WHERE p.category_id IN (SELECT category_id FROM cat_tree)
ORDER BY o.order_date


-- ---------------------------------------------------------------------
-- Задача 4. Клиенты без заказов в прошлом году, по алфавиту
-- ---------------------------------------------------------------------
-- Задача 4. Клиенты, не сделавшие ни одного заказа в прошлом году,
-- отсортированные по алфавиту.
-- «Прошлый год» — календарный год, предшествующий текущему; сравнение
-- идёт по датам через date_trunc, что позволяет использовать индекс.
SELECT c.customer_id,
       c.full_name,
       c.email,
       c.city
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
      AND o.order_date >= date_trunc('year', current_date) - interval '1 year'
      AND o.order_date <  date_trunc('year', current_date)
)
ORDER BY c.full_name COLLATE "ru-RU-x-icu", c.customer_id


-- ---------------------------------------------------------------------
-- Задача 5. Товары, которые не заказывали ни разу, по названию
-- ---------------------------------------------------------------------
-- Задача 5. Товары, которые не были заказаны ни разу,
-- отсортированные по названию.
-- NOT EXISTS вместо NOT IN: безопасно при NULL и не требует
-- материализации списка заказанных товаров.
SELECT p.product_id,
       p.name,
       p.price,
       c.name      AS category_name,
       p.is_active
FROM products p
LEFT JOIN categories c ON c.category_id = p.category_id
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.name COLLATE "ru-RU-x-icu"
