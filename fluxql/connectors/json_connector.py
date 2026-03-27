"""JSON connector using Python stdlib ``json``."""

from __future__ import annotations

import json
import os

from fluxql.connectors.base import BaseConnector
from fluxql.errors import FluxQLConnectorError
from fluxql.runtime.dataframe import RecordSet


class JSONConnector(BaseConnector):
    """Read and write RecordSets to/from JSON files.

    Args:
        uri: URI in the form ``json://path/to/file.json``.
        table: Unused for JSON connector.
    """

    def __init__(self, uri: str, table: str | None = None):
        super().__init__(uri, table)
        self.file_path = uri.replace("json://", "")

    def read(self) -> RecordSet:
        """Read rows from the JSON file.

        Expects the file to contain a JSON array of objects.

        Returns:
            A RecordSet of rows.

        Raises:
            FluxQLConnectorError: If the file cannot be read or parsed.
        """
        try:
            with open(self.file_path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return RecordSet(data)
            raise FluxQLConnectorError("JSON file must contain a list of objects")
        except FileNotFoundError:
            raise FluxQLConnectorError(f"JSON file not found: {self.file_path}")
        except json.JSONDecodeError as exc:
            raise FluxQLConnectorError(f"JSON parse error: {exc}") from exc
        except FluxQLConnectorError:
            raise
        except Exception as exc:
            raise FluxQLConnectorError(f"JSON read error: {exc}") from exc

    def write(self, data: RecordSet) -> None:
        """Write a RecordSet to the JSON file.

        Args:
            data: The RecordSet to write.

        Raises:
            FluxQLConnectorError: If the file cannot be written.
        """
        try:
            os.makedirs(os.path.dirname(self.file_path) or ".", exist_ok=True)
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(data.records, f, indent=2, default=str)
        except Exception as exc:
            raise FluxQLConnectorError(f"JSON write error: {exc}") from exc
