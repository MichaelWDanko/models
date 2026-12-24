"""Load the December 2026 Cove input catalog for an isolated simulator.

Call from the controller, before starting the sandboxed agent. Pass only the
returned descriptors into the temporary home. No Hermes imports, account
configuration, app launch, network, tool handlers or permission changes.
"""

import hashlib
import json
from pathlib import Path
import re


CACHE = Path.home() / ".hermes/profiles/cove-mail-gemma/cache/mcp_schema_cache.json"
SOURCE = Path.home() / "Projects/cove-mail/Sources/CoveMail/MCP/MCPTool.swift"
UTILITY_NAMES = ("list_resources", "read_resource", "list_prompts", "get_prompt")
FIELDS = ("name", "description", "inputSchema")
EXPECTED_SHA256 = "fb4ee4593949a3bf65212330cca92352ec82943e2df87a904d3e6fdb972c69e0"
ORDERED_SHA256 = "59c0a1c4292c8d36ea1b7cd305f4dda96c816d950e4ce0748faaa614c1edfb8f"


def digest(tools, *, ordered=False):
    """Preserve list order. Optionally include JSON object key order for replay."""
    raw = json.dumps(tools, sort_keys=not ordered, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def _read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2**20:
        raise ValueError("expected a bounded local catalog input")
    return json.loads(path.read_text(encoding="utf-8"))


def _cached_tools():
    entry = _read(CACHE)["cove-mail"]
    if tuple(u["handler_key"] for u in entry["utility_tools"]) != UTILITY_NAMES:
        raise ValueError("Hermes utility set or order changed")
    tools = entry["tools"]
    # Current Swift may have a newer projection. Compare names and order only.
    source = SOURCE.read_text(encoding="utf-8")
    names = re.findall(r'MCPToolDefinition\(name:\s*"([^"]+)"', source)
    if names != [t["name"] for t in tools]:
        raise ValueError("Cove source and cached tool order disagree")
    return tools


def load(path=None) -> list[dict]:
    """Return the pinned descriptors without any cache envelope or metadata.

    An explicit path accepts a portable JSON list from an earlier load(), or
    {"tools": that list}. Preserve field order when serializing the snapshot.
    This mode needs neither a personal profile nor a Cove source checkout.
    """
    try:
        if path is None:
            rows = _cached_tools()
        else:
            rows = _read(Path(path))
            if isinstance(rows, dict) and set(rows) == {"tools"}:
                rows = rows["tools"]
            if not isinstance(rows, list) or any(set(row) != set(FIELDS) for row in rows):
                raise ValueError("expected a schema-only snapshot")
        tools = [{key: row[key] for key in FIELDS} for row in rows]
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid Cove schema catalog") from exc
    if len(tools) != 37 or digest(tools) != EXPECTED_SHA256:
        raise ValueError("Cove tool catalog changed")
    # Equivalent JSON can still change the rendered prompt, token count and cache.
    if digest(tools, ordered=True) != ORDERED_SHA256:
        raise ValueError("Cove schema field order changed")
    return tools
