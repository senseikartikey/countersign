select * from {{ ref('fct_ed_daily') }}
where abs(commercial_share + medicare_share + medicaid_share + self_pay_share + unknown_payer_share - 1) > 0.0001
