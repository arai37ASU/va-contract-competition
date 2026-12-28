-- Companies that were never in a year's top 25 are added together.
with ranked as (
    select *, min(rank_in_year) over (partition by parent_group) as best_rank from mart_supplier_concentration
)
select year_text(fiscal_year) as fiscal_year,
    if(best_rank <= 25, coalesce(n.short, parent_group), 'Everyone else') as company,
    if(best_rank <= 25, rank_in_year, 999999) as rank_in_year,
    sum(obligation) as obligation
from ranked left join names n on n.kind = 'company' and n.long = parent_group
group by all
