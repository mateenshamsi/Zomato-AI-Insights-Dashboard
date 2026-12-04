import os
import re
import json
import pandas as pd
import streamlit as st
import snowflake.connector
from openai import OpenAI
from dotenv import load_dotenv
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import load_pem_private_key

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


# ---------------------------------------------------------------
# Snowflake connection (key-pair / JWT)
# ---------------------------------------------------------------
def get_connection():
    config = st.secrets["snowflake"]

    private_key = load_pem_private_key(
        config["private_key"].encode("utf-8"),
        password=config["private_key_passphrase"].encode("utf-8"),
    )

    private_key_der = private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )

    return snowflake.connector.connect(
        account=config["account"],
        user=config["user"],
        authenticator="SNOWFLAKE_JWT",
        private_key=private_key_der,
        warehouse=config["warehouse"],
        database=config["database"],
        schema=config["schema"],
        role=config["role"],
        login_timeout=30,
        network_timeout=60,
    )


@st.cache_data(ttl=3600)
def load_schema_description():
    """Return the schema as text: TABLE_NAME (COL1, COL2, ...) one per line."""
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute("""
            SELECT TABLE_NAME, COLUMN_NAME
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = 'MARTS'
            ORDER BY TABLE_NAME, ORDINAL_POSITION
        """)
        rows = cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

    tables = {}
    for table_name, column_name in rows:
        tables.setdefault(table_name, []).append(column_name)

    return "\n".join(
        f"- {table} ({', '.join(cols)})" for table, cols in tables.items()
    )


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


# ---------------------------------------------------------------
# Text -> SQL
# ---------------------------------------------------------------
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


# ---------------------------------------------------------------
# Run the query and return a clean DataFrame
# ---------------------------------------------------------------
def run_query(sql: str) -> pd.DataFrame:
    connection = get_connection()
    try:
        cur = connection.cursor()
        try:
            cur.execute(sql)
            columns = [c[0] for c in cur.description]
            rows = cur.fetchall()
        finally:
            cur.close()
    finally:
        connection.close()

    df = pd.DataFrame(rows, columns=columns)

    # Snowflake returns NUMBER columns as Decimal objects; convert to real numbers
    for col in df.columns:
        if df[col].dtype == object:
            try:
                df[col] = pd.to_numeric(df[col])
            except (ValueError, TypeError):
                pass

    return df


def prettify_columns(df: pd.DataFrame) -> pd.DataFrame:
    """CITY -> City, AVG_DELIVERY_TIME -> Avg Delivery Time, GMV stays GMV."""
    def pretty(name):
        words = name.replace("_", " ").split()
        return " ".join(w if len(w) <= 3 else w.title() for w in words)

    df = df.copy()
    df.columns = [pretty(c) for c in df.columns]
    return df


def show_table(df: pd.DataFrame):
    formats = {}
    for col in df.select_dtypes("number").columns:
        if pd.api.types.is_integer_dtype(df[col]):
            formats[col] = "{:,}"
        else:
            formats[col] = "{:,.2f}"
    st.dataframe(df.style.format(formats), hide_index=True, use_container_width=True)


# ---------------------------------------------------------------
# UI
# ---------------------------------------------------------------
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
    elif df.empty:
        st.info("The query ran but returned no rows.")
    else:
        df = prettify_columns(df)
        st.success(f"{len(df)} row(s) returned")
        show_table(df)

        # Bar chart when the result is label + number
        if len(df.columns) == 2 and pd.api.types.is_numeric_dtype(df.iloc[:, 1]):
            try:
                st.bar_chart(df, x=df.columns[0], y=df.columns[1], sort=False)
            except TypeError:  # older Streamlit without the `sort` option
                st.bar_chart(df, x=df.columns[0], y=df.columns[1])