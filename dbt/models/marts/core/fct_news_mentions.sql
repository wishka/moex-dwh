-- Грань: новость × упомянутая бумага
select
    {{ dbt_utils.generate_surrogate_key(['m.article_id', 'm.secid']) }} as mention_id,
    m.article_id,
    m.secid,
    a.news_source,
    a.title,
    a.link,
    a.published_at,
    a.published_date
from {{ ref('int_news__security_mentions') }} as m
inner join {{ ref('stg_news__articles') }} as a
    on m.article_id = a.article_id
