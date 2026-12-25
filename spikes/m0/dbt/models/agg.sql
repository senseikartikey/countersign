{{ config(materialized='table') }}
select count(*) as n, max(src) as top from {{ ref('stg') }}
