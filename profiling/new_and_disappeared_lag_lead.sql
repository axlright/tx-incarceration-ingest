/*
Outputs a total count of disappeared and new people for each file_id using LAG() and LEAD() window functions rather than self-joins
*/

WITH lag_lead AS (
    SELECT
        sid_number,
        file_id,
        update_datetime,
        LAG(update_datetime) OVER (
            PARTITION BY sid_number
            ORDER BY update_datetime
        ) AS lag_update_datetime,
        LEAD(update_datetime) OVER (
            PARTITION BY sid_number
            ORDER BY update_datetime
        ) AS lead_update_datetime,
        MIN(update_datetime) OVER() AS min_update_datetime,
        MAX(update_datetime) OVER() AS max_update_datetime
    FROM
        `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
)
SELECT
    file_id,
    CASE
        WHEN update_datetime <> min_update_datetime
        THEN
            COUNTIF(update_datetime IS DISTINCT FROM DATETIME_ADD(lag_update_datetime, INTERVAL 1 MONTH))
        ELSE NULL
    END AS new_people,
    CASE
        WHEN update_datetime <> max_update_datetime
        THEN
            COUNTIF(update_datetime IS DISTINCT FROM DATETIME_SUB(lead_update_datetime, INTERVAL 1 MONTH))
        ELSE NULL
    END AS disappeared_people
FROM
    lag_lead
GROUP BY
    file_id,
    update_datetime,
    min_update_datetime,
    max_update_datetime
ORDER BY
    file_id;

/*
Output results:
Row	file_id	new_people	disappeared_people
1	202605	null	5110
2	202606	5471	5147
3	202607	5548	4578
4	202608	5264	5027
5	202609	5165	5116
6	202610	4866	4283
7	202611	4381	null
*/
