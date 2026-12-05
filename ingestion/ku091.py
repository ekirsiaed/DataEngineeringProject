"""Download KU091 metadata and JSON-stat2 observations, or inspect a saved response.

No indicator names, units, category definitions or national results are invented.
They are carried through from the actual API response for subsequent mapping.
"""

import argparse
from collections import Counter
from decimal import Decimal
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


DEFAULT_URL = 'https://andmed.stat.ee/api/v1/en/stat/KU091'


def json_text(value):
    def encode(item):
        if isinstance(item, Decimal):
            return str(item)
        raise TypeError(f'Cannot serialise {type(item).__name__}')
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False,
                      default=encode) + '\n'


def atomic_write(path, payload):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_bytes(payload)
    temporary.replace(path)


def request_bytes(url, query=None, attempts=3):
    body = None if query is None else json.dumps(query).encode('utf-8')
    request = Request(url, data=body, headers={
        'Accept': 'application/json',
        'Content-Type': 'application/json',
        'User-Agent': 'EstonianTheatreCourseProject/0.1',
    }, method='GET' if body is None else 'POST')
    for attempt in range(attempts):
        try:
            with urlopen(request, timeout=60) as response:
                return response.read()
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise RuntimeError(
                    f'KU091 HTTP {exc.code}. No source observations were fabricated. '
                    'If access is blocked, run this script on a network that permits '
                    'the Statistics Estonia API, or supply an exported JSON-stat2 file.'
                ) from exc
            time.sleep(2 ** attempt)
        except URLError as exc:
            if attempt == attempts - 1:
                raise RuntimeError(f'KU091 network request failed: {exc.reason}') from exc
            time.sleep(2 ** attempt)
    raise RuntimeError('No API response')


def build_query(metadata, years=None):
    variables = metadata.get('variables', [])
    if not variables:
        raise ValueError('Response contains no PxWeb variable metadata')
    query = []
    time_variables = [v for v in variables if v.get('time')]
    if years and len(time_variables) != 1:
        raise ValueError('Cannot identify exactly one year dimension')
    for variable in variables:
        if variable.get('time') and years:
            selected = [str(year) for year in years]
            unavailable = set(selected) - set(variable['values'])
            if unavailable:
                raise ValueError(
                    f'Years unavailable in KU091: {sorted(unavailable)}. '
                    f"Available: {variable['values']}"
                )
            selection = {'filter': 'item', 'values': selected}
        else:
            selection = {'filter': 'all', 'values': ['*']}
        query.append({'code': variable['code'], 'selection': selection})
    return {'query': query, 'response': {'format': 'json-stat2'}}


def flatten_jsonstat(dataset):
    """Expand a JSON-stat2 cube in declared dimension order, preserving nulls/status.

    Lists and sparse dictionaries are accepted for observations. Codes and labels
    stay separate; the metadata file retains unit metadata and hierarchy details.
    """
    ids, sizes = dataset.get('id'), dataset.get('size')
    if not ids or not sizes or len(ids) != len(sizes) or len(set(ids)) != len(ids):
        raise ValueError('Expected JSON-stat2 id/size dimensions')
    members = []
    for code, size in zip(ids, sizes):
        category = dataset['dimension'][code]['category']
        index = category['index']
        if isinstance(index, dict):
            ordered = sorted(index, key=index.get)
            if sorted(index.values()) != list(range(size)):
                raise ValueError(f'Invalid index positions for {code}')
        else:
            ordered = list(index)
        if len(ordered) != size:
            raise ValueError(f'Dimension size mismatch for {code}')
        labels = category.get('label', {})
        members.append([(item, labels.get(item, item)) for item in ordered])
    expected_size = 1
    for size in sizes:
        expected_size *= size
    values = dataset.get('value')
    if not isinstance(values, (dict, list)):
        raise ValueError('Expected a JSON-stat2 observation list or sparse dictionary')
    if isinstance(values, list) and len(values) != expected_size:
        raise ValueError('Observation count does not match the cube dimensions')
    if isinstance(values, dict):
        if any(not str(k).isdigit() or not 0 <= int(k) < expected_size for k in values):
            raise ValueError('Sparse observation index outside the cube')
    statuses = dataset.get('status', {})
    records = []
    for position, combination in enumerate(product(*members)):
        record = {'codes': {}, 'labels': {}}
        for code, (member, label) in zip(ids, combination):
            record['codes'][code] = member
            record['labels'][code] = label
        value = values[position] if isinstance(values, list) else values.get(str(position))
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float, Decimal))):
            raise ValueError(f'Observation {position} is not numeric or null')
        record['value'] = value
        record['status'] = (
            statuses[position] if isinstance(statuses, list) and position < len(statuses)
            else statuses.get(str(position)) if isinstance(statuses, dict)
            else statuses if isinstance(statuses, str) else None
        )
        records.append(record)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default=os.getenv('KU091_API_URL', DEFAULT_URL))
    parser.add_argument('--years', type=int, nargs='+')
    parser.add_argument('--metadata-only', action='store_true')
    parser.add_argument('--from-file', type=Path, help='Read a genuine saved JSON-stat2 response')
    parser.add_argument('--output-dir', type=Path, default=Path('output/ku091'))
    args = parser.parse_args()
    if args.from_file and (args.years or args.metadata_only):
        parser.error('--from-file cannot be combined with --years or --metadata-only')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.from_file:
        raw = args.from_file.read_bytes()
    else:
        parsed_url = urlparse(args.url)
        if parsed_url.scheme != 'https' or parsed_url.hostname != 'andmed.stat.ee':
            parser.error('Use the official HTTPS Statistics Estonia API endpoint')
        raw_metadata = request_bytes(args.url)
        metadata = json.loads(raw_metadata)
        if not metadata.get('variables'):
            raise ValueError('Expected PxWeb metadata, not an HTML error page')
        atomic_write(args.output_dir / 'ku091_metadata.json', raw_metadata)
        print(json_text({'dimensions': [
            {'code': v['code'], 'name': v['text'], 'values': len(v['values']),
             'is_time': v.get('time', False)} for v in metadata['variables']
        ]}))
        if args.metadata_only:
            return
        query = build_query(metadata, args.years)
        raw = request_bytes(args.url, query)
        atomic_write(args.output_dir / 'ku091_query.json', json_text(query).encode('utf-8'))
    dataset = json.loads(raw, parse_float=Decimal)
    records = flatten_jsonstat(dataset)
    profile = {
        'dataset': 'KU091', 'source_sha256': hashlib.sha256(raw).hexdigest(),
        'source': str(args.from_file) if args.from_file else args.url,
        'dimensions': {code: size for code, size in zip(dataset['id'], dataset['size'])},
        'observation_cells': len(records),
        'non_null_cells': sum(r['value'] is not None for r in records),
        'null_cells': sum(r['value'] is None for r in records),
        'status_counts': dict(Counter(str(r['status']) for r in records)),
        'note': 'Cells are indicator observations, not the row count of a pivoted fact table. '
                'Do not sum parent totals with constituent genres or overlapping theatre categories.',
    }
    atomic_write(args.output_dir / 'ku091_data.json', raw)
    lines = ''.join(json.dumps(r, ensure_ascii=False, default=str) + '\n' for r in records)
    atomic_write(args.output_dir / 'ku091_flat.jsonl', lines.encode('utf-8'))
    atomic_write(args.output_dir / 'ku091_profile.json', json_text(profile).encode('utf-8'))
    print(json_text(profile))


if __name__ == '__main__':
    main()
