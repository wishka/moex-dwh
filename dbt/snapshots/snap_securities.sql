{#
    SCD Type 2 для справочника бумаг: смена названия, листинга или лота сохраняется в истории.
#}
{% snapshot snap_securities %}

{{
    config(
        unique_key='secid',
        strategy='check',
        check_cols=['short_name', 'full_name', 'isin', 'lot_size', 'list_level'],
        invalidate_hard_deletes=True,
    )
}}

select
    secid,
    short_name,
    full_name,
    isin,
    lot_size,
    list_level
from {{ ref('stg_moex__securities') }}

{% endsnapshot %}
