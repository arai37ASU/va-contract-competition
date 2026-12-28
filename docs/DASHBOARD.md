# The Tableau workbook

The workbook file isn't in the repository, because the free edition of Tableau Desktop doesn't allow sharing it. The code below builds it in a few seconds, with the data inside. Open it in Tableau Desktop 2026.3 and choose Window > Presentation Mode for a full-screen view.

| Page | Question | Controls | Click |
|---|---|---|---|
| Money | Where do the dollars go, and by what route? | Top companies, Fiscal year | A year |
| Timing | When in the year is the money committed? | Four largest companies, Year | A year |
| Bidders | Which awards draw one offer? | Product, Fiscal year | A product |
| Offices | Which offices get more one-offer awards than their work predicts? | Confidence, Minimum awards, Office | An office |

Click the same bar again to clear it. Fiscal year is shared by Money and Bidders. Line charts keep every year so there is something to compare with.

## Build it

Run the pipeline first (see the [README](../README.md)).

```bash
pip install -r requirements-tableau.txt
python tableau/build_workbook.py
python tableau/check_workbook.py tableau/VA_Contract_Competition.twbx
```

The queries are in `tableau/sql/`, and `tableau/names.csv` holds the short names used on the charts. Changes saved from Tableau are overwritten by the next build, so make lasting changes in `build_workbook.py`.

## Numbers to check after a rebuild

| Page | Setting | Expected |
|---|---|---|
| Money | All years | $379.2B, 90.8% competed, 7.3% stand-alone |
| Money | Top 3, then top 10 | 59.4% and 70.8% in 2025 |
| Money | 2022 | $56.4B, 34.6% one offer |
| Timing | 2024, four largest included, then removed | 7.9% and 10.1% in the final 8 days |
| Bidders | All products and years | 63,393 awards, 36.1% one offer |
| Bidders | Medical supplies, 2022 | 2,840 awards, 40.7% one offer |
| Offices | 99.8%, 300 awards | 11 above, 6 below |
| Offices | 95%, 1,000 awards | 12 above, 7 below |
| Offices | Network 10 | 4,564 awards, 23.8% against 44.6% expected |
