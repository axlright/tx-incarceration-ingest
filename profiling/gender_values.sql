/*
Find the distinct values for gender to confirm known_values in tdcj_high_value_dataset.yaml
*/

SELECT DISTINCT gender
FROM
  `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`;

/*
Output results:
Row	gender
1	M
2	F
*/
