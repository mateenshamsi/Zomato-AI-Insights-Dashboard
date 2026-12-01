import os
from dotenv import load_dotenv
import snowflake.connector

load_dotenv()

conn = snowflake.connector.connect(
    account=os.getenv("SNOWFLAKE_ACCOUNT"),
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
    database=os.getenv("SNOWFLAKE_DATABASE"),
    role="DBT_ROLE",
    enable_server_session_keep_alive_auto_detection=False,
)
try:
    cur = conn.cursor()
    cur.execute("""
        SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE COLUMN_NAME ILIKE '%PAY%'
           OR (TABLE_SCHEMA = 'MARTS' AND TABLE_NAME = 'FACT_ORDERS')
        ORDER BY 1, 2, ORDINAL_POSITION
    """)
    for schema, table, col in cur.fetchall():
        print(f"{schema}.{table}.{col}")
finally:
    conn.close()