-- Измерение бумаг: наш список (сид) + текущая версия атрибутов из SCD2-снапшота
with universe as (

    select * from {{ ref('securities_universe') }}

),

current_attributes as (

    select *
    from {{ ref('snap_securities') }}
    where dbt_valid_to is null

)

select
    universe.secid,
    universe.name_ru,
    universe.sector,
    current_attributes.short_name,
    current_attributes.full_name,
    current_attributes.isin,
    current_attributes.lot_size,
    current_attributes.list_level,
    current_attributes.dbt_valid_from as attributes_valid_from
from universe
left join current_attributes
    on universe.secid = current_attributes.secid
