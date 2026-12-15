"""YAML configuration loading. Every value must carry a `source:` field; null means unknown."""
from __future__ import annotations

import pathlib
from typing import Any

import yaml

CONFIG_DIR = pathlib.Path(__file__).resolve().parents[2] / "configs"


class ConfigError(ValueError):
    pass


def validate_sources(node: Any, path: str = "") -> None:
    """Every mapping with a 'value' key needs a 'source' key; a non-null value needs a non-null source."""
    if isinstance(node, dict):
        if "value" in node:
            if "source" not in node:
                raise ConfigError(f"{path or '<root>'}: entry has a value but no 'source' field")
            if node["value"] is not None and node["source"] is None:
                raise ConfigError(f"{path}: non-null value with null source")
            if node["value"] is None and node["source"] is not None:
                raise ConfigError(f"{path}: null value must have null source")
        for k, v in node.items():
            validate_sources(v, f"{path}.{k}" if path else str(k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            validate_sources(v, f"{path}[{i}]")


def load_config(name: str, directory: pathlib.Path | None = None) -> dict:
    with open((directory or CONFIG_DIR) / name, encoding="utf8") as fh:
        data = yaml.safe_load(fh)
    validate_sources(data)
    return data


def require(entry: dict, label: str = "") -> Any:
    """Return entry['value']; raise if the parameter is unknown (null)."""
    if entry.get("value") is None:
        raise ConfigError(f"parameter {label or entry} is unknown (null); see docs/OPEN_QUESTIONS.md")
    return entry["value"]
