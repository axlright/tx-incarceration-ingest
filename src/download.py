"""Discover and download TDCJ "High Value Dataset" monthly snapshots.

The snapshots are published on the Texas open data portal (data.texas.gov),
which runs on Socrata. Each month is a separate dataset with its own short ID
(e.g. "6nih-2xfd" for May 2026), so the IDs are looked up with Socrata's
catalog search instead of hardcoded. TDCJ only keeps about six months online;
older IDs return 404.
"""

import csv
import io
import re
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import requests

# Socrata's Discovery API: a search over every dataset on the portal.
CATALOG_URL = "https://api.us.socrata.com/api/catalog/v1"
PORTAL_DOMAIN = "data.texas.gov"
SEARCH_TERM = "High Value Dataset"

# The search also returns loose matches (e.g. "Texas Regional Economic
# Snapshots"), so keep only names shaped exactly like this.
# Example match: "High Value Dataset: May 2026" -> ("May", "2026")
SNAPSHOT_NAME_PATTERN = re.compile(r"^High Value Dataset: ([A-Za-z]+) (\d{4})$")

# Identify this client to the API without personal details.
REQUEST_HEADERS = {"User-Agent": "tx-incarceration-ingest"}
REQUEST_TIMEOUT_SECONDS = 30
DOWNLOAD_TIMEOUT_SECONDS = 120  # a 50,000-row page takes longer than a search

# Per-dataset endpoints. {dataset_id} is filled in, e.g. "6nih-2xfd".
METADATA_URL_TEMPLATE = "https://data.texas.gov/api/views/{dataset_id}.json"
ROWS_URL_TEMPLATE = "https://data.texas.gov/resource/{dataset_id}.csv"

# Privacy: people's names are never requested from the portal.
EXCLUDED_COLUMNS = frozenset({"name"})

# The API returns 1,000 rows per request by default, so rows are paged.
PAGE_SIZE = 50_000
PAUSE_BETWEEN_PAGES_SECONDS = 1  # be polite to a free public API

FILE_TAG = "tdcj_high_value_dataset"
# Project root is one level above src/, so this works from any directory.
DATA_DIR = Path(__file__).resolve().parent.parent / "data" / FILE_TAG


@dataclass(frozen=True)
class SnapshotDataset:
    """One monthly snapshot dataset on the portal."""

    dataset_id: str  # Socrata ID, e.g. "6nih-2xfd"
    name: str  # e.g. "High Value Dataset: May 2026"
    snapshot_month: date  # first day of the month, e.g. 2026-05-01


