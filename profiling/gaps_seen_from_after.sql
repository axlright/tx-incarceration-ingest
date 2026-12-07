/*
Outputs a count of gaps, seen from the row after each gap: a person whose previous appearance is more than one month earlier (missing from one or more previous snapshots, then back). Matches gaps_seen_from_before.sql, since each gap has one row on each side.
*/

WITH
  lag_lead AS (
    SELECT
      file_id,
      sid_number,
      update_datetime,
      LAG(update_datetime)
        OVER (
          PARTITION BY sid_number
          ORDER BY update_datetime
        ) AS lag_update_datetime,
      LEAD(update_datetime)
        OVER (
          PARTITION BY sid_number
          ORDER BY update_datetime
        ) AS lead_update_datetime,
      MIN(update_datetime) OVER () AS min_update_datetime,
      MAX(update_datetime) OVER () AS max_update_datetime
    FROM
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
  )
SELECT
  COUNT(*) AS gaps
FROM
  lag_lead
WHERE
    lag_update_datetime < DATETIME_SUB(update_datetime, INTERVAL 1 MONTH);

/*
Output results:
Row	gaps
1	1011
*/
