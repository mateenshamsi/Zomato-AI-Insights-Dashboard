{{ config(materialized='view') }}

select
    try_to_number(user_id::varchar) as user_id,
    nullif(trim(name::varchar), '') as user_name,
    try_to_number(age::varchar) as age,
    nullif(trim(gender::varchar), '') as gender
from {{ source('raw', 'users') }}
where try_to_number(user_id::varchar) is not null
