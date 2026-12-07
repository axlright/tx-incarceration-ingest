/* Outputs a count of all sid_numbers that have more than one distinct gender over the file_ids in the dataset. Note, null values for gender would not be counted as a distinct value, but `gender_values.sql` shows that null is not a value for gender */

WITH sids_with_multiple_genders AS (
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
  COUNT(*) AS sids
FROM
  sids_with_multiple_genders;

/* Output results
Row	sids
1	4 */
