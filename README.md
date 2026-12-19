# tx-incarceration-ingest

A small state data ingest pipeline for Texas prison data, modeled on the stages of
[Recidiviz's pulse-data](https://github.com/Recidiviz/pulse-data) ingest pipeline:
raw data configs, raw tables that keep every file received, ingest views and external
validation.

The source is the Texas Department of Criminal Justice (TDCJ) "High Value Dataset", a
monthly snapshot of everyone in TDCJ custody published on the Texas open data portal
([data.texas.gov](https://data.texas.gov)). Each snapshot says who is in prison that month,
but not who was admitted or released. The goal of the pipeline is to rebuild
incarceration periods (admission, release, facility) from those snapshots, and to check
the result against TDCJ's own published release counts.

Python, SQL and BigQuery.

## Status

| Stage | What it does | Status |
|---|---|---|
| Raw data config | [`config/raw_data/tdcj_high_value_dataset.yaml`](config/raw_data/tdcj_high_value_dataset.yaml) describes the source: columns, types, PII flags, primary key, known values, update cadence | Done |
| Download | [`src/download.py`](src/download.py) finds the monthly snapshots through the portal's catalog API and downloads them, never requesting the `name` column | Done |
| Load | [`src/load_raw.py`](src/load_raw.py) appends every snapshot to one BigQuery raw table, tagged with `file_id` and `update_datetime` so history is never overwritten | Done |
| Profiling | [`profiling/`](profiling/) holds the SQL used to discover and test assumptions about the data before building views | Done for incarceration periods |
| Ingest views | `person` and `incarceration_period` views in BigQuery | In progress: design decided, incarceration_period built, tested and checked against the real data; person next |
| Validation | Compare derived monthly releases with TDCJ's published releases dataset | Planned |
| Tests | Fake fixture rows and expected outputs for each view, run with pytest | Done for `incarceration_period` |

Seven snapshots are loaded (May - November 2026), about 143,000–145,000 people each.

## What the profiling found

All results are aggregate counts across the seven snapshots.

**`sid_number` is the primary key.** It is unique and never NULL in every snapshot
([`duplicate_sids_per_file_id.sql`](profiling/duplicate_sids_per_file_id.sql)), so
each row is one person, and the offense columns describe a single offense per person.

**Admissions and releases can be inferred, and they balance.** Comparing each snapshot with
the one before and after gives people who appear (new) and people who disappear. Two
independent methods, a self-join and `LAG`/`LEAD` window functions, give identical results
([`new_and_disappeared_self_join.sql`](profiling/new_and_disappeared_self_join.sql),
[`new_and_disappeared_lag_lead.sql`](profiling/new_and_disappeared_lag_lead.sql)):

| Snapshot | New since last month | Gone by next month |
|---|---|---|
| 2026-05 | (no earlier snapshot) | 5,110 |
| 2026-06 | 5,471 | 5,147 |
| 2026-07 | 5,548 | 4,578 |
| 2026-08 | 5,264 | 5,027 |
| 2026-09 | 5,165 | 5,116 |
| 2026-10 | 4,866 | 4,283 |
| 2026-11 | 4,381 | (no later snapshot) |

For every month, previous total + new − gone = current total, which checks both queries
against row counts they didn't produce.

**People leave and come back.** 1,368 times, a person is missing from one or more snapshots
and then reappears ([`gaps_seen_from_after.sql`](profiling/gaps_seen_from_after.sql)).
Whether that is one incarceration or two is answered by `tdcj_number`, which TDCJ assigns
anew for each incarceration
([`tdcj_number_changes_across_gaps.sql`](profiling/tdcj_number_changes_across_gaps.sql)):

| Months since last seen | Same `tdcj_number` | New `tdcj_number` |
|---|---|---|
| 2 | 681 | 31 |
| 3 | 273 | 70 |
| 4 | 113 | 65 |
| 5 | 48 | 44 |
| 6 | 19 | 24 |

Short gaps almost always keep the same number (a temporary absence, or a record missing
from one snapshot). Longer gaps increasingly mean a new incarceration.

**`tdcj_number` alone can't identify a period.** 7 numbers belong to more than one person
([`tdcj_numbers_with_multiple_sids.sql`](profiling/tdcj_numbers_with_multiple_sids.sql)),
and 9 people return to a number they had earlier, A → B → A
([`sids_reusing_tdcj_numbers.sql`](profiling/sids_reusing_tdcj_numbers.sql)).
Grouping by `(sid_number, tdcj_number)` would merge those into overlapping periods.

**Some "stable" attributes change.** 4 people have more than one recorded gender across
snapshots and 58 have more than one race, so the `person` view needs an explicit rule for
conflicts.

## Design for `incarceration_period`

Shaped like Recidiviz's `StateIncarcerationPeriod`, one row per period:

- A new period starts whenever a person's `tdcj_number` or facility differs from their
  previous snapshot (a gaps-and-islands query: a running count of changes per person
  numbers the periods). A person missing from one or more snapshots stays in the same
  period if they come back with the same `tdcj_number` and facility; the period runs
  through the missing months.
- `admission_date` is the first month seen. `end_date_exclusive` is the first month the
  person is no longer in the period: the month after they were last seen or, after a
  transfer, the month the next period starts, even across a gap. Monthly snapshots bound
  both dates only to a month.
- People already present in the first snapshot have an unknown admission date (NULL), and
  periods still open in the last snapshot have a NULL `end_date_exclusive`.
- `admission_reason` and `release_reason` tell transfers apart from real admissions and releases.
- Every view outputs `state_code = 'US_TX'`.

## Checks of `incarceration_period` against the real data

The view produces 243,888 periods for 172,345 people. Each period's admission and release
reason was counted by the situation that produced it:

| Reason | Situation | Periods |
|---|---|---|
| Admission `EXTERNAL_UNKNOWN` | already present in the first snapshot | 143,018 |
| Admission `NEW_ADMISSION` | first time seen | 29,327 |
| Admission `NEW_ADMISSION` | new `tdcj_number` | 812 |
| Admission `TRANSFER` | same `tdcj_number`, new facility | 70,731 |
| Release NULL (open) | still present in the last snapshot | 144,452 |
| Release `EXTERNAL_UNKNOWN` | never seen again | 27,893 |
| Release `EXTERNAL_UNKNOWN` | next seen with a new `tdcj_number` | 812 |
| Release `TRANSFER` | same `tdcj_number`, new facility | 70,731 |

The counts check each other:

- Every period matched one of the situations; none was left without a reason.
- Transfers (70,731) and new-number changes (812) match on both sides, because each one
  ends one period and starts the next.
- 143,018 and 144,452 are the populations of the first and last snapshots.
- 143,018 + 29,327 = 144,452 + 27,893 = 172,345, the number of distinct people: each
  person is first seen once and last seen once.

Comparing each period with the same person's previous period:

- 0 periods start before the previous one ends (no overlaps).
- 0 periods follow a period that is still open.
- 0 transfers leave a gap: after a transfer, `admission_date` always equals the previous
  period's `end_date_exclusive`.

## Data and privacy

The data is public, but it describes real people, so the pipeline treats it as sensitive:

- People's names are never downloaded. The download requests every column except `name`.
- Row-level data stays out of the repository. `data/` is gitignored, and committed results
  are aggregate counts only.
- Identifier columns (`sid_number`, `tdcj_number`, `case_number`) are marked as PII in the
  raw data config.
- Test fixtures use fake, hand-made rows, never rows copied from the real data.

## Running it

Requires Python 3.12, [uv](https://docs.astral.sh/uv/) and a Google Cloud project with
BigQuery.

```sh
uv sync
cp .env.example .env              # then set your project ID and dataset names
gcloud auth application-default login

uv run python src/download.py             # list the snapshots on the portal
uv run python src/download.py all         # download them to data/
uv run --env-file .env python src/load_raw.py
uv run --env-file .env python src/ingest_views/view_incarceration_period.py  # create the view
uv run --env-file .env pytest     # run the tests on fake rows
```

The portal keeps only about the six most recent months, so downloaded snapshots are kept
locally as well as in BigQuery. The profiling queries are written for the BigQuery console
and reference this project's own table names.

## Layout

```
config/raw_data/   raw data config (YAML) for each source file
src/download.py    find and download snapshots from data.texas.gov
src/load_raw.py    load snapshots into the BigQuery raw table
profiling/         SQL used to profile the raw data, with results in comments
src/ingest_views/  ingest views (in progress)
src/validation/    external accuracy checks (planned)
tests/             fixtures and expected outputs
```
