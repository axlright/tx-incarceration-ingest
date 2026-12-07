/*
Outputs the number of occurrences where tdcj_number was different after a missing gap month (true) and the number of occurrences where tdcj_number was the same after a missing gap month (false) displayed by the number of months since the sid_number was last seen.
*/

WITH
  lag AS (
    SELECT
      sid_number,
      tdcj_number,
      update_datetime,
      LAG(update_datetime)
        OVER (
          PARTITION BY sid_number
          ORDER BY update_datetime
        ) AS lag_update_datetime,
      LAG(tdcj_number)
        OVER (PARTITION BY sid_number ORDER BY update_datetime)
        AS lag_tdcj_number
    FROM
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
  ),
  lag_gaps AS (
    SELECT
      *,
      tdcj_number IS DISTINCT FROM lag_tdcj_number AS tdcj_number_changed,
      DATETIME_DIFF(update_datetime, lag_update_datetime, MONTH)
        AS months_since_last_seen
    FROM
      lag
    WHERE
      lag_update_datetime < DATETIME_SUB(update_datetime, INTERVAL 1 MONTH)
  )
SELECT
  months_since_last_seen,
  tdcj_number_changed,
  COUNT(*) AS gaps
FROM
  lag_gaps
GROUP BY
  months_since_last_seen,
  tdcj_number_changed
ORDER BY
  months_since_last_seen,
  tdcj_number_changed;

/*
Outputs
Row	months_since_last_seen	tdcj_number_changed	gaps
1	2	false	574
2	2	true	25
3	3	false	196
4	3	true	53
5	4	false	76
6	4	true	39
7	5	false	26
8	5	true	22
*/
