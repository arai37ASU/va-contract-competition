-- Tables exported for Tableau. Flags are exported as 1 or 0 rather than true or
-- false, so they type reliably from CSV and a rate is simply their average.

-- The competition population with only the columns the workbook uses.
CREATE OR REPLACE TABLE mart_competed_awards AS
SELECT
    award_key,
    piid,
    CAST(base_date AS DATE) AS base_date,
    base_fiscal_year,
    office_code,
    office_name,
    parent_group,
    recipient_name,
    psc_group,
    psc_description,
    set_aside_group,
    size_band,
    offers,
    is_one_offer::INTEGER AS one_offer,
    initial_value,
    latest_value,
    value_change,
    was_terminated::INTEGER AS terminated
FROM competed_awards;

-- How spending splits across competition routes, the context for the rate itself.
CREATE OR REPLACE TABLE mart_competition_mix AS
SELECT
    fiscal_year,
    competition_class,
    vehicle_group,
    is_top_parent::INTEGER AS top_four_recipient,
    SUM(obligation) AS obligation,
    COUNT(*) FILTER (WHERE is_base_action) AS new_awards
FROM transactions_scoped
GROUP BY ALL;

-- Daily obligations, split so the calendar can show the market with and without
-- the largest vehicles.
CREATE OR REPLACE TABLE mart_daily_obligations AS
SELECT
    CAST(action_date AS DATE) AS action_date,
    fiscal_year,
    parent_group,
    is_top_parent::INTEGER AS top_four_recipient,
    vehicle_group,
    competition_class,
    SUM(obligation) AS obligation,
    COUNT(*) AS actions
FROM transactions_scoped
GROUP BY ALL;

-- Each parent company's yearly rank and running share of the total.
CREATE OR REPLACE TABLE mart_supplier_concentration AS
WITH yearly AS (
    SELECT fiscal_year, parent_group, SUM(obligation) AS obligation
    FROM transactions
    GROUP BY fiscal_year, parent_group
)
SELECT
    fiscal_year,
    parent_group,
    obligation,
    RANK() OVER by_size AS rank_in_year,
    obligation / SUM(obligation) OVER (PARTITION BY fiscal_year) AS share_of_year,
    SUM(obligation) OVER by_size_running / SUM(obligation) OVER (PARTITION BY fiscal_year) AS cumulative_share
FROM yearly
WINDOW
    by_size AS (PARTITION BY fiscal_year ORDER BY obligation DESC),
    by_size_running AS (
        PARTITION BY fiscal_year ORDER BY obligation DESC, parent_group
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    );

-- Yearly one-offer rate by office, with a trailing three-year rate so that a
-- single unusual year does not decide how an office looks.
CREATE OR REPLACE TABLE mart_office_year AS
WITH yearly AS (
    SELECT
        office_code,
        ANY_VALUE(office_name) AS office_name,
        base_fiscal_year,
        COUNT(*) AS competed_awards,
        COUNT(*) FILTER (WHERE is_one_offer) AS one_offer_awards
    FROM competed_awards
    GROUP BY office_code, base_fiscal_year
)
SELECT
    *,
    one_offer_awards * 1.0 / competed_awards AS one_offer_rate,
    SUM(competed_awards) OVER recent_years AS trailing_awards,
    SUM(one_offer_awards) OVER recent_years * 1.0 / SUM(competed_awards) OVER recent_years AS trailing_one_offer_rate,
    LAG(one_offer_awards * 1.0 / competed_awards) OVER (PARTITION BY office_code ORDER BY base_fiscal_year)
        AS prior_year_rate
FROM yearly
WINDOW recent_years AS (PARTITION BY office_code ORDER BY base_fiscal_year ROWS BETWEEN 2 PRECEDING AND CURRENT ROW);
