select booking_id, hotel_id, arrival, booked_at, lead_time, nights,
       canceled, observed_room_revenue
from {{ ref('int_booking_revenue') }}

