"""Built-in functions available in every FluxQL script.

All built-ins are registered as plain Python callables in the interpreter's
global scope. Pipeline semantics (``|>``) thread the left-hand result as the
first argument automatically.
"""

from __future__ import annotations

import os
from typing import Any, Callable

from fluxql.connectors.base import BaseConnector
from fluxql.connectors.csv_connector import CSVConnector
from fluxql.connectors.json_connector import JSONConnector
from fluxql.connectors.sqlite import SQLiteConnector
from fluxql.errors import FluxQLConnectorError, FluxQLRuntimeError
from fluxql.runtime.dataframe import RecordSet


def _get_connector(uri: str, table: str | None = None) -> BaseConnector:
    """Dispatch to the appropriate connector based on URI scheme.

    Args:
        uri: Connection URI.
        table: Optional table name.

    Returns:
        A connector instance.

    Raises:
        FluxQLConnectorError: If the scheme is unsupported.
    """
    if uri.startswith("sqlite://"):
        return SQLiteConnector(uri, table)
    if uri.startswith("postgres://"):
        from fluxql.connectors.postgres import PostgresConnector

        return PostgresConnector(uri, table)
    if uri.startswith("csv://"):
        return CSVConnector(uri, table)
    if uri.startswith("json://"):
        return JSONConnector(uri, table)
    raise FluxQLConnectorError(f"Unsupported URI scheme: {uri}")


# ------------------------------------------------------------------
# Data I/O
# ------------------------------------------------------------------


def builtin_from(uri: str, table: str | None = None) -> RecordSet:
    """Load data from a URI-identified source.

    Args:
        uri: Connection URI (e.g., ``csv://./data.csv``).
        table: Optional table name for database connectors.

    Returns:
        A RecordSet containing the loaded data.
    """
    connector = _get_connector(uri, table)
    return connector.read()


def builtin_save(data: RecordSet, uri: str, table: str | None = None) -> RecordSet:
    """Save a RecordSet to a URI-identified destination.

    Args:
        data: The RecordSet to save.
        uri: Destination URI.
        table: Optional table name for database connectors.

    Returns:
        The original RecordSet (pass-through for pipeline chaining).
    """
    connector = _get_connector(uri, table)
    connector.write(data)
    return data


# ------------------------------------------------------------------
# Collection transformations
# ------------------------------------------------------------------


def builtin_filter(data: RecordSet | list, predicate: Callable) -> RecordSet | list:
    """Filter records by a predicate function.

    Args:
        data: A RecordSet or list to filter.
        predicate: A callable that returns truthy for items to keep.

    Returns:
        Filtered RecordSet or list.
    """
    if isinstance(data, list):
        return [item for item in data if predicate(item)]
    return data.filter(predicate)


def builtin_map(data: RecordSet | list, transform: Callable) -> RecordSet | list:
    """Apply a transform to each record/element.

    Args:
        data: A RecordSet or list.
        transform: A callable applied to each element.

    Returns:
        Transformed RecordSet or list.
    """
    if isinstance(data, list):
        return [transform(item) for item in data]
    return data.map(transform)


def builtin_reduce(data: RecordSet | list, reducer: Callable, initial: Any = None) -> Any:
    """Reduce a collection to a single value.

    Args:
        data: A RecordSet or list.
        reducer: A function ``(accumulator, current) -> new_accumulator``.
        initial: Starting accumulator value.

    Returns:
        The final accumulated value.
    """
    items = list(data) if isinstance(data, RecordSet) else data
    acc = initial
    for item in items:
        if acc is None:
            acc = item
        else:
            acc = reducer(acc, item)
    return acc


def builtin_sort(data: RecordSet, key: str, direction: str = ":asc") -> RecordSet:
    """Sort records by a column.

    Args:
        data: A RecordSet.
        key: Column name to sort by.
        direction: ``:asc`` or ``:desc``.

    Returns:
        Sorted RecordSet.
    """
    return data.sort(key, direction)


