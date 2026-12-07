/*
Outputs the number of tdcj_numbers with multiple sid_numbers. Functional because there are no null values of tdcj_number.
*/

WITH
  tdcj_sid AS (
    SELECT
      tdcj_number,
      COUNT(DISTINCT sid_number) AS count_distinct_sid_number
    FROM
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
    GROUP BY
      tdcj_number
  )
SELECT
  COUNTIF(count_distinct_sid_number > 1)
    AS tdcj_numbers_with_multiple_sid_numbers
FROM
  tdcj_sid;

/*
Outputs:
Row	tdcj_numbers_with_multiple_sid_numbers
1	4
*/
