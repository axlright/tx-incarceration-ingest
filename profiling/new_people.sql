/*
Generalized count of people in a given month's snapshot who are new compared to the previous month's snapshot. The first month is NULL as there is no previous month's snapshot to compare against. Assumes no month is missing between snapshots.
*/

SELECT
    this_month.file_id,
    CASE
        WHEN this_month.update_datetime != (
            SELECT MIN(update_datetime)
            FROM `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
        )
        THEN COUNT(*)
        ELSE NULL
    END AS new_people
FROM
    `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset` AS this_month
LEFT JOIN
    `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset` AS previous_month
    ON this_month.sid_number = previous_month.sid_number
    AND previous_month.update_datetime = DATETIME_SUB(this_month.update_datetime, INTERVAL 1 MONTH)
WHERE
    previous_month.sid_number IS NULL
GROUP BY
    this_month.file_id,
    this_month.update_datetime
ORDER BY
    this_month.file_id;

/*
Outputs
Row	file_id	new_people
1	202605	null
2	202606	5471
3	202607	5548
4	202608	5264
5	202609	5165
6	202610	4866
*/