def builtin_limit(data: RecordSet | list, n: int) -> RecordSet | list:
    """Limit to at most *n* records.

    Args:
        data: A RecordSet or list.
        n: Maximum rows.

    Returns:
        Truncated collection.
    """
    n = int(n)
    if isinstance(data, list):
        return data[:n]
    return data.limit(n)


def builtin_head(data: RecordSet | list, n: int = 5) -> RecordSet | list:
    """Return the first *n* records.

    Args:
        data: A RecordSet or list.
        n: Number of rows.

    Returns:
        Head of collection.
    """
    n = int(n)
    if isinstance(data, list):
        return data[:n]
    return data.head(n)


def builtin_tail(data: RecordSet | list, n: int = 5) -> RecordSet | list:
    """Return the last *n* records.

    Args:
        data: A RecordSet or list.
        n: Number of rows.

    Returns:
        Tail of collection.
    """
    n = int(n)
    if isinstance(data, list):
        return data[-n:]
    return data.tail(n)


def builtin_take(data: RecordSet | list, n: int) -> RecordSet | list:
    """Take the first *n* records.

    Args:
        data: A RecordSet or list.
        n: Number of rows.

    Returns:
        First *n* elements.
    """
    n = int(n)
    if isinstance(data, list):
        return data[:n]
    return data.take(n)


def builtin_drop(data: RecordSet | list, n: int) -> RecordSet | list:
    """Drop the first *n* records.

    Args:
        data: A RecordSet or list.
        n: Number of rows to skip.

    Returns:
        Collection with first *n* rows removed.
    """
    n = int(n)
    if isinstance(data, list):
        return data[n:]
    return data.drop(n)


def builtin_distinct(data: RecordSet, key: str | None = None) -> RecordSet:
    """Remove duplicate records.

    Args:
        data: A RecordSet.
        key: Optional column to deduplicate on.

    Returns:
        Deduplicated RecordSet.
    """
    return data.distinct(key)


def builtin_join(
    left: RecordSet,
    right: RecordSet,
    predicate: Callable,
    join_type: str = ":inner",
) -> RecordSet:
    """Join two RecordSets.

    Args:
        left: Left RecordSet.
        right: Right RecordSet.
        predicate: A function ``(left_row, right_row) -> bool``.
        join_type: ``:inner`` or ``:left``.

    Returns:
        Joined RecordSet.
    """
    return left.join(right, predicate, join_type)


def builtin_group(data: RecordSet, key: str) -> RecordSet:
    """Tag each record with its group key for later aggregation.

    This stores the group key on the RecordSet for use by ``agg()``.

    Args:
        data: A RecordSet.
        key: Column name to group on.

    Returns:
        The same RecordSet with ``_group_key`` attribute set.
    """
    rs = RecordSet(data.records)
    rs._group_key = key  # type: ignore[attr-defined]
    return rs


def builtin_agg(data: RecordSet, spec: dict[str, Any]) -> RecordSet:
    """Aggregate a grouped RecordSet.

    Args:
        data: A RecordSet previously passed through ``group()``.
        spec: A dict mapping output names to ``(agg_func_name, column_name)``
              tuples (produced by ``sum("col")``, ``count("col")``, etc.).

    Returns:
        Aggregated RecordSet with one row per group.

    Raises:
        FluxQLRuntimeError: If the RecordSet has not been grouped.
    """
    group_key = getattr(data, "_group_key", None)
    if group_key is None:
        raise FluxQLRuntimeError("agg() requires a grouped RecordSet (use group() first)")
    return data.aggregate(group_key, spec)


# ------------------------------------------------------------------
# Aggregate helper functions — return (func_name, column) tuples
# ------------------------------------------------------------------


def builtin_sum(col: str) -> tuple[str, str]:
    """Create a sum aggregation spec.

    Args:
        col: Column name.

    Returns:
        Tuple of ``("sum", col)``.
    """
    return ("sum", col)


