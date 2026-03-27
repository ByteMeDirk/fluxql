"""PostgreSQL connector using ``psycopg2`` (optional dependency)."""

from __future__ import annotations

from fluxql.connectors.base import BaseConnector
from fluxql.errors import FluxQLConnectorError
from fluxql.runtime.dataframe import RecordSet


class PostgresConnector(BaseConnector):
    """Read and write RecordSets to/from PostgreSQL databases.

    Args:
        uri: URI in the form ``postgres://host/dbname``.
        table: The table name.
    """

    def __init__(self, uri: str, table: str | None = None):
        super().__init__(uri, table)
        self.dsn = uri.replace("postgres://", "postgresql://")

    def _get_connection(self):
        """Obtain a psycopg2 connection.

        Returns:
            A psycopg2 connection object.

        Raises:
            FluxQLConnectorError: If psycopg2 is not installed.
        """
        try:
            import psycopg2  # type: ignore[import-untyped]
            import psycopg2.extras  # type: ignore[import-untyped]
        except ImportError:
            raise FluxQLConnectorError(
                "psycopg2 is required for PostgreSQL. Install with: pip install fluxql[postgres]"
            )
        return psycopg2.connect(self.dsn)

    def read(self) -> RecordSet:
        """Read all rows from the configured table.

        Returns:
            A RecordSet of rows.

        Raises:
            FluxQLConnectorError: On any database error.
        """
        if not self.table:
            raise FluxQLConnectorError("PostgreSQL connector requires a table name for read")
        try:
            conn = self._get_connection()
            import psycopg2.extras  # type: ignore[import-untyped]

            cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cursor.execute(f"SELECT * FROM {self.table}")  # noqa: S608
            rows = [dict(row) for row in cursor.fetchall()]
            conn.close()
            return RecordSet(rows)
        except FluxQLConnectorError:
            raise
        except Exception as exc:
            raise FluxQLConnectorError(f"PostgreSQL error: {exc}") from exc

    def write(self, data: RecordSet) -> None:
        """Write a RecordSet to the configured table.

        Args:
            data: The RecordSet to write.

        Raises:
            FluxQLConnectorError: On any database error.
        """
        if not self.table:
            raise FluxQLConnectorError("PostgreSQL connector requires a table name for write")
        records = data.records
        if not records:
            return
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            columns = list(records[0].keys())
            col_names = ", ".join(f'"{c}"' for c in columns)
            placeholders = ", ".join("%s" for _ in columns)
            for row in records:
                values = [row.get(c) for c in columns]
                cursor.execute(
                    f'INSERT INTO "{self.table}" ({col_names}) VALUES ({placeholders})',
                    values,
                )
            conn.commit()
            conn.close()
        except FluxQLConnectorError:
            raise
        except Exception as exc:
            raise FluxQLConnectorError(f"PostgreSQL write error: {exc}") from exc
