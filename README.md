# Trends in Estonian Theatres
LTAT.02.007 Data Engineering course project

## Business Brief
The goal of this project is to design a data architecture and dimensional model for analysing attendance, ticket revenue and repertoire trends in Estonian theatres

The intended **stakeholders** are
* theatre managers and repertoire planners (to compare attendance and revenue across productions, genres and target audiences);
* cultural policymakers (to examine changes in theatre activity and audience reach);
* theatre analysts and researchers (to explore long-term patterns using consistent definitions and comparable measures).

**Key Performance Indicators**:
* Total attendance: the sum of reported in-person visits within the selected scope.
* Attendance per performance: total in-person visits divided by total performances.
* Ticket revenue per performance: total reported ticket revenue divided by total performances.

**Business questions**:
1. Which production genres account for the highest attendance and ticket revenue?
2. Which productions have the highest attendance per performance?
3. How do annual attendance and ticket revenue trends differ between theatres?
4. How does ticket revenue per performance differ between productions aimed at children, young people and adults?
5. How do productions based on Estonian and foreign texts differ in attendance per performance?
6. How does the distribution of attendance across production types in individual theatres compare with the national distribution in the same year?


## Datasets

The project focuses on annual theatre activity. It combines the Estonian Theatre Agency’s [repertoire statistics](https://teater.ee/teatristatistika/sisukord/) with Statistics Estonia’s [KU091 table](https://andmed.stat.ee/en/stat/sotsiaalelu__kultuur__teater/KU091), which provides aggregated statistics by production type or genre.

The repertoire [dataset](https://statistika.teater.ee/stat/stat_filter/show/repertoireConsolidatedList) contains annual records for individual productions within each theatre. Its 14 source columns include the theatre, author, country of origin of the text, production title, production type, genre, premiere date, target audience, permanent venue, number of performances, ticket revenue, in-person attendance and online attendance. Data will be collected through XLS exports for multiple years, with the reporting year added to each record. This dataset supports comparisons between theatres and productions.

KU091 provides national aggregates rather than records for individual theatres. Its dimensions are year, theatre category and production type or genre, with seven statistical indicators. The table currently offers 18 years, three theatre categories and 31 production-type or genre entries. Data will be retrieved through Statistics Estonia's API. 

The datasets will be compared using aligned years, theatre categories and production classifications. Production-level records will first be aggregated to the corresponding level in KU091. Total categories and their constituent categories will be kept separate to prevent double counting. As the datasets contain annual aggregates, they support annual trend analysis rather than analysis of individual performances or ticket transactions.


## Tooling

The proposed implementation would use the following tools covered in the course:
* **Docker** would provide a reproducible environment for running the database, orchestration and reporting services.
* **Apache Airflow** would orchestrate batch ingestion from repertoire XLS files and the Statistics Estonia API, followed by transformation and validation tasks. Refreshes would follow the sources' annual publication cycle, with additional runs for revised data.
* **PostgreSQL** would store ingested records in staging tables and the analytical fact and dimension tables in a separate warehouse schema.
* **dbt** would perform SQL-based transformations, standardise classifications and build the dimensional model. Data quality tests would check required fields, key uniqueness and relationships between fact and dimension tables.
* **Apache Superset** would query the warehouse and provide dashboards for attendance, ticket revenue and repertoire trends.
\end{itemize}

Supporting Python scripts would retrieve API responses and read XLS files. Original source files and responses would be retained for traceability and reprocessing. This project specifies the tools and their intended roles; implementation is planned for the next project.


## Data Architecture

The architecture follows a batch ELT approach. Python ingestion tasks orchestrated by Airflow would load the Theatre Agency's XLS exports and retrieve KU091 data through API requests. Original files and API responses would be retained in raw storage, while extracted records would be loaded into PostgreSQL staging tables.

dbt would standardise classifications, validate records and populate the warehouse's fact and dimension tables. Superset would query the warehouse for reporting. Data would be refreshed annually following source publication, with additional runs for corrections. Validation would include non-null reporting years, uniqueness of the theatre--production--year key in the repertoire dataset, and checks for unmatched classification codes. Failed checks would flag affected records for review before publication.

```mermaid
flowchart LR
    A["Theatre Agency<br/>Annual repertoire XLS exports"]
    B["Statistics Estonia<br/>KU091 API"]
    C["File ingestion<br/>Python tasks in Airflow<br/>Annually; reload corrections"]
    D["API pull via POST requests<br/>Python tasks in Airflow<br/>Annually; reload corrections"]
    E["Storage<br/>Original XLS and JSON responses<br/>PostgreSQL staging tables"]
    F["dbt transformation and validation<br/>Standardise classifications<br/>Check null years and duplicate keys"]
    G["PostgreSQL warehouse<br/>Fact and dimension tables"]
    H["Superset reporting<br/>Attendance, revenue and repertoire"]
    A --> C
    B --> D
    C --> E
    D --> E
    E --> F
    F -->|"Validation passed"| G
    G --> H
```
Figure 1. Proposed batch data architecture for integrating production-level repertoire statistics and national theatre aggregates.

## Data Model

The model consists of two star schemas sharing year, theatre category and production classification dimensions. Surrogate keys identify dimension records, and foreign keys connect them to the fact tables.

**Fact tables**
* **FactRepertoire**: one row per theatre, production and reporting year. Measures are performance count, in-person attendance, online attendance and ticket revenue. Foreign keys reference DimYear, DimTheatre, DimProduction, DimClassification, DimAudience and DimTheatreCategory.
* **FactNational**: one row per reporting year, theatre category and KU091 production-type or genre entry. Measures used for comparison are performance count and attendance. Foreign keys reference DimYear, DimTheatreCategory and DimClassification.

**Dimensions and SCD choices**
* **DimYear -- Static**: contains the reporting year. Calendar-year attributes do not change.
* **DimTheatre -- Type 2**: contains theatre identity, name and ownership form. Changes create a new version with validity years, preserving the theatre's attributes as reported for each year.
* **DimProduction -- Type 1**: contains production identity, title, author, text origin and premiere date. Descriptive corrections overwrite existing values; a distinct staging of the same work receives a separate production identity.
* **DimClassification -- Type 1**: contains production-type and genre codes, labels, reporting level and parent classification. Label corrections overwrite existing values. A change in a category's meaning receives a new identity.
* **DimAudience -- Static**: contains fixed target-audience categories. Changes in a production's target audience are represented by the audience key on its annual fact record.
* **DimTheatreCategory -- Static**: contains the fixed theatre-group categories used for national comparisons. Each repertoire record is assigned to the applicable category for its reporting year.

National observations are compared with repertoire records aggregated to the same year, theatre category and classification level. Parent totals and constituent genres are never summed together. Facts are aggregated separately before comparison to avoid multiplying national totals across production records. Ratios are calculated from summed measures.


## Data Dictionary

The following dictionary defines the proposed warehouse tables. Dimension keys are integer surrogate keys. Fact-table foreign keys reference the corresponding dimensions. Missing measures remain NULL; zero is used only when explicitly reported by the source. Attendance is normalised to visits, and monetary values to euros.

**FactRepertoire** stores annual performance, attendance and revenue measures for each theatre and production.

| Column | Data type | Description |
|---|---|---|
| `repertoire_key` | `BIGINT` | Primary key identifying the fact record. |
| `year_key` | `INTEGER` | Foreign key to `DimYear`; reporting year. |
| `theatre_key` | `INTEGER` | Foreign key to the `DimTheatre` version valid in the reporting year. |
| `production_key` | `INTEGER` | Foreign key to `DimProduction`. |
| `classification_key` | `INTEGER` | Foreign key to `DimClassification`; reported production type or genre. |
| `audience_key` | `INTEGER` | Foreign key to `DimAudience`; reported target audience. |
| `theatre_category_key` | `INTEGER` | Foreign key to `DimTheatreCategory`; category applicable in the reporting year. |
| `performance_count` | `INTEGER` | Number of performances during the reporting year. |
| `attendance` | `BIGINT` | Number of reported in-person visits. |
| `online_attendance` | `BIGINT` | Number of reported online visits. |
| `ticket_revenue_eur` | `NUMERIC(16,2)` | Reported annual ticket revenue in euros. |

The combination of year\_key, theatre\_key and production\_key must be unique.

**FactNational** stores KU091 aggregates for each reporting year, theatre category and classification entry.

| Column | Data type | Description |
|---|---|---|
| `national_key` | `BIGINT` | Primary key identifying the fact record. |
| `year_key` | `INTEGER` | Foreign key to `DimYear`; reporting year. |
| `theatre_category_key` | `INTEGER` | Foreign key to `DimTheatreCategory`. |
| `classification_key` | `INTEGER` | Foreign key to `DimClassification`; KU091 production-type, genre or total entry. |
| `performance_count` | `INTEGER` | Reported aggregate number of performances. |
| `attendance` | `BIGINT` | Reported aggregate attendance, converted from the source unit to visits. |

The combination of year\_key, theatre\_category\_key and classification\_key must be unique. Parent totals and their constituent categories are queried separately.

**DimYear** identifies reporting years.

| Column | Data type | Description |
|---|---|---|
| `year_key` | `INTEGER` | Primary key. |
| `reporting_year` | `SMALLINT` | Calendar year represented by the fact record; unique. |

**DimTheatre** preserves annual versions of theatre attributes using SCD Type 2.

| Column | Data type | Description |
|---|---|---|
| `theatre_key` | `INTEGER` | Primary key identifying a theatre version. |
| `theatre_code` | `TEXT` | Stable canonical identifier shared by all versions of the same theatre. |
| `theatre_name` | `TEXT` | Theatre name applicable to this version. |
| `ownership_form` | `TEXT` | Reported ownership or organisational form. |
| `valid_from_year` | `SMALLINT` | First reporting year for which the version applies, inclusive. |
| `valid_to_year` | `SMALLINT` | First reporting year for which the version no longer applies, exclusive; `NULL` for the latest version. |
| `is_current` | `BOOLEAN` | Indicates whether this is the latest stored version. |

**DimProduction** describes individual stagings of theatrical works.

| Column | Data type | Description |
|---|---|---|
| `production_key` | `INTEGER` | Primary key. |
| `production_code` | `TEXT` | Unique canonical production identifier, mapped from source identifiers where available. |
| `production_title` | `TEXT` | Title of the production. |
| `author_credit` | `TEXT` | Author or dramatiser credit as reported; may contain multiple names. |
| `text_origin` | `TEXT` | Reported country or origin category of the text; may represent multiple countries. |
| `premiere_date` | `DATE` | Reported premiere date of this staging. |
| `text_origin_group` | `TEXT` | Text origin: `Estonian`, `Foreign`, `Mixed`, `Unknown`. |

Different stagings of the same work receive different production identifiers.

**DimClassification** aligns source production types and genres while retaining their reporting levels.

| Column | Data type | Description |
|---|---|---|
| `classification_key` | `INTEGER` | Primary key. |
| `classification_code` | `TEXT` | Unique canonical identifier for the classification entry. |
| `classification_name` | `TEXT` | Standardised label of the entry. |
| `reporting_level` | `TEXT` | Entry level: `type`, `genre` or `total`. |
| `production_type_code` | `TEXT` | Canonical code of the corresponding production type; `NULL` for an overall total. |
| `production_type_name` | `TEXT` | Label of the corresponding production type. |

Source labels and codes are mapped to these entries during transformation. Codes identify category meanings; materially different meanings receive separate identities.

**DimAudience** defines target-audience categories.

| Column | Data type | Description |
|---|---|---|
| `audience_key` | `INTEGER` | Primary key. |
| `audience_code` | `TEXT` | Unique canonical target-audience code. |
| `audience_name` | `TEXT` | Target-audience label. |
| `audience_description` | `TEXT` | Definition of the category, including source age boundaries where available. |


**DimTheatreCategory** defines theatre groups used for national comparisons.

| Column | Data type | Description |
|---|---|---|
| `theatre_category_key` | `INTEGER` | Primary key. |
| `category_code` | `TEXT` | Unique canonical theatre-category code. |
| `category_name` | `TEXT` | Standardised category label. |
| `category_description` | `TEXT` | Definition of which theatres the category includes. |

Category membership is assigned to annual repertoire facts. Aggregate categories may overlap with their constituent groups and must not be added together.



## Demo Queries

The following PostgreSQL queries address the business questions. Ratios use aggregated totals and protect against division by zero. Revenue calculations exclude records with missing revenue, so their denominators cover the same records as their numerators.



-----


# Trends in Estonian Theatres - Project 2

University of Tartu, LTAT.02.007 Data Engineering. PostgreSQL + Airflow + dbt.

## Verification status

The author successfully ran the five-task Airflow DAG and supplied PostgreSQL
exports for all six analytical queries plus an idempotence proof. These files
are preserved unchanged in `results/`. An independent source-cell/cube check
reconciled every supplied result row and ratio. See
[docs/results_validation.json](docs/results_validation.json) and
[docs/results_summary.md](docs/results_summary.md).

The fact tables have 3,451 repertoire rows and 465 national rows. The supplied
proof contains identical complete-content hashes for two refreshes; the separate
export signature agrees with both. This evidence was reviewed here; the assistant
did not itself rerun Docker, PostgreSQL, Airflow or dbt. The earlier local checks
also passed: 17 Python tests, syntax, YAML and static model-reference checks.

Keep the original `results/` files tracked in Git. For final delivery add Airflow
and dbt dependency diagrams or screenshots and finish the report's contribution
and current-chat disclosure details. The report draft now contains real query
findings; it is not yet a final typeset PDF.

Project 1: [submitted design](docs/project1.md), [original queries](docs/project1_queries.sql).
Original source XLSX files are unchanged. Implementation changes are explained in
[docs/implementation.md](docs/implementation.md).

## Business goal

Analyse repertoire, attendance and ticket revenue across Estonian theatres. The
first five questions from Project 1 are retained. The national comparison now
explicitly compares the five core non-circus production types against KU091's
national total category in the same year, with separate source coverage/rounding.
Source datasets have related provenance: these are distinct production-level and
national-aggregate datasets, not independent surveys of unrelated populations.

## Quick start - Windows PowerShell

Prerequisites: Docker Desktop (Linux containers), Docker Compose v2, and enough
memory for two PostgreSQL services plus Airflow (allocate about 6-8 GB if available).
No local Python, dbt or PostgreSQL installation is needed for the container workflow.
Run from the folder containing `compose.yml`:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
docker compose logs -f airflow-init
```

Exit the log view with Ctrl+C after successful initialisation. An init container
exiting with code 0 is normal. Open http://localhost:8080 and use the username and
password from `.env` (defaults: `airflow` / `airflow_local_only`). Enable the DAG
`theatre_warehouse` and trigger it. Default parameters:

- `years`: `[2021, 2022, 2023, 2024, 2025]`
- `national_mode`: `file`

`file` uses the real API export supplied in this project, not synthetic data. Switch
to `api` to make a live GET metadata and POST observation request. File mode is an
explicit reproducibility option; API failures never silently trigger fallback.
Both modes retain original JSON and exercise the same JSONB-to-table SQL.

To run the DAG from the command line instead of the UI:

```powershell
docker compose exec airflow-scheduler airflow dags test theatre_warehouse
```

After a successful run export the six actual query results:

```powershell
docker compose exec airflow-scheduler python -m ingestion.results
docker compose cp airflow-scheduler:/opt/project/output/results ./results
```

Capture a successful DAG run in the Airflow UI. Then trigger the same DAG again.
The following also performs two complete bronze/dbt refreshes and compares actual
fact-table content hashes, independently of the Airflow UI:

```powershell
docker compose exec airflow-scheduler python scripts/verify_idempotence.py
docker compose cp airflow-scheduler:/opt/project/output/results ./results
```

Keep `q01.csv` through `q06.csv`, `gold_signature.json` and `idempotence.json` as
submission evidence after reviewing them. The signature compares all fact fields
in key order, not just row counts. Airflow metadata timestamps are intentionally
excluded from business-data identity. No `idempotence.json` is supplied in advance.

Expected first build with the five default years: **3,451 repertoire facts and
465 national facts** (5 years x 3 categories x 31 entries, including null legacy
entries). These are expectations derived from source structure, not claimed
PostgreSQL execution results.

If a task fails, open its log or use:

```powershell
docker compose logs --tail 100 airflow-scheduler
```

After changing source files or code, rebuild with `docker compose up --build -d`.
Project files are copied into the image; this avoids Windows bind-mount permission
issues. Named volumes preserve database data, dbt artifacts and pipeline outputs.
Stop services with `docker compose down`; it preserves those volumes.

## Configuration

Copy `.env.example` to `.env` and keep `.env` out of Git. Configure warehouse DB,
user, password and published port, Airflow metadata password, UI credentials/port
and a shared web secret there. Use URI-safe characters for the Airflow database
password because it is interpolated into its SQLAlchemy connection URI.

Inside containers the warehouse host is `warehouse` and port is 5432. From the
host, connect to localhost on `WAREHOUSE_PUBLISHED_PORT` (default 5433). Airflow
metadata uses a separate PostgreSQL service/database and is never a bronze source.

Airflow/core ingestion also accept `PROJECT_ROOT`, `REPERTOIRE_DIR`,
`KU091_DATA_FILE`, `KU091_METADATA_FILE`, `RAW_ARCHIVE_DIR` and `KU091_API_URL`.
Defaults resolve relative to the project root. Add environment settings to Compose
if overrides are needed. Do not hard-code workstation paths in DAGs.

## Architecture

```mermaid
flowchart TD
  X["Annual repertoire XLSX files"] --> I["Airflow: validate and load repertoire"]
  J["KU091 live API or saved real response"] --> N["Airflow: validate and load JSONB"]
  I --> B["PostgreSQL bronze and version ledger"]
  N --> B
  B --> C["Airflow bronze quality gate"]
  C --> S["dbt silver: typing, JSON expansion and mappings"]
  S --> G["dbt gold: six dimensions and two facts"]
  G --> Q["dbt tests and six analytical queries"]
```

The implemented DAG is `initialise_bronze` followed by parallel `load_repertoire`
and `load_ku091`, then `check_bronze` and `dbt_build_and_test`. Runs are manual
(`schedule=None`) because sources publish annually and corrections can be reloaded
on demand. A short automatic interval would repeatedly process unchanged annual
statistics without adding information. Maximum active DAG runs is one.

Repertoire writes replace selected source years in a transaction, including
records removed in a revision. National writes version the full JSONB response
and atomically repoint selected year partitions. Primary keys and ledger conflict
handling make repeats safe. Source checks happen before the relevant transaction.
Advisory locks serialize same-source writes; do not run the manual verification
script concurrently with DAGs (the Airflow run limit does not cover external commands).

Silver models are views; gold models are tables rebuilt by dbt. At this volume a
complete gold rebuild is simpler and safer for corrected/deleted source records
and recomputed historical dimension ranges. Bronze refresh is incremental by year;
gold has stable keys, unique grain indexes and year indexes. This project does not
claim incremental dbt materializations. Builds/tests are per-model operations, not
an atomic simultaneous publication of the entire warehouse.

## Model and documentation

- `gold.fact_repertoire`: theatre x staging x reporting year.
- `gold.fact_national`: year x national theatre category x classification entry.
- Shared dimensions: year, theatre category and classification.
- Additional repertoire dimensions: theatre, production and audience.

See `dbt/models/schema.yml` for column descriptions, `dbt/models/sources.yml` for
bronze declarations, and `dbt/tests/` for source/gold reconciliation, mapping,
nonnegative-measure, annual-attribute and historical-range checks. Built-in tests
cover key uniqueness, non-null foreign keys and dimension relationships. Model
SQL uses `source()` and `ref()` dependencies; no dbt package download is required.
Small reviewed mappings live in `dbt/seeds/`; raw source ingestion is performed
by Airflow Python tasks rather than `dbt seed`.

Generate actual dbt lineage artifacts after a successful build:

```powershell
docker compose exec airflow-scheduler /opt/dbt/bin/dbt docs generate --project-dir /opt/project/dbt --profiles-dir /opt/project/dbt
docker compose cp airflow-scheduler:/opt/project/dbt/target ./dbt-artifacts
```

Use the generated documentation/manifest to capture the model dependency graph.
Include that capture and an actual successful Airflow run screenshot in the repository.

## Source evidence and important limitations

Five repertoire files contain 3,451 annual records. Exact per-year counts/sums are
in [docs/repertoire_profiles.json](docs/repertoire_profiles.json). The supplied
KU091 response has 19 years (2007-2025), 3 categories, 31 classifications and 7
indicators: **12,369 observation cells, 7,907 non-null cells**. Counts of observation
cells must not be described as the row count of a pivoted fact table.

Attendance in KU091 is **in thousands** and is multiplied by 1000 in gold. Source
rounding remains; converted attendance is NUMERIC(18,3) rather than a claim of exact
individual visits. No national ticket revenue is invented from the mean price.
Ratios/means and overlapping parent/child totals must not be summed.

Source coverage differs: repertoire in-person visits in 2025 total 1,306,403;
KU091's all-theatres/all-types attendance is 1,288.4 thousand. These are retained
as different source totals. The legacy `updated` timestamp in the JSON is not
used to infer which years exist or as a business-validity date. The category labels
are Theatres total, State and town theatres, and Other theatres. Ownership mappings
are explicit; benchmark query 6 uses only the national total category to avoid
pretending that institution coverage is identical within ownership groups.

Five source audience groups roll up into Children (preschool and 6-11), Young
people (12-16 and 17-20) and Adults. Ambiguous `__Muu/erinev` origin is Unknown.
Exact-name theatre identity is used; current exports may relabel past years with
current theatre names. SCD Type 2 therefore tracks observed ownership/name values,
not unobserved historical renames. Staging identity uses theatre/title/premiere;
corrections to these identity fields require reviewed mappings. See implementation notes.

## Optional semi-structured integration

The real JSON-stat2 API response is stored in `bronze.national_response.payload`
and metadata in JSONB. `stg_national_observation.sql` interprets dimension index
maps, dense/sparse values and statuses; `int_national.sql` pivots seven measures.
This preserves source structure/definitions for audit and handles missing values
without zero-filling. Compared with conventional preflattened PostgreSQL tables,
it retains source fidelity and absorbs extra metadata but requires JSON navigation,
index-order validation and explicit unit/hierarchy mapping. Gold remains a relational
star schema for normal analytical SQL. Any extra-credit claim needs successful
runtime evidence from this implementation; JSON storage alone is not the claim.

## Local extraction and Python tests (optional)

```powershell
python -m pip install -r requirements.txt
python -m ingestion.repertoire "data/*.xlsx" --output-dir output/repertoire
python -m ingestion.ku091 --output-dir output/ku091
$env:REPERTOIRE_SAMPLE = "data/teatri_statistika2025.xlsx"
python -m unittest discover -s tests -v
```

Do not use `--expected-year` with multiple annual files. Repertoire counts, date/
number validation and quoted wildcards have actual source tests. Synthetic fixtures
are used only for protocol edge cases and are explicitly marked in test files.

## Remaining submission work

Add Airflow/dbt dependency diagrams or screenshots; verify the final report's
contributions and LLM share link; typeset it within five pages at 11-point body
text. Preserve the supplied query CSVs and repeat-run proof in Git. The independent
export check can be rerun with `python scripts/check_exported_results.py`.
No Superset service is required for Project 2; SQL exports serve its analytical
query deliverable.

## Course references and LLM disclosure

Environment reference: https://github.com/DataSystemsGroupUT/data_engineering_2026/tree/main/04_dbt

Airflow Docker guidance: https://airflow.apache.org/docs/apache-airflow/2.10.5/howto/docker-compose/index.html

Project 1 LLM chat: https://chatgpt.com/share/e/6ac7d50b-e5f8-8017-9c26-89cfca9c1771

Project 2 also uses this ChatGPT conversation for source inspection, implementation
and testing. Add its actual share URL before submission. No link is invented.


