# Trends in Estonian Theatres
LTAT.02.007 Data Engineering course project

A data warehouse for analysing repertoire, attendance and ticket revenue in
Estonian theatres. The project uses Docker Compose, Apache Airflow, PostgreSQL,
dbt and pgAdmin.

Two sources are combined:

- Estonian Theatre Agency repertoire exports for 2021–2025: individual
  theatre/production/year records.
- Statistics Estonia KU091: national statistics by year, theatre category and
  production type or genre, retrieved from an API or replayed from its saved response.

## Requirements

- Docker Engine or Docker Desktop with Linux containers and Docker Compose v2.
- An internet connection for the initial image build/download and live API mode.
- Approximately 6–8 GB of memory available to Docker is recommended.
- Local ports **8080**, **5050** and **5433** available, or alternative ports configured in `.env`.

Python, Airflow, dbt and PostgreSQL are included in the containers. A separate
local installation is not required for the main workflow.

Run all commands from the repository root, which contains `compose.yml`.
Commands below use PowerShell unless stated otherwise.

## 1. Download and configure

```powershell
git clone https://github.com/ekirsiaed/DataEngineeringProject.git
cd DataEngineeringProject
```

Alternatively, extract the repository ZIP and open a terminal in its root folder.

Create the configuration file on the first setup:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

On Linux/macOS, the equivalent is:

```bash
[ -f .env ] || cp .env.example .env
```

`.env.example` contains the reference settings. `.env` contains the active local
settings and is excluded from Git. The credentials below are the project's local
development defaults; values in `.env` take precedence where configured.

## 2. Start the services

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f airflow-init
```

The first build downloads dependencies and creates the Airflow and dbt environments.
`airflow-init` initialises Airflow's metadata database and administrator account.
Its status **Exited (0)** after completion is normal. Press **Ctrl+C** to leave
the log view; the services continue running.

### Service addresses and default credentials

| Service | Address | Username / email | Password |
|---|---|---|---|
| Airflow | http://localhost:8080 | `airflow` | `airflow_local_only` |
| pgAdmin | http://localhost:5050 | `admin@example.com` | `pgadmin_local_only` |
| Warehouse PostgreSQL, from the host | `localhost:5433`, database `theatre` | `theatre` | `theatre_local_only` |
| Airflow metadata PostgreSQL, internal only | `airflow-db:5432`, database `airflow` | `airflow` | `airflow_local_only` |

The pgAdmin login password and the warehouse database password are separate credentials.

### Main environment settings

| Variable | Default from `.env.example` | Purpose |
|---|---|---|
| `WAREHOUSE_DB` | `theatre` | Warehouse database name |
| `WAREHOUSE_USER` | `theatre` | Warehouse database user |
| `WAREHOUSE_PASSWORD` | `theatre_local_only` | Warehouse database password |
| `WAREHOUSE_PUBLISHED_PORT` | `5433` | Warehouse port on the host computer |
| `AIRFLOW_DB_PASSWORD` | `airflow_local_only` | Airflow metadata database password |
| `AIRFLOW_ADMIN_USER` | `airflow` | Initial Airflow administrator |
| `AIRFLOW_ADMIN_PASSWORD` | `airflow_local_only` | Initial Airflow administrator password |
| `AIRFLOW_UI_PORT` | `8080` | Airflow web interface port |
| `AIRFLOW_WEB_SECRET` | `replace-with-a-long-local-random-string` | Shared Airflow web secret |
| `PGADMIN_EMAIL` | `admin@example.com` | Initial pgAdmin login email |
| `PGADMIN_PASSWORD` | `pgadmin_local_only` | Initial pgAdmin login password |
| `PGADMIN_UI_PORT` | `5050` | pgAdmin web interface port |

Use a URI-safe password for `AIRFLOW_DB_PASSWORD`, as Compose includes it in a
SQLAlchemy connection URI. Initial database and pgAdmin account settings apply
when their persistent data are first created; editing `.env` does not reset
passwords in an existing database or pgAdmin configuration.

## 3. Run the pipeline

Open Airflow and sign in. Find **`theatre_warehouse`**, unpause it and select
**Trigger DAG**. Set the run parameters:

```json
{
  "years": [2021, 2022, 2023, 2024, 2025],
  "national_mode": "api"
}
```

- **`api`**: retrieve KU091 metadata with GET and observations with POST,
  archive the original responses and load bronze.
- **`file`**: load the genuine saved KU091 response included in `data/ku091/`.
  This provides a reproducible run without requiring access to the API.

No API key is required by this client. An API error fails the task and is not
silently replaced by file-mode data.

Every selected year must have a matching repertoire file named
`data/teatri_statistikaYYYY.xlsx` and available national observations. The DAG runs
on demand (`schedule=None`), matching annual publications and revised exports.

### Command-line execution

```powershell
docker compose exec airflow-scheduler airflow dags test theatre_warehouse
```

This executes the complete DAG using the defaults defined in
`dags/theatre_pipeline.py`. To make live API ingestion the default, set:

```python
'national_mode': Param('api', enum=['file', 'api']),
```

Then rebuild the services with `docker compose up --build -d`. To select a mode
for one run without editing code, use the Airflow trigger form above.

### Task dependencies

```mermaid
flowchart TD
    I["initialise_bronze"] --> R["load_repertoire"]
    I --> N["load_ku091"]
    R --> Q["check_bronze"]
    N --> Q
    Q --> D["dbt_build_and_test"]
