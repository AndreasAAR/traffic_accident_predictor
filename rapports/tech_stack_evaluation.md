# Tech Stack Evaluation: Portfolio vs. Reality

You raised a brilliant question: **Are tools like Airflow, dbt, Trino, and Apache Iceberg superfluous for a local portfolio project?** 

The short answer is: **Technically yes, but strategically no.** 

Here is a breakdown of why this stack might feel heavy for a personal project, but why keeping it is actually the smartest move you can make for your career and learning.

---

## 1. The "Superfluous" Argument (Why it's heavy)
If the *only* goal was to build a machine learning model to predict traffic accidents, this entire stack is overkill. 
*   **The Simple Way:** We could just download the CSVs/JSONs, load them into a Jupyter Notebook using `pandas` or `duckdb`, clean the data in memory, train an XGBoost model, and output a Streamlit app. 
*   **The Overhead:** Running MinIO, PostgreSQL (Metastore), Trino, Airflow, and MLflow all simultaneously in Docker via WSL2 requires a lot of RAM (likely 12GB–16GB just for the containers). It's a distributed enterprise architecture squeezed onto a single laptop.

## 2. The "Worthwhile" Argument (Why we should keep it)
If your goal is to build a **Data Engineering / MLOps Portfolio**, you *must* keep this stack. 

When recruiters or senior engineers at large tech companies look at a portfolio, a Jupyter notebook with Pandas doesn't prove you can work in their environment. This stack does.

By keeping these tools, you are building a **Modern Open-Source Lakehouse**:
1.  **MinIO + Iceberg:** Shows you understand decoupled compute and storage, and modern ACID table formats (the successor to Hive). This is highly sought after.
2.  **Trino:** Proves you know how to query federated data across a lake at scale.
3.  **dbt (Data Build Tool):** This is the undisputed industry standard for data transformation. Showing you can build modular SQL pipelines with tests and documentation in dbt is a massive resume booster.
4.  **Apache Airflow:** The industry standard for orchestrating DAGs.
5.  **MLflow:** Shows you understand that ML isn't just a `.fit()` function, but a lifecycle requiring metric tracking and model registries.

## 3. The Compromise: Optimizing for Local Execution
To get the best of both worlds (enterprise learning without melting your PC), we should use a **phased execution approach** rather than running everything 24/7.

*   **Ingestion is already optimized:** By using Windows Task Scheduler for our Python fetchers (like we just did for Polisen), we don't need Airflow running 24/7 just to pull APIs.
*   **Spin Up/Down:** We can write a `docker-compose.yml` that only spins up Trino/MinIO/Postgres when you are actively running your `dbt` models. Once the analytical tables are built, you can spin them down.
*   **Streamlit & MLflow:** These can run on local Python environments (or lightweight containers) reading from the final materialized tables, keeping your system fast.

## Final Verdict
**Keep the stack.** The friction you will experience setting up Trino, Iceberg, and dbt is exactly the friction that teaches you the enterprise skills companies pay top dollar for. It elevates this project from a "data science homework assignment" to a "production-grade engineering prototype."
