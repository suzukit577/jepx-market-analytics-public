# SQL style guide

[日本語](../ja/reference/sql-style.md) · [Documentation](../README.md)

Updated 2026-10-04

This guide combines general rules for applications that execute SQL with conventions for this repository. Across databases and drivers, keep queries separate from values and make row grain, timing, units and missing-value semantics reviewable.

The common rules are reusable. The later repository section specifies DuckDB, Python and medallion architecture choices. Update this document when those local SQL conventions change.

## Using this guide in another project

Keep the common rules and decide 4 points in a local section.

1. Database, connection driver and placeholder syntax
2. Schemas, tables and migration or rebuild strategy
3. Date and time types, reference time zone and units for money and quantities
4. Coverage of automatic checks by formatters, linters and tests

Apply the rules to existing SQL and check them in CI. For multiple databases, share the common rules and maintain a separate profile for each dialect.

## Common rules

### Before writing SQL

Answer the following questions before formatting or implementing a query.

1. What does each output row represent?
2. Which columns uniquely identify a row?
3. Does a timestamp describe the event, publication, retrieval or storage?
4. What units and precision apply to numeric values?
5. Does `NULL` mean unobserved, inapplicable or unavailable?
6. Does the query read or update data? For writes, which operations form one transaction?

Align unique keys with `PRIMARY KEY` declarations and aggregate grain with `GROUP BY`. Even short queries require answers to all 6 questions.

### Pass values through the driver

Pass runtime values as bound parameters using placeholders. Do not concatenate them into query strings.

```python
query = """
    SELECT
        order_id
        , ordered_at
        , amount_yen
    FROM
        sales_order
    WHERE
        customer_id = ?
        AND ordered_at >= ?
    ORDER BY
        ordered_at ASC
        , order_id ASC
    ;
"""
rows = connection.execute(query, (customer_id, period_start)).fetchall()
```

The `?` marker lets the driver receive SQL structure and values separately. The driver handles type conversion and quoting so quotes and SQL fragments inside a value remain data. Binding prevents SQL injection and preserves dates, numbers and `NULL` without converting them to strings first.

Statement preparation and plan reuse depend on the driver. Require binding for safety and measure performance before claiming speedups.

Placeholder syntax varies by driver. Check the API and use one style consistently within a project.

| Style | Example | Typical APIs |
| --- | --- | --- |
| qmark | `WHERE id = ?` | DuckDB, SQLite |
| numeric | `WHERE id = :1` or `$1` | Driver-dependent |
| named | `WHERE id = :order_id` | Some DB-API drivers and ORMs |
| format | `WHERE id = %s` | Some PostgreSQL and MySQL drivers |
| pyformat | `WHERE id = %(order_id)s` | Some DB-API drivers |

Python DB-API drivers expose their style through `paramstyle`. Even when a driver uses `%s`, pass SQL and parameters as separate arguments to the execution API. Do not apply Python’s `%` operator.

```python
# Unsafe. The value becomes part of the SQL structure.
query = f"SELECT order_id FROM sales_order WHERE customer_id = '{customer_id}';"
rows = connection.execute(query).fetchall()
```

```python
# Unsafe. Manual escaping cannot account for all encodings and dialects.
escaped = customer_id.replace("'", "''")
query = f"SELECT order_id FROM sales_order WHERE customer_id = '{escaped}';"
```

#### What can be bound

Placeholders accept values. They cannot represent SQL syntax.

| Input | Handling |
| --- | --- |
| Strings, numbers, dates, Booleans and `NULL` | Bind to placeholders |
| Values in an `IN` clause | Generate 1 placeholder per value and bind each one |
| Table, column and schema names | Fix them in the query or select from a code-defined allowlist |
| `ASC` and `DESC` | Select a fixed query by branching or validate against an allowlist |
| Operators, functions and arbitrary SQL fragments | Use fixed SQL without external input |
| DDL filename where binding is unavailable | Check the API and quote the resolved path as an SQL string literal |

Most drivers treat a table name passed to `?` as a string value. Where dynamic identifiers are necessary, map allowed inputs to SQL names without inserting untrusted text directly.

```python
SORT_COLUMNS = {
    "date": "ordered_at",
    "amount": "amount_yen",
}

sort_column = SORT_COLUMNS[requested_sort]
query = f"""
    SELECT
        order_id
        , ordered_at
        , amount_yen
    FROM
        sales_order
    ORDER BY
        {sort_column} ASC
        , order_id ASC
    ;
"""
```

This f-string is acceptable because `sort_column` can take only values from the fixed dictionary. Raw user input cannot reach the query. Prefer branching among fixed queries when practical.

For DDL such as DuckDB `ATTACH` that cannot bind a filename, interpolate a quoted path only when every condition below holds.

