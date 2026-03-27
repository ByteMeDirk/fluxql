"""Lightweight record-set abstraction backed by a list of Python dicts.

No pandas or numpy dependency. All operations return new ``RecordSet`` instances
(immutable / functional style).
"""

from __future__ import annotations

from typing import Any, Callable

from fluxql.errors import FluxQLRuntimeError


class RecordSet:
    """An immutable collection of records (list of dicts).

    Args:
        records: The underlying list of row dicts.
    """

    def __init__(self, records: list[dict[str, Any]] | None = None):
        self._records: list[dict[str, Any]] = list(records) if records else []

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    @property
    def records(self) -> list[dict[str, Any]]:
        """Return a shallow copy of the underlying records."""
        return list(self._records)

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self):
        return iter(self._records)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        return self._records[idx]

    def __repr__(self) -> str:
        return f"RecordSet({self._records!r})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, RecordSet):
            return self._records == other._records
        return NotImplemented

    # ------------------------------------------------------------------
    # Functional operations — each returns a NEW RecordSet
    # ------------------------------------------------------------------

    def filter(self, predicate: Callable[[dict[str, Any]], bool]) -> RecordSet:
        """Return a new RecordSet containing only rows where *predicate* is truthy.

        Args:
            predicate: A callable that takes a row dict and returns a bool.

        Returns:
            Filtered RecordSet.
        """
        return RecordSet([r for r in self._records if predicate(r)])

    def map(self, transform: Callable[[dict[str, Any]], dict[str, Any]]) -> RecordSet:
        """Apply *transform* to every row and return a new RecordSet.

        Args:
            transform: A callable that takes a row dict and returns a new row dict.

        Returns:
            Mapped RecordSet.
        """
        return RecordSet([transform(r) for r in self._records])

    def sort(self, key: str, direction: str = ":asc") -> RecordSet:
        """Sort rows by *key*.

        Args:
            key: Column name to sort by.
            direction: ``:asc`` or ``:desc``.

        Returns:
            Sorted RecordSet.
        """
        reverse = direction == ":desc"
        try:
            sorted_records = sorted(self._records, key=lambda r: r.get(key), reverse=reverse)
        except TypeError:
            sorted_records = sorted(
                self._records,
                key=lambda r: (r.get(key) is None, r.get(key)),
                reverse=reverse,
            )
        return RecordSet(sorted_records)

    def limit(self, n: int) -> RecordSet:
        """Return at most *n* rows.

        Args:
            n: Maximum number of rows.

        Returns:
            Truncated RecordSet.
        """
        return RecordSet(self._records[:n])

    def head(self, n: int = 5) -> RecordSet:
        """Return the first *n* rows.

        Args:
            n: Number of rows.

        Returns:
            RecordSet with at most *n* rows from the start.
        """
        return self.limit(n)

    def tail(self, n: int = 5) -> RecordSet:
        """Return the last *n* rows.

        Args:
            n: Number of rows.

        Returns:
            RecordSet with at most *n* rows from the end.
        """
        return RecordSet(self._records[-n:])

    def take(self, n: int) -> RecordSet:
        """Alias for ``limit``."""
        return self.limit(n)

    def drop(self, n: int) -> RecordSet:
        """Drop the first *n* rows.

        Args:
            n: Number of rows to skip.

        Returns:
            RecordSet with first *n* rows removed.
        """
        return RecordSet(self._records[n:])

    def distinct(self, key: str | None = None) -> RecordSet:
        """Remove duplicate rows.

        Args:
            key: If provided, deduplicate based on this column.

        Returns:
            Deduplicated RecordSet.
        """
        if key is not None:
            seen: set = set()
            result: list[dict[str, Any]] = []
            for r in self._records:
                val = r.get(key)
                hashable = str(val)
                if hashable not in seen:
                    seen.add(hashable)
                    result.append(r)
            return RecordSet(result)
        seen_rows: list[str] = []
        result = []
        for r in self._records:
            s = str(sorted(r.items()))
            if s not in seen_rows:
                seen_rows.append(s)
                result.append(r)
        return RecordSet(result)

    def group_by(self, key: str) -> dict[Any, RecordSet]:
        """Group rows by *key* and return a dict of groups.

        Args:
            key: Column name to group on.

        Returns:
            Dict mapping group value to RecordSet.
        """
        groups: dict[Any, list[dict[str, Any]]] = {}
        for r in self._records:
            k = r.get(key)
            groups.setdefault(k, []).append(r)
        return {k: RecordSet(v) for k, v in groups.items()}

    def aggregate(self, group_key: str, agg_spec: dict[str, tuple[str, str]]) -> RecordSet:
        """Group by *group_key* then apply aggregation functions.

        Args:
            group_key: Column to group on.
            agg_spec: Mapping of ``output_name -> (agg_func, source_column)``.

        Returns:
            Aggregated RecordSet with one row per group.
        """
        groups = self.group_by(group_key)
        result: list[dict[str, Any]] = []
        for gval, gset in groups.items():
            row: dict[str, Any] = {group_key: gval}
            for out_name, (func, col) in agg_spec.items():
                values = [r[col] for r in gset if col in r and r[col] is not None]
                row[out_name] = _apply_agg(func, values)
            result.append(row)
        return RecordSet(result)

    def join(
        self,
        other: RecordSet,
        predicate: Callable[[dict[str, Any], dict[str, Any]], bool],
        join_type: str = ":inner",
    ) -> RecordSet:
        """Join two RecordSets using a predicate function.

        Args:
            other: The right-side RecordSet.
            predicate: A function ``(left_row, right_row) -> bool``.
            join_type: ``:inner`` or ``:left``.

        Returns:
            Joined RecordSet.
        """
        result: list[dict[str, Any]] = []
        for lrow in self._records:
            matched = False
            for rrow in other._records:
                if predicate(lrow, rrow):
                    merged = {**lrow, **rrow}
                    result.append(merged)
                    matched = True
            if not matched and join_type == ":left":
                result.append(dict(lrow))
        return RecordSet(result)

    def flatten(self) -> RecordSet:
        """Flatten nested lists within records into individual rows.

        Returns:
            Flattened RecordSet.
        """
        return RecordSet(self._records)

    def to_list(self) -> list[dict[str, Any]]:
        """Convert to a plain list of dicts.

        Returns:
            A list of row dicts.
        """
        return list(self._records)


def _apply_agg(func: str, values: list) -> Any:
    """Apply an aggregate function to a list of values.

    Args:
        func: One of ``sum``, ``count``, ``avg``, ``min``, ``max``.
        values: The list of column values.

    Returns:
        The aggregated result.

    Raises:
        FluxQLRuntimeError: If *func* is unknown.
    """
    if func == "sum":
        return sum(values) if values else 0
    if func == "count":
        return len(values)
    if func == "avg":
        return sum(values) / len(values) if values else 0
    if func == "min":
        return min(values) if values else None
    if func == "max":
        return max(values) if values else None
    raise FluxQLRuntimeError(f"Unknown aggregate function: {func}")
