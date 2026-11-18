"""Download VA contract transactions from USAspending's award data archive.

The archive holds pre-built files by agency and fiscal year. Finished years are
skipped, so an interrupted run can be restarted. Usage: python -m vacontracts.extract

An earlier version requested each year through the bulk download API. That meant
queued jobs, and the API became unreachable partway through. The archive is a static
host, and it also gives every year a single snapshot date.
"""

import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

from vacontracts.config import AGENCY_CODE, ARCHIVE_SNAPSHOT, FISCAL_YEARS, MANIFEST_PATH, RAW_DIR

ARCHIVE_ROOT = "https://files.usaspending.gov/award_data_archive"
API_ROOT = "https://api.usaspending.gov/api/v2"
NETWORK_ATTEMPTS = 8
RETRY_SECONDS = 60


class ExtractError(RuntimeError):
    """Raised when a download or published total still fails after repeated attempts."""


def archive_file_name(fiscal_year: int) -> str:
    return f"FY{fiscal_year}_{AGENCY_CODE}_Contracts_Full_{ARCHIVE_SNAPSHOT}.zip"


def with_retries(action, description: str):
    """Run a network call, waiting out the brief outages these public hosts have."""
    for attempt in range(1, NETWORK_ATTEMPTS + 1):
        try:
            return action()
        except requests.RequestException as error:
            print(f"{description}, attempt {attempt}: {error}", flush=True)
            if attempt < NETWORK_ATTEMPTS:
                time.sleep(RETRY_SECONDS)
    raise ExtractError(f"Gave up after {NETWORK_ATTEMPTS} attempts: {description}")


def save_file(url: str, destination: Path) -> str:
    """Stream a file to disk and return its SHA-256. A partial file never takes the real name."""

    def download() -> str:
        digest = hashlib.sha256()
        partial = destination.with_suffix(".partial")
        with requests.get(url, stream=True, timeout=300) as response:
            response.raise_for_status()
            with partial.open("wb") as output:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    output.write(chunk)
                    digest.update(chunk)
        partial.replace(destination)
        return digest.hexdigest()

    return with_retries(download, destination.name)


def published_contract_total(fiscal_year: int) -> float:
    """USAspending's own contract total, which each year must reconcile to."""
    url = f"{API_ROOT}/agency/{AGENCY_CODE}/obligations_by_award_category/"

    def fetch() -> float:
        response = requests.get(url, params={"fiscal_year": fiscal_year}, timeout=60)
        response.raise_for_status()
        results = response.json()["results"]
        return next(row["aggregated_amount"] for row in results if row["category"] == "contracts")

    return with_retries(fetch, f"FY{fiscal_year} published total")


def load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text()) if MANIFEST_PATH.exists() else {}


def save_manifest(manifest: dict) -> None:
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n")


def extract_year(fiscal_year: int, manifest: dict) -> None:
    name = archive_file_name(fiscal_year)
    destination = RAW_DIR / name
    entry = manifest.get(str(fiscal_year), {})
    if destination.exists() and entry.get("file") == name and "published_contract_total" in entry:
        print(f"FY{fiscal_year}: already complete")
        return

    if not destination.exists():
        checksum = save_file(f"{ARCHIVE_ROOT}/{name}", destination)
        entry = {
            "file": name,
            "sha256": checksum,
            "downloaded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        manifest[str(fiscal_year)] = entry
        save_manifest(manifest)

    entry["published_contract_total"] = published_contract_total(fiscal_year)
    save_manifest(manifest)
    print(f"FY{fiscal_year}: {destination.stat().st_size / 1e6:.0f} MB", flush=True)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    for fiscal_year in FISCAL_YEARS:
        extract_year(fiscal_year, manifest)


if __name__ == "__main__":
    main()
