-- =====================================================================
-- Наполнение тестовой БД. Данные детерминированные, но содержат
-- граничные случаи: клиенты без заказов, товары без заказов, NULL,
-- опечатка в статусе, расхождение total_amount с суммой позиций.
-- =====================================================================

-- 1. Категории (1–3 — иерархия: Электроника -> Смартфоны/Ноутбуки)
INSERT INTO categories (category_id, name, parent_id) VALUES
    (1,  'Электроника',     NULL),
    (2,  'Смартфоны',       1),
    (3,  'Ноутбуки',        1),
    (4,  'Бытовая техника', NULL),
    (5,  'Книги',           NULL),
    (6,  'Одежда',          NULL),
    (7,  'Продукты',        NULL),
    (8,  'Спорт',           NULL),
    (9,  'Детские товары',  NULL),
    (10, 'Аксессуары',      NULL),
    (11, 'Архив',           NULL);
SELECT setval(pg_get_serial_sequence('categories', 'category_id'), 11);

-- 2. Клиенты: 5000 записей, часть без телефона/города,
--    у клиентов 1 и 6 e-mail различается только регистром.
INSERT INTO customers (full_name, email, phone, city, created_at)
SELECT
    (ARRAY['Иванов','Петров','Смирнов','Ёлкин','Егоров','Соколов','Морозов',
           'Волков','Зайцев','Лебедев','Новиков','Козлов','Орлов','Киселёв',
           'Макаров','Андреев','Ковалёв','Ильин','Гусев','Титов','Елкин']
    )[1 + i % 21] || ' ' ||
    (ARRAY['Алексей','Мария','Дмитрий','Анна','Сергей','Ольга','Павел','Ирина']
    )[1 + i % 8],
    CASE WHEN i = 6 THEN 'CLIENT1@example.com' ELSE 'client' || i || '@example.com' END,
    CASE WHEN i % 31 = 0 THEN NULL
         ELSE '+7 900 ' || lpad(((i * 37) % 10000000)::text, 7, '0') END,
    CASE WHEN i % 97 = 0 THEN NULL
         ELSE (ARRAY['Москва','Санкт-Петербург','Новосибирск','Екатеринбург',
                     'Казань','Самара','Омск','Томск'])[1 + i % 8] END,
    now() - ((i % 900) || ' days')::interval
FROM generate_series(1, 5000) AS s(i);

-- 3. Товары: 300 записей, у каждого 41-го нет категории,
--    у каждого 23-го is_active = false.
INSERT INTO products (category_id, name, price, sku, is_active)
SELECT
    CASE WHEN i % 41 = 0 THEN NULL ELSE 1 + i % 9 END,
    'Товар ' || lpad(i::text, 3, '0'),
    round((15 + (abs(hashtext('product_' || i)) % 98500) / 100.0)::numeric, 2),
    'SKU-' || lpad(i::text, 3, '0'),
    i % 23 <> 0
FROM generate_series(1, 300) AS s(i);

-- граничные значения цены: у трёх товаров цена ровно равна средней по категории
WITH t AS (
    SELECT p.product_id,
           (sum(p.price) OVER (PARTITION BY p.category_id) - p.price)
           / (count(*) OVER (PARTITION BY p.category_id) - 1) AS avg_others
    FROM products p
    WHERE p.category_id IS NOT NULL
)
UPDATE products p
SET price = round(t.avg_others, 2)
FROM t
WHERE p.product_id = t.product_id
  AND p.product_id IN (5, 150, 250);

-- 4. Заказы: 50 000 записей.
--    Клиенты 1–40 заказов не имеют вообще;
--    клиенты 41–80 заказывали только в прошлом году;
--    клиенты 81–100 — только два года назад.
WITH src AS (
    SELECT i, 41 + (hashtext('cust' || i)::bigint + 2147483648) % 4960 AS cid
    FROM generate_series(1, 50000) AS s(i)
)
INSERT INTO orders (customer_id, order_date, status)
SELECT
    cid,
    CASE
        WHEN cid BETWEEN 41 AND 80
            THEN date_trunc('year', now() - interval '1 year')
                 + ((i % 364) || ' days')::interval
        WHEN cid BETWEEN 81 AND 100
            THEN date_trunc('year', now() - interval '2 years')
                 + ((i % 364) || ' days')::interval
        WHEN i % 8 = 0
            THEN date_trunc('month', now())
                 + ((i % 25) || ' days')::interval
                 + ((i % 24) || ' hours')::interval
        WHEN i % 8 IN (1, 2, 3)
            THEN LEAST(date_trunc('year', now()) + ((i % 330) || ' days')::interval,
                       date_trunc('month', now()) - interval '1 day')
        WHEN i % 8 IN (4, 5)
            THEN date_trunc('year', now() - interval '1 year')
                 + ((i % 364) || ' days')::interval
                 + ((i % 23) || ' hours')::interval
        ELSE date_trunc('year', now() - interval '2 years')
                 + ((i % 364) || ' days')::interval
    END,
    CASE
        WHEN i % 8 = 1            THEN 'new'
        WHEN i % 13 = 0           THEN 'cancelled'
        WHEN i % 97 = 0           THEN 'canceled'   -- опечатка, статус вне справочника
        WHEN i % 3 = 0            THEN 'paid'
        WHEN i % 3 = 1            THEN 'shipped'
        ELSE 'delivered'
    END
FROM src;

-- 5. Позиции заказов: от 1 до 4 товаров в заказе
INSERT INTO order_items (order_id, product_id, quantity, unit_price)
SELECT o.order_id, p.product_id, 1 + (o.order_id + g) % 4, p.price
FROM orders o
JOIN generate_series(1, 4) AS g ON g <= 1 + (o.order_id % 4)
JOIN LATERAL (SELECT product_id, price
              FROM products
              WHERE product_id = 1 + ((o.order_id * 31 + g * 97) % 299)) p ON true;

-- товары 7, 107, 207 никогда не заказывали
DELETE FROM order_items WHERE product_id IN
    (SELECT product_id FROM products WHERE product_id % 100 = 7);

-- 6. Сумма заказа: сначала честно из позиций, затем у 1/97 заказов — расхождение
UPDATE orders o
SET total_amount = COALESCE(
        (SELECT sum(oi.quantity * oi.unit_price) FROM order_items oi
         WHERE oi.order_id = o.order_id), 0);
UPDATE orders SET total_amount = round(total_amount * 1.12, 2)
WHERE order_id % 97 = 5;

-- 7. Один заказ без позиций (пустой заказ)
DELETE FROM order_items WHERE order_id = 7777;

ANALYZE customers;
ANALYZE categories;
ANALYZE products;
ANALYZE orders;
ANALYZE order_items;
