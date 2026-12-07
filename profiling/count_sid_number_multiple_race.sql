/* Outputs a count of all sid_numbers that have more than one distinct race over the file_ids in the dataset. Note, null values for race would not be counted as a distinct value, but `profiling/distinct_race_values.sql` shows that null is not a value for race */

WITH sid_number_multiple_race AS (
  SELECT
    sid_number
  FROM
    `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
  GROUP BY
    sid_number
  HAVING
    COUNT(DISTINCT race) > 1
)

SELECT
  COUNT(*) AS count_sid_number_multiple_race
FROM
  sid_number_multiple_race;

/* Outputs
Row	count_sid_number_multiple_race
1	47
*/
