-- The figures quoted in RECOMMENDATIONS.md, which says how to run this.

-- 1. How much of the one-offer count is medical supplies
select count(*) filter (medical) as medical_awards,
    sum(one_offer) filter (medical) as medical_one_offer,
    sum(one_offer) as all_one_offer,
    round(100 * sum(one_offer) filter (medical) / sum(one_offer), 1) as medical_share
from (select *, psc_description like 'MEDICAL AND SURGICAL%' as medical
      from 'data/marts/mart_competed_awards.csv');

-- 2. Networks 8 and 7 on medical supplies, against every other office
with medical as (
    select *, case office_code when '36C248' then 'Network 8' when '36C247' then 'Network 7' else 'Others' end as office
    from 'data/marts/mart_competed_awards.csv' where psc_description like 'MEDICAL AND SURGICAL%'
), others as (select avg(one_offer) as rate from medical where office = 'Others')
select office, count(*) as awards, sum(one_offer) as one_offer, round(100 * avg(one_offer), 1) as rate,
    round(sum(one_offer) - count(*) * any_value(others.rate)) as above_other_offices
from medical, others group by office order by office;

-- 3. Offers per medical supply award at Network 10
select base_fiscal_year, count(*) as awards, round(100 * avg(one_offer), 1) as one_offer_rate,
    round(100 * avg(cast(offers in (2, 3) as integer)), 1) as two_or_three_offers
from 'data/marts/mart_competed_awards.csv'
where office_code = '36C250' and psc_description like 'MEDICAL AND SURGICAL%'
group by base_fiscal_year order by base_fiscal_year;

-- 4. October against other months buying the same products with the same set-asides
with mix as (
    select month(base_date) = 10 as october, set_aside_group, psc_description, count(*) as awards,
        avg(one_offer) as rate
    from 'data/marts/mart_competed_awards.csv' group by all
)
select sum(o.awards) as october_awards, round(100 * sum(o.awards * o.rate) / sum(o.awards), 1) as october_rate,
    round(100 * sum(o.awards * m.rate) / sum(o.awards), 1) as other_months_same_mix
from mix o join mix m using (set_aside_group, psc_description)
where o.october and not m.october and m.awards >= 20;

attach if not exists 'data/va_contracts.duckdb' as va (read_only);

-- 5. How much of the top three companies' money sits in their five largest contracts
with contracts as (
    select parent_group, coalesce(nullif(parent_piid, ''), piid) as contract, sum(obligation) as dollars
    from va.transactions_scoped
    where regexp_matches(upper(parent_group), '^(UNITEDHEALTH|MCKESSON|TRIWEST)')
    group by all
), ranked as (
    select *, row_number() over (partition by parent_group order by dollars desc) as place from contracts
)
select parent_group, round(sum(dollars) / 1e9, 1) as billions,
    round(sum(dollars) filter (place <= 5) / 1e9, 1) as five_largest
from ranked group by parent_group order by billions desc;
