select year_text(fiscal_year) as fiscal_year,
    case when competition_class <> 'Competed' then 'Not competed or unknown'
         when vehicle_group = 'Standalone award' then 'Stand-alone contract'
         when vehicle_group = 'Order, single-award vehicle' then 'Order on a one-company contract'
         else 'Order on a shared contract' end as route,
    sum(obligation) as obligation,
    sum(if(competition_class = 'Competed', obligation, 0)) as competed,
    sum(if(competition_class = 'Competed' and vehicle_group = 'Standalone award', obligation, 0)) as competed_alone
from mart_competition_mix
group by all
