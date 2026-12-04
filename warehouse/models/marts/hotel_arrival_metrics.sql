with activity as (
  select hotel_id, arrival, count(*) as bookings,
         sum(case when canceled=0 then 1 else 0 end) as arriving_reservations,
         sum(observed_room_revenue) as arrival_cohort_room_revenue,
         sum(case when canceled=0 then nights else 0 end) as observed_room_nights
  from {{ ref('fct_bookings') }} group by hotel_id, arrival
)
select a.*, i.capacity as synthetic_capacity, i.currency,
       arrival_cohort_room_revenue / nullif(observed_room_nights, 0) as cohort_adr,
       arriving_reservations * 1.0 / nullif(i.capacity, 0) as arrival_capacity_ratio
from activity a join {{ ref('dim_hotel') }} i on i.hotel_id = a.hotel_id

