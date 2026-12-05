"""Execute six analytical PostgreSQL queries and export their actual results."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from ingestion.warehouse import ROOT, connect


def signature():
    result = {}
    with connect() as connection, connection.cursor() as cursor:
        for table, key in [('fact_repertoire','repertoire_key'),('fact_national','national_key')]:
            # Identifiers here are fixed literals controlled by this program.
            cursor.execute(f'''SELECT count(*),md5(coalesce(string_agg(to_jsonb(t)::text,
                '' ORDER BY {key}),'')) FROM gold.{table} t''')
            count, digest = cursor.fetchone()
            result[table] = {'rows': count, 'content_hash': digest}
    return result


def export_results(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with connect() as connection, connection.cursor() as cursor:
        for path in sorted((ROOT/'queries').glob('q*.sql')):
            cursor.execute(path.read_text(encoding='utf-8'))
            with (directory/(path.stem+'.csv')).open('w',encoding='utf-8',newline='') as f:
                writer=csv.writer(f)
                writer.writerow([c.name for c in cursor.description])
                writer.writerows(cursor.fetchall())
    (directory/'gold_signature.json').write_text(json.dumps(signature(),indent=2)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',default=str(ROOT/'output/results'))
    args=parser.parse_args()
    export_results(args.output_dir)
    print(json.dumps(signature(),indent=2))


if __name__=='__main__':main()
