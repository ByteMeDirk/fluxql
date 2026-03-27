"""Recursive descent parser for FluxQL with precedence climbing.

Transforms a token stream into an AST.
"""

from __future__ import annotations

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
from fluxql.lexer import Token, TokenType, tokenize

# Operator precedence table (lower number = lower precedence / binds less tightly).
_PRECEDENCE: dict[TokenType, int] = {
    TokenType.OR: 1,
    TokenType.AND: 2,
    TokenType.EQ: 3,
    TokenType.NEQ: 3,
    TokenType.GT: 4,
    TokenType.LT: 4,
    TokenType.GTE: 4,
    TokenType.LTE: 4,
    TokenType.PLUS: 5,
    TokenType.MINUS: 5,
    TokenType.STAR: 6,
    TokenType.SLASH: 6,
    TokenType.MODULO: 6,
}

_OP_STRINGS: dict[TokenType, str] = {
    TokenType.PLUS: "+",
    TokenType.MINUS: "-",
    TokenType.STAR: "*",
    TokenType.SLASH: "/",
    TokenType.MODULO: "%",
    TokenType.EQ: "==",
    TokenType.NEQ: "!=",
    TokenType.GT: ">",
    TokenType.LT: "<",
    TokenType.GTE: ">=",
    TokenType.LTE: "<=",
    TokenType.AND: "and",
    TokenType.OR: "or",
}


