"""Tests for the FluxQL interpreter — end-to-end execution."""

import os
import tempfile

import pytest

from fluxql.errors import FluxQLRuntimeError, FluxQLSyntaxError
from fluxql.interpreter import Interpreter, run
from fluxql.parser import parse
from fluxql.runtime.dataframe import RecordSet


def _exec(source: str):
    """Helper to parse and execute FluxQL source, returning the last value."""
    return run(source)


class TestArithmetic:
    """Test arithmetic expressions."""

    def test_addition(self):
        assert _exec("1 + 2") == 3

    def test_subtraction(self):
        assert _exec("10 - 3") == 7

    def test_multiplication(self):
        assert _exec("4 * 5") == 20

    def test_division(self):
        assert _exec("10 / 2") == 5

    def test_float_division(self):
        assert _exec("7 / 2") == 3.5

    def test_modulo(self):
        assert _exec("10 % 3") == 1

    def test_precedence(self):
        assert _exec("2 + 3 * 4") == 14

    def test_parentheses(self):
        assert _exec("(2 + 3) * 4") == 20

    def test_negation(self):
        assert _exec("-5") == -5

    def test_division_by_zero(self):
        with pytest.raises(FluxQLRuntimeError, match="Division by zero"):
            _exec("1 / 0")


class TestComparisons:
    """Test comparison and logical operators."""

    def test_equality(self):
        assert _exec("1 == 1") is True
        assert _exec("1 == 2") is False

    def test_inequality(self):
        assert _exec("1 != 2") is True

    def test_greater_less(self):
        assert _exec("5 > 3") is True
        assert _exec("3 < 5") is True
        assert _exec("5 >= 5") is True
        assert _exec("4 <= 4") is True

    def test_and(self):
        assert _exec("true and true") is True
        assert _exec("true and false") is False

    def test_or(self):
        assert _exec("false or true") is True
        assert _exec("false or false") is False

    def test_not(self):
        assert _exec("not false") is True
        assert _exec("not true") is False


class TestLetBindings:
    """Test variable binding and lookup."""

    def test_let_and_use(self):
        assert _exec("let x = 42\nx") == 42

    def test_let_expression(self):
        assert _exec("let x = 2 + 3\nx * 2") == 10

    def test_undefined_variable(self):
        with pytest.raises(FluxQLRuntimeError, match="Undefined variable"):
            _exec("unknown_var")


class TestFunctions:
    """Test function definition and invocation."""

    def test_simple_function(self):
        assert _exec("let double = fn(x) => x * 2\ndouble(5)") == 10

    def test_multi_param_function(self):
        assert _exec("let add = fn(a, b) => a + b\nadd(3, 4)") == 7

    def test_closure(self):
        result = _exec("let x = 10\nlet addx = fn(y) => x + y\naddx(5)")
        assert result == 15

    def test_higher_order_function(self):
        result = _exec("let apply = fn(f, x) => f(x)\nlet double = fn(x) => x * 2\napply(double, 5)")
        assert result == 10


class TestStringInterpolation:
    """Test string interpolation."""

    def test_simple_interp(self):
        result = _exec('let name = "World"\n"Hello, {name}!"')
        assert result == "Hello, World!"

    def test_expression_interp(self):
        result = _exec('let x = 5\n"value: {x + 1}"')
        assert result == "value: 6"

    def test_string_concat(self):
        assert _exec('"hello" + " " + "world"') == "hello world"


class TestIfExpr:
    """Test conditional expressions."""

    def test_if_true(self):
        assert _exec('if true then "yes" else "no"') == "yes"

    def test_if_false(self):
        assert _exec('if false then "yes" else "no"') == "no"

    def test_if_with_comparison(self):
        assert _exec('let x = 10\nif x > 5 then "big" else "small"') == "big"


