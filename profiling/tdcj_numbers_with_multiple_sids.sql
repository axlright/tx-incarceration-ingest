/*
Outputs the number of tdcj_numbers with multiple sid_numbers. Functional because there are no null values of tdcj_number.
*/

WITH
  tdcj_sid AS (
    SELECT
      tdcj_number,
      COUNT(DISTINCT sid_number) AS distinct_sids
    FROM
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
    GROUP BY
      tdcj_number
  )
SELECT
  COUNTIF(distinct_sids > 1)
    AS tdcj_numbers
FROM
  tdcj_sid;

/*
Output results:
Row	tdcj_numbers
1	4
*/
