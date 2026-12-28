"""Build tableau/VA_Contract_Competition.twbx from the CSV files in data/marts.

Run it after the pipeline: python tableau/build_workbook.py
"""

import sys
from pathlib import Path

import duckdb
from tableauhyperapi import (
    Connection,
    CreateMode,
    HyperProcess,
    Inserter,
    SqlType,
    TableDefinition,
    TableName,
    Telemetry,
)
from workbook import Note, Theme, Workbook

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER.parent))
from vacontracts import config  # noqa: E402

HYPER = config.MARTS_DIR.parent / "tableau" / "va_contracts.hyper"
TYPES = {"VARCHAR": (SqlType.text, "string"), "DATE": (SqlType.date, "date"),
         "DOUBLE": (SqlType.double, "real")}
WHOLE_NUMBER = (SqlType.big_int, "integer")

BILLIONS, PERCENT, WHOLE = 'c"$"#,##0,,,.0"B"', "p0.0%", "n#,##0"
TEAL, RUST, SLATE, INK = "#0f6e6e", "#b4532a", "#7d8790", "#1e2328"
THEME = Theme(page="#f1efe9", card="#ffffff", header=INK, header_text="#ffffff", header_muted="#c2c7cc",
              ink=INK, muted="#596068", grid="#e8e5de", accent=TEAL, faded="#ccd3d4")
PICKED = {"picked": TEAL, "other": THEME.faded}
ROUTES = {"Order on a one-company contract": INK, "Order on a shared contract": SLATE,
          "Stand-alone contract": TEAL, "Not competed or unknown": "#c4c9cd"}
GROUPS = {"No set-aside": RUST, "Disabled-veteran firms": TEAL, "Small business": SLATE}
STATUS = {"More than expected": RUST, "Within normal range": "#a9b0b6", "Fewer than expected": TEAL}
SERIES = {"This office": INK, "All of VA": "#a9b0b6"}
ALL_YEARS, ALL_PRODUCTS = "All years", "All products"
SOURCE = "USAspending.gov, FY2019 to FY2025. Not affiliated with VA."


def read(sql):
    marts = {path.stem: f"read_csv_auto('{path}')" for path in config.MARTS_DIR.glob("*.csv")}
    with duckdb.connect() as db:
        for name, reader in marts.items():
            db.execute(f"create view {name} as select * from {reader}")
        db.execute("create macro year_text(y) as cast(y as varchar)")
        db.execute("create macro tidy(words) as words[1] || lower(words[2:])")
        names = (FOLDER / "names.csv").as_posix()
        db.execute(f"create view names as select * from read_csv('{names}', header=true, all_varchar=true)")
        return db.execute(sql).fetchall(), [(c[0], str(c[1])) for c in db.description]


def write_hyper(tables):
    """Write each query's result as a table and return the column types."""
    HYPER.parent.mkdir(parents=True, exist_ok=True)
    columns = {}
    with (HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_config": ""}) as hyper,
          Connection(hyper.endpoint, str(HYPER), CreateMode.CREATE_AND_REPLACE) as target):
        for table, sql in tables.items():
            rows, described = read(sql)
            types = {name: TYPES.get(kind, WHOLE_NUMBER) for name, kind in described}
            columns[table] = {name: kind for name, (_, kind) in types.items()}
            definition = TableDefinition(TableName("public", table), [
                TableDefinition.Column(name, sql_type()) for name, (sql_type, _) in types.items()])
            target.catalog.create_table(definition)
            with Inserter(target, definition) as inserter:
                inserter.add_rows(rows)
                inserter.execute()
    return columns


def numbers_row(names, y=0, height=100, x=5, width=1190):
    each = width / len(names)
    return [(name, x + i * each, y, each, height) for i, name in enumerate(names)]


def shown(column, parameter, everything=None):
    """Two calculated fields: is this row in the reader's choice, and should its bar stand out."""
    test = f"[{column}] = [Parameters].[{parameter}]"
    if everything:
        test = f"[Parameters].[{parameter}] = '{everything}' OR " + test
    return {f"{parameter} is shown": ("boolean", test),
            f"{parameter} color": ("string", f"IF {test} THEN 'picked' ELSE 'other' END")}


