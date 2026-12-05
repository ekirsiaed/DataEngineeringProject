# Changes from Project 1 and implementation choices

1. PostgreSQL remains the analytical engine. For 3,451 production-year facts its
   transactional source-year replacement, dbt compatibility and course alignment
   matter more than a columnar scan advantage. We provide no invented benchmark.
2. Explicit bronze/silver/gold schemas replace the generic staging diagram.
   Airflow metadata is a separate PostgreSQL service. No dashboard service is
   needed for the current deliverable; six PostgreSQL result exports serve reporting.
3. dbt materialises gold tables with a full refresh on each run. Source-year bronze
   replacement is incremental and handles removals. Gold is small, and a complete
   rebuild keeps dimensional validity changes and corrected source deletions coherent.
   Year and unique grain indexes support the actual analytical filters and future
   scoped update strategies. No incremental dbt speed-up is claimed.
4. Surrogate identifiers use stable MD5 text hashes rather than integer sequences.
   Reporting-year keys remain integers. This makes reloaded keys deterministic.
   Unique dbt tests/indexes check keys and grains; hashes are identifiers, not security.
5. National attendance is NUMERIC(18,3) after converting source thousands to visits.
   It remains rounded source statistics, not an exact attendance census. Original
   thousands and all seven indicators are retained; means/rates are not additive.
6. National and repertoire classifications have distinct codes, with shared type
   rollups. Historical children categories and nested totals remain queryable but
   are excluded from additive type comparisons. Repertoire unknown genre is explicit.
7. Query 6 compares five core non-circus types against national category 1. Circus
   appears under changing legacy category representations and is excluded from this
   benchmark only; all original circus facts remain available elsewhere. Missing
   national coverage yields null comparison percentages and a false coverage flag.
   An absent repertoire type in a complete annual file contributes zero visits.
8. Five audience groups are retained with a three-group business rollup. An
   ambiguous origin label maps to Unknown, not automatically Foreign or Mixed.
9. Type 2 theatre ranges are computed from reporting-year attribute changes. Exact
   source names identify theatres; these exports do not prove historical renames.
   Production keys include title and premiere. A corrected identity needs manual
   reconciliation rather than silently merging/removing distinct stagings.
10. National raw JSON and metadata have version hashes and are retained in JSONB.
    SQL, not merely a Python preflatten, expands source structure into analytical
    observations. File mode uses the genuine supplied API response; live API mode
    is configurable, with no silent fallback to fake or different source data.

## Validation performed here

17 Python tests passed against original files and protocol edge cases. Five annual
exports reconcile to source counts and exact decimal revenue totals. The real KU091
cube has 12,369 cells, of which 7,907 are populated, and includes 2025. All Python
files compile and YAML files parse. Docker, PostgreSQL, Airflow and dbt execution
remain unverified in this environment. Runtime evidence must be generated locally.

## Original materials

Project 1 README and SQL are preserved in project1.md and project1_queries.sql.
All five original XLSX files are unchanged. No source totals were forced to match.
