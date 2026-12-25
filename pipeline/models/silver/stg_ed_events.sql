-- One row per event. Re-sent events keep the first copy. Local times become UTC.
with ranked as (
    select
        *,
        row_number() over (partition by event_id order by received_at) as copy_number
    from {{ source('bronze', 'raw_ed_events') }}
)

select
    e.event_id,
    e.facility_code,
    e.encounter_id,
    e.patient_key,
    e.event_type,
    cast(timezone('UTC', timezone(f.timezone, e.event_ts_local)) as timestamp) as event_ts_utc,
    e.acuity_code,
    e.payer_code,
    e.disposition_code
from ranked as e
inner join {{ ref('dim_facility') }} as f on e.facility_code = f.facility_code
where e.copy_number = 1
