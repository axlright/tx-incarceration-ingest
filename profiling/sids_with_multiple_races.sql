/* Outputs a count of all sid_numbers that have more than one distinct race over the file_ids in the dataset. Note, null values for race would not be counted as a distinct value, but `race_values.sql` shows that null is not a value for race */

WITH sids_with_multiple_races AS (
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
  COUNT(*) AS sids
FROM
  sids_with_multiple_races;

/* Output results:
Row	sids
1	47
*/
