{{ config(materialized='view') }}

select
    try_to_number(order_item_id::varchar) as order_item_id,
    try_to_number(order_id::varchar) as order_id,
    try_to_number(r_id::varchar) as restaurant_id,
    nullif(trim(f_id::varchar), '') as food_id,
    try_to_decimal(price::varchar, 18, 2) as price,
    try_to_number(quantity::varchar) as quantity,
    try_to_decimal(line_amount::varchar, 18, 2) as line_amount
from {{ source('raw', 'order_items') }}
where try_to_number(order_item_id::varchar) is not null
