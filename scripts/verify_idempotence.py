"""Run actual bronze loading + dbt twice and compare gold content signatures.

Run inside the built Airflow image after its databases are available. This is
database evidence only; capture successful Airflow DAG runs separately as well.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

from ingestion.results import signature
from ingestion.warehouse import ROOT, init_db, load_repertoire, load_national, check_bronze

years=[2021,2022,2023,2024,2025]
init_db()
results=[]
for _ in range(2):
    load_repertoire(years)
    load_national(years,'file')
    check_bronze(years)
    subprocess.run(['/opt/dbt/bin/dbt','build','--project-dir',str(ROOT/'dbt'),
                    '--profiles-dir',str(ROOT/'dbt')],check=True)
    results.append(signature())
if results[0]!=results[1]:
    raise SystemExit('FAIL: gold rows or values changed across identical input runs')
out=ROOT/'output/results'
out.mkdir(parents=True,exist_ok=True)
(out/'idempotence.json').write_text(json.dumps({'passed':True,'runs':results},indent=2)+'\n')
print('PASS: identical fact row counts, keys and measure contents across both runs')
