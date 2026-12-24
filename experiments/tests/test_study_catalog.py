"""Offline catalog checks with synthetic metadata only."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.agents import study_catalog as catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = Path(tmp.name) / "schema.json"
        self.source = Path(tmp.name) / "Tool.swift"
        self.tools = [
            dict(name=f"tool_{i}", description="synthetic",
                 inputSchema={"type": "object", "properties": {}})
            for i in range(37)
        ]
        self.entry = {
            "tools": [dict(t, other="excluded") for t in self.tools],
            "utility_tools": [{"handler_key": u} for u in catalog.UTILITY_NAMES],
        }
        self.cache.write_text(json.dumps({"cove-mail": self.entry}))
        self.source.write_text("\n".join(
            f'MCPToolDefinition(name: "{t["name"]}")' for t in self.tools
        ))
        pins = patch.multiple(
            catalog, CACHE=self.cache, SOURCE=self.source,
            EXPECTED_SHA256=catalog.digest(self.tools),
            ORDERED_SHA256=catalog.digest(self.tools, ordered=True),
        )
        pins.start()
        self.addCleanup(pins.stop)

    def test_project_and_replay(self):
        tools = catalog.load()
        self.assertEqual(tools, self.tools)
        self.source.unlink()
        for snapshot in (tools, {"tools": tools}):
            self.cache.write_text(json.dumps(snapshot))
            self.assertEqual(catalog.load(path=self.cache), tools)

    def test_reject_unreviewed_metadata(self):
        for payload in ({"cove-mail": self.entry}, self.entry, self.entry["tools"]):
            self.cache.write_text(json.dumps(payload))
            with self.assertRaises(ValueError):
                catalog.load(self.cache)

    def test_reject_order_or_content_changes(self):
        for rows in (self.tools[:-1], self.tools[::-1],
                     [dict(self.tools[0], description="changed"), *self.tools[1:]]):
            self.cache.write_text(json.dumps(rows))
            with self.assertRaisesRegex(ValueError, "catalog changed"):
                catalog.load(self.cache)
        self.cache.write_text(json.dumps(self.tools, sort_keys=True))
        with self.assertRaisesRegex(ValueError, "field order"):
            catalog.load(self.cache)

    def test_verify_source_and_utility_order(self):
        self.source.write_text("")
        with self.assertRaisesRegex(ValueError, "source"):
            catalog.load()
        self.entry["utility_tools"].reverse()
        self.cache.write_text(json.dumps({"cove-mail": self.entry}))
        with self.assertRaisesRegex(ValueError, "utility"):
            catalog.load()


if __name__ == "__main__":
    unittest.main()
