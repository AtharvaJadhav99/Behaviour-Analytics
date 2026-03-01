from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import tomllib


DEFAULT_CONFIG_PATH = Path("config/pipeline.toml")


def _merge_dict(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_dict(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(root: Path, config_path: str | None = None) -> dict[str, Any]:
    default_path = root / DEFAULT_CONFIG_PATH
    if not default_path.exists():
        raise FileNotFoundError(f"Missing default config: {default_path}")

    with default_path.open("rb") as f:
        config = tomllib.load(f)

    runtime_config = config_path or os.getenv("PIPELINE_CONFIG", "").strip()
    if runtime_config:
        override_path = Path(runtime_config)
        if not override_path.is_absolute():
            override_path = root / override_path
        if not override_path.exists():
            raise FileNotFoundError(f"Override config not found: {override_path}")
        with override_path.open("rb") as f:
            override = tomllib.load(f)
        config = _merge_dict(config, override)

    return config
