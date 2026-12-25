-- One row per visit, with the times that matter side by side.
with pivoted as (
    select
        encounter_id,
        facility_code,
        max(case when event_type = 'ARRIVAL' then event_ts_utc end) as arrival_utc,
        max(case when event_type = 'PROVIDER_SEEN' then event_ts_utc end) as seen_utc,
        max(case when event_type = 'DEPARTURE' then event_ts_utc end) as departure_utc,
        max(case when event_type = 'TRIAGE' then acuity_code end) as acuity_code,
        max(case when event_type = 'ARRIVAL' then payer_code end) as payer_code,
        max(case when event_type = 'DEPARTURE' then disposition_code end) as disposition_code
    from {{ ref('stg_ed_events') }}
    group by encounter_id, facility_code
),

dated as (
    select
        p.*,
        cast(timezone(f.timezone, timezone('UTC', p.arrival_utc)) as date) as service_date
    from pivoted as p
    inner join {{ ref('dim_facility') }} as f on p.facility_code = f.facility_code
)

select
    d.encounter_id,
    d.facility_code,
    d.service_date,
    d.arrival_utc,
    d.seen_utc,
    d.departure_utc,
    d.acuity_code,
    a.esi_level,
    d.payer_code,
    d.disposition_code,
    date_diff('second', d.arrival_utc, d.seen_utc) / 60.0 as door_to_provider_min,
    date_diff('second', d.arrival_utc, d.departure_utc) / 60.0 as length_of_stay_min
from dated as d
left join {{ ref('acuity_map') }} as a
    on d.facility_code = a.facility_code
    and d.acuity_code = a.source_code
    and d.service_date between a.valid_from and coalesce(a.valid_to, date '9999-12-31')
