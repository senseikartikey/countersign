-- One row per hospital and local arrival date. This is what the dashboards read.
-- Reporting starts the day after the feed does, because a feed's first day is never complete.
with visits as (
    select
        e.*,
        coalesce(p.payer_group, 'Unknown') as payer_group
    from {{ ref('int_encounters') }} as e
    left join {{ ref('dim_payer') }} as p
        on e.payer_code = p.payer_code
        and e.service_date between p.valid_from and p.valid_to
    where e.service_date > (select min(batch_date) from {{ source('bronze', 'raw_ed_events') }})
)

select
    facility_code,
    service_date,
    count(*) as arrivals,
    count(*) filter (where esi_level <= 2) as high_acuity_arrivals,
    median(door_to_provider_min) as median_door_to_provider_min,
    median(door_to_provider_min) filter (where esi_level <= 2) as high_acuity_door_to_provider_min,
    quantile_cont(length_of_stay_min, 0.9) as p90_length_of_stay_min,
    count(*) filter (where disposition_code = 'LWBS') / count(*) as left_without_being_seen_rate,
    count(*) filter (where payer_group = 'Commercial') / count(*) as commercial_share,
    count(*) filter (where payer_group = 'Medicare') / count(*) as medicare_share,
    count(*) filter (where payer_group = 'Medicaid') / count(*) as medicaid_share,
    count(*) filter (where payer_group = 'Self-pay') / count(*) as self_pay_share,
    count(*) filter (where payer_group = 'Unknown') / count(*) as unknown_payer_share
from visits
group by facility_code, service_date
