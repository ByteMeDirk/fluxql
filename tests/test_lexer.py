"""Tests for the FluxQL lexer."""

import pytest

from fluxql.errors import FluxQLSyntaxError
from fluxql.lexer import Token, TokenType, tokenize


class TestBasicTokens:
    """Test recognition of all basic token types."""

    def test_number_integer(self):
        tokens = tokenize("42")
        assert tokens[0].type == TokenType.NUMBER
        assert tokens[0].value == "42"

    def test_number_float(self):
        tokens = tokenize("3.14")
        assert tokens[0].type == TokenType.NUMBER
        assert tokens[0].value == "3.14"

    def test_string_double_quoted(self):
        tokens = tokenize('"hello"')
        assert tokens[0].type == TokenType.STRING
        assert tokens[0].value == "hello"

    def test_string_single_quoted(self):
        tokens = tokenize("'world'")
        assert tokens[0].type == TokenType.STRING
        assert tokens[0].value == "world"

    def test_string_escape_sequences(self):
        tokens = tokenize('"hello\\nworld"')
        assert tokens[0].type == TokenType.STRING
        assert tokens[0].value == "hello\nworld"

    def test_interpolated_string(self):
        tokens = tokenize('"hello {name}"')
        assert tokens[0].type == TokenType.INTERP_STRING
        assert tokens[0].value == "hello {name}"

    def test_symbol(self):
        tokens = tokenize(":desc")
        assert tokens[0].type == TokenType.SYMBOL
        assert tokens[0].value == ":desc"

    def test_identifier(self):
        tokens = tokenize("foo_bar")
        assert tokens[0].type == TokenType.IDENTIFIER
        assert tokens[0].value == "foo_bar"


class TestKeywords:
    """Test keyword recognition."""

    def test_let(self):
        tokens = tokenize("let")
        assert tokens[0].type == TokenType.KEYWORD
        assert tokens[0].value == "let"

    def test_fn(self):
        tokens = tokenize("fn")
        assert tokens[0].type == TokenType.KEYWORD

    def test_if_then_else(self):
        tokens = tokenize("if then else")
        assert tokens[0].type == TokenType.KEYWORD
        assert tokens[0].value == "if"
        assert tokens[1].type == TokenType.KEYWORD
        assert tokens[1].value == "then"
        assert tokens[2].type == TokenType.KEYWORD
        assert tokens[2].value == "else"

    def test_true_false_null(self):
        tokens = tokenize("true false null")
        assert tokens[0].value == "true"
        assert tokens[1].value == "false"
        assert tokens[2].value == "null"

    def test_and_or_not(self):
        tokens = tokenize("and or not")
        assert tokens[0].type == TokenType.AND
        assert tokens[1].type == TokenType.OR
        assert tokens[2].type == TokenType.NOT


class TestOperators:
    """Test operator recognition."""

    def test_pipe(self):
        tokens = tokenize("|>")
        assert tokens[0].type == TokenType.PIPE

    def test_arrow(self):
        tokens = tokenize("=>")
        assert tokens[0].type == TokenType.ARROW

    def test_comparison_operators(self):
        tokens = tokenize("== != >= <= > <")
        types = [t.type for t in tokens if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        assert types == [TokenType.EQ, TokenType.NEQ, TokenType.GTE, TokenType.LTE, TokenType.GT, TokenType.LT]

    def test_arithmetic_operators(self):
        tokens = tokenize("+ - * / %")
        types = [t.type for t in tokens if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        assert types == [TokenType.PLUS, TokenType.MINUS, TokenType.STAR, TokenType.SLASH, TokenType.MODULO]

    def test_assign(self):
        tokens = tokenize("=")
        assert tokens[0].type == TokenType.ASSIGN


class TestDelimiters:
    """Test delimiter recognition."""

    def test_parens(self):
        tokens = tokenize("()")
        assert tokens[0].type == TokenType.LPAREN
        assert tokens[1].type == TokenType.RPAREN

    def test_braces(self):
        tokens = tokenize("{}")
        assert tokens[0].type == TokenType.LBRACE
        assert tokens[1].type == TokenType.RBRACE

    def test_brackets(self):
        tokens = tokenize("[]")
        assert tokens[0].type == TokenType.LBRACKET
        assert tokens[1].type == TokenType.RBRACKET

    def test_comma_dot_colon(self):
        tokens = tokenize(",. :")
        assert tokens[0].type == TokenType.COMMA
        assert tokens[1].type == TokenType.DOT
        assert tokens[2].type == TokenType.COLON


class TestStructure:
    """Test newline handling, comments, and EOF."""

    def test_newline(self):
        tokens = tokenize("a\nb")
        types = [t.type for t in tokens]
        assert TokenType.NEWLINE in types

    def test_comment_ignored(self):
        tokens = tokenize("# this is a comment\n42")
        non_meta = [t for t in tokens if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        assert len(non_meta) == 1
        assert non_meta[0].type == TokenType.NUMBER

    def test_eof(self):
        tokens = tokenize("")
        assert tokens[-1].type == TokenType.EOF

    def test_trailing_newline_added(self):
        tokens = tokenize("42")
        # Should have NEWLINE before EOF
        assert tokens[-2].type == TokenType.NEWLINE
        assert tokens[-1].type == TokenType.EOF

    def test_whitespace_ignored(self):
        tokens = tokenize("  42  ")
        non_meta = [t for t in tokens if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        assert len(non_meta) == 1


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_unexpected_character(self):
        with pytest.raises(FluxQLSyntaxError, match="Unexpected character"):
            tokenize("@")

    def test_line_column_tracking(self):
        tokens = tokenize("a\nb")
        a_tok = tokens[0]
        b_tok = [t for t in tokens if t.type == TokenType.IDENTIFIER and t.value == "b"][0]
        assert a_tok.line == 1
        assert b_tok.line == 2

    def test_complex_expression(self):
        tokens = tokenize('let x = from("csv://./data.csv") |> filter(fn(r) => r.age > 25)')
        types = [t.type for t in tokens if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        assert TokenType.KEYWORD in [t.type for t in tokens]
        assert TokenType.PIPE in types
        assert TokenType.ARROW in types

    def test_empty_string(self):
        tokens = tokenize('""')
        assert tokens[0].type == TokenType.STRING
        assert tokens[0].value == ""

    def test_single_quote_escape(self):
        tokens = tokenize("'it\\'s'")
        assert tokens[0].value == "it's"
