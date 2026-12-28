# Who Actually Competes for VA's Contracts?

The Department of Veterans Affairs obligated $379.2B through contracts from FY2019 to FY2025, and 91% of it is coded as competed. This project asks what that number means in practice: how many firms show up, where competition is thin, and whether it matters afterwards.

All data is public, from [USAspending.gov](https://www.usaspending.gov). This is an independent analysis and is not affiliated with VA.

## Status

| Stage | State |
|---|---|
| Extract and clean with Python | Done. 787,409 transactions, reconciled to USAspending |
| SQL models in DuckDB | Done |
| Exploration and statistics | Done. See [the notebook](notebooks/01_exploration.ipynb) |
| Tableau dashboard | Done. Four pages, described in [docs/DASHBOARD.md](docs/DASHBOARD.md) |
| Recommendations | Done. See [docs/RECOMMENDATIONS.md](docs/RECOMMENDATIONS.md) |

## What the data shows

Full figures and caveats are in [docs/FINDINGS.md](docs/FINDINGS.md).

- **"Competed" covers very different things.** 59% of all dollars are orders under single-award vehicles coded as competed. Competed standalone awards are 7%.
- **Spending is concentrating.** The three largest parent companies went from 35% of dollars in FY2019 to 59% in FY2025.
- **Single offers cluster in unrestricted awards.** 58% of them drew one offer, against 21% of service-disabled veteran-owned set-asides, in every year and in 42 of 43 comparable product codes. This is an association, not proof that set-asides cause competition.
- **Half of the one-offer awards are for medical supplies.** Two regional offices, Networks 8 and 7, run far above the rest of VA on them. Network 10 fell from 34% to 5% in three years, and why is the first thing I'd ask.
- **One-offer awards did not grow more after award.** I expected they would. The data does not support it.
- **Offices differ beyond what they buy.** 17 of 23 large offices sit outside the funnel limits after adjusting for product, size, year and set-aside use.

## How it works

```text
USAspending archive  ->  extract.py  ->  clean.py  ->  DuckDB models  ->  analysis.py  ->  Tableau marts
 (dated zip files)      manifest and     parquet,      awards, marts,     regressions,     data/marts/*.csv
                        checksums        cleaning log  reconciliation     office funnel
```

Each year must match USAspending's published contract total before the marts are written. See [docs/DECISIONS.md](docs/DECISIONS.md) for why the pipeline looks the way it does.

## Run it

Requires Python 3.11 or later.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m vacontracts.extract
python -m vacontracts.clean
python -m vacontracts.build
pytest
```

To rebuild the Tableau workbook as well, see [docs/DASHBOARD.md](docs/DASHBOARD.md).

The extract is about 300 MB and pins the 6 October 2026 archive snapshot, so a rerun uses the same data. The published totals in the manifest come from a live API, which can have brief outages; the extractor retries and can be restarted.

## Project layout

```text
vacontracts/   extract, clean, build and analysis code
sql/           award model, competed population and Tableau marts
seeds/         parent company corrections, checked by hand
notebooks/     exploration, with outputs saved
tests/         hand-worked SQL cases and simulated statistics
docs/          findings, recommendations, decisions, dashboard notes, extract manifest
tableau/       code and queries that build the workbook
```
