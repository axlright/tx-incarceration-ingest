/*
Find the difference between the number of rows in each file_id and the number of distinct sid_number rows in each file_id to determine if sid_number rows are unique per file_id
*/

SELECT
    file_id,
    COUNT(*) - COUNT(DISTINCT sid_number) AS extra_rows_beyond_distinct_sids
FROM
    `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
GROUP BY file_id
ORDER BY file_id;

/*
Output results:
Row	file_id	count_non_unique_sid_number_rows
1	202605	0
2	202606	0
3	202607	0
4	202608	0
5	202609	0
6	202610	0
*/
