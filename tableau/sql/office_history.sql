-- Two rows for each office and year, so one chart can compare the office with all of VA.
with va as (
    select base_fiscal_year, sum(competed_awards) as awards, sum(one_offer_awards) / sum(competed_awards) as rate
    from mart_office_year group by 1
)
select n.short as office, year_text(o.base_fiscal_year) as fiscal_year, 'This office' as series,
    cast(o.competed_awards as bigint) as awards, cast(o.one_offer_rate as double) as rate
from mart_office_year o join names n on n.kind = 'office' and n.long = o.office_code
union all
select n.short, year_text(o.base_fiscal_year), 'All of VA', cast(va.awards as bigint), cast(va.rate as double)
from mart_office_year o join va using (base_fiscal_year)
join names n on n.kind = 'office' and n.long = o.office_code
