"""Discover and download TDCJ "High Value Dataset" monthly snapshots.

The snapshots are published on the Texas open data portal (data.texas.gov),
which runs on Socrata. Each month is a separate dataset with its own short ID
(e.g. "6nih-2xfd" for May 2026), so we look the IDs up with Socrata's catalog
search instead of hardcoding them. TDCJ only keeps about six months online;
older IDs return 404.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime

import requests

# Socrata's Discovery API: a search over every dataset on the portal.
CATALOG_URL = "https://api.us.socrata.com/api/catalog/v1"
PORTAL_DOMAIN = "data.texas.gov"
SEARCH_TERM = "High Value Dataset"

# The search also returns loose matches (e.g. "Texas Regional Economic
# Snapshots"), so keep only names shaped exactly like this.
# Example match: "High Value Dataset: May 2026" -> ("May", "2026")
SNAPSHOT_NAME_PATTERN = re.compile(r"^High Value Dataset: ([A-Za-z]+) (\d{4})$")

# Identify ourselves politely to the API without personal details.
REQUEST_HEADERS = {"User-Agent": "tx-incarceration-ingest"}
REQUEST_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class SnapshotDataset:
    """One monthly snapshot dataset on the portal."""

    dataset_id: str  # Socrata ID, e.g. "6nih-2xfd"
    name: str  # e.g. "High Value Dataset: May 2026"
    snapshot_month: date  # first day of the month, e.g. 2026-05-01


def find_snapshot_datasets() -> list[SnapshotDataset]:
    """Search the portal catalog and return the monthly snapshots, oldest first.

    Raises ValueError if two datasets claim the same month, because we'd need
    to look at that by hand rather than silently pick one.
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


def main() -> None:
    for snapshot in find_snapshot_datasets():
        print(
            f"{snapshot.snapshot_month:%Y-%m}  {snapshot.dataset_id}  {snapshot.name}"
        )


if __name__ == "__main__":
    main()
