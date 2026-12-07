/*
Find the distinct text values for sentence_years to confirm known_values in tdcj_high_value_dataset.yaml
*/

SELECT DISTINCT sentence_years
FROM
  `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
WHERE NOT REGEXP_CONTAINS(sentence_years, r'^[+-]?(\d+(\.\d*)?|\.\d+)$');

/*
Output results:
Row	sentence_years
1	Death
2	Life
3	LWOP
4	Capital Life
*/
