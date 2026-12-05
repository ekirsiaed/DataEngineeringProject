"""Read Theatre Agency annual repertoire XLSX exports without changing them.

This is the file-reading component, not a complete Airflow/dbt pipeline.
Source labels and a raw payload are retained for subsequent dbt transformations.
"""

import argparse
import glob
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re

from openpyxl import load_workbook


HEADERS = (
    'TEATER', 'Autor / dramatiseerija', 'Autor või teksti päritolumaa',
    'Teksti tüüp', 'Lavastuse pealkiri', 'Lavastuse liik', 'Žanr',
    'Esietendus', 'Sihtgrupp', 'Statsionaar', 'Esituskorrad kokku',
    'Piletitulu', 'Külastajaid', 'VEEBIKÜLASTAJAID',
)
FIELDS = (
    'theatre_name', 'author_credit', 'text_origin', 'text_type',
    'production_title', 'production_type', 'genre', 'premiere_date',
    'audience', 'permanent_venue', 'performance_count',
    'ticket_revenue_eur', 'attendance', 'online_attendance',
)
OWNERSHIP_FORMS = {
    'avalik-õiguslik', 'munitsipaal-etendusasutus',
    'riigi osalusega sihtasutusena tegutsevad etendusasutused',
    'eraetendusasutus',
}


class SourceError(ValueError):
    """The workbook cannot safely be interpreted using this source contract."""


def text(value):
    if value is None:
        return None
    result = ' '.join(str(value).split())
    return result or None


def decimal_value(value, field):
    if value is None or value == '':
        return None
    if isinstance(value, bool):
        raise SourceError(f'{field}: boolean is not a number')
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise SourceError(f'{field}: invalid numeric value {value!r}') from exc
    if not number.is_finite() or number < 0:
        raise SourceError(f'{field}: expected a finite nonnegative number')
    return number


def count_value(value, field):
    number = decimal_value(value, field)
    if number is not None and number != number.to_integral_value():
        raise SourceError(f'{field}: expected an integer, got {value!r}')
    return None if number is None else int(number)


def date_value(value):
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    for pattern in ('%d.%m.%Y', '%Y-%m-%d'):
        try:
            return datetime.strptime(str(value).strip(), pattern).date().isoformat()
        except ValueError:
            pass
    raise SourceError(f'Invalid premiere date: {value!r}')


