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
