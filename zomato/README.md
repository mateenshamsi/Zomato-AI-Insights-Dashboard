# Zomato AI Analytics Dashboard

A portfolio project that combines batch analytics and AI-powered exploration of restaurant orders and customer reviews. Snowflake stores the data, dbt builds analytics models, Airflow orchestrates batch work, and Streamlit provides natural-language data and review interfaces.

## What it includes

- **Data models:** dbt staging models and marts for customers, restaurants, food, orders, delivery performance, revenue, and review insights.
- **Batch orchestration:** an Airflow DAG for loading raw Snowflake tables and running dbt builds.
- **Review enrichment:** an LLM-based script that labels review sentiment, topic, and key issue.
- **Review search:** a Streamlit retrieval-augmented chat app that embeds reviews and answers questions from similar reviews.
- **Natural-language analytics:** a Streamlit app that generates read-only Snowflake SQL from questions and displays results.

## Architecture

```text
CSV source data -> Snowflake RAW -> dbt staging and marts -> AI review enrichment -> dbt review insights

Airflow schedules and orchestrates the batch workflow
Streamlit apps query Snowflake for analytics and review exploration
```

## Technologies

Python, Streamlit, Apache Airflow, dbt, Snowflake, OpenAI-compatible API (configured for OpenRouter), Docker Compose.

## Setup overview

1. Install Docker Desktop, Python, and the dbt Snowflake adapter.
2. Configure Snowflake and model-provider credentials in local environment files. Never commit credentials or populated dbt profiles.
3. Configure the Snowflake database, warehouse, schemas, raw tables, and staged source files expected by the DAG and dbt sources.
4. Start Airflow from `airflow/` with Docker Compose; run the Streamlit apps from `ai/` after installing their Python dependencies.
5. Run dbt build and tests against a configured Snowflake account before relying on dashboard results.

This repository currently has no dependency lockfiles or reproducible setup instructions for Python environments. Add and verify those before treating the setup steps above as turnkey.

## Before running or publishing

This is a work in progress, not a production-ready deployment. In particular:

- The project folder initially included populated local credential/config files, a large raw-data archive, local data, generated dbt output, and logs. These are excluded by `.gitignore`; verify with `git status` before pushing and rotate any credentials that were exposed elsewhere.
- The Airflow DAG's review-enrichment task command and ... <!-- TODO: the rest of this section was cut off in the screenshot; paste the remaining text here -->