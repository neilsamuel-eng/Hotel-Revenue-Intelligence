select hotel_id, arrival, booked_at, count(*) as bookings
from {{ ref('fct_bookings') }} group by hotel_id, arrival, booked_at

