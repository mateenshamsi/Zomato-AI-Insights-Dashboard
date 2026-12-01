{{ config(materialized='view') }}

select
    nullif(trim(f_id::varchar), '') as food_id,
    nullif(trim(item::varchar), '') as food_name,
    nullif(trim(veg_or_non_veg::varchar), '') as veg_or_non_veg
from {{ source('raw', 'food') }}
where nullif(trim(f_id::varchar), '') is not null
