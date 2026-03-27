"""Tests for the FluxQL parser."""

import pytest

from fluxql.ast_nodes import (
    BinaryOp,
    DotAccess,
    FunctionCall,
    FunctionDef,
    Identifier,
    IfExpr,
    LetStatement,
    ListLiteral,
    Literal,
    Pipeline,
    Program,
    RecordLiteral,
    StringInterp,
    UnaryOp,
)
from fluxql.errors import FluxQLSyntaxError
from fluxql.parser import parse


class TestLiterals:
    """Test parsing of literal values."""

    def test_integer(self):
        prog = parse("42")
        assert isinstance(prog.statements[0], Literal)
        assert prog.statements[0].value == 42

    def test_float(self):
        prog = parse("3.14")
        assert prog.statements[0].value == 3.14

    def test_string(self):
        prog = parse('"hello"')
        assert isinstance(prog.statements[0], Literal)
        assert prog.statements[0].value == "hello"

    def test_true(self):
        prog = parse("true")
        assert prog.statements[0].value is True

    def test_false(self):
        prog = parse("false")
        assert prog.statements[0].value is False

    def test_null(self):
        prog = parse("null")
        assert prog.statements[0].value is None

    def test_symbol(self):
        prog = parse(":desc")
        assert prog.statements[0].value == ":desc"


class TestLetStatement:
    """Test let binding parsing."""

    def test_simple_let(self):
        prog = parse("let x = 42")
        stmt = prog.statements[0]
        assert isinstance(stmt, LetStatement)
        assert stmt.name == "x"
        assert isinstance(stmt.value, Literal)
        assert stmt.value.value == 42

    def test_let_with_expression(self):
        prog = parse("let y = 1 + 2")
        stmt = prog.statements[0]
        assert isinstance(stmt, LetStatement)
        assert isinstance(stmt.value, BinaryOp)


class TestBinaryOps:
    """Test binary operator parsing and precedence."""

    def test_addition(self):
        prog = parse("1 + 2")
        expr = prog.statements[0]
        assert isinstance(expr, BinaryOp)
        assert expr.op == "+"

    def test_precedence_mult_over_add(self):
        prog = parse("1 + 2 * 3")
        expr = prog.statements[0]
        assert isinstance(expr, BinaryOp)
        assert expr.op == "+"
        assert isinstance(expr.right, BinaryOp)
        assert expr.right.op == "*"

    def test_comparison(self):
        prog = parse("x > 5")
        expr = prog.statements[0]
        assert isinstance(expr, BinaryOp)
        assert expr.op == ">"

    def test_equality(self):
        prog = parse("x == y")
        expr = prog.statements[0]
        assert isinstance(expr, BinaryOp)
        assert expr.op == "=="

    def test_and_or(self):
        prog = parse("a and b or c")
        # or binds less tightly so it should be top-level
        expr = prog.statements[0]
        assert isinstance(expr, BinaryOp)
        assert expr.op == "or"
        assert isinstance(expr.left, BinaryOp)
        assert expr.left.op == "and"

    def test_all_operators(self):
        for op_str, src in [("-", "a - b"), ("*", "a * b"), ("/", "a / b"),
                            ("%", "a % b"), ("!=", "a != b"), (">=", "a >= b"),
                            ("<=", "a <= b"), ("<", "a < b")]:
            prog = parse(src)
            assert prog.statements[0].op == op_str


class TestUnaryOps:
    """Test unary operator parsing."""

    def test_negation(self):
        prog = parse("-5")
        expr = prog.statements[0]
        assert isinstance(expr, UnaryOp)
        assert expr.op == "-"

    def test_not(self):
        prog = parse("not true")
        expr = prog.statements[0]
        assert isinstance(expr, UnaryOp)
        assert expr.op == "not"


class TestFunctions:
    """Test function definition and call parsing."""

    def test_function_def(self):
        prog = parse("fn(x) => x + 1")
        expr = prog.statements[0]
        assert isinstance(expr, FunctionDef)
        assert expr.params == ["x"]
        assert isinstance(expr.body, BinaryOp)

    def test_function_def_multiple_params(self):
        prog = parse("fn(a, b) => a + b")
        expr = prog.statements[0]
        assert expr.params == ["a", "b"]

    def test_function_call(self):
        prog = parse("foo(1, 2)")
        expr = prog.statements[0]
        assert isinstance(expr, FunctionCall)
        assert isinstance(expr.callee, Identifier)
        assert expr.callee.name == "foo"
        assert len(expr.args) == 2

    def test_function_call_no_args(self):
        prog = parse("foo()")
        expr = prog.statements[0]
        assert isinstance(expr, FunctionCall)
        assert len(expr.args) == 0

    def test_zero_param_function(self):
        prog = parse("fn() => 42")
        expr = prog.statements[0]
        assert isinstance(expr, FunctionDef)
        assert expr.params == []


