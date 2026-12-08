{{
    config(
        materialized='incremental',
        unique_key=['secid', 'trade_date'],
        incremental_strategy='delete+insert',
        on_schema_change='append_new_columns',
    )
}}

{% set lookback = var('incremental_lookback_days') | int %}

-- Факт дневных цен с доходностью. Инкрементально пересчитываем последние дни,
-- захватывая ещё 10 дней истории, чтобы lag() считал доходность на границе окна.
with candles as (

    select * from {{ ref('stg_moex__candles') }}
    {% if is_incremental() %}
    where trade_date >= (
        select {{ dbt.dateadd('day', -(lookback + 10), 'max(trade_date)') }} from {{ this }}
    )
    {% endif %}

),

with_returns as (

    select
        *,
        lag(close_price) over (partition by secid order by trade_date) as prev_close_price
    from candles

)

select
    {{ dbt_utils.generate_surrogate_key(['secid', 'trade_date']) }} as price_id,
    secid,
    trade_date,
    open_price,
    high_price,
    low_price,
    close_price,
    prev_close_price,
    close_price / nullif(prev_close_price, 0) - 1               as daily_return,
    turnover_rub,
    volume_shares,
    loaded_at
from with_returns
{% if is_incremental() %}
where trade_date >= (
    select {{ dbt.dateadd('day', -lookback, 'max(trade_date)') }} from {{ this }}
)
{% endif %}
