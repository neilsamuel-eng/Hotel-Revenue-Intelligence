select hotel_id, capacity, currency, commission, synthetic
from {{ input_relation('inventory', 'inventory.parquet') }}

