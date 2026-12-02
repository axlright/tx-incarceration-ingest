"""Load downloaded TDCJ snapshots into one BigQuery raw table.

Every monthly CSV goes into the same table, with two added columns:
  - file_id: the snapshot month as a number, e.g. 202605
  - update_datetime: the snapshot month as a DATETIME, e.g. 2026-05-01 00:00:00
so every snapshot is kept side by side and history is never overwritten.

Source columns are stored as STRING, exactly as received. Dates and numbers
are parsed later, in the ingest views.

Run with: uv run --env-file .env python src/load_raw.py
"""

import csv
import io
import os
from datetime import datetime
from pathlib import Path

import yaml
from google.cloud import bigquery

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FILE_TAG = "tdcj_high_value_dataset"
CONFIG_PATH = PROJECT_ROOT / "config" / "raw_data" / f"{FILE_TAG}.yaml"
DATA_DIR = PROJECT_ROOT / "data" / FILE_TAG

FILE_ID_COLUMN = "file_id"
UPDATE_DATETIME_COLUMN = "update_datetime"


def require_env(name: str) -> str:
    """Return a setting from the environment, or stop with a clear message."""
    value = os.environ.get(name)
    if not value:
        raise SystemExit(
            f"Missing setting {name}. Run with: "
            "uv run --env-file .env python src/load_raw.py"
        )
    return value


def read_config_columns(config_path: Path) -> list[str]:
    """Return the column names listed in the raw data config, in order."""
    with open(config_path, encoding="utf-8") as config_file:
        config = yaml.safe_load(config_file)
    return [column["name"] for column in config["columns"]]


def build_schema(columns: list[str]) -> list[bigquery.SchemaField]:
    """Every source column as STRING, then the two snapshot columns."""
    return [bigquery.SchemaField(column, "STRING") for column in columns] + [
        bigquery.SchemaField(FILE_ID_COLUMN, "INTEGER", mode="REQUIRED"),
        bigquery.SchemaField(UPDATE_DATETIME_COLUMN, "DATETIME", mode="REQUIRED"),
    ]


def build_load_file(
    csv_path: Path, columns: list[str], file_id: int, update_datetime: datetime
) -> tuple[io.BytesIO, int]:
    """Copy a snapshot CSV in memory, adding the two snapshot columns.

    Returns the new file (without a header row) and its number of data rows.
    Raises ValueError if the CSV's columns don't match the raw data config.
    """
    output = io.StringIO()
    writer = csv.writer(output)
    row_count = 0
    with open(csv_path, newline="", encoding="utf-8") as snapshot_file:
        reader = csv.reader(snapshot_file)
        header = next(reader)
        if header != columns:
            raise ValueError(f"{csv_path.name} columns don't match config: {header}")
        for row in reader:
            writer.writerow(row + [file_id, update_datetime.isoformat(sep=" ")])
            row_count += 1
    return io.BytesIO(output.getvalue().encode("utf-8")), row_count


def count_loaded_rows(client: bigquery.Client, table_id: str, file_id: int) -> int:
    """Count the rows already in the table for one snapshot."""
    # file_id is passed as a query parameter, not pasted into the SQL text.
    query = f"SELECT COUNT(*) AS row_count FROM `{table_id}` WHERE {FILE_ID_COLUMN} = @file_id"
    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("file_id", "INT64", file_id)]
    )
    result = client.query(query, job_config=job_config).result()
    return int(next(iter(result))["row_count"])


def main() -> None:
    project_id = require_env("GCP_PROJECT_ID")
    location = require_env("BQ_LOCATION")
    raw_dataset = require_env("RAW_DATASET")

    client = bigquery.Client(project=project_id, location=location)
    columns = read_config_columns(CONFIG_PATH)
    schema = build_schema(columns)
    table_id = f"{project_id}.{raw_dataset}.{FILE_TAG}"

    # Create the dataset and table the first time; leave them alone after that.
    dataset = bigquery.Dataset(f"{project_id}.{raw_dataset}")
    dataset.location = location
    client.create_dataset(dataset, exists_ok=True)
    client.create_table(bigquery.Table(table_id, schema=schema), exists_ok=True)

    csv_paths = sorted(DATA_DIR.glob("*.csv"))
    if not csv_paths:
        raise SystemExit(f"No CSVs in {DATA_DIR}. Run src/download.py first.")

    for csv_path in csv_paths:
        update_datetime = datetime.strptime(csv_path.stem, "%Y-%m")  # "2026-05"
        file_id = int(f"{update_datetime:%Y%m}")  # 202605

        if count_loaded_rows(client, table_id, file_id) > 0:
            print(f"{csv_path.name}: already loaded as file_id {file_id}, skipping")
            continue

        load_file, row_count = build_load_file(
            csv_path, columns, file_id, update_datetime
        )
        job_config = bigquery.LoadJobConfig(
            schema=schema,
            source_format=bigquery.SourceFormat.CSV,
            write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
            allow_quoted_newlines=True,  # a quoted text value may contain a line break
        )
        # A load job is atomic: either every row lands or none do.
        client.load_table_from_file(load_file, table_id, job_config=job_config).result()

        loaded = count_loaded_rows(client, table_id, file_id)
        if loaded != row_count:
            raise ValueError(
                f"{csv_path.name}: CSV has {row_count} rows, table has {loaded}"
            )
        print(f"{csv_path.name}: loaded {loaded:,} rows as file_id {file_id}")


if __name__ == "__main__":
    main()
