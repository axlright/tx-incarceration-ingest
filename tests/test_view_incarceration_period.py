"""Run the incarceration_period view's SQL on fake rows and check the output.

The SQL runs in BigQuery, but against rows passed in as a query parameter
instead of the real raw table, so no real data is read and no table is created.

Run with: uv run --env-file .env pytest
"""

import csv
import os
import sys
from datetime import datetime
from pathlib import Path

import pytest
from google.cloud import bigquery

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src" / "ingest_views"))

from view_incarceration_period import (  # noqa: E402
    OUTPUT_COLUMNS,
    build_view_query,
)

FIXTURE_PATH = PROJECT_ROOT / "tests" / "fixtures" / "tdcj_high_value_dataset.csv"
EXPECTED_PATH = PROJECT_ROOT / "tests" / "expected" / "incarceration_period.csv"


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as csv_file:
        return list(csv.DictReader(csv_file))


def fixture_rows_parameter(rows: list[dict[str, str]]) -> bigquery.ArrayQueryParameter:
    """Turn fixture rows into an array of structs shaped like the raw table."""
    structs = [
        bigquery.StructQueryParameter(
            None,
            bigquery.ScalarQueryParameter("sid_number", "STRING", row["sid_number"]),
            bigquery.ScalarQueryParameter("tdcj_number", "STRING", row["tdcj_number"]),
            bigquery.ScalarQueryParameter(
                "current_facility", "STRING", row["current_facility"]
            ),
            bigquery.ScalarQueryParameter("county", "STRING", row["county"]),
            bigquery.ScalarQueryParameter(
                "update_datetime",
                "DATETIME",
                datetime.strptime(row["update_datetime"], "%Y-%m-%d"),
            ),
        )
        for row in rows
    ]
    return bigquery.ArrayQueryParameter("raw_rows", "STRUCT", structs)


def as_csv_text(value: object) -> str:
    """Format a query result value the way the expected CSV writes it."""
    if value is None:
        return ""  # NULL is an empty cell
    return str(value)  # dates print as YYYY-MM-DD


@pytest.mark.skipif(
    not os.environ.get("GCP_PROJECT_ID"), reason="needs BigQuery settings from .env"
)
def test_incarceration_periods_match_expected() -> None:
    client = bigquery.Client(
        project=os.environ["GCP_PROJECT_ID"], location=os.environ.get("BQ_LOCATION")
    )
    query = build_view_query(raw_table="UNNEST(@raw_rows)")
    job_config = bigquery.QueryJobConfig(
        query_parameters=[fixture_rows_parameter(read_csv(FIXTURE_PATH))]
    )
    result = client.query(query, job_config=job_config).result()

    actual = [
        {column: as_csv_text(row[column]) for column in OUTPUT_COLUMNS}
        for row in result
    ]
    expected = read_csv(EXPECTED_PATH)

    def by_external_id(row: dict[str, str]) -> str:
        return row["external_id"]

    assert sorted(actual, key=by_external_id) == sorted(expected, key=by_external_id)
