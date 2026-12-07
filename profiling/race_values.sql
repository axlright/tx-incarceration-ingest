/*
Find the distinct values for race to confirm known_values in tdcj_high_value_dataset.yaml
*/

SELECT DISTINCT race
FROM
  `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`;

/*
Output results:
Row	race
1	B
2	U
3	I
4	W
5	H
6	A
7	O
*/
