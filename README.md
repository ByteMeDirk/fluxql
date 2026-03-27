# FluxQL

A functional, expression-oriented DSL for composable data pipelines. FluxQL replaces verbose SQL and ETL boilerplate with a minimal, composable syntax implemented entirely in Python.

## Features

- **Pipeline operator** `|>` chains transformations left-to-right
- **First-class functions** with `fn(params) => expr` lambda syntax
- **Record and list literals** for inline data construction
- **String interpolation** with `{expr}` in double-quoted strings
- **Atom/symbol literals** like `:desc`, `:left` for flags
- **Database-agnostic connectors** for SQLite, PostgreSQL, CSV, and JSON
- **Immutable data model** — all operations return new RecordSets
- **Interactive REPL** and script runner CLI

## Quick Start

```bash
pip install -e .
```

Create a file `example.flx`:

```
let users = from("csv://./data.csv")

let result = users
  |> filter(fn(r) => r.age > 25)
  |> sort("age", :desc)
  |> limit(10)

print(result)
```

Run it:

```bash
fluxql run example.flx
```

Or start the REPL:

```bash
fluxql repl
```

## Language Overview

### Data Loading

```
let users = from("sqlite://./app.db", "users")
let orders = from("csv://./orders.csv")
```

### Pipelines

```
let result = users
  |> filter(fn(r) => r.age > 25)
  |> map(fn(r) => { name: r.first_name + " " + r.last_name, age: r.age })
  |> sort("age", :desc)
  |> limit(100)
```

### Joins

```
let enriched = join(users, orders, fn(u, o) => u.id == o.user_id, :left)
```

### Aggregations

```
let summary = orders
  |> group("status")
  |> agg({ total: sum("amount"), count: count("id") })
```

### Saving Results

```
save(result, "sqlite://./output.db", "result_table")
save(summary, "csv://./summary.csv")
```

## Built-in Functions

`from`, `save`, `filter`, `map`, `reduce`, `join`, `sort`, `limit`, `group`, `agg`, `count`, `sum`, `avg`, `min`, `max`, `distinct`, `flatten`, `zip`, `take`, `drop`, `head`, `tail`, `print`, `len`, `type`, `to_string`, `to_number`

## Connector URI Schemes

| Scheme | Example | Backend |
|--------|---------|---------|
| `sqlite://` | `sqlite://./app.db` | Python `sqlite3` |
| `postgres://` | `postgres://localhost/db` | `psycopg2` |
| `csv://` | `csv://./data.csv` | Python `csv` |
| `json://` | `json://./data.json` | Python `json` |

## Development

```bash
pip install -e ".[dev]"
pytest tests/ --cov=fluxql --cov=cli --cov-report=term-missing
```

## License

MIT
