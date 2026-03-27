"""Execution context / scope management for the FluxQL interpreter."""

from __future__ import annotations

from typing import Any

from fluxql.errors import FluxQLRuntimeError


class Context:
    """A scoped execution context that supports nested environments.

    Args:
        parent: Optional parent context for lexical scoping.
    """

    def __init__(self, parent: Context | None = None):
        self._bindings: dict[str, Any] = {}
        self._parent = parent

    def get(self, name: str) -> Any:
        """Look up a variable by name, walking up the scope chain.

        Args:
            name: Variable name.

        Returns:
            The bound value.

        Raises:
            FluxQLRuntimeError: If the name is not defined in any enclosing scope.
        """
        if name in self._bindings:
            return self._bindings[name]
        if self._parent is not None:
            return self._parent.get(name)
        raise FluxQLRuntimeError(f"Undefined variable: {name}")

    def set(self, name: str, value: Any) -> None:
        """Bind *name* to *value* in the current scope.

        Args:
            name: Variable name.
            value: The value to bind.
        """
        self._bindings[name] = value

    def child(self) -> Context:
        """Create a child scope inheriting from this context.

        Returns:
            A new Context whose parent is *self*.
        """
        return Context(parent=self)

    def has(self, name: str) -> bool:
        """Check if *name* is defined in any enclosing scope.

        Args:
            name: Variable name.

        Returns:
            True if the name is bound.
        """
        if name in self._bindings:
            return True
        if self._parent is not None:
            return self._parent.has(name)
        return False
