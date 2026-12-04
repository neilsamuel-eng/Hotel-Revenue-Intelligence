select *,
  case when canceled = 0 and observed_rate >= 0 then nights * observed_rate else 0 end as observed_room_revenue
from {{ ref('stg_bookings') }}

