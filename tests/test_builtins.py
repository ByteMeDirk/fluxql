"""Tests for FluxQL built-in functions in isolation."""

import os
import tempfile

import pytest

from fluxql.builtins import (
    builtin_avg,
    builtin_count,
    builtin_distinct,
    builtin_drop,
    builtin_filter,
    builtin_flatten,
    builtin_from,
    builtin_head,
    builtin_join,
    builtin_len,
    builtin_limit,
    builtin_map,
    builtin_max,
    builtin_min,
    builtin_print,
    builtin_reduce,
    builtin_save,
    builtin_sort,
    builtin_sum,
    builtin_tail,
    builtin_take,
    builtin_to_number,
    builtin_to_string,
    builtin_type,
    builtin_zip,
    get_builtins,
)
from fluxql.errors import FluxQLConnectorError, FluxQLRuntimeError
from fluxql.runtime.dataframe import RecordSet


class TestAggregateHelpers:
    """Test aggregate helper functions."""

    def test_sum(self):
        assert builtin_sum("amount") == ("sum", "amount")

    def test_count(self):
        assert builtin_count("id") == ("count", "id")

    def test_avg(self):
        assert builtin_avg("price") == ("avg", "price")

    def test_min(self):
        assert builtin_min("age") == ("min", "age")

    def test_max(self):
        assert builtin_max("age") == ("max", "age")


class TestFilterBuiltin:
    """Test the filter built-in on RecordSets and lists."""

    def test_filter_recordset(self):
        rs = RecordSet([{"x": 1}, {"x": 2}, {"x": 3}])
        result = builtin_filter(rs, lambda r: r["x"] > 1)
        assert isinstance(result, RecordSet)
        assert len(result) == 2

    def test_filter_list(self):
        result = builtin_filter([1, 2, 3, 4], lambda x: x % 2 == 0)
        assert result == [2, 4]


class TestMapBuiltin:
    """Test the map built-in."""

    def test_map_recordset(self):
        rs = RecordSet([{"x": 1}, {"x": 2}])
        result = builtin_map(rs, lambda r: {"x": r["x"] * 10})
        assert result[0]["x"] == 10

    def test_map_list(self):
        result = builtin_map([1, 2, 3], lambda x: x * 2)
        assert result == [2, 4, 6]


class TestReduceBuiltin:
    """Test the reduce built-in."""

    def test_reduce_list(self):
        result = builtin_reduce([1, 2, 3], lambda acc, x: acc + x, 0)
        assert result == 6

    def test_reduce_no_initial(self):
        result = builtin_reduce([1, 2, 3], lambda acc, x: acc + x)
        assert result == 6

    def test_reduce_recordset(self):
        rs = RecordSet([{"x": 1}, {"x": 2}, {"x": 3}])
        result = builtin_reduce(rs, lambda acc, r: acc + r["x"], 0)
        assert result == 6


class TestSortBuiltin:
    """Test the sort built-in."""

    def test_sort_asc(self):
        rs = RecordSet([{"x": 3}, {"x": 1}, {"x": 2}])
        result = builtin_sort(rs, "x", ":asc")
        assert [r["x"] for r in result] == [1, 2, 3]

    def test_sort_desc(self):
        rs = RecordSet([{"x": 1}, {"x": 3}, {"x": 2}])
        result = builtin_sort(rs, "x", ":desc")
        assert [r["x"] for r in result] == [3, 2, 1]


class TestLimitTakeDropHeadTail:
    """Test collection slicing builtins."""

    def test_limit(self):
        rs = RecordSet([{"x": i} for i in range(10)])
        assert len(builtin_limit(rs, 3)) == 3

    def test_head(self):
        rs = RecordSet([{"x": i} for i in range(10)])
        assert len(builtin_head(rs, 2)) == 2

    def test_tail(self):
        rs = RecordSet([{"x": i} for i in range(10)])
        result = builtin_tail(rs, 2)
        assert len(result) == 2
        assert result[0]["x"] == 8

    def test_take(self):
        rs = RecordSet([{"x": i} for i in range(5)])
        assert len(builtin_take(rs, 3)) == 3

    def test_drop(self):
        rs = RecordSet([{"x": i} for i in range(5)])
        result = builtin_drop(rs, 3)
        assert len(result) == 2
        assert result[0]["x"] == 3


class TestDistinctBuiltin:
    """Test the distinct built-in."""

    def test_distinct_with_key(self):
        rs = RecordSet([{"x": 1}, {"x": 2}, {"x": 1}])
        result = builtin_distinct(rs, "x")
        assert len(result) == 2

    def test_distinct_without_key(self):
        rs = RecordSet([{"x": 1}, {"x": 2}, {"x": 1}])
        result = builtin_distinct(rs)
        assert len(result) == 2


