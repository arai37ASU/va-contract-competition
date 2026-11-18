"""Turn raw USAspending files into typed transactions, keeping every award dollar.

Negative transactions stay: deobligations are real money moving back, and each year
has to reconcile to USAspending's published total. Records that cannot support a
metric are flagged and left out of that metric.

The one thing removed is contract vehicle (IDV) records. They are not awards, and
USAspending reports them in a separate total. The cleaning log records what went.
"""

import json
import zipfile
from pathlib import Path

import pandas as pd

from vacontracts.config import CLEAN_DIR, CLEANING_LOG_PATH, FISCAL_YEARS, RAW_DIR
from vacontracts.extract import archive_file_name

SOURCE_COLUMNS = {
    "contract_transaction_unique_key": "transaction_key",
    "award_or_idv_flag": "record_type",
    "contract_award_unique_key": "award_key",
    "award_id_piid": "piid",
    "parent_award_id_piid": "parent_piid",
    "modification_number": "modification_number",
    "action_date": "action_date",
    "action_date_fiscal_year": "fiscal_year",
    "action_type": "action_type",
    "federal_action_obligation": "obligation",
    "total_dollars_obligated": "cumulative_obligation",
    "potential_total_value_of_award": "cumulative_potential_value",
    "period_of_performance_current_end_date": "current_end_date",
    "period_of_performance_potential_end_date": "potential_end_date",
    "awarding_office_code": "office_code",
    "awarding_office_name": "office_name",
    "recipient_uei": "recipient_uei",
    "recipient_name": "recipient_name",
    "recipient_parent_uei": "parent_uei",
    "recipient_parent_name": "parent_name",
    "product_or_service_code": "psc",
    "product_or_service_code_description": "psc_description",
    "naics_code": "naics",
    "naics_description": "naics_description",
    "award_type": "award_type",
    "parent_award_single_or_multiple": "vehicle_award_type",
    "extent_competed": "extent_competed",
    "extent_competed_code": "extent_competed_code",
    "number_of_offers_received": "offers",
    "type_of_set_aside": "set_aside",
    "type_of_contract_pricing": "pricing_type",
}

DATE_COLUMNS = ["action_date", "current_end_date", "potential_end_date"]

COMPETITION_BY_CODE = {
    "A": "Competed",  # Full and open
    "D": "Competed",  # Full and open after excluding sources, which is how set-asides are coded
    "F": "Competed",  # Competed under simplified acquisition procedures
    "CDO": "Competed",  # Competitive delivery order, a code used on older records
    "B": "Not available",
    "C": "Not competed",
    "G": "Not competed",  # Not competed under SAP: always shows one offer, by definition
    "E": "Not competed",  # Follow-on to a competed action
    "NDO": "Not competed",
}


def competition_class(codes: pd.Series) -> pd.Series:
    return codes.map(COMPETITION_BY_CODE).fillna("Not reported")


def vehicle_group(award_types: pd.Series, vehicle_award_types: pd.Series) -> pd.Series:
    """Separate awards where the offer count can mean different things.

    A standalone award reports offers on that award. An order under a contract
    held by a single firm has nobody to compete against.
    """
    standalone = award_types.isin(["DEFINITIVE CONTRACT", "PURCHASE ORDER"])
    single = vehicle_award_types.fillna("").str.upper().str.contains("SINGLE")
    multiple = vehicle_award_types.fillna("").str.upper().str.contains("MULTIPLE")
    groups = pd.Series("Order, vehicle not reported", index=award_types.index, dtype="object")
    groups[multiple] = "Order, multiple-award vehicle"
    groups[single] = "Order, single-award vehicle"
    groups[standalone] = "Standalone award"
    return groups


def set_aside_group(values: pd.Series) -> pd.Series:
    """Group the set-aside text, which uses different wording across years."""
    text = values.fillna("").str.upper()
    groups = pd.Series("Other small business", index=values.index, dtype="object")
    groups[text.str.contains("SOLE SOURCE")] = "Sole source"
    groups[text.str.contains("SERVICE DISABLED|SDVOSB") & ~text.str.contains("SOLE SOURCE")] = "SDVOSB"
    groups[text.str.contains("VETERAN") & ~text.str.contains("SERVICE DISABLED|SOLE SOURCE")] = "Veteran-owned"
    groups[text.str.contains("SMALL BUSINESS SET ASIDE")] = "Small business"
    groups[text.str.contains("NO SET ASIDE")] = "No set-aside"
    groups[text == ""] = "Not reported"
    return groups


def clean_transactions(raw: pd.DataFrame) -> pd.DataFrame:
    frame = raw[list(SOURCE_COLUMNS)].rename(columns=SOURCE_COLUMNS)
    for column in DATE_COLUMNS:
        frame[column] = pd.to_datetime(frame[column], errors="coerce")

    return frame.assign(
        modification_number=frame["modification_number"].astype("string").str.strip(),
        is_base_action=frame["modification_number"].astype("string").str.strip() == "0",
        competition_class=competition_class(frame["extent_competed_code"]),
        vehicle_group=vehicle_group(frame["award_type"], frame["vehicle_award_type"]),
        set_aside_group=set_aside_group(frame["set_aside"]),
        # Zero offers on a placed contract is impossible, so it means "not recorded".
        offers=frame["offers"].where(frame["offers"] > 0),
        psc_group=frame["psc"].astype("string").str[:2],
    )


def read_year(zip_path: Path) -> pd.DataFrame:
    """Read every CSV in a year's zip. Large years are split across several files."""
    with zipfile.ZipFile(zip_path) as archive:
        names = [name for name in archive.namelist() if name.endswith(".csv")]
        frames = []
        for name in names:
            with archive.open(name) as handle:
                frames.append(pd.read_csv(handle, usecols=list(SOURCE_COLUMNS), low_memory=False))
    return pd.concat(frames, ignore_index=True)


def split_vehicle_records(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (award transactions, contract vehicle records)."""
    is_vehicle = raw["award_or_idv_flag"].str.upper().eq("IDV")
    return raw[~is_vehicle], raw[is_vehicle]


def year_log(raw: pd.DataFrame, cleaned: pd.DataFrame, vehicles: pd.DataFrame) -> dict:
    return {
        "raw_rows": len(raw),
        "vehicle_rows_removed": len(vehicles),
        "vehicle_dollars_removed": round(float(vehicles["federal_action_obligation"].sum()), 2),
        "transactions_kept": len(cleaned),
        "obligations_kept": round(float(cleaned["obligation"].sum()), 2),
        "negative_transactions": int((cleaned["obligation"] < 0).sum()),
        "zero_offer_values_blanked": int((raw["number_of_offers_received"] == 0).sum()),
        "competition_not_reported": int((cleaned["competition_class"] == "Not reported").sum()),
    }


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    log = {}
    for fiscal_year in FISCAL_YEARS:
        raw = read_year(RAW_DIR / archive_file_name(fiscal_year))
        awards, vehicles = split_vehicle_records(raw)
        cleaned = clean_transactions(awards)
        cleaned.to_parquet(CLEAN_DIR / f"transactions_fy{fiscal_year}.parquet", index=False)
        log[str(fiscal_year)] = year_log(raw, cleaned, vehicles)
        print(f"FY{fiscal_year}: {len(cleaned):,} transactions, ${cleaned['obligation'].sum() / 1e9:.2f}B", flush=True)
    CLEANING_LOG_PATH.write_text(json.dumps(log, indent=2) + "\n")


if __name__ == "__main__":
    main()