class TestCollections:
    """Test list and record operations."""

    def test_list_literal(self):
        result = _exec("[1, 2, 3]")
        assert result == [1, 2, 3]

    def test_record_literal(self):
        result = _exec('{ name: "Alice", age: 30 }')
        assert result == {"name": "Alice", "age": 30}

    def test_dot_access(self):
        result = _exec('let r = { name: "Alice" }\nr.name')
        assert result == "Alice"

    def test_list_map(self):
        result = _exec("let nums = [1, 2, 3]\nnums |> map(fn(x) => x * 2)")
        assert result == [2, 4, 6]

    def test_list_filter(self):
        result = _exec("let nums = [1, 2, 3, 4, 5]\nnums |> filter(fn(x) => x > 3)")
        assert result == [4, 5]


class TestPipeline:
    """Test pipeline operator."""

    def test_simple_pipeline(self):
        result = _exec("[1, 2, 3] |> map(fn(x) => x + 1)")
        assert result == [2, 3, 4]

    def test_chained_pipeline(self):
        result = _exec("[1, 2, 3, 4, 5] |> filter(fn(x) => x > 2) |> map(fn(x) => x * 10)")
        assert result == [30, 40, 50]

    def test_pipeline_with_identifier(self):
        result = _exec("let double = fn(x) => x * 2\n5 |> double")
        assert result == 10


