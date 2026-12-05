"""Explicitly synthetic protocol fixtures; these are not KU091 observations."""
from decimal import Decimal
import unittest

from ingestion.ku091 import build_query, flatten_jsonstat


def example_cube(values):
    return {
        'class': 'dataset', 'id': ['Year', 'Measure'], 'size': [2, 2],
        'dimension': {
            'Year': {'category': {'index': {'2024': 1, '2023': 0}}},
            'Measure': {'category': {
                'index': ['A', 'B'], 'label': {'A': 'Example A', 'B': 'Example B'}
            }},
        }, 'value': values,
    }


class JsonStatTests(unittest.TestCase):
    def test_dimension_order_null_and_zero(self):
        records = flatten_jsonstat(example_cube([1, None, 0, Decimal('2.50')]))
        self.assertEqual(records[0]['codes'], {'Year': '2023', 'Measure': 'A'})
        self.assertEqual(records[2]['codes'], {'Year': '2024', 'Measure': 'A'})
        self.assertIsNone(records[1]['value'])
        self.assertEqual(records[2]['value'], 0)
        self.assertEqual(records[3]['value'], Decimal('2.50'))

    def test_sparse_values_and_status(self):
        cube = example_cube({'0': 10, '3': 20})
        cube['status'] = {'1': 'missing'}
        records = flatten_jsonstat(cube)
        self.assertIsNone(records[1]['value'])
        self.assertEqual(records[1]['status'], 'missing')
        self.assertEqual(records[3]['value'], 20)

    def test_incomplete_dense_response_is_rejected(self):
        with self.assertRaises(ValueError):
            flatten_jsonstat(example_cube([1]))

    def test_html_or_error_json_is_rejected(self):
        with self.assertRaises(ValueError):
            flatten_jsonstat({'error': '403 Forbidden'})

    def test_year_selection_checks_metadata(self):
        metadata = {'variables': [
            {'code': 'Year', 'time': True, 'values': ['2023', '2024']},
            {'code': 'Measure', 'values': ['A', 'B']},
        ]}
        query = build_query(metadata, [2024])
        self.assertEqual(query['query'][0]['selection']['values'], ['2024'])
        self.assertEqual(query['query'][1]['selection']['filter'], 'all')
        with self.assertRaises(ValueError):
            build_query(metadata, [2025])
