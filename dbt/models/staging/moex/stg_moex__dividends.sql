with source as (

    select * from {{ source('raw', 'moex_dividends') }}

),

deduplicated as (

    select *
    from source
    qualify row_number() over (partition by secid, registryclosedate order by _loaded_at desc) = 1

)

select
    secid,
    isin,
    cast(registryclosedate as date) as record_date,
    cast(value as double)           as dividend_per_share,
    upper(currencyid)               as currency,
    _loaded_at                      as loaded_at
from deduplicated
where value is not null
  and registryclosedate is not null