class TestCSVConnector:
    """Test CSV connector integration."""

    def test_load_csv(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("name,age\nAlice,30\nBob,25\n")
            path = f.name
        try:
            result = _exec(f'from("csv://{path}")')
            assert isinstance(result, RecordSet)
            assert len(result) == 2
            assert result[0]["name"] == "Alice"
        finally:
            os.unlink(path)

    def test_csv_roundtrip(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("x,y\n1,2\n3,4\n")
            in_path = f.name
        out_path = in_path + ".out.csv"
        try:
            _exec(f'let data = from("csv://{in_path}")\nsave(data, "csv://{out_path}")')
            result = _exec(f'from("csv://{out_path}")')
            assert len(result) == 2
        finally:
            os.unlink(in_path)
            if os.path.exists(out_path):
                os.unlink(out_path)


class TestSQLiteConnector:
    """Test SQLite connector integration."""

    def test_sqlite_roundtrip(self):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        try:
            # Write data
            source = f"""
let data = [{{ name: "Alice", age: 30 }}, {{ name: "Bob", age: 25 }}]
let rs = data |> map(fn(r) => r)
"""
            # Manually create and write
            from fluxql.connectors.sqlite import SQLiteConnector
            from fluxql.runtime.dataframe import RecordSet

            rs = RecordSet([{"name": "Alice", "age": 30}, {"name": "Bob", "age": 25}])
            conn = SQLiteConnector(f"sqlite://{db_path}", "people")
            conn.write(rs)

            # Read back
            result = _exec(f'from("sqlite://{db_path}", "people")')
            assert isinstance(result, RecordSet)
            assert len(result) == 2
        finally:
            os.unlink(db_path)

    def test_sqlite_save_and_read(self):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        try:
            with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
                f.write("name,age\nAlice,30\nBob,25\n")
                csv_path = f.name
            _exec(f'let data = from("csv://{csv_path}")\nsave(data, "sqlite://{db_path}", "test_table")')
            result = _exec(f'from("sqlite://{db_path}", "test_table")')
            assert len(result) == 2
        finally:
            os.unlink(db_path)
            os.unlink(csv_path)


class TestFullPipeline:
    """Test complete pipeline scenarios end-to-end."""

    def test_filter_sort_limit(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("name,age\nAlice,30\nBob,25\nCharlie,35\nDiana,28\n")
            path = f.name
        try:
            result = _exec(f"""
let data = from("csv://{path}")
data |> filter(fn(r) => r.age > 26) |> sort("age", :desc) |> limit(2)
""")
            assert isinstance(result, RecordSet)
            assert len(result) == 2
            assert result[0]["name"] == "Charlie"
        finally:
            os.unlink(path)

    def test_group_agg(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("status,amount\ncompleted,10\npending,20\ncompleted,30\n")
            path = f.name
        try:
            result = _exec(f"""
let data = from("csv://{path}")
data |> group("status") |> agg({{ total: sum("amount"), cnt: count("amount") }})
""")
            assert isinstance(result, RecordSet)
            assert len(result) == 2
            for row in result:
                if row["status"] == "completed":
                    assert row["total"] == 40
                    assert row["cnt"] == 2
        finally:
            os.unlink(path)

    def test_map_with_record_literal(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("first,last\nAlice,Smith\nBob,Jones\n")
            path = f.name
        try:
            result = _exec(f"""
let data = from("csv://{path}")
data |> map(fn(r) => {{ full_name: r.first + " " + r.last }})
""")
            assert isinstance(result, RecordSet)
            assert result[0]["full_name"] == "Alice Smith"
        finally:
            os.unlink(path)

    def test_join_two_sources(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f1:
            f1.write("id,name\n1,Alice\n2,Bob\n")
            path1 = f1.name
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f2:
            f2.write("user_id,item\n1,Widget\n1,Gadget\n2,Gizmo\n")
            path2 = f2.name
        try:
            result = _exec(f"""
let users = from("csv://{path1}")
let items = from("csv://{path2}")
join(users, items, fn(u, i) => u.id == i.user_id)
""")
            assert isinstance(result, RecordSet)
            assert len(result) == 3
        finally:
            os.unlink(path1)
            os.unlink(path2)


class TestBuiltinMisc:
    """Test miscellaneous built-in functions."""

    def test_reduce(self):
        result = _exec("[1, 2, 3, 4] |> reduce(fn(acc, x) => acc + x, 0)")
        assert result == 10

    def test_flatten(self):
        result = _exec("[[1, 2], [3, 4]] |> flatten()")
        assert result == [1, 2, 3, 4]

    def test_zip(self):
        result = _exec("zip([1, 2], [3, 4])")
        assert result == [[1, 3], [2, 4]]

    def test_head(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("x\n1\n2\n3\n4\n5\n")
            path = f.name
        try:
            result = _exec(f'from("csv://{path}") |> head(2)')
            assert len(result) == 2
        finally:
            os.unlink(path)

    def test_tail(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("x\n1\n2\n3\n4\n5\n")
            path = f.name
        try:
            result = _exec(f'from("csv://{path}") |> tail(2)')
            assert len(result) == 2
            assert result[0]["x"] == 4
        finally:
            os.unlink(path)

    def test_take(self):
        result = _exec("let nums = [1, 2, 3, 4, 5]\nnums |> take(3)")
        # take on list goes through builtin
        assert len(result) == 3

    def test_drop(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("x\n1\n2\n3\n4\n5\n")
            path = f.name
        try:
            result = _exec(f'from("csv://{path}") |> drop(3)')
            assert len(result) == 2
        finally:
            os.unlink(path)

    def test_distinct(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("x\n1\n2\n1\n2\n3\n")
            path = f.name
        try:
            result = _exec(f'from("csv://{path}") |> distinct("x")')
            assert len(result) == 3
        finally:
            os.unlink(path)

    def test_print_passthrough(self, capsys):
        result = _exec("print(42)")
        assert result == 42
        captured = capsys.readouterr()
        assert "42" in captured.out

    def test_len_builtin(self):
        assert _exec("len([1, 2, 3])") == 3

    def test_type_builtin(self):
        assert _exec('type(42)') == "Number"
        assert _exec('type("hi")') == "String"
        assert _exec('type(true)') == "Bool"
        assert _exec('type(null)') == "Null"
        assert _exec('type([1])') == "List"
        assert _exec('type({ x: 1 })') == "Record"

    def test_to_string(self):
        assert _exec("to_string(42)") == "42"

    def test_to_number(self):
        assert _exec('to_number("42")') == 42


class TestUnknownNode:
    """Test error on unknown AST node."""

    def test_unknown_node(self):
        interp = Interpreter()
        with pytest.raises(FluxQLRuntimeError, match="Unknown AST node"):
            interp._visit("not_a_node")


class TestMemberAccess:
    """Test bracket-based member access."""

    def test_dict_access(self):
        result = _exec('let r = { name: "Alice" }\nr["name"]')
        assert result == "Alice"

    def test_list_index(self):
        result = _exec("let xs = [10, 20, 30]\nxs[1]")
        assert result == 20
