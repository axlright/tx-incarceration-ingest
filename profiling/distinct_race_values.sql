/*
Find the distinct values for race to confirm known_values in tdcj_high_value_dataset.yaml
*/

SELECT DISTINCT race AS distinct_race_values
FROM
  `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`;

/*
Outputs:
Row	distinct_race_values
1	U
2	B
3	W
4	H
5	A
6	I
7	O
*/
