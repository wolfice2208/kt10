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
