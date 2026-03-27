"""Hand-written tokenizer for FluxQL using Python ``re`` with named groups.

Produces a stream of ``Token`` objects consumed by the parser.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, auto

from fluxql.errors import FluxQLSyntaxError


class TokenType(Enum):
    """All token types recognised by the FluxQL lexer."""

    # Literals
    NUMBER = auto()
    STRING = auto()
    INTERP_STRING = auto()
    SYMBOL = auto()

    # Identifiers & keywords
    IDENTIFIER = auto()
    KEYWORD = auto()

    # Operators
    PIPE = auto()        # |>
    ARROW = auto()       # =>
    EQ = auto()          # ==
    NEQ = auto()         # !=
    GTE = auto()         # >=
    LTE = auto()         # <=
    GT = auto()          # >
    LT = auto()          # <
    PLUS = auto()        # +
    MINUS = auto()       # -
    STAR = auto()        # *
    SLASH = auto()       # /
    ASSIGN = auto()      # =
    AND = auto()         # and
    OR = auto()          # or
    NOT = auto()         # not
    MODULO = auto()      # %

    # Delimiters
    LPAREN = auto()      # (
    RPAREN = auto()      # )
    LBRACE = auto()      # {
    RBRACE = auto()      # }
    LBRACKET = auto()    # [
    RBRACKET = auto()    # ]
    COMMA = auto()       # ,
    DOT = auto()         # .
    COLON = auto()       # :

    # Structure
    NEWLINE = auto()
    EOF = auto()


KEYWORDS = {"let", "fn", "if", "then", "else", "true", "false", "null", "and", "or", "not"}

KEYWORD_TOKEN_MAP = {
    "and": TokenType.AND,
    "or": TokenType.OR,
    "not": TokenType.NOT,
}

# Master regex — order matters (longest match first where ambiguous).
_TOKEN_SPEC = [
    ("COMMENT",     r"#[^\n]*"),
    ("NEWLINE",     r"\n"),
    ("SKIP",        r"[ \t]+"),
    ("NUMBER",      r"\d+(?:\.\d+)?"),
    ("DQSTRING",    r'"(?:[^"\\]|\\.)*"'),
    ("SQSTRING",    r"'(?:[^'\\]|\\.)*'"),
    ("SYMBOL",      r":[a-zA-Z_][a-zA-Z_0-9]*"),
    ("PIPE",        r"\|>"),
    ("ARROW",       r"=>"),
    ("EQ",          r"=="),
    ("NEQ",         r"!="),
    ("GTE",         r">="),
    ("LTE",         r"<="),
    ("GT",          r">"),
    ("LT",          r"<"),
    ("PLUS",        r"\+"),
    ("MINUS",       r"-"),
    ("STAR",        r"\*"),
    ("SLASH",       r"/"),
    ("MODULO",      r"%"),
    ("ASSIGN",      r"="),
    ("LPAREN",      r"\("),
    ("RPAREN",      r"\)"),
    ("LBRACE",      r"\{"),
    ("RBRACE",      r"\}"),
    ("LBRACKET",    r"\["),
    ("RBRACKET",    r"\]"),
    ("COMMA",       r","),
    ("DOT",         r"\."),
    ("COLON",       r":"),
    ("IDENTIFIER",  r"[a-zA-Z_][a-zA-Z_0-9]*"),
    ("MISMATCH",    r"."),
]

_MASTER_RE = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in _TOKEN_SPEC))

_SIMPLE_MAP: dict[str, TokenType] = {
    "NEWLINE": TokenType.NEWLINE,
    "NUMBER": TokenType.NUMBER,
    "SYMBOL": TokenType.SYMBOL,
    "PIPE": TokenType.PIPE,
    "ARROW": TokenType.ARROW,
    "EQ": TokenType.EQ,
    "NEQ": TokenType.NEQ,
    "GTE": TokenType.GTE,
    "LTE": TokenType.LTE,
    "GT": TokenType.GT,
    "LT": TokenType.LT,
    "PLUS": TokenType.PLUS,
    "MINUS": TokenType.MINUS,
    "STAR": TokenType.STAR,
    "SLASH": TokenType.SLASH,
    "MODULO": TokenType.MODULO,
    "ASSIGN": TokenType.ASSIGN,
    "LPAREN": TokenType.LPAREN,
    "RPAREN": TokenType.RPAREN,
    "LBRACE": TokenType.LBRACE,
    "RBRACE": TokenType.RBRACE,
    "LBRACKET": TokenType.LBRACKET,
    "RBRACKET": TokenType.RBRACKET,
    "COMMA": TokenType.COMMA,
    "DOT": TokenType.DOT,
    "COLON": TokenType.COLON,
}


@dataclass
class Token:
    """A single lexical token.

    Attributes:
        type: The token's category.
        value: The raw string value of the token.
        line: 1-based line number.
        column: 1-based column number.
    """

    type: TokenType
    value: str
    line: int
    column: int


def _parse_interp_string(raw: str, line: int, column: int) -> Token:
    """Determine whether a double-quoted string contains interpolation.

    Args:
        raw: The raw string literal including quotes.
        line: Line number of the token start.
        column: Column number of the token start.

    Returns:
        A STRING token if no interpolation, else an INTERP_STRING token.
    """
    inner = raw[1:-1]
    if "{" in inner:
        return Token(TokenType.INTERP_STRING, inner, line, column)
    # Unescape
    value = inner.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"').replace("\\\\", "\\")
    return Token(TokenType.STRING, value, line, column)


def tokenize(source: str) -> list[Token]:
    """Tokenize FluxQL source code into a list of tokens.

    Args:
        source: The FluxQL source text.

    Returns:
        List of tokens ending with an EOF token.

    Raises:
        FluxQLSyntaxError: If an unrecognised character is encountered.
    """
    tokens: list[Token] = []
    line = 1
    line_start = 0

    for match in _MASTER_RE.finditer(source):
        kind = match.lastgroup
        value = match.group()
        col = match.start() - line_start + 1

        if kind == "COMMENT" or kind == "SKIP":
            continue

        if kind == "NEWLINE":
            tokens.append(Token(TokenType.NEWLINE, "\\n", line, col))
            line += 1
            line_start = match.end()
            continue

        if kind == "MISMATCH":
            raise FluxQLSyntaxError(f"Unexpected character {value!r}", line, col)

        if kind == "DQSTRING":
            tokens.append(_parse_interp_string(value, line, col))
            continue

        if kind == "SQSTRING":
            inner = value[1:-1].replace("\\'", "'").replace("\\\\", "\\")
            tokens.append(Token(TokenType.STRING, inner, line, col))
            continue

        if kind == "IDENTIFIER":
            if value in KEYWORD_TOKEN_MAP:
                tokens.append(Token(KEYWORD_TOKEN_MAP[value], value, line, col))
            elif value in KEYWORDS:
                tokens.append(Token(TokenType.KEYWORD, value, line, col))
            else:
                tokens.append(Token(TokenType.IDENTIFIER, value, line, col))
            continue

        if kind == "NUMBER":
            tokens.append(Token(TokenType.NUMBER, value, line, col))
            continue

        if kind in _SIMPLE_MAP:
            tokens.append(Token(_SIMPLE_MAP[kind], value, line, col))
            continue

    # Ensure trailing newline so parser can rely on statement terminators.
    if tokens and tokens[-1].type != TokenType.NEWLINE:
        tokens.append(Token(TokenType.NEWLINE, "\\n", line, 0))

    tokens.append(Token(TokenType.EOF, "", line, 0))
    return tokens
