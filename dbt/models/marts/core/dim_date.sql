with spine as (

    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('" ~ var('calendar_start') ~ "' as date)",
        end_date=dbt.dateadd('year', 1, 'current_date')
    ) }}

)

select
    cast(date_day as date)                      as date_day,
    extract(year from date_day)                 as year_num,
    extract(quarter from date_day)              as quarter_num,
    extract(month from date_day)                as month_num,
    dayofweek(date_day)                         as day_of_week,   -- 0 = воскресенье
    dayofweek(date_day) in (0, 6)               as is_weekend,
    cast({{ dbt.date_trunc('month', 'date_day') }} as date) as month_start
from spine