def read_repertoire(path, expected_year=None):
    """Validate one single-sheet annual export and return (records, profile).

    Year comes from workbook content, never from the filename. Unknown layouts,
    group labels and repeated theatre/title/year keys fail explicitly.
    """
    path = Path(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    workbook = load_workbook(path, read_only=True, data_only=False)
    try:
        if len(workbook.worksheets) != 1:
            raise SourceError('Expected one worksheet; select the repertoire export only')
        sheet = workbook.active
        rows = list(sheet.iter_rows(values_only=True))
        if len(rows) < 3 or sheet.max_column != len(HEADERS):
            raise SourceError('Expected a 14-column repertoire export')
        if text(rows[0][0]) != 'Repertuaari koondnimekiri':
            raise SourceError('Unexpected workbook title')
        match = re.fullmatch(r'AASTAL\s+(\d{4})', text(rows[1][0]) or '')
        if not match:
            raise SourceError('Expected AASTAL YYYY in cell A2')
        year = int(match.group(1))
        if expected_year is not None and year != expected_year:
            raise SourceError(f'Expected year {expected_year}, workbook reports {year}')
        if tuple(text(v) for v in rows[2]) != HEADERS:
            raise SourceError('Source headers changed; review the mapping before loading')

        records, seen, groups = [], set(), []
        ownership = None
        for row_number, row in enumerate(rows[3:], 4):
            if all(v is None or v == '' for v in row):
                continue
            if any(isinstance(v, str) and v.startswith('=') for v in row):
                raise SourceError(f'Row {row_number}: formulas require source review')
            if row[0] and all(v is None or v == '' for v in row[1:]):
                ownership = text(row[0])
                if ownership not in OWNERSHIP_FORMS:
                    raise SourceError(f'Row {row_number}: unknown group {ownership!r}')
                groups.append(ownership)
                continue
            if not ownership or not text(row[0]) or not text(row[4]):
                raise SourceError(f'Row {row_number}: missing theatre, title or group')
            record = {field: text(value) for field, value in zip(FIELDS, row)}
            record['premiere_date'] = date_value(row[7])
            for index in (10, 12, 13):
                field = FIELDS[index]
                record[field] = count_value(row[index], field)
            money = decimal_value(row[11], 'ticket_revenue_eur')
            if money is not None and money != money.quantize(Decimal('0.01')):
                raise SourceError(f'Row {row_number}: revenue has sub-cent precision')
            record['ticket_revenue_eur'] = (
                None if money is None else format(money, '.2f')
            )
            key = (year, record['theatre_name'], record['production_title'])
            if key in seen:
                raise SourceError(f'Row {row_number}: duplicate annual production {key}')
            seen.add(key)
            record.update(
                reporting_year=year,
                ownership_form=ownership,
                record_key=hashlib.sha256(
                    json.dumps(key, ensure_ascii=False).encode('utf-8')
                ).hexdigest(),
                source_file=path.name,
                source_sha256=digest,
                source_sheet=sheet.title,
                source_row=row_number,
                raw_payload={
                    header: value.isoformat() if isinstance(value, (date, datetime)) else value
                    for header, value in zip(HEADERS, row)
                },
            )
            records.append(record)
        if not records:
            raise SourceError('No production records found')
        profile = {
            'source_file': path.name, 'source_sha256': digest,
            'reporting_year': year, 'source_columns': len(HEADERS),
            'production_rows': len(records), 'ownership_heading_rows': len(groups),
            'theatre_count': len({r['theatre_name'] for r in records}),
            'production_types': dict(Counter(r['production_type'] for r in records)),
            'audiences': dict(Counter(r['audience'] for r in records)),
            'totals': {
                field: sum(r[field] or 0 for r in records)
                for field in ('performance_count', 'attendance', 'online_attendance')
            },
            'missing_measures': {
                field: sum(r[field] is None for r in records)
                for field in ('performance_count', 'attendance', 'online_attendance',
                              'ticket_revenue_eur')
            },
            'grain_check': 'unique reporting_year + theatre_name + production_title',
        }
        profile['totals']['ticket_revenue_eur'] = format(sum(
            (Decimal(r['ticket_revenue_eur']) for r in records
             if r['ticket_revenue_eur'] is not None), Decimal('0.00')
        ), '.2f')
        return records, profile
    finally:
        workbook.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', nargs='+', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--expected-year', type=int)
    args = parser.parse_args()
    input_paths = []
    for pattern in args.inputs:
        matches = sorted(glob.glob(str(pattern)))
        if not matches:
            parser.error(f'No files found: {pattern}')
        input_paths.extend(Path(match).resolve() for match in matches)
    input_paths = list(dict.fromkeys(input_paths))
    results = [read_repertoire(path, args.expected_year) for path in input_paths]
    years = [profile['reporting_year'] for _, profile in results]
    if len(set(years)) != len(years):
        parser.error('Supply one source version per year in each invocation')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for records, profile in results:
        stem = f"repertoire_{profile['reporting_year']}"
        payload = ''.join(json.dumps(r, ensure_ascii=False, allow_nan=False) + '\n'
                          for r in records)
        target = args.output_dir / f'{stem}.jsonl'
        temporary = target.with_suffix('.jsonl.tmp')
        temporary.write_text(payload, encoding='utf-8')
        temporary.replace(target)
        (args.output_dir / f'{stem}_profile.json').write_text(
            json.dumps(profile, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
        print(json.dumps({'year': profile['reporting_year'],
                          'rows': len(records), 'output': str(target)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
