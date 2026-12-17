"""Ingest view: one row per incarceration period, rebuilt from monthly snapshots.

A period is a continuous stretch of time a person spends in one TDCJ facility
under one tdcj_number. The snapshots only say who is present each month, so:

  - A new period starts on any row whose tdcj_number or facility differs from
    the same person's previous snapshot. A new tdcj_number means a new
    incarceration; a new facility with the same number is a transfer.
  - Missing months alone don't end a period. A person who comes back with the
    same tdcj_number and facility stays in the same period, which runs through
    the missing months.
  - Dates are the 1st of the snapshot month, so they are accurate only to the
    month. admission_date is NULL for people already present in the first
    snapshot (their real admission date is unknown), and end_date_exclusive is
    NULL for periods still open in the last snapshot.
  - admission_reason and release_reason use values from Recidiviz's
    StateIncarcerationPeriod enums. Each is worked out on the row where the
    period starts or ends, from the same columns that flag the start or end.
    They tell transfers apart from real admissions and releases. The
    snapshots never say what kind of release it was, so every real release is
    EXTERNAL_UNKNOWN.
  - end_date_exclusive follows from release_reason: a transfer ends when the
    next period starts; a release ends on the 1st of the month after the
    person was last seen.

Run with: uv run --env-file .env python src/ingest_views/view_incarceration_period.py
"""

import os

from google.cloud import bigquery

VIEW_NAME = "incarceration_period"
RAW_FILE_TAG = "tdcj_high_value_dataset"

# Output columns, in order. Tests compare against these names.
OUTPUT_COLUMNS = [
    "state_code",
    "external_id",
    "sid_number",
    "tdcj_number",
    "admission_date",
    "end_date_exclusive",
    "facility",
    "conviction_county",
    "admission_reason",
    "release_reason",
]

