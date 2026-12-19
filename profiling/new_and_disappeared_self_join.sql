/*
Outputs a total count of disappeared and new people for each file_id using self-joins
*/

WITH
  new_per_month AS (
    SELECT
      this_month.file_id,
      CASE
        WHEN
          this_month.update_datetime
          != (
            SELECT MIN(update_datetime)
            FROM
              `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
          )
          THEN COUNT(*)
        ELSE NULL
        END AS new_people
    FROM
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
        AS this_month
    LEFT JOIN
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
        AS previous_month
      ON
        this_month.sid_number = previous_month.sid_number
        AND previous_month.update_datetime
          = DATETIME_SUB(this_month.update_datetime, INTERVAL 1 MONTH)
    WHERE
      previous_month.sid_number IS NULL
    GROUP BY
      this_month.file_id,
      this_month.update_datetime
  ),
  disappeared_per_month AS (
    SELECT
      this_month.file_id,
      CASE
        WHEN
          this_month.update_datetime
          != (
            SELECT MAX(update_datetime)
            FROM
              `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
          )
          THEN COUNT(*)
        ELSE NULL
        END AS disappeared_people
    FROM
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
        AS this_month
    LEFT JOIN
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
        AS next_month
      ON
        this_month.sid_number = next_month.sid_number
        AND next_month.update_datetime
          = DATETIME_ADD(this_month.update_datetime, INTERVAL 1 MONTH)
    WHERE
      next_month.sid_number IS NULL
    GROUP BY
      this_month.file_id,
      this_month.update_datetime
  )
SELECT
  new_per_month.file_id,
  new_per_month.new_people,
  disappeared_per_month.disappeared_people
FROM
  new_per_month
INNER JOIN
  disappeared_per_month
  ON new_per_month.file_id = disappeared_per_month.file_id
ORDER BY
  new_per_month.file_id;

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
