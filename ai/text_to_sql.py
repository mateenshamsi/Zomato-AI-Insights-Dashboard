import os
import re
import json
import pandas as pd
import streamlit as st
import snowflake.connector
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

MODEL = "openai/gpt-4o-mini"  # OpenRouter "provider/model" format

# "replace" removed: REPLACE() is a harmless SQL function, and the
# query must start with SELECT/WITH anyway.
FORBIDDEN_WORDS = ["drop", "delete", "truncate", "alter", "update",
                   "insert", "create", "grant", "revoke", "merge", "call"]

EXAMPLE_QUESTIONS = [
    "Top 10 cities by GMV",
    "Which cuisine has the most orders?",
    "Average delivery time by city, worst first",
    "Cancel rate by payment method",
]

client = OpenAI(
    api_key=os.getenv("OPENROUTER_API_KEY"),
    base_url="https://openrouter.ai/api/v1",
)


@st.cache_resource
def get_connection():
    return snowflake.connector.connect(
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        database=os.getenv("SNOWFLAKE_DATABASE"),
        schema="MARTS",
        role="DBT_ROLE",
        enable_server_session_keep_alive_auto_detection=False,
    )


@st.cache_data
def load_schema_description():
    """Build the table/column list from Snowflake so names never drift."""
    cur = get_connection().cursor()
    cur.execute("""
        SELECT TABLE_NAME, COLUMN_NAME
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = 'MARTS'
        ORDER BY TABLE_NAME, ORDINAL_POSITION
    """)
    tables = {}
    for table, column in cur.fetchall():
        tables.setdefault(table, []).append(column.lower())
    return "\n".join(f"{t}({', '.join(cols)})" for t, cols in tables.items())


def get_system_prompt():
    return f"""
You are a Snowflake SQL expert. Write ONE SELECT query that answers the question.

Rules:
- SELECT queries only, never modify data.
- Use bare table names exactly as listed below (no database or schema prefix).
- Use ONLY the tables and columns listed below. Never invent names.
- Add a LIMIT of 100 or less, unless the question asks for a single total.
- Reply as JSON in this exact format: {{"sql": "your query here"}}

Tables available (Snowflake):
{load_schema_description()}

Note: gmv means delivered revenue. Prefer the MART_ tables when they fit the question.
"""


def generate_sql(question, previous_sql=None, error=None):
    messages = [
        {"role": "system", "content": get_system_prompt()},
        {"role": "user", "content": question},
    ]
    if previous_sql and error:
        messages.append({"role": "assistant", "content": json.dumps({"sql": previous_sql})})
        messages.append({
            "role": "user",
            "content": f"That query failed with this Snowflake error:\n{error}\n"
                       "Fix it. Use only tables and columns from the schema list, "
                       "and make sure every column exists in the table in FROM. "
                       'Reply as JSON: {"sql": "..."}'
        })

    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=messages,
    )
    answer = response.choices[0].message.content.strip()
    if answer.startswith("```"):
        answer = answer.strip("`").removeprefix("json").strip()

    sql = json.loads(answer)["sql"]
    sql = sql.replace("ZOMATO.MARTS.", "").replace("ZOMATO.", "")
    return sql.strip().rstrip(";")

def is_safe(sql):
    lowered = sql.lower().strip()

    if not lowered.startswith(("select", "with")):
        return False

    if ";" in lowered:  # blocks multiple statements
        return False

    for word in FORBIDDEN_WORDS:
        if re.search(rf"\b{word}\b", lowered):  # whole words only
            return False

    return True


def run_query(sql):
    cursor = get_connection().cursor()
    try:
        return cursor.execute(sql).fetch_pandas_all()
    finally:
        cursor.close()


st.title("Chat with your Zomato Data")
st.caption(f"Ask in English, {MODEL} writes the SQL, Snowflake runs it")

with st.sidebar:
    st.header("Example Questions")
    for q in EXAMPLE_QUESTIONS:
        st.markdown(f" - {q}")

question = st.text_input(
    "Enter your question here",
    placeholder="e.g. Top 10 restaurants by revenue in Bangalore",
)
if question:
    sql = generate_sql(question)
    df, error = None, None

    for attempt in range(2):  # first try + one repair
        if not is_safe(sql):
            st.error("The generated SQL is not safe to run. Please modify your question.")
            st.stop()
        try:
            df = run_query(sql)
            break
        except Exception as e:
            error = str(e)
            if attempt == 0:
                sql = generate_sql(question, previous_sql=sql, error=error)

    st.code(sql, language="sql")

    if df is None:
        st.error(f"Error running query: {error}")
    else:
        st.success(f"{len(df)} rows returned")
        st.dataframe(df, hide_index=True)
        if len(df.columns) == 2 and pd.api.types.is_numeric_dtype(df.iloc[:, 1]):
            st.bar_chart(df, x=df.columns[0], y=df.columns[1])