```

The final task executes `dbt build`, including the mapping seeds, silver/gold
models and dbt tests. A successful DAG has five successful tasks.

## 4. Browse the warehouse in pgAdmin

Open http://localhost:5050 and sign in using the pgAdmin credentials above.
Expand **Servers → Project 2 → Theatre warehouse**. Enter the warehouse password
when prompted: **`theatre_local_only`** by default.

The preconfigured connection uses:

| Connection field | Value |
|---|---|
| Host name/address | `warehouse` |
| Port | `5432` |
| Maintenance database | `theatre` |
| Username | `theatre` |
| Password | `WAREHOUSE_PASSWORD` from `.env` |

`warehouse:5432` is the address **inside the Docker network**.
`localhost:5433` is the address for clients running directly on the host computer.

If the database name or username differs from the defaults, update the connection
in **Properties → Connection**. Preloaded server definitions are imported only
when pgAdmin's configuration database is first created.

Tables are under:

**Databases → theatre → Schemas → gold → Tables**

Use **View/Edit Data → All Rows** to inspect a table, or open **Query Tool**:

```sql
SELECT count(*) FROM gold.fact_repertoire;
SELECT count(*) FROM gold.fact_national;
```

The reviewed outputs for the supplied five years contain **3,451 repertoire facts**
and **465 national facts**. Values can change when source versions or selected
years change.

For a readable production-level view:

```sql
SELECT
    f.year_key AS reporting_year,
    t.theatre_name,
    p.production_title,
    f.performance_count,
    f.attendance,
    f.ticket_revenue_eur
FROM gold.fact_repertoire f
JOIN gold.dim_theatre t USING (theatre_key)
JOIN gold.dim_production p USING (production_key)
ORDER BY reporting_year DESC, theatre_name, production_title
LIMIT 20;
```

## 5. Run analytical queries and export results

The six analytical queries are stored in `queries/q01.sql` through `q06.sql`.
They can be run individually in pgAdmin or exported together:

```powershell
docker compose exec airflow-scheduler python -m ingestion.results
New-Item -ItemType Directory -Force ./results | Out-Null
docker compose cp airflow-scheduler:/opt/project/output/results/. ./results/
```

The export creates `q01.csv` through `q06.csv` and `gold_signature.json`.
Reviewed reference outputs are committed under `results/`, with interpretation in
[docs/results_summary.md](docs/results_summary.md).

| Query | Business question |
|---|---|
| Q1 | Which genres account for the highest attendance and ticket revenue? |
| Q2 | Which stagings have the highest attendance per performance? |
| Q3 | How do annual attendance and revenue trends differ between theatres? |
| Q4 | How does revenue per performance differ between audience groups? |
| Q5 | How does attendance per performance differ between Estonian and foreign texts? |
| Q6 | How does each theatre's attendance distribution across five comparable production types differ from the national distribution? |

## 6. Verify repeatability and data quality

When no DAG run is active, execute the database-level repeatability check:

```powershell
docker compose exec airflow-scheduler python scripts/verify_idempotence.py
```

It loads both sources and executes dbt twice, then compares complete fact-table
content signatures. A successful check prints **PASS** and creates
`/opt/project/output/results/idempotence.json`. Copy it to the host with the same
results-copy command used above.

The committed proof records matching fact counts and content hashes across two
refreshes. This checks both row identity and values, rather than row counts alone.

Additional commands:

```powershell
# Run dbt models, seeds and tests
docker compose exec airflow-scheduler /opt/dbt/bin/dbt build --project-dir /opt/project/dbt --profiles-dir /opt/project/dbt

