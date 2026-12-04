select hotel_id, stay_date, occupied_room_nights, capacity, adr, synthetic_capacity_revpar
from {{ ref('hotel_stay_metrics') }}
where
  ((capacity <= 0 or occupied_room_nights > capacity) and synthetic_capacity_revpar is not null)
  or (capacity > 0 and occupied_room_nights <= capacity and synthetic_capacity_revpar > adr)