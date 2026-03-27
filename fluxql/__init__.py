"""FluxQL — A functional, expression-oriented DSL for composable data pipelines.

Public API exports for programmatic use.
"""

from fluxql.errors import FluxQLConnectorError, FluxQLRuntimeError, FluxQLSyntaxError
from fluxql.interpreter import Interpreter, run
from fluxql.lexer import Token, TokenType, tokenize
from fluxql.parser import Parser, parse
from fluxql.runtime.dataframe import RecordSet

__all__ = [
    "FluxQLConnectorError",
    "FluxQLRuntimeError",
    "FluxQLSyntaxError",
    "Interpreter",
    "Parser",
    "RecordSet",
    "Token",
    "TokenType",
    "parse",
    "run",
    "tokenize",
]

__version__ = "0.1.0"