1. Confirm through a runtime check or official specification that the API rejects placeholders.
2. Use `Path.resolve(strict=True)` to resolve an existing file and reject NUL characters.
3. Use a dedicated function to double single quotes in the SQL string literal.
4. Name the variable containing the quoted value `*_sql_literal` to distinguish it from ordinary values and unvalidated text.
5. Explicitly request `READ_ONLY` for read access.

This exception never replaces binding where available. Continue to use placeholders in SELECT, INSERT, UPDATE, DELETE and DDL that supports them.

#### Variable-length IN clauses

When the value count is known only at runtime, generate just the placeholders dynamically.

```python
if not order_ids:
    return []

id_placeholders = ", ".join("?" for _ in order_ids)
query = f"""
    SELECT
        order_id
        , amount_yen
    FROM
        sales_order
    WHERE
        order_id IN ({id_placeholders})
    ORDER BY
        order_id ASC
    ;
"""
rows = connection.execute(query, order_ids).fetchall()
```

Never turn an empty array into `IN ()`. Specify whether to return no rows, omit the condition or use a fixed false predicate. Prefer array or table-valued parameters where supported.

#### LIKE clauses

Bind search terms as values. Specify whether wildcard patterns are allowed or searches should treat them literally.

```python
query = """
    SELECT
        customer_id
        , customer_name
    FROM
        customer
    WHERE
        customer_name LIKE ?
    ORDER BY
        customer_id ASC
    ;
"""
pattern = f"%{search_term}%"
rows = connection.execute(query, (pattern,)).fetchall()
```

To match `%` and `_` literally, escape the term according to the database’s `ESCAPE` syntax. Binding prevents SQL injection but leaves LIKE wildcard semantics unchanged.

### Embedding SQL in applications

- Store SQL in a descriptively named variable before passing it to `execute()`.
- Prefer `query_<action>_<target>` names such as `query_insert_snapshot` and `query_select_daily_market`.
- Store only 1 SQL statement per variable.
- Pass SQL and parameters as separate execution arguments.
- Use `executemany()` to repeat a statement across rows. For large data sets consider COPY, a bulk loader, Appender or a similar database facility.
- Before logging full SQL or parameters, check for credentials, personal information and transaction details.
- Introduce a general query builder for tables or predicates only when multiple concrete uses exist.

### Naming

- Use lowercase `snake_case` for schemas, tables, views, columns and aliases.
- Prefer singular table and view names that describe a row.
- Suffix numeric columns with units when possible, as in `amount_yen`, `energy_mwh` and `capacity_mw`.
- Use `*_date` for dates, `*_at` for instants and `*_start` and `*_end` for interval boundaries.
- Name aggregates after their calculation, such as `row_count` and `mean_price_yen_per_kwh`.
- Write `AS` explicitly. Prefer meaningful table aliases such as `orders` and `customer` over `a` and `t1`.
- Avoid names resembling reserved words or built-in functions. Do not rely on quoting to make them legal.

### Capitalization, line breaks and indentation