def build():
    columns = write_hyper({path.stem: path.read_text() for path in sorted((FOLDER / "sql").glob("*.sql"))})
    book = Workbook(THEME, "VA_Contract_Competition")
    years = [str(year) for year in config.FISCAL_YEARS]
    products = [name for name, in read("""select coalesce(n.short, tidy(a.psc_description)) from mart_competed_awards a
        left join names n on n.kind = 'product' and n.long = a.psc_description
        group by 1 order by count(*) desc limit 10""")[0]]
    offices = [name for name, in read("""select n.short from mart_office_comparison o
        join names n on n.kind = 'office' and n.long = o.office_code
        where o.awards >= 100 order by o.awards desc""")[0]]
    book.add_parameter("Fiscal year", [ALL_YEARS, *years], ALL_YEARS)
    book.add_parameter("Top companies", list(range(1, 11)), 3)
    book.add_parameter("Year", years, "2024")
    book.add_parameter("Four largest companies", ["Included", "Removed"], "Included")
    book.add_parameter("Product", [ALL_PRODUCTS, *products], ALL_PRODUCTS)
    book.add_parameter("Office", offices, offices[0])
    book.add_parameter("Confidence", ["95%", "99.8%"], "99.8%")
    book.add_parameter("Minimum awards", [100, 300, 500, 1000], 300)
    by_year = shown("fiscal_year", "Fiscal year", ALL_YEARS)
    by_product = shown("product", "Product", ALL_PRODUCTS)
    YEAR, PRODUCT = ["Fiscal year is shown"], ["Product is shown"]
    picked_year = dict(color="none:Fiscal year color", colors=PICKED)
    year = "none:fiscal_year"

    spending = book.add_source("spending", "Spending", columns["spending"], {
        "Coded as competed": "SUM([competed]) / SUM([obligation])",
        "Competed on its own": "SUM([competed_alone]) / SUM([obligation])",
        "Share of dollars": "SUM([obligation]) / MIN({ FIXED : SUM([obligation]) })",
    } | by_year, {"obligation": BILLIONS, "Coded as competed": PERCENT, "Competed on its own": PERCENT,
                  "Share of dollars": PERCENT})
    companies = book.add_source("companies", "Companies", columns["companies"], {
        "Share of top companies": "SUM(IF [rank_in_year] <= [Parameters].[Top companies] THEN [obligation] END)"
                                  " / SUM([obligation])",
        "Is named": ("boolean", "[company] <> 'Everyone else'"),
    } | by_year, {"obligation": BILLIONS, "Share of top companies": PERCENT})
    calendar = book.add_source("calendar", "Calendar", columns["calendar"], {
        "Right companies": ("boolean", "[four_largest] = [Parameters].[Four largest companies]"),
        "Final 8 days": "SUM([final_8_days]) / SUM([obligation])",
        "Share of year": "SUM([obligation]) / MIN({ FIXED [fiscal_year] : SUM([obligation]) })",
    } | shown("fiscal_year", "Year"), {"obligation": BILLIONS, "Final 8 days": PERCENT, "Share of year": PERCENT,
                                       "actions": WHOLE})
    awards = book.add_source("awards", "Awards", columns["awards"], {
        "One-offer rate": "SUM([one_offer]) / SUM([awards])",
        "One-offer rate, 30 or more awards": "IF SUM([awards]) >= 30 THEN SUM([one_offer]) / SUM([awards]) END",
        "No set-aside rate": "SUM(IF [set_aside] = 'No set-aside' THEN [one_offer] END)"
                             " / SUM(IF [set_aside] = 'No set-aside' THEN [awards] END)",
        "Disabled-veteran rate": "SUM(IF [set_aside] = 'Disabled-veteran firms' THEN [one_offer] END)"
                                 " / SUM(IF [set_aside] = 'Disabled-veteran firms' THEN [awards] END)",
        "Main group": ("boolean", "[set_aside] <> 'Other set-aside'"),
        "Common product": ("boolean", " OR ".join(f"[product] = '{name}'" for name in products)),
    } | by_year | by_product, {"awards": WHOLE, "one_offer": WHOLE, "One-offer rate": PERCENT,
                               "One-offer rate, 30 or more awards": PERCENT, "No set-aside rate": PERCENT,
                               "Disabled-veteran rate": PERCENT})
    limit = "IF [Parameters].[Confidence] = '95%' THEN [{0}_95] ELSE [{0}_998] END"
    office_data = book.add_source("offices", "Offices", columns["offices"], {
        "Enough awards": ("boolean", "[awards] >= [Parameters].[Minimum awards]"),
        "Against expected": "SUM([one_offer]) / SUM([expected]) - 1",
        "One-offer rate": "SUM([one_offer]) / SUM([awards])",
        "Expected rate": "SUM([expected]) / SUM([awards])",
        "Status": ("string", f"IF [ratio] > ({limit.format('upper')}) THEN 'More than expected' "
                             f"ELSEIF [ratio] < ({limit.format('lower')}) THEN 'Fewer than expected' "
                             "ELSE 'Within normal range' END"),
    } | shown("office", "Office"), {"awards": WHOLE, "Against expected": "*+0%;-0%;0%", "One-offer rate": PERCENT,
                                    "Expected rate": PERCENT})
    history = book.add_source("office_history", "Office by year", columns["office_history"],
                              shown("office", "Office"), {"rate": PERCENT, "awards": WHOLE})
    office_products = book.add_source("office_products", "Office by product", columns["office_products"],
                                      shown("office", "Office"), {"rate": PERCENT, "awards": WHOLE})

    def number(name, source, field, only=()):
        return book.add_sheet(name, source, mark="Text", label=field, number=True, only=only)

    def bars(name, source, title, rows, measure, **more):
        options = dict(label=measure, sort_by=measure, hide_axis=True) | more
        return book.add_sheet(name, source, title, rows=[rows], cols=[measure], **options)

    # 1. Where the money goes
    page = "Where the money goes"
    row = [number("Obligated", spending, "sum:obligation", YEAR),
           number("Recorded as competed", spending, "calc:Coded as competed", YEAR),
           number("Competed as a stand-alone contract", spending, "calc:Competed on its own", YEAR),
           number("Stand-alone awards with one offer", awards, "calc:One-offer rate", YEAR)]
    bars("Dollars by year", spending, "Dollars by fiscal year (click to filter)", year, "sum:obligation",
         sort_by=None, **picked_year)
    book.add_sheet("Top company share", companies, "Share going to the top <Top companies> companies each year",
                   rows=["calc:Share of top companies"], cols=[year], mark="Line",
                   label="calc:Share of top companies")
    bars("Routes", spending, "How the money was awarded (share of dollars)", "none:route",
         "calc:Share of dollars", color="none:route", colors=ROUTES, only=YEAR, tooltip=["sum:obligation"])
    bars("Largest companies", companies, "Top 10 companies", "none:company", "sum:obligation",
         only=[*YEAR, "Is named"], top=("none:company", 10, "SUM([obligation])", "top"))
    book.add_dashboard(page, "Money", SOURCE, [
        *numbers_row(row), ("Dollars by year", 5, 100, 595, 270), ("Top company share", 600, 100, 595, 270),
        ("Routes", 5, 370, 595, 326), ("Largest companies", 600, 370, 595, 326),
    ], ["Top companies", "Fiscal year"])
    book.on_click(page, "Dollars by year", spending, year, "Fiscal year")

    # 2. When it is spent
    page = "When the money moves"
    chosen = ["Right companies", "Year is shown"]
    row = [number("Obligated in the year", calendar, "sum:obligation", chosen),
           number("Largest single day", calendar, "max:obligation", chosen),
           number("Share in the final 8 days (an even pace is 2.2%)", calendar, "calc:Final 8 days", chosen)]
    book.add_sheet("Dollars by day", calendar, "Dollars by day, fiscal year <Year>", rows=["sum:obligation"],
                   cols=["date:action_date"], mark="Area", only=chosen, tooltip=["sum:actions"])
    book.add_sheet("Dollars by month", calendar, "Share of each year's dollars by month (darker is more)",
                   rows=["none:month"], cols=[year], mark="Square", color="calc:Share of year",
                   colors=(0, 0.35, ["#eef5f4", "#c3dcd9", "#93bfbb", "#5e9f9a"]), label="calc:Share of year",
                   only=["Right companies"], sort_by="avg:month_order", descending=False)
    bars("Year-end rush", calendar, "Share spent in the final 8 days (click a year)", year, "calc:Final 8 days",
         only=["Right companies"], sort_by=None, color="none:Year color", colors=PICKED)
    book.add_dashboard(page, "Timing", SOURCE, [
        *numbers_row(row), ("Dollars by day", 5, 100, 1190, 240),
        ("Dollars by month", 5, 340, 700, 356), ("Year-end rush", 705, 340, 490, 356),
    ], ["Four largest companies", "Year"])
    book.on_click(page, "Year-end rush", calendar, year, "Year")

    # 3. Who shows up
    page = "Who shows up to bid"
    both = YEAR + PRODUCT
    row = [number("Competed awards", awards, "sum:awards", both),
           number("Drew only one offer", awards, "calc:One-offer rate", both),
           number("One offer, no set-aside", awards, "calc:No set-aside rate", both),
           number("One offer, set aside for disabled-veteran firms", awards, "calc:Disabled-veteran rate", both)]
    book.add_sheet("Rate by size", awards, "One-offer rate by contract size (groups of 30 or more awards)",
                   rows=["none:size"], cols=["calc:One-offer rate, 30 or more awards"], mark="Circle",
                   color="none:set_aside", colors=GROUPS, key=GROUPS, only=[*both, "Main group"],
                   sort_by="avg:size_order", descending=False, tooltip=["sum:awards"])
    book.add_sheet("Rate by year", awards, "One-offer rate by year, <Product>",
                   rows=["calc:One-offer rate, 30 or more awards"], cols=[year], mark="Line",
                   color="none:set_aside", colors=GROUPS, key=GROUPS, only=[*PRODUCT, "Main group"],
                   tooltip=["sum:awards"])
    bars("Rate by product", awards, "One-offer rate, ten most bought products (click to filter)", "none:product",
         "calc:One-offer rate", only=[*YEAR, "Common product"], color="none:Product color", colors=PICKED,
         tooltip=["sum:awards"])
    caveat = Note("Read this with care", (
        "A set-aside may not be what brings the bidders. By law, VA reserves a contract for veteran-owned firms "
        "when it expects at least two of them to bid at a fair price. What is left over may be work few firms "
        "can do, so fewer bids are no surprise.\n"
        "The gap holds after adjusting for product, size and year: 56.1% with no set-aside against 21.9% with "
        "one (from the regression in the notebook). This data can't say which explanation is right."))
    book.add_dashboard(page, "Bidders", "Competed stand-alone contracts only. " + SOURCE, [
        *numbers_row(row), ("Rate by size", 5, 100, 595, 300), ("Rate by year", 600, 100, 595, 300),
        ("Rate by product", 5, 400, 740, 296), (caveat, 745, 400, 450, 296),
    ], ["Product", "Fiscal year"])
    book.on_click(page, "Rate by product", awards, "none:product", "Product")

    # 4. Office by office
    page = "Which offices stand out"
    selected = ["Office is shown"]
    bars("Offices", office_data, "One-offer awards against what the office's work predicts (click an office)",
         "none:office", "calc:Against expected", color="none:Status", colors=STATUS, key=STATUS,
         only=["Enough awards"], tooltip=["sum:awards", "calc:One-offer rate", "calc:Expected rate"])
    row = [number("Awards", office_data, "sum:awards", selected),
           number("Drew one offer", office_data, "calc:One-offer rate", selected),
           number("Expected for its work", office_data, "calc:Expected rate", selected)]
    book.add_sheet("Office by year", history, "<Office>, one-offer rate by year", rows=["avg:rate"], cols=[year],
                   mark="Line", color="none:series", colors=SERIES, key=SERIES, only=selected,
                   tooltip=["sum:awards"])
    book.add_sheet("Office by product", office_products, "Its most bought products (one-offer rate)",
                   rows=["none:product"], cols=["avg:rate"], mark="Circle", color="none:series", colors=SERIES,
                   key=SERIES, only=selected, sort_by="avg:office_awards", tooltip=["sum:awards"])
    reading = Note("How to read this", (
        "Expected rates allow for what an office buys, contract size, year and set-asides. "
        "Colored offices are outside the range chance would give. That's a reason to ask, not proof of a problem."))
    book.add_dashboard(page, "Offices", "Competed stand-alone contracts only. " + SOURCE, [
        ("Offices", 5, 0, 590, 596), (reading, 5, 596, 590, 100),
        *numbers_row(row, x=595, width=600), ("Office by year", 595, 100, 600, 270),
        ("Office by product", 595, 370, 600, 326),
    ], ["Confidence", "Minimum awards", "Office"])
    book.on_click(page, "Offices", office_data, "none:office", "Office")

    book.save(FOLDER / "VA_Contract_Competition.twbx", HYPER)
    print(f"VA_Contract_Competition.twbx: {len(book.dashboards)} dashboards, {len(book.sheets)} sheets")


if __name__ == "__main__":
    build()
