select facility_code, facility_name, timezone, licensed_beds
from {{ source('bronze', 'raw_facility') }}
