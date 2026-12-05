# Source data details

This directory contains the original source files used by **Trends in Estonian
Theatres**. The project combines two distinct datasets: annual repertoire exports
from the Estonian Theatre Agency and national theatre statistics from Statistics
Estonia. The documented snapshot covers repertoire years 2021-2025; the saved
national response covers 2007-2025. Live API responses may contain revised values.

Paths in this document are relative to the repository root unless stated otherwise.
For service setup and pipeline execution, see the [project README](../README.md).

## 1. Estonian Theatre Agency: repertoire statistics

| Property | Description |
| --- | --- |
| Publisher | Estonian Theatre Agency (Eesti Teatri Agentuur) |
| Statistics overview | [Theatre statistics](https://teater.ee/teatristatistika/sisukord/) |
| Export page | [Consolidated repertoire list](https://statistika.teater.ee/stat/stat_filter/show/repertoireConsolidatedList) |
| Source format | Annual XLSX exports, retained unchanged |
| Included years | 2021-2025 |
| Source grain | One reported production within a theatre and reporting year |
| Source columns | 14, plus report metadata and ownership-group headings |
| Parsed records | 3,451 across the five annual files |
| Acquisition | Files downloaded from the source portal and included in `data/`; Airflow loads the files automatically |
| Refresh pattern | Annual source releases and revised annual exports; pipeline runs on demand |

### Files and record counts

Counts exclude report titles, column headers, blank rows and ownership-group
headings. The five files are annual partitions of one repertoire dataset.

| File | Reporting year | Production records | Reported theatre names |
| --- | --- | --- | --- |
| `data/teatri_statistika2021.xlsx` | 2021 | 587 | 49 |
| `data/teatri_statistika2022.xlsx` | 2022 | 673 | 52 |
| `data/teatri_statistika2023.xlsx` | 2023 | 734 | 55 |
| `data/teatri_statistika2024.xlsx` | 2024 | 739 | 55 |
| `data/teatri_statistika2025.xlsx` | 2025 | 718 | 53 |
| **Total records** | **2021-2025** | **3,451** | Annual theatre counts are not additive. |

Source SHA-256 hashes, annual counts, measure totals and missing-value profiles
are recorded in [repertoire_profiles.json](../docs/repertoire_profiles.json).

### Workbook structure and fields

The loader expects a single worksheet. Cell A1 contains `Repertuaari koondnimekiri`,
A2 contains `AASTAL YYYY`, and row 3 contains the 14 column headers. The reporting
year is read from the workbook and checked against the selected pipeline year.
Ownership headings occur among data rows and are carried forward as
`ownership_form`; they are not production records.

| Source column | Loaded field | Meaning / unit |
| --- | --- | --- |
| `TEATER` | `theatre_name` | Reported theatre name |
| `Autor / dramatiseerija` | `author_credit` | Author or dramatiser credit |
| `Autor või teksti päritolumaa` | `text_origin` | Reported origin of the author or text |
| `Teksti tüüp` | `text_type` | Source text-type label |
| `Lavastuse pealkiri` | `production_title` | Production title |
| `Lavastuse liik` | `production_type` | Broad production type |
| `Žanr` | `genre` | Genre within the reported classification |
| `Esietendus` | `premiere_date` | Premiere date of the staging |
| `Sihtgrupp` | `audience` | Source target-audience category |
| `Statsionaar` | `permanent_venue` | Source permanent-venue field |
| `Esituskorrad kokku` | `performance_count` | Annual number of performances |
| `Piletitulu` | `ticket_revenue_eur` | Annual ticket revenue in euros |
| `Külastajaid` | `attendance` | Annual in-person visits |
| `VEEBIKÜLASTAJAID` | `online_attendance` | Annual online visits, kept separate |

The loader also adds reporting year, ownership form, source filename, worksheet,
row number, file hash, annual record key and a raw payload for traceability.

### Validation and identity

`ingestion/repertoire.py` validates the workbook layout, reporting year, required
identity fields, recognised ownership headings, dates and numeric values. It
rejects negative/non-finite measures, fractional counts, sub-cent revenue and
duplicate `(reporting_year, theatre_name, production_title)` records. Empty
measures remain null; an explicitly reported zero remains zero.

In the dimensional model, theatre identity uses a normalised exact source name.
Staging identity also includes the title and premiere date, distinguishing
stagings of the same work. Renamed theatres or corrections to identity fields
require reviewed reconciliation. These exports do not contain individual ticket
sales or performance timestamps.

## 2. Statistics Estonia: KU091

| Property | Description |
| --- | --- |
| Publisher | Statistics Estonia (Statistikaamet) |
| Table | [KU091: theatre statistics](https://andmed.stat.ee/en/stat/sotsiaalelu__kultuur__teater/KU091) |
| API endpoint | [KU091 PxWeb API](https://andmed.stat.ee/api/v1/en/stat/KU091) |
| Source format | JSON-stat2 observations with PxWeb metadata |
| Acquisition | HTTP GET for metadata; HTTP POST for selected observations |
| Authentication | No API key is configured or required by the client |
| Saved response coverage | 2007-2025: 19 years, 3 theatre categories, 31 classification entries and 7 indicators |
| Saved observation cells | 12,369, including 7,907 non-null and 4,462 null cells |
| Default analytical scope | 2021-2025, aligned with the repertoire files |
| Gold grain | One reporting year, theatre category and classification entry; indicators become measure columns |
| Gold rows for the five-year scope | 465 = 5 years × 3 categories × 31 classification entries |
| Refresh pattern | Annual statistics and revisions; API requests run when the DAG is triggered |

Observation-cell counts describe the unpivoted source cube, not the number of
rows in the final fact table. A null observation is retained as missing data.

### Saved files

| File | Purpose |
| --- | --- |
| `data/ku091/ku091_data.json` | Saved JSON-stat2 cube containing observations, dimension indexes and labels |
| `data/ku091/ku091_metadata.json` | Companion metadata containing variable definitions, available codes and labels |

These files are genuine saved API responses used for reproducible replay. They
are required only when `national_mode="file"`. The normal DAG configuration uses
`national_mode="api"`, which downloads metadata and observations automatically.
Both modes feed the same bronze-to-gold transformations. An API error fails the
task; there is no automatic switch to file mode.

### Dimensions

The saved cube declares these dimensions in this order:

| Source dimension code | Meaning | Members in saved response |
| --- | --- | --- |
| `Aasta` | Reporting year | 19 |
| `Kategooria` | Theatre category | 3 |
| `Lavastuse liik / žanr` | Production type, genre or total | 31 |
| `Näitaja` | Statistical indicator | 7 |

The theatre categories are `1` = Theatres total, `2` = State and town theatres,
and `3` = Other theatres. The total overlaps the constituent categories.

### Indicators and units

| Indicator code | Source label | Silver / gold measure |
| --- | --- | --- |
| `1` | Productions | `production_count` |
| `2` | ..new productions | `new_production_count` |
| `3` | Performances | `performance_count` |
| `4` | ..guest performances | `guest_performance_count` |
| `5` | Attendance, thousands | `attendance_thousands`; multiplied by 1,000 into `attendance` in gold |
| `6` | Attendance per 1,000 inhabitants | `attendance_per_1000_inhabitants` |
| `7` | Average ticket price, euros | `average_ticket_price_eur` |

The attendance conversion preserves the source's rounding limitations. Multiplying
by 1,000 does not make the figures exact counts of individual visits. Published
average ticket prices and population-normalised rates are not additive. KU091
does not supply the production-level ticket revenue used by repertoire queries;
revenue is not estimated by multiplying attendance by average ticket price.

### API selection and reproducibility

`ingestion/ku091.py` reads available variables from GET metadata. Its POST query
selects the requested years and all available members of the remaining dimensions,
with `response.format` set to `json-stat2`. Unavailable years fail validation.
The Airflow parameters for the documented five-year scope are:

```json
{
  "years": [2021, 2022, 2023, 2024, 2025],
  "national_mode": "api"
}
```

For a standalone API extraction inside the running Airflow container:

```powershell
docker compose exec airflow-scheduler python -m ingestion.ku091 --years 2021 2022 2023 2024 2025 --output-dir output/ku091
```

This extraction command writes metadata, request, observations, flattened JSONL
and a source profile under `/opt/project/output/ku091/`; it does not refresh the
warehouse. Use the Airflow DAG for the full ingestion and dbt workflow.

During warehouse loading, original response bytes and metadata are archived under
`output/raw/`. PostgreSQL stores the documents in `bronze.national_response`,
identified by a SHA-256 hash of observations and metadata together.
`bronze.national_partition` identifies the active source version for each year;
`bronze.load_ledger` records loaded versions. These mechanisms support traceability,
revised-year loading and repeatable use of identical inputs.

The dbt model `stg_national_observation` expands the JSON-stat2 dimension indexes,
extracts observations from dense arrays or sparse objects, and retains source
status markers. `int_national` pivots the seven indicators before
`fact_national` creates the dimensional result.

## 3. Combining and interpreting the sources

- **Common years:** the default comparison scope is 2021-2025. Each requested year
  needs a repertoire workbook and available national observations.
- **Separate grains:** repertoire facts describe individual theatre stagings;
  national facts describe annual aggregates. Aggregate repertoire measures before
  comparing distributions so that national totals are not multiplied by joins.
- **Classification:** source classification identities remain separate, with
  reviewed mappings to common production-type codes. Q6 compares drama, music,
  dance, puppet/object and crosstype productions with national category `1`.
  Circus and overlapping historical classifications are excluded from this
  particular comparison, while their original records remain available.
- **Overlapping totals:** do not add parent classification totals to their child
  genres or national category totals to their constituent categories.
- **Audience:** five source age groups are retained and rolled up to Children,
  Young people and Adults using `dbt/seeds/audience_map.csv`.
- **Origin:** ambiguous text origins remain Unknown. Production descriptions use
  Type 1 history, so origin comparisons reflect the latest staging description.
- **Coverage and meaning:** institutional scope and rounding differ between the
  publishers. Totals are not forced to agree. Attendance is visits, not unique
  people or necessarily sold tickets. Revenue is nominal ticket revenue, not profit.

Reference mappings are in [`dbt/seeds/`](../dbt/seeds/). Model and field
documentation is in [`dbt/models/schema.yml`](../dbt/models/schema.yml).
Executed query outputs and their interpretation are linked from the
[project README](../README.md).
