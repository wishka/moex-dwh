-- Дивиденды с ценой закрытия перед отсечкой и доходностью выплаты
with dividends as (

    select d.*
    from {{ ref('stg_moex__dividends') }} as d
    inner join {{ ref('dim_security') }} as s
        on d.secid = s.secid

),

with_price as (

    select
        dividends.secid,
        dividends.record_date,
        dividends.dividend_per_share,
        dividends.currency,
        prices.trade_date   as price_date,
        prices.close_price  as close_before_record
    from dividends
    left join {{ ref('fct_daily_prices') }} as prices
        on prices.secid = dividends.secid
        and prices.trade_date <= dividends.record_date
    qualify row_number() over (
        partition by dividends.secid, dividends.record_date
        order by prices.trade_date desc
    ) = 1

)

select
    {{ dbt_utils.generate_surrogate_key(['secid', 'record_date']) }} as dividend_id,
    secid,
    record_date,
    dividend_per_share,
    currency,
    price_date,
    close_before_record,
    case
        when currency = 'RUB'
            then dividend_per_share / nullif(close_before_record, 0)
    end as dividend_yield
from with_price
