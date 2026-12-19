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
1	1	28835
2	2	213

Total number of disappearances is 29,261
(28835 * 1) = 28,835
+ (213 * 2 ) = 426
= 29,261

Total number of distinct people disappeared is 29,048
28835 + 213 = 29,048
*/
