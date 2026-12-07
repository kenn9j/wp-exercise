# 0001 DuckDB + dbt locally; file replay in place of a queue

Status: decided (Kenny, 10:20)

Context: time-boxed first slice, synthetic data, must run from a fresh clone with `just setup`.
Decision: DuckDB file as the warehouse, dbt-duckdb for models and tests. A replay file read one line at a time stands in for the live queue, through the same `Source` protocol as the batch loader.
Rejected: Snowflake/BigQuery (credentials, time), Kafka/Redpanda (infra not the point of the slice).
Consequence: a path-to-production record later names what changes for a real warehouse and queue.
