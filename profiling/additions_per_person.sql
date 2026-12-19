/*
Outputs the number of times that people have been added and a count of how many people have been added each number of times.
*/

WITH
  lag AS (
    SELECT
      sid_number,
      update_datetime,
      LAG(update_datetime)
        OVER (
          PARTITION BY sid_number
          ORDER BY update_datetime
        ) AS lag_update_datetime,
      MIN(update_datetime) OVER () AS min_update_datetime
    FROM
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
  ),
  additions_per_person AS (
    SELECT
      sid_number,
      COUNT(*) AS times_added
    FROM
      lag
    WHERE
      lag_update_datetime
        IS DISTINCT FROM DATETIME_SUB(update_datetime, INTERVAL 1 MONTH)
      AND update_datetime IS DISTINCT FROM min_update_datetime
    GROUP BY
      sid_number
  )
SELECT
  times_added,
  COUNT(*) AS people
FROM
  additions_per_person
GROUP BY
  times_added
ORDER BY
  times_added;

/*
Outputs:
Row	times_added	people
1	1	30184
2	2	254
3	3	1

Total number of additions is 30,695
(30184 * 1) = 30,184
+ (254 * 2 ) = 508
+ (1 * 3) = 3
= 30,695

Total number of distinct people added is 30,439
30,184 + 254 + 1 = 30,439
*/
