"""Paths and scope shared across the pipeline."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
MARTS_DIR = PROJECT_ROOT / "data" / "marts"
SQL_DIR = PROJECT_ROOT / "sql"
MANIFEST_PATH = PROJECT_ROOT / "docs" / "extract_manifest.json"
CLEANING_LOG_PATH = PROJECT_ROOT / "docs" / "cleaning_log.json"

AGENCY_NAME = "Department of Veterans Affairs"
AGENCY_CODE = "036"

# Federal fiscal years, which run October to September. FY2026 is left out
# because agencies keep correcting a year's records for some time after it closes.
FISCAL_YEARS = range(2019, 2026)

# USAspending rebuilds its agency archive monthly. Pinning one snapshot means every
# year describes the same moment, and a rerun gets exactly the same files.
ARCHIVE_SNAPSHOT = "20261006"
