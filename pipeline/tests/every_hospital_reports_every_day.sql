select f.facility_code, d.service_date
from {{ ref('dim_facility') }} as f
cross join (select distinct service_date from {{ ref('fct_ed_daily') }}) as d
left join {{ ref('fct_ed_daily') }} as g on f.facility_code = g.facility_code and d.service_date = g.service_date
where g.facility_code is null
