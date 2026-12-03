/*
Find the distinct values for gender to confirm known_values in tdcj_high_value_dataset.yaml
*/

SELECT DISTINCT gender AS distinct_gender_values
FROM
  `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`;

/*
Outputs:
Row	distinct_gender_values
1	M
2	F
*/
