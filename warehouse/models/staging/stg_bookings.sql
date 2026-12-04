select booking_id, hotel_id, cast(arrival as date) as arrival,
       cast(booked_at as date) as booked_at, lead_time, nights,
       adults, children, month, canceled,
       cast(observed_rate as {{ 'float64' if target.type == 'bigquery' else 'double' }}) as observed_rate
from {{ input_relation('bookings', env_var('HOTEL_BOOKINGS_INPUT', 'bookings.parquet')) }}

