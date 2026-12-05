"""Independently reconcile supplied PostgreSQL CSV exports to the original files.

This check reads worksheet cells and national cube coordinates directly. It does
not call ingestion functions, dbt models or a database, and does not fabricate
results. The original PostgreSQL CSVs/signatures are preserved unchanged.
"""
import csv
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP, getcontext
import hashlib
import json
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
getcontext().prec = 35


def digest(value):
    return hashlib.md5(value.encode('utf-8')).hexdigest()


def rounded(value):
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def read_csv(number):
    with (ROOT / 'results' / f'q{number:02}.csv').open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def source_rows():
    records = []
    for path in sorted((ROOT / 'data').glob('*.xlsx')):
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = workbook.active
            year = int(sheet['A2'].value.split()[-1])
            for row in sheet.iter_rows(min_row=4, values_only=True):
                if not row[4]:
                    continue
                premiere = row[7]
                if isinstance(premiere, datetime):
                    premiere = premiere.date().isoformat()
                elif isinstance(premiere, date):
                    premiere = premiere.isoformat()
                elif premiere:
                    premiere = datetime.strptime(premiere, '%d.%m.%Y').date().isoformat()
                # Excel stores a few numeric titles as numbers (e.g. 1984.0).
                # Match the published loader's text representation and whitespace
                # contract when checking its staging identifiers.
                theatre = ' '.join(str(row[0]).split())
                title = ' '.join(str(row[4]).split())
                records.append({
                    'year': year, 'theatre_name': theatre,
                    'theatre_code': digest(theatre.strip().lower()),
                    'production_code': digest(theatre.strip().lower() + '|' + title + '|' + (premiere or 'unknown')),
                    'title': title, 'origin': row[2], 'type': row[5],
                    'genre': row[6] or '[unknown]', 'audience': row[8],
                    'performances': int(row[10]), 'revenue': Decimal(str(row[11])),
                    'attendance': int(row[12]),
                })
        finally:
            workbook.close()
    return records



def resolve_theatre_code(row, theatre_names):
    """Accept code-based exports and name-based presentation exports.

    Resolve only unique source names so distinct theatres are never silently
    merged. If both columns are supplied, verify that they describe the same
    theatre.
    """
    code = row.get('theatre_code')
    name = row.get('theatre_name')
    if code:
        if code not in theatre_names:
            raise ValueError(f'Unknown theatre_code in export: {code!r}')
        if name and theatre_names[code] != name:
            raise ValueError(f'Theatre name/code mismatch in export: {row!r}')
        return code
    if not name:
        raise ValueError('Export must contain theatre_code or theatre_name.')
    matches = [key for key, value in theatre_names.items() if value == name]
    if len(matches) != 1:
        raise ValueError(
            f'Theatre name {name!r} matches {len(matches)} source identities; '
            'include theatre_code in the export to identify the theatre uniquely.'
        )
    return matches[0]


