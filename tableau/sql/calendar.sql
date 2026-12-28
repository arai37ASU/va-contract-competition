-- Each day appears twice: with every company, and without the four largest.
with days as (
    select action_date, fiscal_year, 'Included' as four_largest, obligation, actions from mart_daily_obligations
    union all
    select action_date, fiscal_year, 'Removed', obligation, actions from mart_daily_obligations
    where top_four_recipient = 0
)
select year_text(fiscal_year) as fiscal_year, four_largest, action_date,
    strftime(action_date, '%B') as month,
    (month(action_date) + 2) % 12 as month_order,
    sum(obligation) as obligation,
    sum(if(month(action_date) = 9 and day(action_date) >= 23, obligation, 0)) as final_8_days,
    cast(sum(actions) as bigint) as actions
from days
group by all
