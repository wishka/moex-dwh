with source as (

    select * from {{ source('raw', 'news_articles') }}

),

deduplicated as (

    select *
    from source
    where published_at is not null
    qualify row_number() over (partition by guid order by _loaded_at desc) = 1

)

select
    md5(guid)                       as article_id,
    guid,
    source                          as news_source,
    title,
    nullif(summary, '')             as summary,
    link,
    published_at,
    cast(published_at as date)      as published_date,
    _loaded_at                      as loaded_at
from deduplicated
