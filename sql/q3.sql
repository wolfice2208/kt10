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
