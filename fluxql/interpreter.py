"""Tree-walking interpreter for FluxQL.

Evaluates an AST produced by the parser, dispatching on node type
via ``visit_*`` methods.
"""

from __future__ import annotations

import os
from typing import Any, Callable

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
    MemberAccess,
    Pipeline,
    Program,
    RecordLiteral,
    StringInterp,
    UnaryOp,
)
from fluxql.builtins import get_builtins
from fluxql.errors import FluxQLRuntimeError
from fluxql.runtime.context import Context
from fluxql.runtime.dataframe import RecordSet


class _FluxQLFunction:
    """A user-defined FluxQL function (closure).

    Attributes:
        params: Parameter names.
        body: The AST body expression.
        closure: The enclosing context at definition time.
    """

    def __init__(self, params: list[str], body: Any, closure: Context):
        self.params = params
        self.body = body
        self.closure = closure
        self._interpreter: Interpreter | None = None

    def bind(self, interpreter: Interpreter) -> _FluxQLFunction:
        """Bind an interpreter for direct __call__ support.

        Args:
            interpreter: The interpreter instance.

        Returns:
            Self, for chaining.
        """
        self._interpreter = interpreter
        return self

    def __call__(self, *args: Any) -> Any:
        """Allow FluxQL functions to be called as Python callables."""
        if self._interpreter is None:
            raise FluxQLRuntimeError("FluxQL function not bound to an interpreter")
        return self._interpreter._call(self, list(args))

    def __repr__(self) -> str:
        return f"<fn({', '.join(self.params)})>"


