{{ config(materialized='view') }}

select
    try_to_number(review_id::varchar) as review_id,
    try_to_number(order_id::varchar) as order_id,
    try_to_number(user_id::varchar) as user_id,
    try_to_number(restaurant_id::varchar) as restaurant_id,
    try_to_decimal(rating::varchar, 3, 1) as rating,
    nullif(trim(comment::varchar), '') as review_comment,
    try_to_date(review_date::varchar) as review_date
from {{ source('raw', 'reviews') }}
where try_to_number(review_id::varchar) is not null
