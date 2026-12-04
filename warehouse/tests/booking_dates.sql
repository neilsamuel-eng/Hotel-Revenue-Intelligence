select booking_id from {{ ref('fct_bookings') }} where booked_at > arrival or nights < 0