class Interpreter:
    """Tree-walking interpreter for a FluxQL AST.

    Args:
        working_dir: Working directory for resolving relative paths.
    """

    def __init__(self, working_dir: str | None = None):
        self.ctx = Context()
        self.working_dir = working_dir or os.getcwd()
        # Register builtins
        for name, func in get_builtins().items():
            self.ctx.set(name, func)

    def execute(self, program: Program) -> Any:
        """Execute a complete FluxQL program.

        Args:
            program: The AST root node.

        Returns:
            The value of the last evaluated statement.
        """
        result: Any = None
        for stmt in program.statements:
            result = self._visit(stmt)
        return result

    def _visit(self, node: Any) -> Any:
        """Dispatch to the appropriate visit method for *node*.

        Args:
            node: An AST node.

        Returns:
            The evaluated result.

        Raises:
            FluxQLRuntimeError: If the node type is unknown.
        """
        method_name = f"_visit_{type(node).__name__}"
        method = getattr(self, method_name, None)
        if method is None:
            raise FluxQLRuntimeError(f"Unknown AST node: {type(node).__name__}")
        return method(node)

    # ------------------------------------------------------------------
    # Visit methods
    # ------------------------------------------------------------------

    def _visit_LetStatement(self, node: LetStatement) -> Any:
        """Evaluate a let binding."""
        value = self._visit(node.value)
        self.ctx.set(node.name, value)
        return value

    def _visit_Literal(self, node: Literal) -> Any:
        """Return the literal value."""
        return node.value

    def _visit_Identifier(self, node: Identifier) -> Any:
        """Look up an identifier in the current context."""
        return self.ctx.get(node.name)

    def _visit_DotAccess(self, node: DotAccess) -> Any:
        """Evaluate dot access: ``obj.field``."""
        obj = self._visit(node.object)
        if isinstance(obj, dict):
            return obj.get(node.field)
        if isinstance(obj, RecordSet):
            # Allow RecordSet method access
            method = getattr(obj, node.field, None)
            if method is not None:
                return method
        raise FluxQLRuntimeError(f"Cannot access field '{node.field}' on {type(obj).__name__}")

    def _visit_MemberAccess(self, node: MemberAccess) -> Any:
        """Evaluate bracket access: ``obj[key]``."""
        obj = self._visit(node.object)
        key = self._visit(node.key)
        if isinstance(obj, (dict, list)):
            try:
                return obj[key]
            except (KeyError, IndexError, TypeError) as exc:
                raise FluxQLRuntimeError(f"Member access error: {exc}") from exc
        if isinstance(obj, RecordSet):
            return obj[key]
        raise FluxQLRuntimeError(f"Cannot index {type(obj).__name__}")

    def _visit_BinaryOp(self, node: BinaryOp) -> Any:
        """Evaluate a binary operation."""
        left = self._visit(node.left)
        right = self._visit(node.right)
        op = node.op
        try:
            if op == "+":
                return left + right
            if op == "-":
                return left - right
            if op == "*":
                return left * right
            if op == "/":
                if right == 0:
                    raise FluxQLRuntimeError("Division by zero")
                result = left / right
                if isinstance(left, int) and isinstance(right, int) and left % right == 0:
                    return int(result)
                return result
            if op == "%":
                return left % right
            if op == "==":
                return left == right
            if op == "!=":
                return left != right
            if op == ">":
                return left > right
            if op == "<":
                return left < right
            if op == ">=":
                return left >= right
            if op == "<=":
                return left <= right
            if op == "and":
                return left and right
            if op == "or":
                return left or right
        except TypeError as exc:
            raise FluxQLRuntimeError(f"Type error in '{op}': {exc}") from exc
        raise FluxQLRuntimeError(f"Unknown operator: {op}")

    def _visit_UnaryOp(self, node: UnaryOp) -> Any:
        """Evaluate a unary operation."""
        operand = self._visit(node.operand)
        if node.op == "-":
            return -operand
        if node.op == "not":
            return not operand
        raise FluxQLRuntimeError(f"Unknown unary operator: {node.op}")

    def _visit_FunctionDef(self, node: FunctionDef) -> _FluxQLFunction:
        """Create a closure from a function definition."""
        fn = _FluxQLFunction(node.params, node.body, self.ctx)
        fn.bind(self)
        return fn

    def _visit_FunctionCall(self, node: FunctionCall) -> Any:
        """Evaluate a function call."""
        callee = self._visit(node.callee)
        args = [self._visit(arg) for arg in node.args]
        return self._call(callee, args)

    def _call(self, callee: Any, args: list[Any]) -> Any:
        """Invoke a callable value with arguments.

        Args:
            callee: A built-in function or FluxQL closure.
            args: Evaluated arguments.

        Returns:
            The call result.

        Raises:
            FluxQLRuntimeError: If the callee is not callable.
        """
        if isinstance(callee, _FluxQLFunction):
            child_ctx = callee.closure.child()
            for i, param in enumerate(callee.params):
                if i < len(args):
                    child_ctx.set(param, args[i])
                else:
                    child_ctx.set(param, None)
            saved = self.ctx
            self.ctx = child_ctx
            try:
                result = self._visit(callee.body)
            finally:
                self.ctx = saved
            return result
        if callable(callee):
            try:
                return callee(*args)
            except TypeError as exc:
                raise FluxQLRuntimeError(f"Call error: {exc}") from exc
        raise FluxQLRuntimeError(f"Value is not callable: {callee!r}")

    def _visit_Pipeline(self, node: Pipeline) -> Any:
        """Evaluate a pipeline: ``left |> right``.

        The left result is threaded as the first argument to the right
        function call.
        """
        left_val = self._visit(node.left)

        # Right side must be a function call — thread left_val as first arg
        if isinstance(node.right, FunctionCall):
            callee = self._visit(node.right.callee)
            args = [left_val] + [self._visit(arg) for arg in node.right.args]
            return self._call(callee, args)

        # If right side is an identifier resolving to a callable, call it with left_val
        right_val = self._visit(node.right)
        if callable(right_val) or isinstance(right_val, _FluxQLFunction):
            return self._call(right_val, [left_val])

        raise FluxQLRuntimeError("Right side of |> must be a function call")

    def _visit_RecordLiteral(self, node: RecordLiteral) -> dict[str, Any]:
        """Evaluate a record literal to a Python dict."""
        return {key: self._visit(val) for key, val in node.pairs}

    def _visit_ListLiteral(self, node: ListLiteral) -> list[Any]:
        """Evaluate a list literal to a Python list."""
        return [self._visit(elem) for elem in node.elements]

    def _visit_IfExpr(self, node: IfExpr) -> Any:
        """Evaluate an if-then-else expression."""
        cond = self._visit(node.condition)
        if cond:
            return self._visit(node.consequent)
        return self._visit(node.alternate)

    def _visit_StringInterp(self, node: StringInterp) -> str:
        """Evaluate an interpolated string."""
        parts: list[str] = []
        for part in node.parts:
            if isinstance(part, str):
                parts.append(part)
            else:
                val = self._visit(part)
                parts.append(str(val))
        return "".join(parts)


def run(source: str, working_dir: str | None = None) -> Any:
    """Parse and execute FluxQL source code.

    Args:
        source: FluxQL source text.
        working_dir: Working directory for resolving relative paths.

    Returns:
        The value of the last evaluated statement.
    """
    from fluxql.parser import parse

    ast = parse(source)
    interp = Interpreter(working_dir=working_dir)
    # Change to working dir for relative path resolution
    saved_cwd = os.getcwd()
    if working_dir:
        os.chdir(working_dir)
    try:
        return interp.execute(ast)
    finally:
        os.chdir(saved_cwd)
