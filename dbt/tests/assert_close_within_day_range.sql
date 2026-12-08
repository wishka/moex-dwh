-- Цена закрытия не может выходить за дневной диапазон (допуск 0,1% на округление биржи)
select secid, trade_date, low_price, close_price, high_price
from {{ ref('fct_daily_prices') }}
where close_price < low_price * 0.999
   or close_price > high_price * 1.001
