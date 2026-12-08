-- Поток новостей по дням и источникам и доля новостей про компании из корзины
with mentioned as (

    select distinct article_id
    from {{ ref('int_news__security_mentions') }}

)

select
    a.published_date,
    a.news_source,
    count(*)                    as articles,
    count(mentioned.article_id) as articles_with_mentions
from {{ ref('stg_news__articles') }} as a
left join mentioned
    on a.article_id = mentioned.article_id
group by a.published_date, a.news_source
