{{ config(materialized='view') }}

select
    try_to_number(order_id::varchar) as order_id,
    try_to_timestamp_ntz(order_timestamp::varchar) as order_timestamp,
    try_to_date(order_date::varchar) as order_date,
    try_to_number(user_id::varchar) as user_id,
    try_to_number(r_id::varchar) as restaurant_id,
    nullif(trim(coalesce(regexp_substr(restaurant_city, '[^,]+$'), restaurant_city)), '') as restaurant_city,
    nullif(trim(cuisine::varchar), '') as cuisine,
    try_to_number(items_count::varchar) as items_count,
    try_to_number(sales_qty::varchar) as sales_qty,
    try_to_decimal(subtotal::varchar, 18, 2) as subtotal,
    try_to_decimal(discount::varchar, 18, 2) as discount,
    try_to_decimal(delivery_fee::varchar, 18, 2) as delivery_fee,
    try_to_decimal(gst::varchar, 18, 2) as gst,
    try_to_decimal(sales_amount::varchar, 18, 2) as sales_amount,
    nullif(upper(trim(currency::varchar)), '') as currency,
    nullif(trim(payment_method::varchar), '') as payment_method,
    nullif(trim(order_status::varchar), '') as order_status,
    try_to_decimal(customer_rating::varchar, 3, 1) as customer_rating,
    try_to_decimal(delivery_time_min::varchar, 10, 2) as delivery_time_min
from {{ source('raw', 'orders') }}
where try_to_number(order_id::varchar) is not null
