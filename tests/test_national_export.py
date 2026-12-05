"""Checks against the genuine attached KU091 response, not protocol fixtures."""
from decimal import Decimal
import json
from pathlib import Path
import unittest

from ingestion.ku091 import build_query,flatten_jsonstat

ROOT=Path(__file__).resolve().parents[1]


class NationalSourceTests(unittest.TestCase):
    def test_source_cube_and_year_2025(self):
        raw=json.loads((ROOT/'data/ku091/ku091_data.json').read_text(encoding='utf-8'),parse_float=Decimal)
        metadata=json.loads((ROOT/'data/ku091/ku091_metadata.json').read_text(encoding='utf-8'))
        rows=flatten_jsonstat(raw)
        self.assertEqual(len(rows),12369)
        self.assertEqual(sum(r['value'] is not None for r in rows),7907)
        build_query(metadata,[2021,2022,2023,2024,2025])
        selected=[r for r in rows if r['codes']=={
            'Aasta':'2025','Kategooria':'1','Lavastuse liik / žanr':'1','Näitaja':'5'}]
        self.assertEqual(selected[0]['value'],Decimal('1288.4'))
        self.assertEqual(selected[0]['value']*1000,Decimal('1288400'))

    def test_source_counts_are_integral(self):
        raw=json.loads((ROOT/'data/ku091/ku091_data.json').read_text(encoding='utf-8'),parse_float=Decimal)
        for row in flatten_jsonstat(raw):
            if row['codes']['Näitaja'] in ('1','2','3','4') and row['value'] is not None:
                value=Decimal(str(row['value']))
                self.assertGreaterEqual(value,0)
                self.assertEqual(value,value.to_integral_value())
