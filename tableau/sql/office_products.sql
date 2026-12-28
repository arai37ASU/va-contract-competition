-- The eight products each office buys most, with at least 20 awards, next to VA's rate for them.
with named as (
    select a.office_code, coalesce(n.short, tidy(a.psc_description)) as product, a.one_offer
    from mart_competed_awards a left join names n on n.kind = 'product' and n.long = a.psc_description
), va as (
    select product, count(*) as awards, avg(one_offer) as rate from named group by 1
), office as (
    select office_code, product, count(*) as awards, avg(one_offer) as rate from named group by 1, 2
    having count(*) >= 20
    qualify row_number() over (partition by office_code order by count(*) desc, product) <= 8
)
select n.short as office, product, 'This office' as series, office.awards, office.rate, office.awards as office_awards
from office join names n on n.kind = 'office' and n.long = office_code
union all
select n.short, product, 'All of VA', va.awards, va.rate, office.awards
from office join va using (product) join names n on n.kind = 'office' and n.long = office_code
