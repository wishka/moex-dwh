-- Разовая настройка Snowflake под проект. Выполнить под ролью ACCOUNTADMIN.
-- Принцип: отдельная роль и сервисный пользователь, XS-склад с автоостановкой, лимит кредитов.

use role accountadmin;

-- Ограничитель расходов: не больше 5 кредитов в месяц, при 100% склад останавливается
create resource monitor if not exists moex_dwh_monitor
    with credit_quota = 5
    frequency = monthly
    start_timestamp = immediately
    triggers on 80 percent do notify
             on 100 percent do suspend;

create warehouse if not exists compute_xs
    warehouse_size = xsmall
    auto_suspend = 60
    auto_resume = true
    initially_suspended = true
    resource_monitor = moex_dwh_monitor;

create database if not exists moex_dwh;
create schema if not exists moex_dwh.raw;

create role if not exists transformer;
grant usage on warehouse compute_xs to role transformer;
grant usage, create schema on database moex_dwh to role transformer;
grant all on schema moex_dwh.raw to role transformer;
grant all on future tables in schema moex_dwh.raw to role transformer;

-- Сервисный пользователь для GitHub Actions. Лучше ключевая пара, чем пароль:
-- alter user dbt_svc set rsa_public_key = '<PUBLIC KEY>';
create user if not exists dbt_svc
    password = '<СМЕНИТЕ_ПАРОЛЬ>'
    default_role = transformer
    default_warehouse = compute_xs
    must_change_password = false;
grant role transformer to user dbt_svc;

-- Дальше: GitHub → Settings → Secrets: SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER=DBT_SVC, SNOWFLAKE_PASSWORD
--         GitHub → Settings → Variables: DBT_TARGET=snowflake
