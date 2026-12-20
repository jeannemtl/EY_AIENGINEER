"""Step 5: tools are ordinary Python functions paired with a JSON declaration.

The declarations (name, description, parameter schema) are sent to the LLM. When the
LLM asks for a tool, the agent loop hands the request to ToolRegistry.dispatch(),
which checks the arguments against the schema and calls the real function.

Failures never raise into the loop: an unknown tool, bad arguments or an exception
inside the tool all come back as an error result, which the loop returns to the model
as a tool message so it can correct itself. That is a deliberate recovery path, and
every failure is still visible in the trace.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

MAX_RESULT_CHARS = 4000  # keeps one verbose tool result from flooding the context window

_JSON_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "array": (list,),
    "object": (dict,),
}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema: {"type": "object", "properties": {...}, "required": [...]}
    func: Callable[..., Any]

    def declaration(self) -> dict[str, Any]:
        """The shape Ollama (and OpenAI-compatible APIs) expect in the `tools` field."""
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": self.parameters},
        }


@dataclass(frozen=True)
class ToolResult:
    ok: bool
    content: str  # serialised result (JSON) or error message, sent back to the model as-is
    error: str | None = None


def validate_arguments(schema: dict[str, Any], args: dict[str, Any]) -> list[str]:
    """Light JSON-schema check: required keys, unknown keys, top-level types and enums."""
    props: dict[str, Any] = schema.get("properties", {})
    problems = [f"missing required argument '{k}'" for k in schema.get("required", []) if k not in args]
    for key, value in args.items():
        if key not in props:
            problems.append(f"unknown argument '{key}' (expected one of {sorted(props)})")
            continue
        spec = props[key]
        expected = spec.get("type")
        if expected in _JSON_TYPES:
            ok = isinstance(value, _JSON_TYPES[expected])
            if expected in ("integer", "number") and isinstance(value, bool):
                ok = False  # bool is an int subclass in Python, but not a JSON number
            if not ok:
                problems.append(f"argument '{key}' must be {expected}, got {type(value).__name__}")
                continue
        if "enum" in spec and value not in spec["enum"]:
            problems.append(f"argument '{key}' must be one of {spec['enum']}")
    return problems


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None):
        self._tools: dict[str, Tool] = {}
        for t in tools or []:
            self.register(t)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' is already registered")
        self._tools[tool.name] = tool

    def names(self) -> list[str]:
        return list(self._tools)

    def __len__(self) -> int:
        return len(self._tools)

    def subset(self, names: list[str]) -> "ToolRegistry":
        """Each agent gets only its own declared tools."""
        missing = [n for n in names if n not in self._tools]
        if missing:
            raise KeyError(f"Unknown tools: {missing}")
        return ToolRegistry([self._tools[n] for n in names])

    def declarations(self) -> list[dict[str, Any]]:
        return [t.declaration() for t in self._tools.values()]

    def dispatch(self, name: str, arguments: dict[str, Any] | str | None) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            msg = f"Unknown tool '{name}'. Available tools: {self.names()}"
            return ToolResult(False, json.dumps({"error": msg}), msg)

        # Some models send arguments as a JSON string rather than an object.
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments) if arguments.strip() else {}
            except json.JSONDecodeError as e:
                msg = f"Arguments for '{name}' are not valid JSON: {e}"
                return ToolResult(False, json.dumps({"error": msg}), msg)
        arguments = arguments or {}
        if not isinstance(arguments, dict):
            msg = f"Arguments for '{name}' must be a JSON object"
            return ToolResult(False, json.dumps({"error": msg}), msg)

        problems = validate_arguments(tool.parameters, arguments)
        if problems:
            msg = f"Invalid arguments for '{name}': " + "; ".join(problems)
            return ToolResult(False, json.dumps({"error": msg}), msg)

        try:
            result = tool.func(**arguments)
        except Exception as e:  # tool bugs are reported to the model, not crashed on
            msg = f"Tool '{name}' failed: {type(e).__name__}: {e}"
            return ToolResult(False, json.dumps({"error": msg}), msg)

        content = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)
        if len(content) > MAX_RESULT_CHARS:
            content = content[:MAX_RESULT_CHARS] + f"... [truncated, {len(content)} chars total]"
        return ToolResult(True, content)
