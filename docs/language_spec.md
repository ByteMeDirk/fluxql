# FluxQL Language Specification

## Grammar (BNF-style)

```
program       ::= statement*
statement     ::= let_stmt | expression NEWLINE
let_stmt      ::= "let" IDENTIFIER "=" expression NEWLINE

expression    ::= pipeline
pipeline      ::= binary_expr ("|>" binary_expr)*
binary_expr   ::= unary_expr (BINOP unary_expr)*
unary_expr    ::= ("-" | "not") unary_expr | postfix
postfix       ::= primary (call | dot_access | bracket_access)*
call          ::= "(" (expression ("," expression)*)? ")"
dot_access    ::= "." IDENTIFIER
bracket_access ::= "[" expression "]"

primary       ::= NUMBER | STRING | INTERP_STRING | SYMBOL
              | "true" | "false" | "null"
              | IDENTIFIER
              | fn_def | if_expr
              | record_literal | list_literal
              | "(" expression ")"

fn_def        ::= "fn" "(" (IDENTIFIER ("," IDENTIFIER)*)? ")" "=>" expression
if_expr       ::= "if" expression "then" expression "else" expression
record_literal ::= "{" (IDENTIFIER ":" expression ("," IDENTIFIER ":" expression)*)? "}"
list_literal  ::= "[" (expression ("," expression)*)? "]"

BINOP         ::= "+" | "-" | "*" | "/" | "%" | "==" | "!=" | ">" | "<" | ">=" | "<=" | "and" | "or"
```

## Operator Precedence (low to high)

1. `or`
2. `and`
3. `==`, `!=`
4. `>`, `<`, `>=`, `<=`
5. `+`, `-`
6. `*`, `/`, `%`
7. Unary `-`, `not`

## Keywords

`let`, `fn`, `if`, `then`, `else`, `true`, `false`, `null`, `and`, `or`, `not`

## Token Types

- **NUMBER**: `42`, `3.14`
- **STRING**: `"hello"`, `'world'`
- **INTERP_STRING**: `"Hello, {name}!"`
- **SYMBOL**: `:desc`, `:left`, `:inner`
- **IDENTIFIER**: `foo`, `bar_baz`
- **KEYWORD**: `let`, `fn`, etc.
- **OPERATOR**: `|>`, `=>`, `==`, etc.

## Data Types

| Type | Example | Description |
|------|---------|-------------|
| Number | `42`, `3.14` | Integer or float |
| String | `"hello"` | Text value |
| Bool | `true`, `false` | Boolean |
| Null | `null` | Absence of value |
| Symbol | `:desc` | Atom/tag literal |
| List | `[1, 2, 3]` | Ordered collection |
| Record | `{ name: "Alice" }` | Key-value map |
| RecordSet | (from connectors) | List of records |
| Function | `fn(x) => x + 1` | First-class callable |

## Pipeline Operator `|>`

The pipeline operator threads the left-hand value as the first argument to the right-hand function call:

```
data |> filter(fn(r) => r.age > 25)
# equivalent to: filter(data, fn(r) => r.age > 25)
```

Pipelines can be chained across lines:

```
data
  |> filter(fn(r) => r.age > 25)
  |> sort("age", :desc)
  |> limit(10)
```

## String Interpolation

Double-quoted strings support `{expression}` interpolation:

```
let msg = "Hello, {user.name}! You have {count} items."
```

Single-quoted strings do not support interpolation.

## Comments

Single-line comments start with `#`:

```
# This is a comment
let x = 42  # inline comment
```

## Built-in Functions

### Data I/O

| Function | Signature | Description |
|----------|-----------|-------------|
| `from` | `from(uri, table?)` | Load data from a URI |
| `save` | `save(data, uri, table?)` | Save data to a URI |

### Transformations

| Function | Signature | Description |
|----------|-----------|-------------|
| `filter` | `filter(data, predicate)` | Keep rows matching predicate |
| `map` | `map(data, transform)` | Transform each row |
| `reduce` | `reduce(data, reducer, initial?)` | Reduce to single value |
| `sort` | `sort(data, key, direction?)` | Sort by column |
| `limit` | `limit(data, n)` | Take at most n rows |
| `head` | `head(data, n?)` | First n rows (default 5) |
| `tail` | `tail(data, n?)` | Last n rows (default 5) |
| `take` | `take(data, n)` | Take first n rows |
| `drop` | `drop(data, n)` | Skip first n rows |
| `distinct` | `distinct(data, key?)` | Remove duplicates |
| `flatten` | `flatten(data)` | Flatten nested lists |
| `zip` | `zip(a, b)` | Zip two lists |

### Joins

| Function | Signature | Description |
|----------|-----------|-------------|
| `join` | `join(left, right, predicate, type?)` | Join two RecordSets |

Join types: `:inner` (default), `:left`

### Aggregation

| Function | Signature | Description |
|----------|-----------|-------------|
| `group` | `group(data, key)` | Group by column |
| `agg` | `agg(data, spec)` | Aggregate grouped data |
| `sum` | `sum(column)` | Sum aggregation spec |
| `count` | `count(column)` | Count aggregation spec |
| `avg` | `avg(column)` | Average aggregation spec |
| `min` | `min(column)` | Minimum aggregation spec |
| `max` | `max(column)` | Maximum aggregation spec |

### Utility

| Function | Signature | Description |
|----------|-----------|-------------|
| `print` | `print(value)` | Print and return value |
| `len` | `len(value)` | Collection length |
| `type` | `type(value)` | Type name string |
| `to_string` | `to_string(value)` | Convert to string |
| `to_number` | `to_number(value)` | Convert to number |

## Connector URI Schemes

| Scheme | Module | Backend |
|--------|--------|---------|
| `sqlite://` | `sqlite3` (stdlib) | SQLite database |
| `postgres://` | `psycopg2` (optional) | PostgreSQL database |
| `csv://` | `csv` (stdlib) | CSV files |
| `json://` | `json` (stdlib) | JSON files |

CSV connector auto-converts numeric strings to `int`/`float`.

## Error Types

- `FluxQLSyntaxError` — lexer/parser errors with line/column
- `FluxQLRuntimeError` — interpreter errors
- `FluxQLConnectorError` — data source errors
