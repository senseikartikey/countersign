{{ config(materialized='table') }}
select id, upper(src) as src from bronze.t
