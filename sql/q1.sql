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
