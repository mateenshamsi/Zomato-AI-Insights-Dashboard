{{ config(materialized='view') }}

select
    nullif(trim(menu_id::varchar), '') as menu_id,
    try_to_number(r_id::varchar) as restaurant_id,
    nullif(trim(f_id::varchar), '') as food_id,
    nullif(trim(cuisine::varchar), '') as cuisine,
    try_to_decimal(price::varchar, 18, 2) as price
from {{ source('raw', 'menu') }}
where nullif(trim(menu_id::varchar), '') is not null
