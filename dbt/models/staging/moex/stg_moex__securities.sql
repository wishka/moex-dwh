with source as (

    select * from {{ source('raw', 'moex_securities') }}

),

deduplicated as (

    select *
    from source
    qualify row_number() over (partition by secid order by _loaded_at desc) = 1

)

select
    secid,
    shortname                   as short_name,
    secname                     as full_name,
    isin,
    cast(lotsize as integer)    as lot_size,
    cast(listlevel as integer)  as list_level,
    _loaded_at                  as loaded_at
from deduplicated
