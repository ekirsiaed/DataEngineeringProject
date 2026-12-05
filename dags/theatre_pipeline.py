"""Year-parameterised two-source refresh; no network calls during DAG parsing."""
from datetime import datetime, timedelta
import os
import subprocess

from airflow import DAG
from airflow.models.param import Param
from airflow.operators.python import PythonOperator
from ingestion.warehouse import init_db, load_repertoire, load_national, check_bronze


def years_from(context):
    years = context['params']['years']
    return sorted(set(int(y) for y in years))


def repertoire_task(**context):
    return load_repertoire(years_from(context))


def national_task(**context):
    return load_national(years_from(context), context['params']['national_mode'])


def quality_task(**context):
    return check_bronze(years_from(context))


def dbt_task():
    root = os.getenv('PROJECT_ROOT', '/opt/project')
    subprocess.run(['/opt/dbt/bin/dbt', 'build', '--project-dir', root + '/dbt',
                    '--profiles-dir', root + '/dbt'], check=True, cwd=root)


with DAG(
    dag_id='theatre_warehouse', start_date=datetime(2026, 1, 1), schedule=None,
    catchup=False, max_active_runs=1,
    default_args={'retries': 2, 'retry_delay': timedelta(seconds=20)},
    params={
        'years': Param([2021, 2022, 2023, 2024, 2025], type='array', minItems=1,
                       items={'type': 'integer', 'minimum': 2007, 'maximum': 2100}),
        'national_mode': Param('api', enum=['file', 'api']),
    },
    description='Two-source bronze ingestion, quality gate and dbt silver/gold build',
) as dag:
    initialise = PythonOperator(task_id='initialise_bronze', python_callable=init_db)
    repertoire = PythonOperator(task_id='load_repertoire', python_callable=repertoire_task)
    national = PythonOperator(task_id='load_ku091', python_callable=national_task)
    quality = PythonOperator(task_id='check_bronze', python_callable=quality_task)
    build = PythonOperator(task_id='dbt_build_and_test', python_callable=dbt_task)
    initialise >> [repertoire, national] >> quality >> build
