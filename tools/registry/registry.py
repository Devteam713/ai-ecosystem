"""Tool registry: metadata + explicitly registered safe handlers only.

The registry does not execute untrusted code. Handlers are Python
callables registered by the host program; invoking an unregistered or
unsafe tool raises. Tool *descriptions* are data and are never executed.
"""

from __future__ import annotations


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, dict] = {}

    def register(self, name: str, description: str, handler=None, safe: bool = True) -> None:
        if not name or not isinstance(name, str):
            raise ValueError("tool name must be a non-empty string")
        self._tools[name] = {
            "name": name,
            "description": description,
            "handler": handler,
            "safe": safe,
        }

    def get(self, name: str) -> dict | None:
        tool = self._tools.get(name)
        if tool is None:
            return None
        return {"name": tool["name"], "description": tool["description"], "safe": tool["safe"]}

    def list_tools(self) -> list[dict]:
        return [self.get(name) for name in sorted(self._tools)]

    def invoke(self, name: str, *args, **kwargs):
        tool = self._tools.get(name)
        if tool is None:
            raise KeyError(f"unknown tool {name!r}")
        if tool["handler"] is None or not tool["safe"]:
            raise PermissionError(f"tool {name!r} cannot be invoked through the registry")
        return tool["handler"](*args, **kwargs)