# Run Python/source tests, including the optional 2025 sample checks
docker compose exec -e REPERTOIRE_SAMPLE=data/teatri_statistika2025.xlsx airflow-scheduler python -m unittest discover -s tests -v

# Independently check committed query exports against the original data
# Requires the reviewed results/ files to be included in the current image
docker compose exec airflow-scheduler python scripts/check_exported_results.py
```

The Python/source suite contains 17 tests when the optional sample is enabled.
dbt tests cover non-null/unique keys, dimension relationships, mapping coverage,
source-to-gold reconciliation, nonnegative repertoire measures, integral national
counts and non-overlapping theatre-history intervals.

## 7. View dbt documentation and lineage

Generate dbt documentation after building the warehouse:

```powershell
docker compose exec airflow-scheduler /opt/dbt/bin/dbt docs generate --project-dir /opt/project/dbt --profiles-dir /opt/project/dbt
```

Serve the generated documentation from a temporary container:

```powershell
docker compose run --rm --no-deps -p "127.0.0.1:8081:8081" airflow-scheduler python -m http.server 8081 --bind 0.0.0.0 --directory /opt/project/dbt/target
```

Open http://localhost:8081 to inspect model descriptions and the lineage graph.
Keep this command running while viewing the documentation; **Ctrl+C** stops the
temporary documentation server.

## Architecture and data model

| Layer | Contents | Managed by |
|---|---|---|
| Bronze | Validated repertoire records, original national JSONB/metadata, source-year partitions and version ledger | Airflow Python tasks |
| Silver | Typed repertoire views, JSON-stat2 observations, pivoted national measures and reference mappings | dbt |
| Gold | Two fact tables and six dimensions | dbt |

Gold tables:

- `fact_repertoire`: one theatre, staging and reporting year.
- `fact_national`: one year, national theatre category and classification entry.
- Dimensions: `dim_year`, `dim_theatre`, `dim_production`, `dim_classification`,
  `dim_audience` and `dim_theatre_category`.

PostgreSQL suits this small annual dataset, transactional corrections and indexed
analytical joins. Bronze refreshes replace complete selected years, including
records removed in revised exports. Version hashes, primary keys and transactions
make repeated loading safe. National JSON responses are versioned, and each year
points to its active response.

Gold tables are rebuilt on each run. At this volume, this keeps corrected/deleted
records and historical dimension ranges consistent. Fact tables have year and
unique-grain indexes. Airflow metadata is stored in a separate PostgreSQL database.

Theatre history uses observed reporting-year Type 2 versions. Production attributes
use Type 1 updates, so origin comparisons use the latest description of each staging.
Static dimensions and mappings retain source audience and classification definitions.

Detailed choices and field documentation are in
[docs/implementation.md](docs/implementation.md) and `dbt/models/schema.yml`.

### Interpretation rules

- KU091 attendance is reported **in thousands** and is multiplied by 1,000 in gold.
  Its original rounding remains; it is not an exact count of individual visits.
- In-person attendance and online attendance are separate measures.
- Visits are not unique people or necessarily sold tickets. Revenue is not profit.
- National and repertoire sources have different coverage; their totals are not
  forced to match.
- Parent totals, constituent genres and overlapping theatre categories must not be
  added together. Q6 uses five comparable non-circus types and national category 1.
- Missing values remain null. Reported zeros remain zero.
- Five source audience categories roll up into Children, Young people and Adults.
- Ambiguous text origin stays Unknown and is excluded from Q5.

## Source files and repository layout

```text
DataEngineeringProject/
|-- README.md
|-- compose.yml
|-- Dockerfile
|-- .dockerignore
|-- .env.example
|-- .gitignore
|-- requirements.txt
|-- dags/                   # Airflow DAG
|-- ingestion/              # Source extraction, database loading and result exports
|-- sql/                    # Bronze table definitions
|-- data/                   # Annual XLSX files and saved KU091 JSON/metadata
|-- dbt/
|   |-- dbt_project.yml
|   |-- profiles.yml
|   |-- macros/
|   |-- seeds/              # Reference mappings
|   |-- models/
|   |   |-- sources.yml
|   |   |-- schema.yml
|   |   |-- silver/
|   |   `-- gold/
|   `-- tests/
|-- queries/                # Six analytical queries
|-- results/                # Reviewed query results and repeatability proof
|-- scripts/                # Initialisation and verification utilities
|-- tests/                  # Python/source tests
|-- pgadmin/                # Preconfigured warehouse connection
`-- docs/                   # Design, implementation notes and result interpretation
```

