"""Reusable book metadata import and config updates."""

import json
import subprocess
import tomllib
from pathlib import Path

import tomlkit

from .description import wrap_description


def amazon_metadata(source, domain="de"):
    """Read an HTML path, product URL or ISBN without changing the project."""
    # Use Calibre's own interpreter, compiled plugins and dependencies.
    helper = Path(__file__).with_name("amazon.py")
    result = subprocess.run(
        ["calibre-debug", "-e", helper, "--", source, domain],
        stdout=subprocess.PIPE, text=True, check=True,
    )
    # calibre-debug can print startup warnings before running the helper.
    return json.loads(result.stdout.splitlines()[-1])


def update_config(metadata, path="config.toml"):
    """Merge imported fields, preserving other settings and template comments."""
    path = Path(path)
    config = tomlkit.parse(path.read_text()) if path.exists() else tomlkit.document()
    if "title" in metadata and not metadata.get("subtitle"):
        config.pop("subtitle", None)
    new_fields = tomlkit.document()
    for key, value in metadata.items():
        if key == "subtitle" and not value:
            continue
        if key in ("isbn", "asin") and isinstance(value, str) and value.isdecimal():
            number = int(value)
            if str(number) == value:
                value = number
        if key == "original":
            config.setdefault(key, tomlkit.table()).update(value)
            continue
        if key == "description":
            value = tomlkit.string("\n" + wrap_description(value.strip("\n")) + "\n", multiline=True)
        target = config if key in config else new_fields
        target[key] = value
    # Keep new top-level fields together above the scanner settings.
    output = tomlkit.dumps(config)
    if new_fields:
        output = tomlkit.dumps(new_fields) + "\n" + output
    tomllib.loads(output)
    path.write_text(output)
