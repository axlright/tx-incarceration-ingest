/*
Find the number of distinct sid_number rows in each file_id
*/

SELECT
    file_id,
    COUNT(DISTINCT sid_number) AS distinct_sids
FROM
    `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
GROUP BY file_id
ORDER BY file_id;

/*
Output results:
Row	file_id	distinct_sids
1	202605	143018
2	202606	143379
3	202607	143780
4	202608	144466
5	202609	144604
6	202610	144354
7	202611	144452
*/
