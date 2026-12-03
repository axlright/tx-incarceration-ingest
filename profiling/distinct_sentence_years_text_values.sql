/*
Find the distinct text values for sentence_years to confirm known_values in tdcj_high_value_dataset.yaml
*/

SELECT
 DISTINCT sentence_years AS distinct_sentence_years_text_values
FROM
  `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
WHERE NOT REGEXP_CONTAINS(sentence_years, r'^[+-]?(\d+(\.\d*)?|\.\d+)$');

/*
Outputs:
Row	distinct_sentence_years_text_values
1	Capital Life
2	Death
3	LWOP
4	Life
*/
