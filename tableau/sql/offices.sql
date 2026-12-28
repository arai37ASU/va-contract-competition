select n.short as office, awards, one_offer_awards as one_offer, expected_one_offer as expected,
    observed_to_expected as ratio, lower_95, upper_95, lower_998, upper_998
from mart_office_comparison join names n on n.kind = 'office' and n.long = office_code