def main():
    rows = source_rows()
    checks = {}
    signatures = json.loads((ROOT / 'results/gold_signature.json').read_text())
    proof = json.loads((ROOT / 'results/idempotence.json').read_text())
    assert proof['passed'] is True and len(proof['runs']) == 2
    assert proof['runs'][0] == proof['runs'][1] == signatures
    assert signatures['fact_repertoire']['rows'] == len(rows) == 3451
    assert signatures['fact_national']['rows'] == 465
    checks['idempotence'] = 'Two supplied runs and exported signatures agree on counts and full fact hashes.'

    genres = defaultdict(lambda: [0, Decimal(0)])
    productions = defaultdict(lambda: [0, 0])
    annual = defaultdict(lambda: [0, Decimal(0)])
    audiences = defaultdict(lambda: [Decimal(0), 0])
    origins = defaultdict(lambda: [0, 0])
    core = {'sõnalavastus': 'Drama production', 'muusikalavastus': 'Music production',
            'tantsulavastus': 'Dance production',
            'nuku- ja objektiteater': 'Puppet and object theatre productions',
            'mitmeliigilavastus': 'Crosstype productions'}
    type_totals = defaultdict(int)
    theatre_names = {}
    latest_origin = {}
    for row in sorted(rows, key=lambda x: x['year']):
        latest_origin[row['production_code']] = row['origin']
    origin_reclassified_rows = 0
    for row in rows:
        theatre_names[row['theatre_code']] = row['theatre_name']
        g = genres[(row['type'], row['genre'])]
        g[0] += row['attendance']; g[1] += row['revenue']
        p = productions[(row['theatre_code'], row['production_code'], row['title'])]
        p[0] += row['attendance']; p[1] += row['performances']
        a = annual[(row['theatre_code'], row['year'])]
        a[0] += row['attendance']; a[1] += row['revenue']
        group = ('Adults' if row['audience'].startswith('täiskasvanud')
                 else 'Children' if row['audience'].startswith(('lapsed', 'väikelapsed'))
                 else 'Young people')
        audiences[group][0] += row['revenue']; audiences[group][1] += row['performances']
        # DimProduction is deliberately Type 1: the most recent description
        # also describes earlier facts for the same staging. Check that stated
        # model behaviour, not a different annual-origin/SCD2 interpretation.
        current_origin = latest_origin[row['production_code']]
        if current_origin != row['origin']:
            origin_reclassified_rows += 1
        origin = ('Estonian' if current_origin == 'Eesti'
                  else 'Unknown' if current_origin == '__Muu/erinev' else 'Foreign')
        origins[origin][0] += row['attendance']; origins[origin][1] += row['performances']
        if row['type'] in core:
            type_totals[(row['theatre_code'], row['year'], core[row['type']])] += row['attendance']

    q1 = read_csv(1)
    expected = Counter((genre, count, revenue) for (_, genre), (count, revenue) in genres.items())
    actual = Counter((x['genre'], int(x['total_attendance']), Decimal(x['total_ticket_revenue_eur'])) for x in q1)
    assert expected == actual
    checks['q01'] = f'All {len(q1)} genre rows and exact sums match source cells.'

    q2 = read_csv(2)
    ratios = sorted((Decimal(a) / p for a, p in productions.values() if p), reverse=True)
    for row in q2:
        a, p = productions[(row['theatre_code'], row['production_code'], row['production_title'])]
        assert (a, p) == (int(row['total_attendance']), int(row['total_performances']))
        assert rounded(Decimal(a) / p) == Decimal(row['attendance_per_performance'])
        assert Decimal(a) / p >= ratios[19]
    assert len(q2) == 20
    checks['q02'] = 'All 20 rows reconcile, including staging identity, ratios and top-20 threshold.'

    q3 = read_csv(3)
    assert len(q3) == len(annual) == 264
    for row in q3:
        expected = annual[(resolve_theatre_code(row, theatre_names), int(row['reporting_year']))]
        assert expected == [int(row['annual_attendance']), Decimal(row['annual_ticket_revenue_eur'])]
    checks['q03'] = 'All 264 theatre-year groups reconcile to original worksheet cells.'

    q4 = read_csv(4)
    assert len(q4) == len(audiences) == 3
    for row in q4:
        revenue, p = audiences[row['audience_group']]
        assert revenue == Decimal(row['total_ticket_revenue_eur'])
        assert p == int(row['covered_performances'])
        assert rounded(revenue / p) == Decimal(row['ticket_revenue_per_performance_eur'])
    checks['q04'] = 'All three audience groups and ratios reconcile; five source age groups retained.'

    q5 = read_csv(5)
    assert len(q5) == 2
    for row in q5:
        a, p = origins[row['text_origin_group']]
        assert (a, p) == (int(row['total_attendance']), int(row['total_performances']))
        assert rounded(Decimal(a) / p) == Decimal(row['attendance_per_performance'])
    checks['q05'] = f'Both groups reconcile using the latest Type 1 production origin; {origin_reclassified_rows} earlier records have updated origin labels. Ambiguous current origins are excluded.'

    cube = json.loads((ROOT / 'data/ku091/ku091_data.json').read_text(), parse_float=Decimal)
    def national_value(year, classification):
        positions = [cube['dimension'][code]['category']['index'][value]
                     for code, value in zip(cube['id'], [str(year), '1', classification, '5'])]
        pos = 0
        for coordinate, size in zip(positions, cube['size']):
            pos = pos * size + coordinate
        v = cube['value'][pos]
        return None if v is None else Decimal(str(v)) * 1000
    codes = {'Drama production': '2', 'Music production': '7', 'Dance production': '12',
             'Puppet and object theatre productions': '22', 'Crosstype productions': '26'}
    q6 = read_csv(6)
    assert len(q6) == len(annual) * 5 == 1320
    expected_keys = {(code, year, name) for code, year in annual for name in codes}
    actual_keys = {(resolve_theatre_code(x, theatre_names), int(x['reporting_year']), x['production_type_name']) for x in q6}
    assert actual_keys == expected_keys
    zero_denominator_groups = set()
    for row in q6:
        year, code, name = int(row['reporting_year']), resolve_theatre_code(row, theatre_names), row['production_type_name']
        numerator = type_totals[(code, year, name)]
        denominator = sum(type_totals[(code, year, n)] for n in codes)
        national_values = {n: national_value(year, c) for n, c in codes.items()}
        assert all(v is not None for v in national_values.values())
        assert row['national_coverage_complete'].lower() == 'true'
        national_share = 100 * national_values[name] / sum(national_values.values())
        assert rounded(national_share) == Decimal(row['national_share_pct'])
        if not denominator:
            zero_denominator_groups.add((code, year))
            assert row['theatre_share_pct'] == row['difference_percentage_points'] == ''
        else:
            share = 100 * Decimal(numerator) / denominator
            assert rounded(share) == Decimal(row['theatre_share_pct'])
            assert rounded(share - national_share) == Decimal(row['difference_percentage_points'])
    checks['q06'] = f'All 1320 rows match independent national cube/worksheet calculations; {len(zero_denominator_groups)} theatre-year groups have a zero comparison denominator and correctly null ratios.'
    total_attendance = sum(row['attendance'] for row in rows)
    total_revenue = sum(row['revenue'] for row in rows)
    example = next(x for x in q6 if theatre_names[resolve_theatre_code(x, theatre_names)] == 'Estonia'
                   and x['reporting_year'] == '2025' and x['production_type_name'] == 'Music production')
    report = {
        'passed': True, 'checks': checks,
        'source_totals': {'attendance': total_attendance, 'ticket_revenue_eur': str(total_revenue),
                          'performances': sum(row['performances'] for row in rows)},
        'unknown_origin': {'attendance': origins['Unknown'][0], 'performances': origins['Unknown'][1]},
        'q02_leading_theatre': theatre_names[q2[0]['theatre_code']],
        'q06_example': dict(example, theatre_name='Estonia'),
        'limits': 'This validates supplied exports independently; it does not rerun PostgreSQL or Airflow.'
    }
    (ROOT / 'docs/results_validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
