"""Abstract base connector class for FluxQL data sources."""

from __future__ import annotations

from abc import ABC, abstractmethod

from fluxql.runtime.dataframe import RecordSet


class BaseConnector(ABC):
    """Abstract base class for all FluxQL data connectors.

    Args:
        uri: The connection URI.
        table: Optional table or collection name.
    """

    def __init__(self, uri: str, table: str | None = None):
        self.uri = uri
        self.table = table

    @abstractmethod
    def read(self) -> RecordSet:
        """Read data from the source and return a RecordSet.

        Returns:
            A RecordSet containing the loaded data.
        """

    @abstractmethod
    def write(self, data: RecordSet) -> None:
        """Write a RecordSet to the destination.

        Args:
            data: The RecordSet to write.
        """
