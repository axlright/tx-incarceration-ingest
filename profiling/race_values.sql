/*
Find the distinct values for race to confirm known_values in tdcj_high_value_dataset.yaml
*/

SELECT DISTINCT race
FROM
  `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`;

/*
Output results:
Row	race
1	U
2	W
3	B
4	I
5	H
6	O
7	A
*/
