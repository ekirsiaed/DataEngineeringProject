"""Boundary checks and reconciliation against the supplied, unmodified export."""
from decimal import Decimal
import os
from pathlib import Path
import unittest

from ingestion.repertoire import SourceError, count_value, date_value, decimal_value, read_repertoire


class ValueTests(unittest.TestCase):
    def test_missing_is_distinct_from_zero(self):
        self.assertIsNone(count_value(None, 'attendance'))
        self.assertEqual(count_value(0.0, 'attendance'), 0)

    def test_fractional_attendance_is_rejected(self):
        with self.assertRaises(SourceError):
            count_value(1.5, 'attendance')

    def test_invalid_measures_are_rejected(self):
        for value in (-1, float('inf'), float('nan'), 'not a number', True):
            with self.subTest(value=value), self.assertRaises(SourceError):
                decimal_value(value, 'measure')

    def test_dates(self):
        self.assertEqual(date_value('09.02.2024'), '2024-02-09')
        self.assertIsNone(date_value(None))
        with self.assertRaises(SourceError):
            date_value('31.02.2024')


@unittest.skipUnless(os.environ.get('REPERTOIRE_SAMPLE'), 'Set REPERTOIRE_SAMPLE for source checks')
class SourceTests(unittest.TestCase):
    def test_actual_2025_export(self):
        records, profile = read_repertoire(Path(os.environ['REPERTOIRE_SAMPLE']), 2025)
        self.assertEqual(profile['production_rows'], 718)
        self.assertEqual(profile['ownership_heading_rows'], 4)
        self.assertEqual(profile['theatre_count'], 53)
        self.assertEqual(profile['totals']['performance_count'], 7437)
        self.assertEqual(profile['totals']['attendance'], 1306403)
        self.assertEqual(profile['totals']['online_attendance'], 941)
        self.assertEqual(profile['totals']['ticket_revenue_eur'], '26548130.34')
        self.assertEqual(Decimal(records[0]['ticket_revenue_eur']), Decimal('76500.13'))
        self.assertEqual(len({r['record_key'] for r in records}), 718)

    def test_wrong_year_is_rejected(self):
        with self.assertRaises(SourceError):
            read_repertoire(Path(os.environ['REPERTOIRE_SAMPLE']), 2024)

    def test_repeated_read_is_deterministic(self):
        source = Path(os.environ['REPERTOIRE_SAMPLE'])
        self.assertEqual(read_repertoire(source), read_repertoire(source))


if __name__ == '__main__':
    unittest.main()
