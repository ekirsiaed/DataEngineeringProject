"""Idempotent local course-stack metadata/user initialisation."""
import json
import os
import subprocess

subprocess.run(['airflow','db','migrate'],check=True)
result=subprocess.run(['airflow','users','list','--output','json'],
                      check=True,capture_output=True,text=True)
users=json.loads(result.stdout)
if not any(user['username']==os.environ['AIRFLOW_ADMIN_USER'] for user in users):
    subprocess.run(['airflow','users','create','--username',os.environ['AIRFLOW_ADMIN_USER'],
                    '--password',os.environ['AIRFLOW_ADMIN_PASSWORD'],
                    '--firstname','Theatre','--lastname','Admin','--role','Admin',
                    '--email','local@example.invalid'],check=True)
