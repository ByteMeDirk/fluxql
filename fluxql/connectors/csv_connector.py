"""CSV connector using Python stdlib ``csv``."""

from __future__ import annotations

import csv
import os

from fluxql.connectors.base import BaseConnector
from fluxql.errors import FluxQLConnectorError
from fluxql.runtime.dataframe import RecordSet


class CSVConnector(BaseConnector):
    """Read and write RecordSets to/from CSV files.

    Args:
        uri: URI in the form ``csv://path/to/file.csv``.
        table: Unused for CSV connector.
    """

    def __init__(self, uri: str, table: str | None = None):
        super().__init__(uri, table)
        self.file_path = uri.replace("csv://", "")

    def read(self) -> RecordSet:
        """Read all rows from the CSV file.

        Returns:
            A RecordSet of rows.

        Raises:
            FluxQLConnectorError: If the file cannot be read.
        """
        try:
            with open(self.file_path, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = [dict(row) for row in reader]
            # Attempt numeric conversion
            for row in rows:
                for key, val in row.items():
                    if isinstance(val, str):
                        try:
                            if "." in val:
                                row[key] = float(val)
                            else:
                                row[key] = int(val)
                        except (ValueError, TypeError):
                            pass
            return RecordSet(rows)
        except FileNotFoundError:
            raise FluxQLConnectorError(f"CSV file not found: {self.file_path}")
        except Exception as exc:
            raise FluxQLConnectorError(f"CSV read error: {exc}") from exc

    def write(self, data: RecordSet) -> None:
        """Write a RecordSet to the CSV file.

        Args:
            data: The RecordSet to write.

        Raises:
            FluxQLConnectorError: If the file cannot be written.
        """
        records = data.records
        if not records:
            return
        try:
            os.makedirs(os.path.dirname(self.file_path) or ".", exist_ok=True)
            with open(self.file_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
                writer.writeheader()
                writer.writerows(records)
        except Exception as exc:
            raise FluxQLConnectorError(f"CSV write error: {exc}") from exc
