-- Дневные свечи: типы, понятные имена, одна строка на бумагу и день (последняя загрузка побеждает)
with source as (

    select * from {{ source('raw', 'moex_candles') }}

),

deduplicated as (

    select *
    from source
    qualify row_number() over (partition by secid, tradedate order by _loaded_at desc) = 1

)

select
    secid,
    boardid                     as board_id,
    cast(tradedate as date)     as trade_date,
    cast(open as double)        as open_price,
    cast(high as double)        as high_price,
    cast(low as double)         as low_price,
    cast(close as double)       as close_price,
    cast(value as double)       as turnover_rub,
    cast(volume as double)      as volume_shares,
    _loaded_at                  as loaded_at
from deduplicated
-- в дни без сделок ISS отдаёт пустые цены
where close is not null
  and volume > 0
