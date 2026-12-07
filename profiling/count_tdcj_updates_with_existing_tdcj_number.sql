/*
Outputs a count of the number of sid_numbers that have changed tdcj_numbers more times than the distinct number of tdcj_numbers associated with that sid_number, showing a re-use of an existing tdcj_number. Functional because there are no null values of tdcj_number.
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
  updated_tdcj_numbers AS (
    SELECT
      *,
      tdcj_number IS DISTINCT FROM lag_tdcj_number AS updated_tdcj_number
    FROM
      lag
  ),
  tdcj_updates_with_existing_tdcj_number AS (
    SELECT
      sid_number,
      COUNT(DISTINCT tdcj_number) AS distinct_tdcj_numbers,
      COUNTIF(updated_tdcj_number) AS tdcj_number_updates
    FROM
      updated_tdcj_numbers
    GROUP BY
      sid_number
    HAVING
      COUNTIF(updated_tdcj_number) > COUNT(DISTINCT tdcj_number)
  )
SELECT
  COUNT(*) AS count_tdcj_updates_with_existing_tdcj_number
FROM
  tdcj_updates_with_existing_tdcj_number;

/*
Outputs:
Row	count_tdcj_updates_with_existing_tdcj_number
1	5
*/
