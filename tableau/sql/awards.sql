select year_text(base_fiscal_year) as fiscal_year,
    case set_aside_group when 'SDVOSB' then 'Disabled-veteran firms'
         when 'No set-aside' then 'No set-aside'
         when 'Small business' then 'Small business'
         else 'Other set-aside' end as set_aside,
    size_band[4:] as size,
    cast(size_band[1] as bigint) as size_order,
    coalesce(n.short, tidy(psc_description)) as product,
    count(*) as awards,
    cast(sum(one_offer) as bigint) as one_offer
from mart_competed_awards left join names n on n.kind = 'product' and n.long = psc_description
group by all
