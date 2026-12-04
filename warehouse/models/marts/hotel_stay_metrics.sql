with room_nights as ({{ room_night_rows(ref('stg_bookings')) }}),
daily as (
  select hotel_id, stay_date, count(*) as occupied_room_nights, sum(observed_rate) as gross_revenue
  from room_nights group by hotel_id, stay_date
)
select d.*, i.currency, i.capacity, i.commission,
       occupied_room_nights * 1.0 / nullif(i.capacity,0) as synthetic_capacity_occupancy,
       gross_revenue / nullif(occupied_room_nights,0) as adr,
       case when occupied_room_nights <= i.capacity then gross_revenue / nullif(i.capacity,0) end as synthetic_capacity_revpar,
       gross_revenue * (1 - i.commission) as modeled_net_room_revenue
from daily d join {{ ref('dim_hotel') }} i on i.hotel_id = d.hotel_id

