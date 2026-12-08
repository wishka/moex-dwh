# MOEX DWH

Хранилище рыночных данных Московской биржи и финансовых новостей. Открытый проект, на котором видно, как я строю хранилища: загрузка на Python, dbt со звёздной схемой, тесты качества, CI/CD и документация.

**Демо:** [wishka.github.io/moex-dwh](https://wishka.github.io/moex-dwh/) · [dbt docs](https://wishka.github.io/moex-dwh/docs/) · дашборд на [сайте-портфолио](../work-landing)

```mermaid
flowchart LR
    ISS[MOEX ISS API<br/>свечи · справочник · дивиденды] --> ING
    RSS[RSS<br/>Интерфакс · РБК] --> ING
    ING[ingestion<br/>Python, append-only] --> RAW[(raw)]
    RAW --> STG[staging<br/>типы, дедупликация]
    STG --> SNAP[snapshot<br/>SCD2 бумаг]
    STG --> INT[intermediate<br/>упоминания в новостях]
    SNAP --> CORE
    INT --> CORE
    STG --> CORE[core<br/>dim_security · dim_date<br/>fct_daily_prices · fct_dividends<br/>fct_news_mentions]
    CORE --> REP[reporting<br/>mart_security_overview<br/>mart_market_daily · mart_news_daily]
    REP --> EXP[export → JSON] --> DASH[Дашборд на сайте]
    CORE -. dbt docs .-> PAGES[GitHub Pages]
```

## Что здесь показано

| Область | Как сделано |
|---|---|
| Загрузка | MOEX ISS с постраничной загрузкой по курсору, RSS через ElementTree. Ретраи с экспоненциальной паузой, инкремент от последней даты с запасом 3 дня, ошибка одного источника не валит загрузку. Только стандартная библиотека. |
| Моделирование | Kimball: измерения `dim_security` (SCD2 через снапшот), `dim_date`; факты `fct_daily_prices`, `fct_dividends`, `fct_news_mentions`. Витрины под конкретный потребитель — дашборд. |
| Инкремент | `fct_daily_prices` — `delete+insert` с окном пересчёта: биржа иногда правит последние дни. |
| Качество | Уникальность граней, ссылочная целостность, диапазоны, свежесть источников, сингулярные тесты (close в пределах high/low, нет дат из будущего). |
| Переносимость | Модели под Snowflake, бесплатное демо — на DuckDB. Разница диалектов спрятана в макросе `regex_contains` (в Snowflake `REGEXP_LIKE` матчит строку целиком). |
| Оркестрация | GitHub Actions каждый торговый день; DAG для Airflow с docker-compose для локального запуска. |
| Стоимость | Snowflake: XS-склад, автоостановка через 60 с, resource monitor на 5 кредитов в месяц (`setup/snowflake.sql`). |

## Быстрый старт (DuckDB, ничего настраивать не нужно)

```bash
python -m venv .venv && source .venv/bin/activate
make install
make all      # загрузка → dbt build → JSON → dbt docs
make serve    # http://localhost:8000
```

Около 6 тысяч строк свечей за 400 дней по 16 бумагам, загрузка занимает около минуты.

## Переключение на Snowflake

1. Выполнить `setup/snowflake.sql` под `ACCOUNTADMIN` (сменить пароль в файле).
2. В GitHub: **Settings → Secrets** — `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`; **Settings → Variables** — `DBT_TARGET=snowflake`.
3. Запустить workflow `pipeline` вручную. Модели и тесты те же, меняется только цель в `profiles.yml`.

Локально: `pip install -r requirements-snowflake.txt`, экспортировать те же переменные и `make all DBT_TARGET=snowflake`.

## Публикация демо

1. **Settings → Pages → Source: GitHub Actions.**
2. **Actions → pipeline → Run workflow.** После первого запуска данные и документация появятся на `https://<user>.github.io/moex-dwh/`; дальше — каждый будний день в 19:20 МСК.

DuckDB-файл хранится в кэше Actions между запусками, поэтому инкремент и история SCD2 работают и в демо. Кэш живёт 7 дней без обращений; если он пропал, пайплайн просто загрузит 400 дней заново.

## Сертификаты

С 2026 года сайты Мосбиржи (в том числе `iss.moex.com`) подписаны **Russian Trusted Root CA** — корнем НУЦ Минцифры. Его нет в стандартных хранилищах Linux, macOS и GitHub Actions, поэтому без него загрузка падает с `CERTIFICATE_VERIFY_FAILED`.

Проверка TLS не отключается. Загрузчик добавляет к системным корням PEM-файл из `EXTRA_CA_BUNDLE` или, если он есть, `certs/russian_trusted_ca.pem` — только внутри своего процесса. В GitHub Actions это делает шаг `Russian Trusted CA for MOEX`: скачивает сертификаты с официального `gu-st.ru`, печатает их отпечатки в лог и проверяет, что это действительно Russian Trusted.

Локально:

```bash
mkdir -p certs
curl -fsSL https://gu-st.ru/content/lending/russian_trusted_root_ca_pem.crt  > certs/russian_trusted_ca.pem
curl -fsSL https://gu-st.ru/content/lending/russian_trusted_sub_ca_pem.crt  >> certs/russian_trusted_ca.pem
```

## Структура

```
ingestion/        загрузчик: moex.py, news.py, sinks.py (DuckDB/Snowflake), тесты
dbt/              проект dbt: seeds, snapshots, models/{staging,intermediate,marts}, tests, macros
scripts/          export_dashboard.py — витрины → JSON для сайта
airflow/          DAG и docker-compose
setup/            DDL и права для Snowflake
.github/workflows ci.yml (линтер, тесты, dbt parse), pipeline.yml (ежедневный прогон + Pages)
```

Список бумаг и шаблоны для поиска упоминаний — в `dbt/seeds/*.csv`; загрузчик читает тот же сид, так что источник правды один.
