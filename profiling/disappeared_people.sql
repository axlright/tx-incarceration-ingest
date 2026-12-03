/*
Generalized count of people in a given month's snapshot who are missing from the next month's snapshot. The final month is NULL as there is no later month's snapshot to compare against. Assumes no month is missing between snapshots.
*/

SELECT
    this_month.file_id,
    CASE
        WHEN this_month.update_datetime != (
            SELECT MAX(update_datetime)
            FROM `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
        )
        THEN COUNT(*)
        ELSE NULL
    END AS disappeared_people
FROM
    `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset` AS this_month
LEFT JOIN
    `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset` AS next_month
    ON this_month.sid_number = next_month.sid_number
    AND next_month.update_datetime = DATETIME_ADD(this_month.update_datetime, INTERVAL 1 MONTH)
WHERE
    next_month.sid_number IS NULL
GROUP BY
    this_month.file_id,
    this_month.update_datetime
ORDER BY
    this_month.file_id;

/*
Outputs
Row	file_id	disappeared_people
1	202605	5110
2	202606	5147
3	202607	4578
4	202608	5027
5	202609	5116
6	202610	null
*/
