-- Рынок по дням: ширина рынка, оборот и равновзвешенный индекс корзины (база 100)
with daily as (

    select
        trade_date,
        count(*)                                                as securities_traded,
        sum(case when daily_return > 0 then 1 else 0 end)       as advancers,
        sum(case when daily_return < 0 then 1 else 0 end)       as decliners,
        avg(daily_return)                                       as avg_return,
        sum(turnover_rub)                                       as turnover_rub
    from {{ ref('fct_daily_prices') }}
    where daily_return is not null
    group by trade_date

)

select
    trade_date,
    securities_traded,
    advancers,
    decliners,
    avg_return,
    turnover_rub,
    100 * exp(
        sum(ln(1 + avg_return)) over (order by trade_date rows between unbounded preceding and current row)
    ) as equal_weight_index
from daily
