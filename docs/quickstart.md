# FluxQL Quickstart Guide

Get up and running with FluxQL in 5 minutes.

## Installation

```bash
git clone https://github.com/ByteMeDirk/fluxql.git
cd fluxql
pip install -e .
```

For PostgreSQL support:

```bash
pip install -e ".[postgres]"
```

## Your First Script

Create a CSV file `data.csv`:

```csv
name,age,city
Alice,30,NYC
Bob,25,SF
Charlie,35,NYC
Diana,28,LA
```

Create `hello.flx`:

```
let people = from("csv://./data.csv")

let nyc_people = people
  |> filter(fn(r) => r.city == "NYC")
  |> sort("age", :desc)

print(nyc_people)
```

Run it:

```bash
fluxql run hello.flx
```

Output:

```
{'name': 'Charlie', 'age': 35, 'city': 'NYC'}
{'name': 'Alice', 'age': 30, 'city': 'NYC'}
```

## Using the REPL

```bash
fluxql repl
```

```
FluxQL REPL v0.1.0 — type 'exit' or Ctrl-D to quit
flx> let x = [1, 2, 3, 4, 5]
flx> x |> filter(fn(n) => n > 2) |> map(fn(n) => n * 10)
[30, 40, 50]
flx> exit
```

## Key Concepts

### Pipelines

Chain transformations with `|>`:

```
data |> filter(pred) |> map(transform) |> sort("col", :desc) |> limit(10)
```

### Lambda Functions

```
fn(x) => x * 2
fn(a, b) => a + b
fn(r) => { name: r.first + " " + r.last }
```

### Aggregation

```
orders
  |> group("status")
  |> agg({ total: sum("amount"), avg_amt: avg("amount") })
```

### Joins

```
join(users, orders, fn(u, o) => u.id == o.user_id, :left)
```

### Saving Data

```
save(result, "sqlite://./output.db", "my_table")
save(result, "csv://./output.csv")
```

## Next Steps

- Read the full [Language Specification](language_spec.md)
- Explore the `examples/` directory for working scripts
- Try the REPL for interactive experimentation
