# Findings

Scope: VA prime contract transactions, FY2019 to FY2025, 6 October 2026 archive snapshot. Everything here can be reproduced from [the notebook](../notebooks/01_exploration.ipynb). These describe the data. None of them measure savings or waste.

## 1. "Competed" is mostly not a live competition

| Coded as | Route | Dollars | Share |
|---|---|---:|---:|
| Competed | Order under a single-award vehicle | $225.4B | 59.4% |
| Competed | Order under a multiple-award vehicle | $91.2B | 24.0% |
| Competed | Standalone award | $27.8B | 7.3% |
| Not competed | Order under a single-award vehicle | $19.6B | 5.2% |
| Not competed | Standalone award | $10.8B | 2.9% |

Competition on a single-award vehicle most likely happened once, when the vehicle was awarded, and the code carries down to its orders. I infer that from the structure of the data and have not yet confirmed it against the data dictionary. It is not a compliance finding. It does mean 91% says little about how much rivalry there is on a given purchase.

## 2. Dollars are concentrating, and the rest is growing more slowly

| Fiscal year | Total | Top three share | Everyone else |
|---|---:|---:|---:|
| 2019 | $28.8B | 35.4% | $18.6B |
| 2022 | $56.4B | 54.4% | $25.7B |
| 2025 | $78.3B | 59.4% | $31.8B |

## 3. One in three competed standalone awards draws one offer

Across 63,393 awards the rate is 36.1%, ranging from 34% to 38% by year. This is the only population where the offer count clearly describes the award, and it covers a small part of total dollars.

## 4. Single offers cluster in unrestricted awards

| Set-aside | Awards | One-offer rate |
|---|---:|---:|
| No set-aside | 24,371 | 58.1% |
| Small business | 11,863 | 26.5% |
| Veteran-owned | 605 | 25.3% |
| Service-disabled veteran-owned (SDVOSB) | 26,106 | 20.7% |

After adjusting for product group, size and year, the rates are 56.1% and 21.9% (odds ratio 0.21, 95% interval 0.15 to 0.29, errors clustered by office). SDVOSB is lower in 42 of 43 product codes used both ways.

**Read this carefully.** By law ([38 U.S.C. 8127(d)](https://www.law.cornell.edu/uscode/text/38/8127)), VA sets work aside when it reasonably expects offers from at least two eligible veteran-owned firms at a fair price. So unrestricted awards may be thin markets before anyone bids. The data cannot separate the two explanations.

## 5. One-offer awards did not grow more

On finished awards, one-offer awards were no more likely to grow by over 10% (odds ratio 0.99, 95% interval 0.91 to 1.07, p = 0.78). I expected a difference. The data has no comparable price for the same requirement, so this says nothing about whether the first price was higher.

## 6. Offices differ beyond what they buy

17 of 23 offices with at least 300 awards sit outside 99.8% funnel limits after adjusting for product, size, year and set-aside use.

| Office | Awards | One-offer rate | Expected | Observed / expected |
|---|---:|---:|---:|---:|
| Network Contract Office 8 | 5,152 | 55.8% | 39.8% | 1.40 |
| Network Contract Office 7 | 3,717 | 54.8% | 39.8% | 1.38 |
| Network Contract Office 2 | 3,796 | 19.6% | 34.4% | 0.57 |
| Network Contract Office 10 | 4,564 | 23.8% | 44.6% | 0.53 |

Office 8 stayed between 53% and 59% in all seven years. Office 10 fell from 35% to 11% while leaving 61% of its awards unrestricted, the highest share of these four. Most of the fall is in medical supplies, where the rate went from 33.7% in FY2022 to 5.1% in FY2025 and 94% of FY2025 awards show exactly two or three offers. That could be a new buying process or a new way of counting offers. The National CMOP pharmacy office has a very different pattern, so it should not be a benchmark.

## 7. Timing

Without the four largest recipients, 6.7% to 16.5% of each year's dollars landed in the final 8 days, against an even pace of 2.2%. With them, the figure swings from 6.7% to 37.0%, driven by very large orders, so a year-end story has to separate the two. Year-end awards do not draw fewer offers: September has the lowest one-offer rate of any month, at 34.0%. October is highest at 43.0%. More of its awards have no set-aside (52%, against 30% in September). Other months buying the same products with the same set-asides would sit at about 40%, so the mix explains roughly half of October's gap and the rest is open.

## Open questions

- Confirm how competition codes carry from vehicles to orders.
- Find out what changed at Office 10 from FY2023: the process, or the record keeping.
- Explain the rest of October's higher rate.
