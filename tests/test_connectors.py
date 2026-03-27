"""Tests for FluxQL data connectors."""

import json
import os
import sqlite3
import tempfile

import pytest

from fluxql.connectors.csv_connector import CSVConnector
from fluxql.connectors.json_connector import JSONConnector
from fluxql.connectors.postgres import PostgresConnector
from fluxql.connectors.sqlite import SQLiteConnector
from fluxql.errors import FluxQLConnectorError, FluxQLRuntimeError
from fluxql.runtime.dataframe import RecordSet


class TestCSVConnector:
    """Test CSV read/write operations."""

    def test_read(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("name,age\nAlice,30\nBob,25\n")
            path = f.name
        try:
            conn = CSVConnector(f"csv://{path}")
            result = conn.read()
            assert isinstance(result, RecordSet)
            assert len(result) == 2
            assert result[0]["name"] == "Alice"
            assert result[0]["age"] == 30  # numeric conversion
        finally:
            os.unlink(path)

    def test_write(self):
        path = tempfile.mktemp(suffix=".csv")
        try:
            conn = CSVConnector(f"csv://{path}")
            rs = RecordSet([{"x": 1, "y": 2}, {"x": 3, "y": 4}])
            conn.write(rs)
            assert os.path.exists(path)
            # Read back
            result = conn.read()
            assert len(result) == 2
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_write_empty(self):
        path = tempfile.mktemp(suffix=".csv")
        conn = CSVConnector(f"csv://{path}")
        conn.write(RecordSet([]))
        assert not os.path.exists(path)

    def test_file_not_found(self):
        conn = CSVConnector("csv:///nonexistent/file.csv")
        with pytest.raises(FluxQLConnectorError, match="not found"):
            conn.read()

    def test_numeric_conversion_float(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("val\n3.14\nhello\n")
            path = f.name
        try:
            conn = CSVConnector(f"csv://{path}")
            result = conn.read()
            assert result[0]["val"] == 3.14
            assert result[1]["val"] == "hello"
        finally:
            os.unlink(path)


class TestSQLiteConnector:
    """Test SQLite read/write operations."""

    def _setup_db(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE test (name TEXT, age INTEGER)")
        conn.execute("INSERT INTO test VALUES ('Alice', 30)")
        conn.execute("INSERT INTO test VALUES ('Bob', 25)")
        conn.commit()
        conn.close()
        return path

    def test_read(self):
        path = self._setup_db()
        try:
            conn = SQLiteConnector(f"sqlite://{path}", "test")
            result = conn.read()
            assert isinstance(result, RecordSet)
            assert len(result) == 2
        finally:
            os.unlink(path)

    def test_write(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            conn = SQLiteConnector(f"sqlite://{path}", "output")
            rs = RecordSet([{"name": "Charlie", "age": "35"}])
            conn.write(rs)
            result = conn.read()
            assert len(result) == 1
        finally:
            os.unlink(path)

    def test_write_empty(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            conn = SQLiteConnector(f"sqlite://{path}", "output")
            conn.write(RecordSet([]))  # No error
        finally:
            os.unlink(path)

    def test_read_no_table(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            conn = SQLiteConnector(f"sqlite://{path}")
            with pytest.raises(FluxQLConnectorError, match="requires a table name"):
                conn.read()
        finally:
            os.unlink(path)

    def test_write_no_table(self):
        conn = SQLiteConnector("sqlite:///tmp/test.db")
        with pytest.raises(FluxQLConnectorError, match="requires a table name"):
            conn.write(RecordSet([{"x": 1}]))

    def test_read_nonexistent_table(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            conn = SQLiteConnector(f"sqlite://{path}", "nonexistent")
            with pytest.raises(FluxQLConnectorError, match="SQLite error"):
                conn.read()
        finally:
            os.unlink(path)


class TestJSONConnector:
    """Test JSON read/write operations."""

    def test_read(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump([{"name": "Alice"}, {"name": "Bob"}], f)
            path = f.name
        try:
            conn = JSONConnector(f"json://{path}")
            result = conn.read()
            assert isinstance(result, RecordSet)
            assert len(result) == 2
        finally:
            os.unlink(path)

    def test_write(self):
        path = tempfile.mktemp(suffix=".json")
        try:
            conn = JSONConnector(f"json://{path}")
            rs = RecordSet([{"x": 1}])
            conn.write(rs)
            assert os.path.exists(path)
            with open(path) as f:
                data = json.load(f)
            assert len(data) == 1
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_file_not_found(self):
        conn = JSONConnector("json:///nonexistent/file.json")
        with pytest.raises(FluxQLConnectorError, match="not found"):
            conn.read()

    def test_invalid_json(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write("{invalid json")
            path = f.name
        try:
            conn = JSONConnector(f"json://{path}")
            with pytest.raises(FluxQLConnectorError, match="parse error"):
                conn.read()
        finally:
            os.unlink(path)

    def test_non_list_json(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump({"key": "value"}, f)
            path = f.name
        try:
            conn = JSONConnector(f"json://{path}")
            with pytest.raises(FluxQLConnectorError, match="list of objects"):
                conn.read()
        finally:
            os.unlink(path)


class TestPostgresConnector:
    """Test PostgreSQL connector (without a real connection)."""

    def test_missing_psycopg2(self):
        conn = PostgresConnector("postgres://localhost/test", "table")
        # psycopg2 is not installed in test env, so this should fail gracefully
        try:
            conn.read()
        except FluxQLConnectorError as exc:
            assert "psycopg2" in str(exc)

    def test_write_no_table(self):
        conn = PostgresConnector("postgres://localhost/test")
        with pytest.raises(FluxQLConnectorError, match="requires a table name"):
            conn.write(RecordSet([{"x": 1}]))

    def test_read_no_table(self):
        conn = PostgresConnector("postgres://localhost/test")
        with pytest.raises(FluxQLConnectorError, match="requires a table name"):
            conn.read()

    def test_write_empty(self):
        conn = PostgresConnector("postgres://localhost/test", "table")
        # Empty write should return without error (no connection attempted)
        conn.write(RecordSet([]))


class TestRecordSetOperations:
    """Test RecordSet methods directly."""

    def test_equality(self):
        rs1 = RecordSet([{"x": 1}])
        rs2 = RecordSet([{"x": 1}])
        assert rs1 == rs2

    def test_inequality(self):
        rs = RecordSet([{"x": 1}])
        assert rs != "not a recordset"

    def test_repr(self):
        rs = RecordSet([{"x": 1}])
        assert "RecordSet" in repr(rs)

    def test_records_property(self):
        original = [{"x": 1}]
        rs = RecordSet(original)
        records = rs.records
        records.append({"x": 2})
        assert len(rs) == 1  # Should not modify original

    def test_to_list(self):
        rs = RecordSet([{"x": 1}, {"x": 2}])
        lst = rs.to_list()
        assert isinstance(lst, list)
        assert len(lst) == 2

    def test_group_by(self):
        rs = RecordSet([{"g": "a", "v": 1}, {"g": "b", "v": 2}, {"g": "a", "v": 3}])
        groups = rs.group_by("g")
        assert len(groups) == 2
        assert len(groups["a"]) == 2

    def test_aggregate(self):
        rs = RecordSet([
            {"g": "a", "v": 10},
            {"g": "a", "v": 20},
            {"g": "b", "v": 30},
        ])
        result = rs.aggregate("g", {"total": ("sum", "v"), "cnt": ("count", "v"), "average": ("avg", "v")})
        for row in result:
            if row["g"] == "a":
                assert row["total"] == 30
                assert row["cnt"] == 2
                assert row["average"] == 15.0

    def test_aggregate_min_max(self):
        rs = RecordSet([{"g": "a", "v": 10}, {"g": "a", "v": 20}])
        result = rs.aggregate("g", {"mn": ("min", "v"), "mx": ("max", "v")})
        assert result[0]["mn"] == 10
        assert result[0]["mx"] == 20

    def test_aggregate_empty_group(self):
        rs = RecordSet([{"g": "a", "v": None}])
        result = rs.aggregate("g", {"total": ("sum", "v")})
        assert result[0]["total"] == 0

    def test_aggregate_unknown_func(self):
        from fluxql.runtime.dataframe import _apply_agg
        with pytest.raises(FluxQLRuntimeError, match="Unknown aggregate"):
            _apply_agg("bogus", [1, 2])

    def test_sort_with_none(self):
        rs = RecordSet([{"x": None}, {"x": 1}, {"x": 2}])
        result = rs.sort("x")
        assert len(result) == 3

    def test_join_left(self):
        left = RecordSet([{"id": 1}, {"id": 2}])
        right = RecordSet([{"uid": 1, "val": "a"}])
        result = left.join(right, lambda l, r: l["id"] == r["uid"], ":left")
        assert len(result) == 2

    def test_iter(self):
        rs = RecordSet([{"x": 1}, {"x": 2}])
        items = list(rs)
        assert len(items) == 2
