from datetime import datetime, timedelta

from airflow.sdk import DAG  # type: ignore[import-untyped]
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator  # type: ignore[import-untyped]
from airflow.providers.standard.operators.bash import BashOperator  # type: ignore[import-untyped]

DBT = "/opt/airflow/dbt_venv/bin/dbt"
DBT_PROJECT = "/opt/airflow/dbt/zomato"

COPY_RAW = [
    "COPY INTO ZOMATO.RAW.restaurants FROM @ZOMATO.RAW.ZOMATO_RAW_STAGE/restaurants/ ON_ERROR='CONTINUE'",
    "COPY INTO ZOMATO.RAW.users FROM @ZOMATO.RAW.ZOMATO_RAW_STAGE/users/ ON_ERROR='CONTINUE'",
    "COPY INTO ZOMATO.RAW.food FROM @ZOMATO.RAW.ZOMATO_RAW_STAGE/food/ ON_ERROR='CONTINUE'",
    "COPY INTO ZOMATO.RAW.menu FROM @ZOMATO.RAW.ZOMATO_RAW_STAGE/menu/ ON_ERROR='CONTINUE'",
    "COPY INTO ZOMATO.RAW.orders FROM @ZOMATO.RAW.ZOMATO_RAW_STAGE/orders/ ON_ERROR='CONTINUE'",
    "COPY INTO ZOMATO.RAW.order_items FROM @ZOMATO.RAW.ZOMATO_RAW_STAGE/order_items/ ON_ERROR='CONTINUE'",
    "COPY INTO ZOMATO.RAW.reviews FROM @ZOMATO.RAW.ZOMATO_RAW_STAGE/reviews/ ON_ERROR='CONTINUE'",
]

default_args = {
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="zomato_batch",
    start_date=datetime(2024, 1, 1),
    schedule="@daily",
    catchup=False,
    default_args=default_args,
    tags=["zomato", "batch", "dbt"],
    doc_md="Zomato batch data load and dbt transformations",
) as dag:

    reload_raw = SQLExecuteQueryOperator(
        task_id="reload_raw",
        conn_id="Snowflake_default",
        sql=COPY_RAW,
        split_statements=True,
        autocommit=True,
        # Overrides the connection so the right role/warehouse/database are always used
        hook_params={
            "role": "DBT_ROLE",
            "warehouse": "ZOMATO_WH",
            "database": "ZOMATO",
            "schema": "RAW",
        },
    )

    dbt_build_core = BashOperator(
        task_id="dbt_build_code",
        bash_command=(
            f"{DBT} build "
            f"--project-dir {DBT_PROJECT} "
            f"--profiles-dir {DBT_PROJECT}/profiles"
        ),
    )
    enrich_reviews = BashOperator(
        task_id = "enrich_reviews",
        bash_command= f"python/opt/airflow/ai/enrich_reviews.py "
    )
    dbt_build_ai = BashOperator(
        task_id = "dbt_build_ai",
        bash_command= f"{DBT} build --select tag:ai --project-dir {DBT_PROJECT} --profiles-dir {DBT_PROJECT}/profiles"

    )
    # Run dbt only after the raw load succeeds
    reload_raw >> dbt_build_core