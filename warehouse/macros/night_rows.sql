{% macro room_night_rows(relation) %}
{% if target.type == 'duckdb' %}
select b.hotel_id, cast(b.arrival + cast(night.n as integer) as date) as stay_date, b.observed_rate
from {{ relation }} b cross join lateral range(0, b.nights) night(n)
{% else %}
select b.hotel_id, date_add(b.arrival, interval night_offset day) as stay_date, b.observed_rate
from {{ relation }} b cross join unnest(generate_array(0, b.nights - 1)) as night_offset
{% endif %}
where b.canceled = 0 and b.observed_rate >= 0
{% endmacro %}

