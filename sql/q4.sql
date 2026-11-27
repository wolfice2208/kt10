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
