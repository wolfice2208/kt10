-- Индексы, рекомендованные по итогам анализа планов выполнения.
-- Скрипт идемпотентен: сначала удаляются ранее созданные индексы.

DROP INDEX IF EXISTS orders_customer_id_idx;
DROP INDEX IF EXISTS orders_order_date_idx;
DROP INDEX IF EXISTS orders_active_date_idx;
DROP INDEX IF EXISTS order_items_product_id_idx;
DROP INDEX IF EXISTS products_category_id_idx;
DROP INDEX IF EXISTS customers_email_lower_idx;

-- 1. Поиск заказов клиента (задачи 1, 4): FK-столбец без индекса.
CREATE INDEX orders_customer_id_idx ON orders (customer_id);

-- 2. Отбор заказов по периоду (задачи 1, 3, 4).
CREATE INDEX orders_order_date_idx ON orders (order_date);

-- 3. Частичный индекс под «живые» заказы: отменённые в отчётность не входят.
CREATE INDEX orders_active_date_idx ON orders (order_date)
    WHERE status NOT IN ('cancelled', 'canceled');

-- 4. Поиск позиций по товару (задачи 3, 5): без него — seq scan по order_items.
CREATE INDEX order_items_product_id_idx ON order_items (product_id);

-- 5. Группировка товаров по категории (задача 2).
CREATE INDEX products_category_id_idx ON products (category_id);

-- 6. Регистронезависимый поиск e-mail.
--    Уникальный вариант (см. sql/19_attempt_unique_email.sql) на текущих
--    данных не создаётся: есть дубли, различающиеся только регистром.
CREATE INDEX customers_email_lower_idx ON customers (lower(email));

ANALYZE orders;
ANALYZE order_items;
ANALYZE products;
ANALYZE customers;