class TestJoinBuiltin:
    """Test the join built-in."""

    def test_inner_join(self):
        left = RecordSet([{"id": 1, "name": "A"}, {"id": 2, "name": "B"}])
        right = RecordSet([{"uid": 1, "item": "X"}, {"uid": 3, "item": "Y"}])
        result = builtin_join(left, right, lambda l, r: l["id"] == r["uid"])
        assert len(result) == 1

    def test_left_join(self):
        left = RecordSet([{"id": 1, "name": "A"}, {"id": 2, "name": "B"}])
        right = RecordSet([{"uid": 1, "item": "X"}])
        result = builtin_join(left, right, lambda l, r: l["id"] == r["uid"], ":left")
        assert len(result) == 2


class TestFlattenZip:
    """Test flatten and zip builtins."""

    def test_flatten_list(self):
        result = builtin_flatten([[1, 2], [3, 4]])
        assert result == [1, 2, 3, 4]

    def test_flatten_mixed(self):
        result = builtin_flatten([1, [2, 3], 4])
        assert result == [1, 2, 3, 4]

    def test_flatten_recordset(self):
        rs = RecordSet([{"x": 1}])
        result = builtin_flatten(rs)
        assert isinstance(result, RecordSet)

    def test_zip(self):
        result = builtin_zip([1, 2], ["a", "b"])
        assert result == [[1, "a"], [2, "b"]]


class TestPrintBuiltin:
    """Test the print built-in."""

    def test_print_value(self, capsys):
        result = builtin_print(42)
        assert result == 42
        assert "42" in capsys.readouterr().out

    def test_print_recordset(self, capsys):
        rs = RecordSet([{"x": 1}, {"x": 2}])
        result = builtin_print(rs)
        assert isinstance(result, RecordSet)
        out = capsys.readouterr().out
        assert "x" in out


class TestTypeConversion:
    """Test type introspection and conversion."""

    def test_len(self):
        assert builtin_len([1, 2, 3]) == 3
        assert builtin_len("hello") == 5

    def test_type(self):
        assert builtin_type(42) == "Number"
        assert builtin_type(3.14) == "Number"
        assert builtin_type("hi") == "String"
        assert builtin_type(True) == "Bool"
        assert builtin_type(None) == "Null"
        assert builtin_type([]) == "List"
        assert builtin_type({}) == "Record"
        assert builtin_type(RecordSet([])) == "RecordSet"

    def test_to_string(self):
        assert builtin_to_string(42) == "42"

    def test_to_number(self):
        assert builtin_to_number("42") == 42
        assert builtin_to_number("3.14") == 3.14
        assert builtin_to_number(42) == 42


class TestGetBuiltins:
    """Test the registry."""

    def test_all_builtins_present(self):
        builtins = get_builtins()
        expected = [
            "from", "save", "filter", "map", "reduce", "join", "sort",
            "limit", "group", "agg", "count", "sum", "avg", "min", "max",
            "distinct", "flatten", "zip", "take", "drop", "head", "tail",
            "print", "len", "type", "to_string", "to_number",
        ]
        for name in expected:
            assert name in builtins, f"Missing builtin: {name}"


class TestFromConnectorDispatch:
    """Test URI-based connector dispatch."""

    def test_csv_from(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("a,b\n1,2\n")
            path = f.name
        try:
            result = builtin_from(f"csv://{path}")
            assert len(result) == 1
        finally:
            os.unlink(path)

    def test_unsupported_scheme(self):
        with pytest.raises(FluxQLConnectorError, match="Unsupported URI scheme"):
            builtin_from("ftp://nowhere")

    def test_save_csv(self):
        out_path = tempfile.mktemp(suffix=".csv")
        try:
            rs = RecordSet([{"a": 1, "b": 2}])
            result = builtin_save(rs, f"csv://{out_path}")
            assert isinstance(result, RecordSet)
            assert os.path.exists(out_path)
        finally:
            if os.path.exists(out_path):
                os.unlink(out_path)


class TestGroupAgg:
    """Test group + agg pipeline."""

    def test_group_agg(self):
        from fluxql.builtins import builtin_agg, builtin_group

        rs = RecordSet([
            {"status": "a", "amount": 10},
            {"status": "b", "amount": 20},
            {"status": "a", "amount": 30},
        ])
        grouped = builtin_group(rs, "status")
        result = builtin_agg(grouped, {"total": ("sum", "amount"), "cnt": ("count", "amount")})
        assert isinstance(result, RecordSet)
        for row in result:
            if row["status"] == "a":
                assert row["total"] == 40
                assert row["cnt"] == 2

    def test_agg_without_group(self):
        from fluxql.builtins import builtin_agg

        rs = RecordSet([{"x": 1}])
        with pytest.raises(FluxQLRuntimeError, match="grouped"):
            builtin_agg(rs, {"total": ("sum", "x")})
