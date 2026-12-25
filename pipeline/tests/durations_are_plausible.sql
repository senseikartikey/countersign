select * from {{ ref('int_encounters') }}
where door_to_provider_min < 0 or length_of_stay_min <= 0 or length_of_stay_min > 60 * 48 or seen_utc > departure_utc
