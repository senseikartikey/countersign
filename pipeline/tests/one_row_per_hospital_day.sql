select facility_code, service_date from {{ ref('fct_ed_daily') }} group by all having count(*) > 1
