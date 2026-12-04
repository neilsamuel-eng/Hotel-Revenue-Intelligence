{% snapshot hotel_inventory %}
{{ config(target_schema=target.schema, unique_key='hotel_id', strategy='check',
          check_cols=['capacity', 'currency', 'synthetic']) }}
select * from {{ ref('stg_inventory') }}
{% endsnapshot %}

