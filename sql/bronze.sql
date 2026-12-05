CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE TABLE IF NOT EXISTS bronze.repertoire (
 reporting_year integer NOT NULL,
 record_key text NOT NULL,
 payload jsonb NOT NULL,
 source_sha256 text NOT NULL,
 PRIMARY KEY (reporting_year, record_key)
);
CREATE TABLE IF NOT EXISTS bronze.national_response (
 source_sha256 text PRIMARY KEY,
 payload jsonb NOT NULL,
 metadata jsonb NOT NULL,
 source_name text NOT NULL,
 loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS bronze.national_partition (
 reporting_year integer PRIMARY KEY,
 source_sha256 text NOT NULL REFERENCES bronze.national_response(source_sha256)
);
CREATE TABLE IF NOT EXISTS bronze.load_ledger (
 dataset text NOT NULL,
 reporting_year integer NOT NULL,
 source_sha256 text NOT NULL,
 row_count integer NOT NULL CHECK (row_count > 0),
 source_name text NOT NULL,
 loaded_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (dataset, reporting_year, source_sha256)
);
