-- Какие компании упоминаются в новости: поиск шаблонов из сида security_aliases как целых слов
with articles as (

    select
        article_id,
        lower(title || ' ' || coalesce(summary, '')) as search_text
    from {{ ref('stg_news__articles') }}

),

aliases as (

    select secid, lower(pattern) as pattern
    from {{ ref('security_aliases') }}

)

select distinct
    articles.article_id,
    aliases.secid
from articles
inner join aliases
    on {{ regex_contains('articles.search_text', word_pattern('aliases.pattern')) }}