def builtin_count(col: str) -> tuple[str, str]:
    """Create a count aggregation spec.

    Args:
        col: Column name.

    Returns:
        Tuple of ``("count", col)``.
    """
    return ("count", col)


def builtin_avg(col: str) -> tuple[str, str]:
    """Create an avg aggregation spec.

    Args:
        col: Column name.

    Returns:
        Tuple of ``("avg", col)``.
    """
    return ("avg", col)


def builtin_min(col: str) -> tuple[str, str]:
    """Create a min aggregation spec.

    Args:
        col: Column name.

    Returns:
        Tuple of ``("min", col)``.
    """
    return ("min", col)


def builtin_max(col: str) -> tuple[str, str]:
    """Create a max aggregation spec.

    Args:
        col: Column name.

    Returns:
        Tuple of ``("max", col)``.
    """
    return ("max", col)


def builtin_flatten(data: RecordSet | list) -> RecordSet | list:
    """Flatten nested lists.

    Args:
        data: A RecordSet or nested list.

    Returns:
        Flattened result.
    """
    if isinstance(data, list):
        result: list = []
        for item in data:
            if isinstance(item, list):
                result.extend(item)
            else:
                result.append(item)
        return result
    return data.flatten()


def builtin_zip(a: list, b: list) -> list:
    """Zip two lists into a list of pairs.

    Args:
        a: First list.
        b: Second list.

    Returns:
        List of ``[a_i, b_i]`` pairs.
    """
    return [list(pair) for pair in zip(a, b)]


def builtin_print(value: Any) -> Any:
    """Print a value and return it (pass-through for pipelines).

    Args:
        value: The value to print.

    Returns:
        The original value.
    """
    if isinstance(value, RecordSet):
        for row in value:
            print(row)
    else:
        print(value)
    return value


def builtin_len(value: Any) -> int:
    """Return the length of a collection.

    Args:
        value: A list, RecordSet, or string.

    Returns:
        The length.
    """
    return len(value)


def builtin_type(value: Any) -> str:
    """Return the type name of a value.

    Args:
        value: Any value.

    Returns:
        String type name.
    """
    if isinstance(value, RecordSet):
        return "RecordSet"
    if isinstance(value, list):
        return "List"
    if isinstance(value, dict):
        return "Record"
    if isinstance(value, str):
        return "String"
    if isinstance(value, bool):
        return "Bool"
    if isinstance(value, (int, float)):
        return "Number"
    if value is None:
        return "Null"
    return type(value).__name__


def builtin_to_string(value: Any) -> str:
    """Convert a value to its string representation.

    Args:
        value: Any value.

    Returns:
        String representation.
    """
    return str(value)


def builtin_to_number(value: Any) -> int | float:
    """Convert a value to a number.

    Args:
        value: A numeric string or value.

    Returns:
        An int or float.
    """
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return float(value)
    return value


def get_builtins() -> dict[str, Any]:
    """Return a dict of all built-in functions for the interpreter.

    Returns:
        Dict mapping function names to callables.
    """
    return {
        "from": builtin_from,
        "save": builtin_save,
        "filter": builtin_filter,
        "map": builtin_map,
        "reduce": builtin_reduce,
        "join": builtin_join,
        "sort": builtin_sort,
        "limit": builtin_limit,
        "group": builtin_group,
        "agg": builtin_agg,
        "count": builtin_count,
        "sum": builtin_sum,
        "avg": builtin_avg,
        "min": builtin_min,
        "max": builtin_max,
        "distinct": builtin_distinct,
        "flatten": builtin_flatten,
        "zip": builtin_zip,
        "take": builtin_take,
        "drop": builtin_drop,
        "head": builtin_head,
        "tail": builtin_tail,
        "print": builtin_print,
        "len": builtin_len,
        "type": builtin_type,
        "to_string": builtin_to_string,
        "to_number": builtin_to_number,
    }
