"""Transactional annual bronze refreshes, called by Airflow or the local CLI."""
import argparse
from collections import defaultdict
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path

from ingestion.repertoire import read_repertoire
from ingestion.ku091 import build_query, flatten_jsonstat, request_bytes

ROOT = Path(os.getenv('PROJECT_ROOT', Path(__file__).resolve().parents[1]))


def connect():
    import psycopg2
    return psycopg2.connect(
        host=os.getenv('WAREHOUSE_HOST', 'localhost'),
        port=os.getenv('WAREHOUSE_PORT', '5433'),
        dbname=os.getenv('WAREHOUSE_DB', 'theatre'),
        user=os.getenv('WAREHOUSE_USER', 'theatre'),
        password=os.environ['WAREHOUSE_PASSWORD'],
        connect_timeout=15,
    )


def init_db():
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute((ROOT / 'sql/bronze.sql').read_text(encoding='utf-8'))


def load_repertoire(years):
    from psycopg2.extras import Json, execute_values
    source_dir = Path(os.getenv('REPERTOIRE_DIR', ROOT / 'data'))
    batches = [read_repertoire(source_dir / f'teatri_statistika{year}.xlsx', year)
               for year in years]
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(940901)")
        for records, profile in batches:
            year, sha = profile['reporting_year'], profile['source_sha256']
            cursor.execute('DELETE FROM bronze.repertoire WHERE reporting_year=%s', (year,))
            execute_values(cursor, 'INSERT INTO bronze.repertoire VALUES %s', [
                (year, row['record_key'], Json(row), sha) for row in records
            ])
            cursor.execute('''INSERT INTO bronze.load_ledger
                (dataset,reporting_year,source_sha256,row_count,source_name)
                VALUES ('repertoire',%s,%s,%s,%s) ON CONFLICT DO NOTHING''',
                (year, sha, len(records), profile['source_file']))
    return {str(p['reporting_year']): p['production_rows'] for _, p in batches}


def load_national(years, mode='file'):
    from psycopg2.extras import Json
    if mode == 'api':
        url = os.getenv('KU091_API_URL', 'https://andmed.stat.ee/api/v1/en/stat/KU091')
        metadata_raw = request_bytes(url)
        metadata = json.loads(metadata_raw)
        raw = request_bytes(url, build_query(metadata, years))
        source_name = url
    elif mode == 'file':
        source_path = Path(os.getenv('KU091_DATA_FILE', ROOT / 'data/ku091/ku091_data.json'))
        metadata_path = Path(os.getenv('KU091_METADATA_FILE', ROOT / 'data/ku091/ku091_metadata.json'))
        raw = source_path.read_bytes()
        metadata_raw = metadata_path.read_bytes()
        metadata = json.loads(metadata_raw)
        source_name = source_path.name
    else:
        raise ValueError('national_mode must be file or api')
    payload = json.loads(raw)
    if payload.get('id') != ['Aasta', 'Kategooria', 'Lavastuse liik / žanr', 'Näitaja']:
        raise ValueError('KU091 dimensions/order changed: review silver extraction SQL')
    # Validate units/meaning before relying on source indicator codes in dbt.
    indicator = next(v for v in metadata['variables'] if v['code'] == 'Näitaja')
    labels = dict(zip(indicator['values'], indicator['valueTexts']))
    if labels.get('3') != 'Performances' or labels.get('5') != 'Attendance, thousands':
        raise ValueError('KU091 indicator definitions changed: review code/unit mapping')
    observations = flatten_jsonstat(payload)
    counts = defaultdict(int)
    non_null = defaultdict(int)
    for row in observations:
        year = int(row['codes']['Aasta'])
        counts[year] += 1
        if row['value'] is not None:
            non_null[year] += 1
    if any(not non_null[y] for y in years):
        raise ValueError('A requested year has no KU091 observations')
    # Include metadata in version identity as definitions may be corrected too.
    sha = hashlib.sha256(raw + b'\x00' + metadata_raw).hexdigest()
    raw_sha = hashlib.sha256(raw).hexdigest()
    archive = Path(os.getenv('RAW_ARCHIVE_DIR', ROOT / 'output/raw'))
    archive.mkdir(parents=True, exist_ok=True)
    (archive / f'ku091_{raw_sha}.json').write_bytes(raw)
    (archive / f'ku091_{sha}_metadata.json').write_bytes(metadata_raw)
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(940902)')
        cursor.execute('''INSERT INTO bronze.national_response
            (source_sha256,payload,metadata,source_name) VALUES (%s,%s,%s,%s)
            ON CONFLICT DO NOTHING''', (sha, Json(payload), Json(metadata), source_name))
        for year in years:
            cursor.execute('''INSERT INTO bronze.national_partition VALUES (%s,%s)
                ON CONFLICT(reporting_year) DO UPDATE SET source_sha256=excluded.source_sha256''',
                (year, sha))
            cursor.execute('''INSERT INTO bronze.load_ledger
                (dataset,reporting_year,source_sha256,row_count,source_name)
                VALUES ('national',%s,%s,%s,%s) ON CONFLICT DO NOTHING''',
                (year, sha, counts[year], source_name))
    return {str(year): counts[year] for year in years}


def check_bronze(years):
    with connect() as connection, connection.cursor() as cursor:
        for year in years:
            cursor.execute('''SELECT count(*) FROM bronze.repertoire
                WHERE reporting_year=%s AND payload->>'theatre_name' IS NOT NULL
                AND payload->>'production_title' IS NOT NULL''', (year,))
            if not cursor.fetchone()[0]:
                raise ValueError(f'No valid repertoire records for {year}')
            cursor.execute('SELECT count(*) FROM bronze.national_partition WHERE reporting_year=%s', (year,))
            if cursor.fetchone()[0] != 1:
                raise ValueError(f'No national partition for {year}')
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--years', type=int, nargs='+', default=[2021, 2022, 2023, 2024, 2025])
    parser.add_argument('--national-mode', choices=['file', 'api'], default='file')
    args = parser.parse_args()
    years = sorted(set(args.years))
    init_db()
    print('Repertoire:', load_repertoire(years))
    print('National:', load_national(years, args.national_mode))
    check_bronze(years)


if __name__ == '__main__':
    main()
