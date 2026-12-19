# Profiling

SQL used to test assumptions about the raw TDCJ snapshot table before building ingest
views. Each file states the question in its header comment and records its output at the
bottom. Every result is an aggregate count.

The queries run in the BigQuery console against the raw table, which holds all seven
monthly snapshots (2026-05 to 2026-11) stacked, one `file_id` per month.

They are listed in the order the questions were investigated: each answer shaped the next
question.

## 1. Is `sid_number` the primary key?

| Query | Question | Result |
|---|---|---|
| [`rows_per_file_id.sql`](rows_per_file_id.sql) | How many rows are in each snapshot? Do they match the rows loaded? | 143,018 to 144,604 per month, matching the load |
| [`distinct_sids_per_file_id.sql`](distinct_sids_per_file_id.sql) | How many distinct people are in each snapshot? | Same as the row counts |
| [`duplicate_sids_per_file_id.sql`](duplicate_sids_per_file_id.sql) | How many rows are there beyond one per `sid_number`? | 0 in every month, so `sid_number` is unique and never NULL |

## 2. Do the documented code values match the data?

| Query | Question | Result |
|---|---|---|
| [`gender_values.sql`](gender_values.sql) | What values does `gender` take? | M, F |
| [`race_values.sql`](race_values.sql) | What values does `race` take? | W, H, B, I, A, O, U |
| [`sentence_years_text_values.sql`](sentence_years_text_values.sql) | Which `sentence_years` values aren't numbers? | Life, Capital Life, LWOP, Death |

All three match the known values in the raw data config, derived from initial discovery on an individual month's `file_id`.

## 3. Can admissions and releases be inferred from snapshots?

| Query | Question | Result |
|---|---|---|
| [`new_and_disappeared_self_join.sql`](new_and_disappeared_self_join.sql) | Per month, how many people are new since the previous snapshot, and how many are gone by the next? | 4,866 to 5,548 new and 4,578 to 5,147 gone per month |
| [`new_and_disappeared_lag_lead.sql`](new_and_disappeared_lag_lead.sql) | The same question with `LAG`/`LEAD` window functions instead of self-joins | Identical results from one scan of the table |

For every month, previous total + new − gone = current total. The first month has no "new"
count and the last has no "gone" count (NULL), because there is no snapshot to compare
against.

## 4. Do people leave and come back?

| Query | Question | Result |
|---|---|---|
| [`additions_per_person.sql`](additions_per_person.sql) | How many times is each person newly added? | 26,001 once, 155 twice, 1 three times |
| [`disappearances_per_person.sql`](disappearances_per_person.sql) | How many times does each person disappear? | 24,678 once, 150 twice |
| [`gaps_seen_from_before.sql`](gaps_seen_from_before.sql) | How many rows are followed by one or more missing months? | 1,011 |
| [`gaps_seen_from_after.sql`](gaps_seen_from_after.sql) | How many rows follow one or more missing months? | 1,011, matching: each gap has one row on each side |
| [`tdcj_number_changes_across_gaps.sql`](tdcj_number_changes_across_gaps.sql) | After a gap, does the person have a new `tdcj_number`? By gap length | One missing month: 4% new. Four missing months: 46% new |

TDCJ assigns a new `tdcj_number` for each incarceration, so a gap with the same number is
the same stay, and a new number is a new one.

## 5. Can `tdcj_number` and personal attributes be trusted as stable?

| Query | Question | Result |
|---|---|---|
| [`tdcj_numbers_with_multiple_sids.sql`](tdcj_numbers_with_multiple_sids.sql) | Does any `tdcj_number` belong to more than one person? | 4 numbers |
| [`sids_reusing_tdcj_numbers.sql`](sids_reusing_tdcj_numbers.sql) | Does anyone return to a number they had earlier (A → B → A)? | 5 people |
| [`sids_with_multiple_genders.sql`](sids_with_multiple_genders.sql) | Does anyone's recorded gender change across snapshots? | 4 people |
| [`sids_with_multiple_races.sql`](sids_with_multiple_races.sql) | Does anyone's recorded race change across snapshots? | 47 people |

`tdcj_number` has no NULLs. Because numbers can be shared and reused, an incarceration
period can't be identified by grouping on `(sid_number, tdcj_number)`: a new period starts
whenever a person's number differs from their previous snapshot.
