"""Reconcile all genuine annual exports shipped with the user's repository."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ingestion.repertoire import read_repertoire


ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    2021: (587, 49, 4912, 664987, '7965185.58'),
    2022: (673, 52, 6900, 1141080, '14955789.50'),
    2023: (734, 55, 7351, 1347367, '20028496.45'),
    2024: (739, 55, 7353, 1283456, '22649786.87'),
    2025: (718, 53, 7437, 1306403, '26548130.34'),
}


class AnnualExportTests(unittest.TestCase):
    def test_all_years_and_cross_year_keys(self):
        keys = set()
        for year, expected in EXPECTED.items():
            with self.subTest(year=year):
                records, profile = read_repertoire(ROOT / f'data/teatri_statistika{year}.xlsx', year)
                actual = (len(records), profile['theatre_count'],
                          profile['totals']['performance_count'],
                          profile['totals']['attendance'],
                          profile['totals']['ticket_revenue_eur'])
                self.assertEqual(actual, expected)
                self.assertTrue(all(v == 0 for v in profile['missing_measures'].values()))
                keys.update(r['record_key'] for r in records)
        self.assertEqual(len(keys), 3451)

    def test_quoted_glob_and_repeated_cli_output(self):
        with tempfile.TemporaryDirectory() as output:
            command = [sys.executable, '-m', 'ingestion.repertoire', 'data/*.xlsx',
                       '--output-dir', output]
            subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
            before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in Path(output).glob('*')}
            self.assertEqual(len(before), 10)
            subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
            after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in Path(output).glob('*')}
            self.assertEqual(before, after)

    def test_unmatched_glob_is_clear_error(self):
        with tempfile.TemporaryDirectory() as output:
            result = subprocess.run(
                [sys.executable, '-m', 'ingestion.repertoire', 'data/no-such-file*.xlsx',
                 '--output-dir', output], cwd=ROOT, capture_output=True, text=True
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('No files found', result.stderr)
            self.assertEqual(list(Path(output).iterdir()), [])
