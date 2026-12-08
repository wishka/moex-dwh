{#
    Поиск регулярного выражения внутри строки — одинаково на DuckDB и Snowflake.
    В Snowflake REGEXP_LIKE сопоставляет строку целиком, поэтому оборачиваем шаблон в .*
    и включаем флаг 's', чтобы точка захватывала переводы строк.
#}
{% macro regex_contains(expr, pattern) -%}
    {{ return(adapter.dispatch('regex_contains', 'moex_dwh')(expr, pattern)) }}
{%- endmacro %}

{% macro default__regex_contains(expr, pattern) -%}
    regexp_like({{ expr }}, '.*' || ({{ pattern }}) || '.*', 's')
{%- endmacro %}

{% macro duckdb__regex_contains(expr, pattern) -%}
    regexp_matches({{ expr }}, {{ pattern }})
{%- endmacro %}


{# Шаблон «целое слово» для кириллицы и латиницы: \b в RE2 и Snowflake не знает кириллицу. #}
{% macro word_pattern(pattern) -%}
    '(^|[^а-яёa-z0-9])(' || {{ pattern }} || ')($|[^а-яёa-z0-9])'
{%- endmacro %}
