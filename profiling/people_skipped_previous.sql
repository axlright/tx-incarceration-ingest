/*
Outputs a count of rows of sid_numbers that were skipped in one or more previous months.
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
  COUNT(*) AS count_skipped_previous
FROM
  lag_lead
WHERE
    lag_update_datetime < DATETIME_SUB(update_datetime, INTERVAL 1 MONTH);

/*
Outputs:
Row	count_skipped_previous
1	1011
*/