- Capitalize keywords such as `SELECT`, `FROM`, `WHERE`, `JOIN` and `GROUP BY`, and types such as `VARCHAR` and `TIMESTAMPTZ`.
- Use lowercase for tables, columns and functions, including `count(*)`, `coalesce()` and `date_trunc()`.
- Match embedded SQL indentation to the host language. Indent clause contents 1 level further.
- Put `SELECT`, `FROM`, `WHERE`, `JOIN`, `ON`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`, `INSERT INTO`, `VALUES`, `UPDATE`, `SET` and `DELETE FROM` on their own lines.
- List columns, expressions, conditions and keys vertically. Use leading commas after the first entry where commas separate items.
- Start conditions with `AND` or `OR`. Use parentheses to show precedence when both occur.
- End each SQL statement with a semicolon.
- A self-contained statement such as `BEGIN;` or a single-table `SELECT count(*) FROM ...;` may fit on one line.

### SELECT and aggregation

- Name columns explicitly. `SELECT *` allows new input columns to change the output contract silently.
- Qualify every column with its table or alias where a join introduces duplicate names.
- Use column names in place of positional references such as `GROUP BY 1` or `ORDER BY 2`.
- Specify `ASC` or `DESC` in `ORDER BY`. When order matters, include enough keys for a unique order.
- Correct grain and join conditions that create duplicates. Do not hide them with `DISTINCT`.
- Use `count(*)` for rows and `count(column)` for non-`NULL` values.
- Give aggregates aliases that convey calculation and unit.
- Where division by zero is possible use `nullif(denominator, 0)`. Leave undefined values distinct from `0`.

### JOIN, subqueries and CTEs

- Specify join types such as `INNER JOIN` and `LEFT JOIN`. Avoid comma joins.
- Express primary or business key matches in `ON`. Test row counts and grain before and after any potential many-to-many join.
- Filtering right-hand columns in `WHERE` after a `LEFT JOIN` can give inner-join behavior. Keep right-side conditions in `ON` unless that effect is intended.
- A single derived table can use a subquery when clear. Use common table expressions (CTEs) for multi-stage transformations or repeated references to the same intermediate result.
- Use descriptive CTE names such as `latest_revision` and `daily_sales` in place of `cte1` or `tmp`.
- Give each CTE an identifiable input and output grain. A processing step alone does not justify a separate CTE.

### NULL, time and units

- Do not substitute zero, empty strings or dummy dates for `NULL`.
- Use `coalesce()` only where the replacement has a domain meaning.
- Distinguish absolute instants with time zones, local date-times and business dates. Fix types and time zones per project.
- For daily aggregation, make the time zone used for date conversion explicit in SQL.
- Match conversion formulas to output column names. Keep each column in one unit.
- Preserve full source precision and round only for final display.

### DDL and DML

- In `CREATE TABLE` declare known column types and applicable `NOT NULL`, `CHECK`, `UNIQUE` and `PRIMARY KEY` constraints.
- Always list columns in `INSERT INTO` to avoid relying on declaration order.
- Place long column lists vertically in parentheses with leading commas.
- Specify target predicates in `UPDATE` and `DELETE` so affected row counts can be checked before execution.
- Record schema changes as migrations or rebuild procedures. Avoid manual-only production edits.

### Transactions and connections

- Group writes in one transaction when partial success would break consistency.
- `COMMIT` only on success and `ROLLBACK` on exceptions.
- Close connections reliably with context management or `finally`.
- Keep external API calls and long calculations outside transactions.
- Check the driver specification before sharing a connection across threads.

## Repository conventions

### DuckDB and Python

Use the DuckDB Python API’s `execute()` and `executemany()` with `?` for all value placeholders.

```python
query_insert = """
    INSERT INTO
        bronze.source_snapshot (
            snapshot_id
            , provider
            , dataset
        )
    VALUES
        (?, ?, ?)
    ;
"""
connection.execute(query_insert, (snapshot_id, provider, dataset))
```

DuckDB also supports `$1` and named parameters, but this repository uses a single style. The current implementation allows SQL f-strings only for `VALUES` placeholders generated from column counts or quoted `ATTACH` paths meeting the conditions above. Name interpolated variables with a `placeholders` or `sql_literal` suffix. Pass all bindable data as the second execution argument.

### Medallion layers

| Schema | Contents |
| --- | --- |
| `bronze` | Raw file versions, hashes and retrieval and publication time status |
| `silver` | Validated atomic observations with consistent types, times and units |
| `reference` | Directions, mappings and thresholds rebuilt from settings |
| `gold` | Aggregate and join views shared across analyses |

- Store absolute instants as `TIMESTAMPTZ` and market or aggregation days as `DATE`.
- To derive a Japanese date from UTC explicitly apply `timezone('Asia/Tokyo', timestamp)` before casting to `DATE`.
- Keep unknown publication times as `NULL`. Record assumed times and their rationale in separate columns.
- Distinguish prices, energy and power with `_yen_per_kwh`, `_mwh` and `_mw`.
- Treat DuckDB as rebuildable. Before adding a corrective `UPDATE` or `DELETE`, establish why a rebuild cannot express the change.
- Put mutually dependent writes such as register and detail records in one transaction.

See [Medallion architecture](../design/medallion-architecture.md) for layer contents and transformation contracts.

### Automatic checks

`tests/unit/warehouse/test_sql_style.py` checks these conditions.

- `execute()` and `executemany()` receive named query variables.
- Query variables contain SQL strings or approved f-strings for placeholders or quoted DDL paths.
- SQL statements end with a semicolon.
- No query uses `SELECT *`.
- `INSERT INTO` specifies target columns.
- SQL f-strings never interpolate real data or unchecked identifiers.

Review clause layout, leading commas, column units, timestamp and `NULL` semantics, and grain before and after joins manually.

## Review checklist

1. Does the unique key match what one output row represents?
2. Are SQL text and runtime values separate?
3. Are dynamic identifiers and sort directions restricted by an allowlist?
4. Do names match the handling of times, units and `NULL`?
5. Do joins avoid unintended changes in row count?
6. Does the transaction boundary match the update scope?
7. Where output order matters, is `ORDER BY` deterministic?
8. Can a reader trace inputs, operations and outputs from the SQL alone?

## Specifications

- [Python Database API Specification v2.0 (PEP 249)](https://peps.python.org/pep-0249/)
- [DuckDB Python DB API](https://duckdb.org/docs/stable/clients/python/dbapi)
- [DuckDB Prepared Statements](https://duckdb.org/docs/stable/clients/c/prepared)