The default repertoire files are `data/teatri_statistika2021.xlsx` through
`data/teatri_statistika2025.xlsx`. In **file mode**, both of these are also required:

```text
data/ku091/ku091_data.json
data/ku091/ku091_metadata.json
```

Keep source files and reference mappings in the repository for reproducibility.
Local credentials, caches, `output/`, `dbt/target/` and `dbt/logs/` are excluded
from Git. Selected reviewed results belong under the tracked `results/` directory.

### Data sources

- [Estonian Theatre Agency repertoire statistics](https://statistika.teater.ee/stat/stat_filter/show/repertoireConsolidatedList)
- [Statistics Estonia KU091](https://andmed.stat.ee/en/stat/sotsiaalelu__kultuur__teater/KU091)
- [KU091 API endpoint](https://andmed.stat.ee/api/v1/en/stat/KU091)

## Updating code, data or services

Project code and source data are copied into the Docker image. After changing
DAGs, SQL, source files or the DAG's default mode, rebuild and recreate services:

```powershell
docker compose up --build -d
```

Then trigger the pipeline again. Repeating the same inputs is safe. pgAdmin's
server-definition file is mounted separately; existing saved connections can be
edited through pgAdmin Properties.

Named volumes preserve the warehouse, Airflow metadata, pgAdmin configuration,
pipeline output and dbt artifacts between container restarts.

To stop services while retaining those volumes:

```powershell
docker compose down
```

To start them again:

```powershell
docker compose up -d
```

## Troubleshooting

| Symptom | Check or action |
|---|---|
| `aiflow: executable file not found` | Use the command name `airflow`. |
| Missing `/opt/project/data/ku091/ku091_data.json` | File mode requires both JSON files under `data/ku091/`. Add them and rebuild, or trigger the DAG in API mode. |
| pgAdmin connection to `localhost:5433` is refused | Within pgAdmin use host `warehouse`, port `5432`. |
| API returns HTTP 403 or another access error | Check network access to the API. Select file mode explicitly if replaying the included response. |
| A host port is occupied | Change its published-port setting in `.env` and recreate the affected service. |
| A DAG change is not visible | Rebuild with `docker compose up --build -d`. |
| Authentication fails after editing `.env` | Existing database/account passwords are not reset by changing initialisation variables. Use the existing account password or update the account password in the service. |
| An Airflow task fails | Open its task log in the Airflow UI. |

Useful diagnostic commands:

```powershell
docker compose ps
docker compose logs --tail 100 airflow-init
docker compose logs --tail 100 airflow-scheduler
docker compose logs --tail 100 warehouse
docker compose logs --tail 100 pgadmin
```
