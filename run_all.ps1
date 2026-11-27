# Полный цикл: пересоздание БД, наполнение, замеры до/после индексов,
# диагностика и аналитика. Требует запущенного кластера на порту 55432.
$ErrorActionPreference = "Continue"
$d = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $d
$env:PATH = "$d\pg\pgsql\bin;$env:PATH"
$env:PGCLIENTENCODING = "UTF8"
$env:PGOPTIONS = "-c lc_messages=C"
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

$psql = "$d\pg\pgsql\bin\psql.exe"
$py = "$d\pg\pgsql\pgAdmin 4\python\python.exe"
$conn = @("-h", "127.0.0.1", "-p", "55432", "-U", "postgres")

& "$d\pg\pgsql\bin\dropdb.exe" @conn --if-exists shop_test
& "$d\pg\pgsql\bin\createdb.exe" @conn shop_test
& $psql @conn -d shop_test -X -q -v ON_ERROR_STOP=1 -o logs\schema.out -f sql\00_schema.sql
& $psql @conn -d shop_test -X -q -v ON_ERROR_STOP=1 -o logs\seed.out -f sql\01_seed.sql

& $py run_queries.py base
& $psql @conn -d shop_test -X -q -v ON_ERROR_STOP=1 -o logs\indexes.out -f sql\20_indexes.sql
& $py run_queries.py after
& $py run_diagnostics.py
& $py run_analysis.py