def find_snapshot_datasets() -> list[SnapshotDataset]:
    """Search the portal catalog and return the monthly snapshots, oldest first.

    Raises ValueError if two datasets claim the same month: that needs a
    person to check by hand, rather than the code silently picking one.
    """
    response = requests.get(
        CATALOG_URL,
        params={"domains": PORTAL_DOMAIN, "q": SEARCH_TERM, "limit": "100"},
        headers=REQUEST_HEADERS,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()  # stop on HTTP errors instead of parsing junk

    snapshots: list[SnapshotDataset] = []
    for result in response.json()["results"]:
        resource = result["resource"]
        match = SNAPSHOT_NAME_PATTERN.match(resource["name"])
        if match is None:
            continue  # not a monthly snapshot

        month_name, year = match.groups()
        # "May 2026" -> 2026-05-01. Raises ValueError on a bad month name.
        snapshot_month = datetime.strptime(f"{month_name} {year}", "%B %Y").date()
        snapshots.append(
            SnapshotDataset(
                dataset_id=resource["id"],
                name=resource["name"],
                snapshot_month=snapshot_month,
            )
        )

    months = [snapshot.snapshot_month for snapshot in snapshots]
    duplicate_months = sorted({month for month in months if months.count(month) > 1})
    if duplicate_months:
        raise ValueError(f"More than one dataset for month(s): {duplicate_months}")

    return sorted(snapshots, key=lambda snapshot: snapshot.snapshot_month)


def get_column_names(dataset_id: str) -> list[str]:
    """Return the dataset's API column names (e.g. "sid_number"), in order.

    Reads metadata only; no rows are downloaded.
    """
    response = requests.get(
        METADATA_URL_TEMPLATE.format(dataset_id=dataset_id),
        headers=REQUEST_HEADERS,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    # Names starting with ":" are Socrata's hidden system columns (e.g. ":id").
    return [
        column["fieldName"]
        for column in response.json()["columns"]
        if not column["fieldName"].startswith(":")
    ]


def get_row_count(dataset_id: str) -> int:
    """Ask the API how many rows the dataset has, without downloading them."""
    response = requests.get(
        ROWS_URL_TEMPLATE.format(dataset_id=dataset_id),
        params={"$select": "count(*)"},
        headers=REQUEST_HEADERS,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    # The response is a tiny CSV: a header row, then one row with the count.
    _header, values = list(csv.reader(io.StringIO(response.text)))
    return int(values[0])


def download_snapshot(snapshot: SnapshotDataset) -> Path:
    """Download one monthly snapshot, without excluded columns, to a local CSV.

    Returns the path of the CSV. If the file already exists, it is kept as is:
    every snapshot is kept on purpose, because the portal deletes old months.
    """
    output_path = DATA_DIR / f"{snapshot.snapshot_month:%Y-%m}.csv"
    if output_path.exists():
        print(f"Already downloaded, skipping: {output_path}")
        return output_path

    columns = [
        c for c in get_column_names(snapshot.dataset_id) if c not in EXCLUDED_COLUMNS
    ]
    expected_row_count = get_row_count(snapshot.dataset_id)

    # Write to a ".partial" file first and rename only at the end, so a
    # download that fails halfway never looks like a complete file.
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    partial_path = output_path.with_suffix(".csv.partial")
    rows_written = 0
    try:
        with open(partial_path, "w", newline="", encoding="utf-8") as output_file:
            writer = csv.writer(output_file)
            writer.writerow(columns)

            offset = 0
            while True:
                response = requests.get(
                    ROWS_URL_TEMPLATE.format(dataset_id=snapshot.dataset_id),
                    params={
                        "$select": ",".join(columns),
                        # ":id" is Socrata's internal row number. Sorting by it
                        # keeps pages from overlapping or skipping rows.
                        "$order": ":id",
                        "$limit": str(PAGE_SIZE),
                        "$offset": str(offset),
                    },
                    headers=REQUEST_HEADERS,
                    timeout=DOWNLOAD_TIMEOUT_SECONDS,
                )
                response.raise_for_status()

                # Parse with the csv module, not by splitting lines: a quoted
                # text value can contain a line break.
                page_header, *page_rows = list(csv.reader(io.StringIO(response.text)))
                if page_header != columns:
                    raise ValueError(f"Unexpected columns in page: {page_header}")
                if not page_rows:
                    break  # past the last row

                writer.writerows(page_rows)
                rows_written += len(page_rows)
                offset += PAGE_SIZE
                time.sleep(PAUSE_BETWEEN_PAGES_SECONDS)

        if rows_written != expected_row_count:
            raise ValueError(
                f"Expected {expected_row_count} rows, downloaded {rows_written}"
            )
    except BaseException:
        partial_path.unlink(missing_ok=True)  # never leave a half file behind
        raise

    partial_path.replace(output_path)
    print(f"Downloaded {rows_written:,} rows to {output_path}")
    print(f"Columns ({len(columns)}): {', '.join(columns)}")
    return output_path


def main() -> None:
    """With no arguments, list the snapshots on the portal.

    With months (e.g. `2026-05 2026-06`) or `all`, download those snapshots.
    """
    snapshots = find_snapshot_datasets()
    requested = sys.argv[1:]
    if not requested:
        for snapshot in snapshots:
            print(
                f"{snapshot.snapshot_month:%Y-%m}  {snapshot.dataset_id}  {snapshot.name}"
            )
        return

    by_month = {f"{s.snapshot_month:%Y-%m}": s for s in snapshots}
    months = list(by_month) if requested == ["all"] else requested
    unknown = [month for month in months if month not in by_month]
    if unknown:
        raise SystemExit(f"Not on the portal: {unknown}. Available: {list(by_month)}")
    for month in months:
        download_snapshot(by_month[month])


if __name__ == "__main__":
    main()
