/*
Outputs the number of times that people have disappeared and a count of how many people have disappeared each number of times.
*/

WITH
  lead AS (
    SELECT
      sid_number,
      update_datetime,
      LEAD(update_datetime)
        OVER (
          PARTITION BY sid_number
          ORDER BY update_datetime
        ) AS lead_update_datetime,
      MAX(update_datetime) OVER () AS max_update_datetime
    FROM
      `tx-incarceration-ingest.us_tx_raw_data.tdcj_high_value_dataset`
  ),
  disappearances_per_person AS (
    SELECT
      sid_number,
      COUNT(*) AS times_disappeared
    FROM
      lead
    WHERE
      lead_update_datetime
        IS DISTINCT FROM DATETIME_ADD(update_datetime, INTERVAL 1 MONTH)
      AND update_datetime IS DISTINCT FROM max_update_datetime
    GROUP BY
      sid_number
  )
SELECT
  times_disappeared,
  COUNT(*) AS people
FROM
  disappearances_per_person
GROUP BY
  times_disappeared
ORDER BY
  times_disappeared;

/*
Outputs:
Row	times_disappeared	people
1	1	24678
2	2	150

Total number of disappearances is 24,978
(24678 * 1) = 24,678
+ (150 * 2 ) = 300
= 24,978

Total number of distinct people disappeared is 24,828
24,678 + 150 = 24,828
*/