class TestPipeline:
    """Test pipeline operator parsing."""

    def test_simple_pipeline(self):
        prog = parse("x |> foo()")
        expr = prog.statements[0]
        assert isinstance(expr, Pipeline)
        assert isinstance(expr.left, Identifier)
        assert isinstance(expr.right, FunctionCall)

    def test_chained_pipeline(self):
        prog = parse("x |> foo() |> bar()")
        expr = prog.statements[0]
        assert isinstance(expr, Pipeline)
        assert isinstance(expr.left, Pipeline)

    def test_pipeline_with_lambda(self):
        prog = parse("x |> filter(fn(r) => r.age > 25)")
        expr = prog.statements[0]
        assert isinstance(expr, Pipeline)


class TestCollections:
    """Test record and list literal parsing."""

    def test_record_literal(self):
        prog = parse('{ name: "Alice", age: 30 }')
        expr = prog.statements[0]
        assert isinstance(expr, RecordLiteral)
        assert len(expr.pairs) == 2
        assert expr.pairs[0][0] == "name"

    def test_empty_list(self):
        prog = parse("[]")
        expr = prog.statements[0]
        assert isinstance(expr, ListLiteral)
        assert len(expr.elements) == 0

    def test_list_literal(self):
        prog = parse("[1, 2, 3]")
        expr = prog.statements[0]
        assert isinstance(expr, ListLiteral)
        assert len(expr.elements) == 3

    def test_nested_record_in_list(self):
        prog = parse('[{ x: 1 }, { x: 2 }]')
        expr = prog.statements[0]
        assert isinstance(expr, ListLiteral)
        assert isinstance(expr.elements[0], RecordLiteral)


class TestIfExpr:
    """Test if-then-else expression parsing."""

    def test_if_expr(self):
        prog = parse('if x > 5 then "big" else "small"')
        expr = prog.statements[0]
        assert isinstance(expr, IfExpr)
        assert isinstance(expr.condition, BinaryOp)
        assert isinstance(expr.consequent, Literal)
        assert isinstance(expr.alternate, Literal)


class TestDotAccess:
    """Test dot access parsing."""

    def test_dot_access(self):
        prog = parse("r.name")
        expr = prog.statements[0]
        assert isinstance(expr, DotAccess)
        assert expr.field == "name"

    def test_chained_dot_access(self):
        prog = parse("a.b.c")
        expr = prog.statements[0]
        assert isinstance(expr, DotAccess)
        assert expr.field == "c"
        assert isinstance(expr.object, DotAccess)


class TestStringInterpolation:
    """Test interpolated string parsing."""

    def test_interp_string(self):
        prog = parse('"hello {name}"')
        expr = prog.statements[0]
        assert isinstance(expr, StringInterp)
        assert len(expr.parts) == 2
        assert expr.parts[0] == "hello "
        assert isinstance(expr.parts[1], Identifier)


class TestGroupedExpressions:
    """Test parenthesized expressions."""

    def test_grouped(self):
        prog = parse("(1 + 2) * 3")
        expr = prog.statements[0]
        assert isinstance(expr, BinaryOp)
        assert expr.op == "*"
        assert isinstance(expr.left, BinaryOp)
        assert expr.left.op == "+"


class TestErrorHandling:
    """Test parser error reporting."""

    def test_missing_assign_in_let(self):
        with pytest.raises(FluxQLSyntaxError):
            parse("let x 42")

    def test_unexpected_token(self):
        with pytest.raises(FluxQLSyntaxError):
            parse(")")

    def test_missing_rparen(self):
        with pytest.raises(FluxQLSyntaxError):
            parse("foo(1, 2")

    def test_missing_else(self):
        with pytest.raises(FluxQLSyntaxError):
            parse('if true then "a"')


class TestMultipleStatements:
    """Test parsing multiple statements."""

    def test_two_statements(self):
        prog = parse("let x = 1\nlet y = 2")
        assert len(prog.statements) == 2

    def test_mixed_statements(self):
        prog = parse("let x = 1\nx + 2")
        assert len(prog.statements) == 2
        assert isinstance(prog.statements[0], LetStatement)
        assert isinstance(prog.statements[1], BinaryOp)
