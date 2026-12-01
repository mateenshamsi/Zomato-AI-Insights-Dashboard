select
    f.restaurant_id,
    r.restaurant_name,
    r.city,
    r.cuisine,
    count(*) as orders,
    sum(iff(f.is_delivered, f.sales_amount, 0)) as revenue,
    round(avg(f.delivery_time_min), 1) as avg_delivery_min
from {{ ref('fact_orders') }} f
left join {{ ref('dim_restaurants') }} r on f.restaurant_id = r.restaurant_id
group by 1, 2, 3, 4
