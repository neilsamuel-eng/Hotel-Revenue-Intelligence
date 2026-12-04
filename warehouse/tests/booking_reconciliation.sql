with source_count as (select count(*) as n from {{ ref('stg_bookings') }}),
fact_count as (select count(*) as n from {{ ref('fct_bookings') }})
select source_count.n from source_count cross join fact_count where source_count.n <> fact_count.n

