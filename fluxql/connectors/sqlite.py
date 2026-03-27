"""SQLite connector using Python stdlib ``sqlite3``."""

from __future__ import annotations

import sqlite3
from typing import Any

from fluxql.connectors.base import BaseConnector
from fluxql.errors import FluxQLConnectorError
from fluxql.runtime.dataframe import RecordSet


class SQLiteConnector(BaseConnector):
    """Read and write RecordSets to/from SQLite databases.

    Args:
        uri: URI in the form ``sqlite://path/to/db``.
        table: The table name.
    """

    def __init__(self, uri: str, table: str | None = None):
        super().__init__(uri, table)
        # Strip scheme prefix
        self.db_path = uri.replace("sqlite://", "")

    def read(self) -> RecordSet:
        """Read all rows from the configured table.

        Returns:
            A RecordSet of rows.

        Raises:
            FluxQLConnectorError: On any database error.
        """
        if not self.table:
            raise FluxQLConnectorError("SQLite connector requires a table name for read")
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(f"SELECT * FROM {self.table}")  # noqa: S608
            rows = [dict(row) for row in cursor.fetchall()]
            conn.close()
            return RecordSet(rows)
        except sqlite3.Error as exc:
            raise FluxQLConnectorError(f"SQLite error: {exc}") from exc

    def write(self, data: RecordSet) -> None:
        """Write a RecordSet to the configured table, creating it if needed.

        Args:
            data: The RecordSet to write.

        Raises:
            FluxQLConnectorError: On any database error.
        """
        if not self.table:
            raise FluxQLConnectorError("SQLite connector requires a table name for write")
        records = data.records
        if not records:
            return
        try:
            conn = sqlite3.connect(self.db_path)
            columns = list(records[0].keys())
            col_defs = ", ".join(f'"{c}" TEXT' for c in columns)
            conn.execute(f'CREATE TABLE IF NOT EXISTS "{self.table}" ({col_defs})')
            placeholders = ", ".join("?" for _ in columns)
            col_names = ", ".join(f'"{c}"' for c in columns)
            for row in records:
                values: list[Any] = [row.get(c) for c in columns]
                conn.execute(
                    f'INSERT INTO "{self.table}" ({col_names}) VALUES ({placeholders})',
                    values,
                )
            conn.commit()
            conn.close()
        except sqlite3.Error as exc:
            raise FluxQLConnectorError(f"SQLite write error: {exc}") from exc
