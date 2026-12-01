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

    cur.execute("SELECT CURRENT_ROLE(), CURRENT_DATABASE()")
    print("Role / database:", cur.fetchone())

    print("\nTables and views DBT_ROLE can see:")
    cur.execute("""
        SELECT TABLE_SCHEMA, TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_SCHEMA <> 'INFORMATION_SCHEMA'
        ORDER BY 1, 2
    """)
    for schema, table in cur.fetchall():
        print(f"  {schema}.{table}")

    print("\nSchemas DBT_ROLE can see:")
    cur.execute("SHOW SCHEMAS")
    for row in cur.fetchall():
        print(" ", row[1])
finally:
    conn.close()