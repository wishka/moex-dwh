{#
    Схемы называются ровно так, как задано в dbt_project.yml (staging, marts, ...),
    без префикса целевой схемы. Так структура одинакова в DuckDB и Snowflake.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
