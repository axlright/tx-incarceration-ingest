/*
Find the number of rows in each file_id, should line up with number of rows uploaded
*/

SELECT
    file_id,
    COUNT(*) AS count_rows_per_file_id
FROM
    `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
GROUP BY file_id
ORDER BY file_id;

/*
Output results:
Row	file_id	count_rows_per_file_id
1	202605	143018
2	202606	143379
3	202607	143780
4	202608	144466
5	202609	144604
6	202610	144354
*/
