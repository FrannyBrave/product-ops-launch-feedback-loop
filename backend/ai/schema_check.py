"""Minimal, dependency-free JSON Schema validator for the structured tool outputs we request.

Supports the subset used by GrowthPilot tool schemas: type (object/array/string/boolean/
number/integer), properties, required, enum, items. Returns a list of human-readable
violations (empty list == valid). This is structural validation only — it does not
verify that the content is factually correct.
"""

from __future__ import annotations

from typing import Any

_TYPE_CHECKS = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
}


def validate_against_schema(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    errors: list[str] = []
    expected = schema.get("type")
    if expected:
        check = _TYPE_CHECKS.get(expected)
        if check is None:
            errors.append(f"{path}: unsupported schema type '{expected}'")
            return errors
        if not check(value):
            errors.append(f"{path}: expected {expected}, got {type(value).__name__}")
            return errors
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value {value!r} not in enum {schema['enum']}")
    if expected == "object":
        for req in schema.get("required", []):
            if req not in value:
                errors.append(f"{path}: missing required property '{req}'")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                errors.extend(validate_against_schema(value[key], sub, f"{path}.{key}"))
    if expected == "array" and "items" in schema:
        for idx, item in enumerate(value):
            errors.extend(validate_against_schema(item, schema["items"], f"{path}[{idx}]"))
    return errors