class Parser:
    """Recursive descent parser for FluxQL.

    Args:
        tokens: List of tokens produced by the lexer.
    """

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _current(self) -> Token:
        """Return the current token without consuming it."""
        return self.tokens[self.pos]

    def _peek(self, offset: int = 0) -> Token:
        """Peek ahead by *offset* tokens."""
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return self.tokens[-1]  # EOF

    def _advance(self) -> Token:
        """Consume and return the current token."""
        tok = self.tokens[self.pos]
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def _expect(self, tt: TokenType, value: str | None = None) -> Token:
        """Consume a token of the given type (and optionally value).

        Raises:
            FluxQLSyntaxError: If the current token does not match.
        """
        tok = self._current()
        if tok.type != tt:
            raise FluxQLSyntaxError(
                f"Expected {tt.name} but got {tok.type.name} ({tok.value!r})",
                tok.line,
                tok.column,
            )
        if value is not None and tok.value != value:
            raise FluxQLSyntaxError(
                f"Expected {value!r} but got {tok.value!r}",
                tok.line,
                tok.column,
            )
        return self._advance()

    def _skip_newlines(self) -> None:
        """Skip over any newline tokens."""
        while self._current().type == TokenType.NEWLINE:
            self._advance()

    def _at_end(self) -> bool:
        return self._current().type == TokenType.EOF

    # ------------------------------------------------------------------
    # Top-level
    # ------------------------------------------------------------------

    def parse(self) -> Program:
        """Parse the full token stream into a Program AST.

        Returns:
            A Program node containing all top-level statements.
        """
        self._skip_newlines()
        stmts: list = []
        while not self._at_end():
            stmt = self._parse_statement()
            if stmt is not None:
                stmts.append(stmt)
            self._skip_newlines()
        return Program(statements=stmts)

    # ------------------------------------------------------------------
    # Statements
    # ------------------------------------------------------------------

    def _parse_statement(self):
        """Parse a single statement (let binding or expression)."""
        tok = self._current()

        if tok.type == TokenType.KEYWORD and tok.value == "let":
            return self._parse_let()

        expr = self._parse_pipeline()
        # Consume optional trailing newline
        if self._current().type == TokenType.NEWLINE:
            self._advance()
        return expr

    def _parse_let(self) -> LetStatement:
        """Parse: ``let name = expr``."""
        let_tok = self._expect(TokenType.KEYWORD, "let")
        name_tok = self._expect(TokenType.IDENTIFIER)
        self._expect(TokenType.ASSIGN)
        value = self._parse_pipeline()
        # Consume optional trailing newline
        if self._current().type == TokenType.NEWLINE:
            self._advance()
        return LetStatement(name=name_tok.value, value=value, line=let_tok.line)

    # ------------------------------------------------------------------
    # Expressions
    # ------------------------------------------------------------------

    def _parse_pipeline(self):
        """Parse pipeline expressions (lowest precedence)."""
        left = self._parse_expression(0)
        while True:
            self._skip_newlines()
            if self._current().type == TokenType.PIPE:
                tok = self._advance()
                self._skip_newlines()
                right = self._parse_expression(0)
                left = Pipeline(left=left, right=right, line=tok.line)
            else:
                break
        return left

    def _parse_expression(self, min_prec: int):
        """Precedence climbing expression parser.

        Args:
            min_prec: Minimum precedence level to parse.
        """
        left = self._parse_unary()

        while True:
            tok = self._current()
            if tok.type not in _PRECEDENCE:
                break
            prec = _PRECEDENCE[tok.type]
            if prec < min_prec:
                break
            op_tok = self._advance()
            self._skip_newlines()
            right = self._parse_expression(prec + 1)
            left = BinaryOp(
                op=_OP_STRINGS[op_tok.type],
                left=left,
                right=right,
                line=op_tok.line,
            )
        return left

    def _parse_unary(self):
        """Parse unary operators (-, not)."""
        tok = self._current()
        if tok.type == TokenType.MINUS:
            self._advance()
            operand = self._parse_unary()
            return UnaryOp(op="-", operand=operand, line=tok.line)
        if tok.type == TokenType.NOT:
            self._advance()
            operand = self._parse_unary()
            return UnaryOp(op="not", operand=operand, line=tok.line)
        return self._parse_postfix()

    def _parse_postfix(self):
        """Parse postfix operations: function calls, dot access."""
        node = self._parse_primary()
        while True:
            tok = self._current()
            if tok.type == TokenType.LPAREN:
                node = self._parse_call(node)
            elif tok.type == TokenType.DOT:
                self._advance()
                field_tok = self._expect(TokenType.IDENTIFIER)
                node = DotAccess(object=node, field=field_tok.value, line=tok.line)
            elif tok.type == TokenType.LBRACKET:
                self._advance()
                key = self._parse_pipeline()
                self._expect(TokenType.RBRACKET)
                from fluxql.ast_nodes import MemberAccess
                node = MemberAccess(object=node, key=key, line=tok.line)
            else:
                break
        return node

    def _parse_call(self, callee) -> FunctionCall:
        """Parse function call arguments: ``(arg1, arg2, ...)``."""
        self._expect(TokenType.LPAREN)
        args: list = []
        if self._current().type != TokenType.RPAREN:
            args.append(self._parse_pipeline())
            while self._current().type == TokenType.COMMA:
                self._advance()
                self._skip_newlines()
                args.append(self._parse_pipeline())
        self._expect(TokenType.RPAREN)
        return FunctionCall(callee=callee, args=args, line=callee.line if hasattr(callee, "line") else 0)

    def _parse_primary(self):
        """Parse primary expressions: literals, identifiers, grouped, etc."""
        tok = self._current()

        # Number literal
        if tok.type == TokenType.NUMBER:
            self._advance()
            val = float(tok.value) if "." in tok.value else int(tok.value)
            return Literal(value=val, line=tok.line)

        # String literal
        if tok.type == TokenType.STRING:
            self._advance()
            return Literal(value=tok.value, line=tok.line)

        # Interpolated string
        if tok.type == TokenType.INTERP_STRING:
            return self._parse_interp_string()

        # Symbol/atom literal
        if tok.type == TokenType.SYMBOL:
            self._advance()
            return Literal(value=tok.value, line=tok.line)

        # Boolean literals
        if tok.type == TokenType.KEYWORD and tok.value == "true":
            self._advance()
            return Literal(value=True, line=tok.line)
        if tok.type == TokenType.KEYWORD and tok.value == "false":
            self._advance()
            return Literal(value=False, line=tok.line)
        if tok.type == TokenType.KEYWORD and tok.value == "null":
            self._advance()
            return Literal(value=None, line=tok.line)

        # If expression
        if tok.type == TokenType.KEYWORD and tok.value == "if":
            return self._parse_if()

        # Function literal: fn(params) => body
        if tok.type == TokenType.KEYWORD and tok.value == "fn":
            return self._parse_fn()

        # Record literal: { key: value, ... }
        if tok.type == TokenType.LBRACE:
            return self._parse_record()

        # List literal: [elem, ...]
        if tok.type == TokenType.LBRACKET:
            return self._parse_list()

        # Grouped expression: (expr)
        if tok.type == TokenType.LPAREN:
            self._advance()
            expr = self._parse_pipeline()
            self._expect(TokenType.RPAREN)
            return expr

        # Identifier
        if tok.type == TokenType.IDENTIFIER:
            self._advance()
            return Identifier(name=tok.value, line=tok.line)

        raise FluxQLSyntaxError(
            f"Unexpected token {tok.type.name} ({tok.value!r})",
            tok.line,
            tok.column,
        )

    def _parse_if(self) -> IfExpr:
        """Parse: ``if cond then consequent else alternate``."""
        tok = self._expect(TokenType.KEYWORD, "if")
        condition = self._parse_pipeline()
        self._expect(TokenType.KEYWORD, "then")
        consequent = self._parse_pipeline()
        self._expect(TokenType.KEYWORD, "else")
        alternate = self._parse_pipeline()
        return IfExpr(condition=condition, consequent=consequent, alternate=alternate, line=tok.line)

    def _parse_fn(self) -> FunctionDef:
        """Parse: ``fn(params) => body``."""
        tok = self._expect(TokenType.KEYWORD, "fn")
        self._expect(TokenType.LPAREN)
        params: list[str] = []
        if self._current().type != TokenType.RPAREN:
            params.append(self._expect(TokenType.IDENTIFIER).value)
            while self._current().type == TokenType.COMMA:
                self._advance()
                params.append(self._expect(TokenType.IDENTIFIER).value)
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.ARROW)
        self._skip_newlines()
        body = self._parse_pipeline()
        return FunctionDef(params=params, body=body, line=tok.line)

    def _parse_record(self) -> RecordLiteral:
        """Parse: ``{ key: value, ... }``."""
        tok = self._expect(TokenType.LBRACE)
        self._skip_newlines()
        pairs: list[tuple[str, object]] = []
        if self._current().type != TokenType.RBRACE:
            key = self._expect(TokenType.IDENTIFIER).value
            self._expect(TokenType.COLON)
            self._skip_newlines()
            value = self._parse_pipeline()
            pairs.append((key, value))
            while self._current().type == TokenType.COMMA:
                self._advance()
                self._skip_newlines()
                if self._current().type == TokenType.RBRACE:
                    break
                key = self._expect(TokenType.IDENTIFIER).value
                self._expect(TokenType.COLON)
                self._skip_newlines()
                value = self._parse_pipeline()
                pairs.append((key, value))
        self._skip_newlines()
        self._expect(TokenType.RBRACE)
        return RecordLiteral(pairs=pairs, line=tok.line)

    def _parse_list(self) -> ListLiteral:
        """Parse: ``[elem, ...]``."""
        tok = self._expect(TokenType.LBRACKET)
        self._skip_newlines()
        elements: list = []
        if self._current().type != TokenType.RBRACKET:
            elements.append(self._parse_pipeline())
            while self._current().type == TokenType.COMMA:
                self._advance()
                self._skip_newlines()
                if self._current().type == TokenType.RBRACKET:
                    break
                elements.append(self._parse_pipeline())
        self._skip_newlines()
        self._expect(TokenType.RBRACKET)
        return ListLiteral(elements=elements, line=tok.line)

    def _parse_interp_string(self) -> StringInterp:
        """Parse an interpolated string, extracting embedded expressions."""
        tok = self._advance()  # consume INTERP_STRING
        raw = tok.value
        parts: list = []
        i = 0
        buf = ""
        while i < len(raw):
            ch = raw[i]
            if ch == "\\" and i + 1 < len(raw):
                nch = raw[i + 1]
                if nch == "n":
                    buf += "\n"
                elif nch == "t":
                    buf += "\t"
                elif nch == '"':
                    buf += '"'
                elif nch == "\\":
                    buf += "\\"
                elif nch == "{":
                    buf += "{"
                else:
                    buf += ch + nch
                i += 2
                continue
            if ch == "{":
                if buf:
                    parts.append(buf)
                    buf = ""
                # Find matching }
                depth = 1
                j = i + 1
                while j < len(raw) and depth > 0:
                    if raw[j] == "{":
                        depth += 1
                    elif raw[j] == "}":
                        depth -= 1
                    j += 1
                expr_src = raw[i + 1 : j - 1]
                inner_tokens = tokenize(expr_src)
                inner_parser = Parser(inner_tokens)
                expr_node = inner_parser._parse_pipeline()
                parts.append(expr_node)
                i = j
            else:
                buf += ch
                i += 1
        if buf:
            parts.append(buf)
        return StringInterp(parts=parts, line=tok.line)


def parse(source: str) -> Program:
    """Parse FluxQL source code into an AST.

    Args:
        source: The FluxQL source text.

    Returns:
        A Program AST node.

    Raises:
        FluxQLSyntaxError: On any parse error.
    """
    tokens = tokenize(source)
    parser = Parser(tokens)
    return parser.parse()
