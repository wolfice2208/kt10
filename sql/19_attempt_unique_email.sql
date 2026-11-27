-- Проверка гипотезы: уникальность e-mail без учёта регистра.
-- На текущем наборе данных оператор завершается ошибкой 23505,
-- так как в таблице есть дубль client1@example.com / CLIENT1@example.com.
CREATE UNIQUE INDEX customers_email_lower_uniq ON customers (lower(email));
