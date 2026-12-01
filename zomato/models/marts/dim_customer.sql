select
    user_id as customer_id,
    user_name as customer_name,
    age,
    case
        when age is null then 'Unknown'
        when age < 25 then 'Gen Z'
        when age < 40 then 'Millennial'
        when age < 55 then 'Gen X'
        else 'Boomer'
    end as generation,
    gender
from {{ ref('stg_users') }}
