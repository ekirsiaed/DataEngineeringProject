# Reviewed PostgreSQL query results

These findings cover the supplied repertoire files for 2021-2025. All six original
query exports and the author's signature/proof files are retained unchanged in
`results/`. The independent checker reads original worksheet cells and national
JSON-stat2 coordinates directly, without calling the ingestion parser or SQL.
It checks every exported row and ratio, source-year groups, the top-20 threshold,
Type 1 origin semantics and national comparison denominators.

## Query findings

| Question | Representative result |
|---|---|
| Q1: Attendance and revenue by genre | Drama leads with 2,680,053 visits and EUR 44,629,407.41 ticket revenue over the five-year period. |
| Q2: Attendance per performance | “Lotte ja kadunud jõuluvana”, reported under Lavastusprojektid, has 16,752 visits across 5 performances: 3,350.40 visits per performance. This is a staging-level result, not a comparison of theatre profitability. |
| Q3: Annual theatre trends | All 264 theatre-year groups reconcile. Summed repertoire attendance rises from 664,987 in 2021 to 1,306,403 in 2025; nominal ticket revenue rises from EUR 7,965,185.58 to EUR 26,548,130.34. Institutional composition and reporting coverage can change. |
| Q4: Revenue per performance by audience | Adults: EUR 3,322.06; young people: EUR 2,687.31; children: EUR 1,224.17. These are aggregate revenue/performance ratios, not average ticket prices. |
| Q5: Origin and attendance per performance | Foreign texts: 196.43 visits per performance; Estonian texts: 144.53. Current unknown origins are excluded. Results use the latest Type 1 production description. |
| Q6: Theatre versus national type distribution | For Estonia in 2025, music productions account for 50.30% of visits across the five comparison types, versus 11.91% nationally: a difference of 38.39 percentage points. |

Across the complete supplied repertoire scope there are 5,743,293 in-person visits,
33,953 performances and EUR 92,147,388.74 ticket revenue. Visits are not unique people.
The results are descriptive: venue sizes, production mix, audience categories and
annual coverage affect comparisons. Revenue is nominal and is not profit or an
inflation-adjusted growth measure.

## Type 1 origin clarification

Three earlier production-year records have an origin label different from the
latest description of the same staging. That latest description is used by
DimProduction, as specified by its Type 1 design. Therefore Q5 does not exactly
match grouping the annual raw rows by their original origin labels. The verifier
explicitly checks this behaviour. After Type 1 attribution, unknown-origin facts
account for 61,458 visits and 366 performances and are excluded from Q5.

## Validation and idempotence

- Q1: all 20 genre rows and exact sums match.
- Q2: all 20 staging rows, ratios and top-20 membership threshold match.
- Q3: all 264 theatre-year groups match.
- Q4: all 3 broad audience groups and ratios match.
- Q5: both groups and ratios match the declared Type 1 semantics.
- Q6: all 1,320 rows match original repertoire cells and KU091 cube values. All
  requested national denominators are complete; no theatre-year denominator is zero.
- Both refreshes in `idempotence.json` and `gold_signature.json` agree on all fact
  fields through the recorded content hashes and on row counts: 3,451 and 465.

This review validates supplied artifacts. It does not claim that the assistant
reran PostgreSQL, dbt or Airflow. The author reported a successful five-task DAG run;
a dependency diagram or screenshot remains part of the final repository evidence.
