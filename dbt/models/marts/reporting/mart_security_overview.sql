-- Витрина для дашборда: одна строка на бумагу — цена, доходности, риск, дивиденды, новости

{# горизонты доходности: имя → выражение «целевая дата» от last_date #}
{% set horizons = {
    '1w':  dbt.dateadd('day', -7, 'latest.last_date'),
    '1m':  dbt.dateadd('day', -30, 'latest.last_date'),
    '3m':  dbt.dateadd('day', -91, 'latest.last_date'),
    'ytd': dbt.dateadd('day', -1, dbt.date_trunc('year', 'latest.last_date')),
    '1y':  dbt.dateadd('day', -365, 'latest.last_date'),
} %}

with prices as (

    select * from {{ ref('fct_daily_prices') }}

),

latest as (

    select secid, max(trade_date) as last_date
    from prices
    group by secid

),

last_price as (

    select prices.secid, latest.last_date, prices.close_price, prices.daily_return
    from prices
    inner join latest
        on prices.secid = latest.secid
        and prices.trade_date = latest.last_date

),

{% for name, target in horizons.items() %}
ref_{{ name }} as (

    -- последняя цена закрытия на дату горизонта или раньше
    select prices.secid, prices.close_price
    from prices
    inner join latest
        on prices.secid = latest.secid
        and prices.trade_date <= {{ target }}
    qualify row_number() over (partition by prices.secid order by prices.trade_date desc) = 1

),
{% endfor %}

risk as (

    select
        prices.secid,
        stddev_samp(case when prices.trade_date > {{ dbt.dateadd('day', -30, 'latest.last_date') }}
                         then prices.daily_return end) * sqrt(252)               as volatility_30d,
        avg(case when prices.trade_date > {{ dbt.dateadd('day', -30, 'latest.last_date') }}
                 then prices.turnover_rub end)                                    as avg_turnover_30d_rub,
        max(case when prices.trade_date > {{ dbt.dateadd('day', -365, 'latest.last_date') }}
                 then prices.high_price end)                                      as high_52w,
        min(case when prices.trade_date > {{ dbt.dateadd('day', -365, 'latest.last_date') }}
                 then prices.low_price end)                                       as low_52w
    from prices
    inner join latest on prices.secid = latest.secid
    group by prices.secid

),

dividends as (

    select
        d.secid,
        sum(d.dividend_per_share) as dividends_ltm,
        max(d.record_date)        as last_record_date
    from {{ ref('fct_dividends') }} as d
    inner join latest on d.secid = latest.secid
    where d.currency = 'RUB'
      and d.record_date > {{ dbt.dateadd('day', -365, 'latest.last_date') }}
      and d.record_date <= latest.last_date
    group by d.secid

),

news as (

    select
        secid,
        count(*) as news_mentions_7d
    from {{ ref('fct_news_mentions') }}
    where published_date > {{ dbt.dateadd('day', -7, 'current_date') }}
    group by secid

)

select
    s.secid,
    s.name_ru,
    s.sector,
    s.isin,
    lp.last_date,
    lp.close_price,
    lp.daily_return                                                     as return_1d,
    {% for name in horizons %}
    lp.close_price / nullif(ref_{{ name }}.close_price, 0) - 1          as return_{{ name }},
    {% endfor %}
    risk.volatility_30d,
    risk.avg_turnover_30d_rub,
    risk.high_52w,
    risk.low_52w,
    coalesce(dividends.dividends_ltm, 0)                                as dividends_ltm,
    coalesce(dividends.dividends_ltm, 0) / nullif(lp.close_price, 0)    as dividend_yield_ltm,
    dividends.last_record_date,
    coalesce(news.news_mentions_7d, 0)                                  as news_mentions_7d
from {{ ref('dim_security') }} as s
inner join last_price as lp on s.secid = lp.secid
{% for name in horizons %}
left join ref_{{ name }} on s.secid = ref_{{ name }}.secid
{% endfor %}
left join risk on s.secid = risk.secid
left join dividends on s.secid = dividends.secid
left join news on s.secid = news.secid
