"""AST node definitions for FluxQL.

All nodes are immutable dataclasses representing the abstract syntax tree
produced by the parser and consumed by the interpreter.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Program:
    """Root node containing a list of top-level statements."""

    statements: list = field(default_factory=list)


@dataclass(frozen=True)
class LetStatement:
    """Variable binding: ``let name = expr``."""

    name: str = ""
    value: object = None
    line: int = 0


@dataclass(frozen=True)
class FunctionDef:
    """Anonymous function: ``fn(params) => body``."""

    params: list[str] = field(default_factory=list)
    body: object = None
    line: int = 0


@dataclass(frozen=True)
class FunctionCall:
    """Function invocation: ``callee(args)``."""

    callee: object = None
    args: list = field(default_factory=list)
    line: int = 0


@dataclass(frozen=True)
class Pipeline:
    """Pipeline expression: ``left |> right``."""

    left: object = None
    right: object = None
    line: int = 0


@dataclass(frozen=True)
class BinaryOp:
    """Binary operation: ``left op right``."""

    op: str = ""
    left: object = None
    right: object = None
    line: int = 0


@dataclass(frozen=True)
class UnaryOp:
    """Unary operation: ``op operand``."""

    op: str = ""
    operand: object = None
    line: int = 0


@dataclass(frozen=True)
class Identifier:
    """Variable or field reference."""

    name: str = ""
    line: int = 0


@dataclass(frozen=True)
class DotAccess:
    """Dot-access expression: ``object.field``."""

    object: object = None
    field: str = ""
    line: int = 0


@dataclass(frozen=True)
class Literal:
    """Literal value: number, string, bool, null, or symbol/atom."""

    value: object = None
    line: int = 0


@dataclass(frozen=True)
class RecordLiteral:
    """Record/dict literal: ``{ key: value, ... }``."""

    pairs: list[tuple[str, object]] = field(default_factory=list)
    line: int = 0


@dataclass(frozen=True)
class ListLiteral:
    """List literal: ``[elem, ...]``."""

    elements: list = field(default_factory=list)
    line: int = 0


@dataclass(frozen=True)
class IfExpr:
    """Conditional expression: ``if cond then consequent else alternate``."""

    condition: object = None
    consequent: object = None
    alternate: object = None
    line: int = 0


@dataclass(frozen=True)
class StringInterp:
    """String with interpolation segments.

    Parts is a list of either plain strings or AST expression nodes.
    """

    parts: list = field(default_factory=list)
    line: int = 0


@dataclass(frozen=True)
class MemberAccess:
    """Bracket member access: ``object[key]``."""

    object: object = None
    key: object = None
    line: int = 0
