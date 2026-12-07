/* Outputs a count of all sid_numbers that have more than one distinct gender over the file_ids in the dataset. Note, null values for gender would not be counted as a distinct value, but `profiling/distinct_gender_values.sql` shows that null is not a value for gender */

WITH sid_number_multiple_gender AS (
  SELECT
    sid_number
  FROM
    `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
  GROUP BY
    sid_number
  HAVING
    COUNT(DISTINCT gender) > 1
)

SELECT
  COUNT(*) AS count_sid_number_multiple_gender
FROM
  sid_number_multiple_gender;

/* Outputs
Row	count_sid_number_multiple_gender
1	4 */