# {raw_table} is the raw snapshot table, e.g.
# `my-project.us_tx_raw_data.tdcj_high_value_dataset`. Tests swap in fake rows.
VIEW_QUERY_TEMPLATE = """
WITH
  snapshot_rows AS (
    SELECT
      sid_number,
      tdcj_number,
      current_facility,
      county,
      update_datetime,
      LAG(tdcj_number)
        OVER (PARTITION BY sid_number ORDER BY update_datetime)
        AS previous_tdcj_number,
      LAG(current_facility)
        OVER (PARTITION BY sid_number ORDER BY update_datetime)
        AS previous_facility,
      LEAD(tdcj_number)
        OVER (PARTITION BY sid_number ORDER BY update_datetime)
        AS next_tdcj_number,
      LEAD(current_facility)
        OVER (PARTITION BY sid_number ORDER BY update_datetime)
        AS next_facility,
      LEAD(update_datetime)
        OVER (PARTITION BY sid_number ORDER BY update_datetime)
        AS next_update_datetime,
      MIN(update_datetime) OVER () AS first_snapshot,
      MAX(update_datetime) OVER () AS last_snapshot
    FROM
      {raw_table}
  ),
  flagged_rows AS (
    SELECT
      *,
      tdcj_number IS DISTINCT FROM previous_tdcj_number
        OR current_facility IS DISTINCT FROM previous_facility
        AS starts_period,
      tdcj_number IS DISTINCT FROM next_tdcj_number
        OR current_facility IS DISTINCT FROM next_facility
        AS ends_period,
      -- Why did the period start? Applicable when starts_period = true
      CASE
        -- Already there when the data starts
        WHEN previous_tdcj_number IS NULL
          AND update_datetime = first_snapshot
          THEN 'EXTERNAL_UNKNOWN'
        -- First time seen
        WHEN previous_tdcj_number IS NULL
          AND update_datetime IS DISTINCT FROM first_snapshot
          THEN 'NEW_ADMISSION'
        -- New TDCJ number
        WHEN tdcj_number IS DISTINCT FROM previous_tdcj_number
          THEN 'NEW_ADMISSION'
        -- Moved facilities
        WHEN tdcj_number = previous_tdcj_number
          AND current_facility IS DISTINCT FROM previous_facility
          THEN 'TRANSFER'
      END AS admission_reason,
      -- Why did the period end? Applicable when ends_period = true
      CASE
        -- Still there when the data ends
        WHEN next_tdcj_number IS NULL
          AND update_datetime = last_snapshot
          THEN NULL
        -- Never seen again
        WHEN next_tdcj_number IS NULL
          AND update_datetime IS DISTINCT FROM last_snapshot
          THEN 'EXTERNAL_UNKNOWN'
        -- Next period has new TDCJ number
        WHEN tdcj_number IS DISTINCT FROM next_tdcj_number
          THEN 'EXTERNAL_UNKNOWN'
        -- Moved facilities
        WHEN tdcj_number = next_tdcj_number
          AND current_facility IS DISTINCT FROM next_facility
          THEN 'TRANSFER'
      END AS release_reason
    FROM
      snapshot_rows
  ),
  numbered_rows AS (
    SELECT
      *,
      COUNTIF(starts_period)
        OVER (PARTITION BY sid_number ORDER BY update_datetime)
        AS period_number
    FROM
      flagged_rows
  ),
  period_rows AS (
    SELECT
      *,
      FIRST_VALUE(update_datetime)
        OVER (
          PARTITION BY sid_number, period_number
          ORDER BY update_datetime
        ) AS period_first_month,
      FIRST_VALUE(admission_reason)
        OVER (
          PARTITION BY sid_number, period_number
          ORDER BY update_datetime
        ) AS period_admission_reason
    FROM
      numbered_rows
  )
SELECT
  'US_TX' AS state_code,
  CONCAT(sid_number, '-', CAST(period_number AS STRING)) AS external_id,
  sid_number,
  tdcj_number,
  CASE
    -- Present in the first snapshot. Real admission date (and reason) is unknown.
    WHEN period_first_month = first_snapshot THEN NULL
    -- New admission or transfer.
    ELSE DATE(period_first_month)
  END AS admission_date,
  CASE
    -- Still there when the data ends: the period is open.
    -- Works because final WHERE ends_period = true only keeps last rows
    WHEN release_reason IS NULL THEN NULL
    -- Moved facilities: ends when the next period starts, even after
    -- missing months, so the stay has no hole.
    WHEN release_reason = 'TRANSFER' THEN DATE(next_update_datetime)
    -- Released (never seen again, or back with a new tdcj_number):
    -- last seen this month, so gone by the 1st of next month.
    ELSE DATE(DATETIME_ADD(update_datetime, INTERVAL 1 MONTH))
  END AS end_date_exclusive,
  current_facility AS facility,
  -- County of conviction as of the period's last month, closest to the release.
  county AS conviction_county,
  period_admission_reason AS admission_reason,
  release_reason
FROM
  period_rows
WHERE
  ends_period
"""


def build_view_query(raw_table: str) -> str:
    """Return the view's SQL, reading snapshot rows from raw_table."""
    return VIEW_QUERY_TEMPLATE.format(raw_table=raw_table)


def require_env(name: str) -> str:
    """Return a setting from the environment, or stop with a clear message."""
    value = os.environ.get(name)
    if not value:
        raise SystemExit(
            f"Missing setting {name}. Run with: "
            "uv run --env-file .env python src/ingest_views/view_incarceration_period.py"
        )
    return value


def main() -> None:
    project_id = require_env("GCP_PROJECT_ID")
    location = require_env("BQ_LOCATION")
    raw_dataset = require_env("RAW_DATASET")
    views_dataset = require_env("INGEST_VIEWS_DATASET")

    client = bigquery.Client(project=project_id, location=location)
    dataset = bigquery.Dataset(f"{project_id}.{views_dataset}")
    dataset.location = location
    client.create_dataset(dataset, exists_ok=True)

    raw_table = f"`{project_id}.{raw_dataset}.{RAW_FILE_TAG}`"
    view_id = f"{project_id}.{views_dataset}.{VIEW_NAME}"
    client.query(
        f"CREATE OR REPLACE VIEW `{view_id}` AS {build_view_query(raw_table)}"
    ).result()
    print(f"Created or replaced view {view_id}")


if __name__ == "__main__":
    main()
