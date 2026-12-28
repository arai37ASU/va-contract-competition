# Decisions and problems along the way

The reasoning behind the project, including what went wrong.

## Choosing the data

I wanted delivery performance and budgets, but no public source I found had those alongside competition data. California's purchase orders have item prices but stop in 2015. USAspending lacks budgets and delivery dates, and it has offers, competition route, set-asides, offices and values for current years. I changed the question to fit what the data can answer.

VA came next because its veteran set-aside rules give the competition question a specific angle. Defense data is larger and, as I understand it, reported with a delay.

## The first one-offer rate was wrong

My first filter gave 68%. It included code G, not competed under simplified procedures, which always reports one offer. The correct rate on that same year was 37.6%. `competition_class` now has a test that exists only to stop this happening again.

## The first extractor was the wrong design

I started with USAspending's bulk download API. It queues a job per year, and the service became unreachable after two years. While diagnosing that I found the agency archive on a separate static host. It is simpler and also gives every year one snapshot date, so I rewrote the extractor around it. Both hosts still dropped connections, so all network calls now retry.

## Reconciliation caught a scope problem

The archive came out $4M to $31M above published totals, with about 14,000 more rows per year. The gap for FY2024 was $27,488,404.31, the exact figure USAspending publishes as `idvs`. Those rows are contract vehicle records rather than awards, so cleaning now removes them and logs them. After that, FY2019 and FY2020 match to the cent and every year is within 0.012%. The remaining gap is a dated snapshot compared with a live figure, which is why the tolerance against published totals is 0.05% while internal checks must match to the dollar.

## What the value fields mean

`base_and_all_options_value` is a change on each transaction, while `potential_total_value_of_award` is a running total. I checked this on real award histories. Growth compares the first and last running totals. Summing the running total would count an award once per modification.

## What was kept and removed

Negative transactions stay, because deobligations are real and totals would not reconcile without them. Offer counts of zero are blanked, as a placed contract cannot have none.

Parent company names needed hand corrections. Optum sat apart from UnitedHealth, Cerner from Oracle, and Cardinal Health appeared under several spellings. Building the dashboard turned up one more: Booz Allen Hamilton was listed twice. Joining the two moved the FY2022 top-ten share from 64.1% to 64.6% and changed no totals. `seeds/parent_overrides.csv` lists them. Grouping Cerner under Oracle applies that acquisition to earlier years too, so it is a view of current ownership.

## Which awards count

One-offer rates use standalone awards only. On an order, the offer count may describe the parent vehicle, and on a single-award vehicle nobody else can bid. That leaves 63,393 awards, which is a small share of dollars, and the write-up says so.

## Why these statistics

Set-aside and office comparisons use logistic regression because raw rates mix practice with what is being bought. Errors are clustered by office because awards from one office are not independent. Office comparisons use funnel limits so small offices aren't flagged for noise. Value growth is measured only on finished awards, since a running award has not had its full chance to grow.

## A text comparison bug

An early year-end query compared month and day as text, so October to December counted as "after 23 September". Share came out near 35%, which looked wrong, and the query now uses date parts.

## Why DuckDB

The work is analytical and runs on one machine. DuckDB handles window functions over 800,000 rows with no server, and the SQL stays in plain files. Tableau reads the exported marts, so the published workbook needs no live database.

## Shaping the data for Tableau

Flags are exported as 1 or 0 rather than true or false. Type detection read the text inconsistently, and as numbers a rate is simply an average. Dates are exported as plain dates, because a midnight time would make Tableau treat them as date-times.

The tables stay separate data sources rather than one model, because they have different grains and joining them would duplicate rows. Parameters connect them.

## Building the workbook with code

A Python script writes the Tableau workbook. Changes show up in version control, and the dashboard can be rebuilt when the data changes. The catch is that edits saved in Tableau are lost on the next build.

I had planned a funnel plot for the offices. It is the standard chart for this, but few people read one easily, and you can't see which dot is which office. Ranked bars show the names, and the color comes from the same funnel limits. The limits are calculated in Python for both confidence levels, and the control picks between them.
