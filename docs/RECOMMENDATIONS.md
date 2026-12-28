# Recommendations

Written for someone who oversees VA contracting. The figures come from [recommendations.sql](recommendations.sql) and [FINDINGS.md](FINDINGS.md). They show where to look. They don't show savings, because the data has no price for the same item bought two ways.

## 1. Report competition by route, next to the 90.8%

"90.8% competed" mixes three different things. 59.4% of dollars are orders on contracts held by one company, 24.0% are orders on shared contracts, and 7.3% are stand-alone contracts that were competed. Publishing the three shares each year, plus the one-offer rate for stand-alone awards (36.1%), would tell a reader far more. VA already has the fields to do it.

## 2. Start with medical supplies

One product code, medical and surgical supplies, accounts for 11,759 of the 22,896 one-offer awards. That is 51.4%. These are small purchases (the median is about $22,000), so the way they are bought matters more than any single contract. An improvement here moves the overall rate more than work on any other product.

## 3. Ask Networks 8 and 7 how they buy them

| Medical supply awards | Awards | Drew one offer |
|---|---:|---:|
| Network 8 | 2,666 | 77.4% |
| Network 7 | 1,814 | 72.2% |
| All other offices | 19,693 | 42.6% |

At the other offices' rate, the two networks would have had about 1,467 fewer one-offer awards over seven years. Good first questions: how long are notices open, where are they posted, and do the descriptions name a brand? A high rate isn't proof of a problem. Local suppliers or urgent needs could explain some of it.

## 4. Find out what Network 10 changed before copying it

Network 10's one-offer rate on medical supplies was 33.7% in FY2022, 15.5% in FY2023 and 5.1% in FY2025. In the rest of VA it rose over the same years. In FY2025, 94% of Network 10's awards show exactly two or three offers.

That could be a buying process that requires a few quotes. It could also be a change in how offers are counted. A sample of contract files would settle it. If the process changed, Networks 8 and 7 are the obvious places to try it.

## 5. Review the largest companies separately

The top three companies went from 35.4% of dollars in FY2019 to 59.4% in FY2025. Nearly all of it sits in a few contracts: the five largest at each company carry $197.6B of the $201.2B the three received. Office-level fixes won't touch that. The time to act is when those contracts come up for renewal, and that planning needs its own review.

## What I would not recommend

- **More set-asides as a way to get more bids.** Set-aside awards draw one offer less often, but [VA must set work aside](https://www.law.cornell.edu/uscode/text/38/8127) when it reasonably expects offers from at least two eligible veteran-owned firms at a fair price. The bidders may come first and the set-aside second.
- **A crackdown on September spending.** September has the lowest one-offer rate of any month, 34.0%.
- **Ranking offices by raw one-offer rate.** Offices buy different things. Compare each with what its own mix predicts, as the Offices page does.

## Check the figures

Run this from the project folder once the pipeline has finished:

```bash
.venv/bin/python -c "import duckdb; [print(duckdb.sql(q)) for q in open('docs/recommendations.sql').read().split(';')[:-1]]"
```
