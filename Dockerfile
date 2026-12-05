FROM apache/airflow:2.10.5-python3.11
USER root
RUN mkdir -p /opt/dbt /opt/project/output /opt/project/dbt/target /opt/project/dbt/logs && chown -R airflow:root /opt/dbt /opt/project
USER airflow
RUN pip install --no-cache-dir "apache-airflow==2.10.5" "openpyxl==3.1.5" "psycopg2-binary==2.9.10"
# Keep dbt dependencies separate from Airflow's dependency set.
RUN python -m venv /opt/dbt && /opt/dbt/bin/pip install --no-cache-dir "dbt-core==1.9.1" "dbt-postgres==1.9.0"
COPY --chown=airflow:root . /opt/project
ENV PYTHONPATH=/opt/project PROJECT_ROOT=/opt/project DBT_PROFILES_DIR=/opt/project/dbt
WORKDIR /opt/project
