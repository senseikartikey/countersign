-- One row per payer version.
select
    payer_code || '-' || strftime(valid_from, '%Y%m%d') as payer_version_id,
    payer_code,
    payer_group,
    valid_from,
    coalesce(valid_to, date '9999-12-31') as valid_to
from {{ source('bronze', 'raw_payer_ref') }}
