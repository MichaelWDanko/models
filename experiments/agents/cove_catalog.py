#!/usr/bin/env python3
"""Build a public-safe read-only Cove Mail MCP catalog from pinned Swift source.

The Swift source is read only. Pure schema declarations are copied to a private
temporary Swift program, compiled with a private module cache, and discarded.
No Cove Mail target, app, account, mailbox, or network endpoint is opened.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

PINNED = {
    "MCPTool.swift": "1d10c5e56b33dc6c6246b9c079608ba2108d56e18e72a42beecad4790cb365dd",
    "MCPAttachmentResources.swift": "edff33f47e2602e1195c8cfcd2158ef6b585dda96e5c68b623526e907b81d9d6",
    "MailRuleModel.swift": "c75044a178aa477f23b908c1977b929bc579802b448577f731701cc53a2786d1",
}
READ_ONLY = {
    "list_accounts", "get_account_status", "list_mailboxes", "list_messages",
    "get_message_metadata", "get_message_body", "list_message_attachments",
    "search_messages", "analyze_mailbox", "list_drafts", "get_outgoing_message",
    "get_draft", "list_rules", "list_activity",
}
READ_ONLY_ORDER = [
    "list_accounts", "get_account_status", "list_mailboxes", "list_messages",
    "get_message_metadata", "get_message_body", "list_message_attachments",
    "search_messages", "analyze_mailbox", "list_drafts", "get_outgoing_message",
    "get_draft", "list_rules", "list_activity",
]

def declaration(source: str, marker: str) -> str:
    start = source.find(marker)
    if start < 0:
        raise ValueError(f"missing Swift declaration: {marker}")
    brace = source.find("{", start)
    if brace < 0:
        raise ValueError(f"missing declaration body: {marker}")
    depth, quote, escaped = 0, False, False
    for i in range(brace, len(source)):
        ch = source[i]
        if quote:
            if escaped: escaped = False
            elif ch == "\\": escaped = True
            elif ch == '"': quote = False
            continue
        if ch == '"': quote = True
        elif ch == "{": depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0: return source[start:i + 1]
    raise ValueError(f"unbalanced Swift declaration: {marker}")

def static_value(source: str, marker: str) -> str:
    start = source.find(marker)
    if start < 0: raise ValueError(f"missing Swift value: {marker}")
    # The schema declaration has no nested braces outside the literal. Find its
    # terminating line semicolon-safe by the next private declaration.
    end = source.find("\n    private static let", start + len(marker))
    if end < 0: raise ValueError(f"missing value terminator: {marker}")
    return source[start:end].strip()

def swift_program(tool: str, attachment: str, max_conditions: int, max_actions: int) -> str:
    input_fn = declaration(tool, "static func inputSchema(for toolName: String)")
    helper_names = [
        "static func accountProperties()", "static func mailboxProperties()",
        "static func messageProperties()", "static func messageActionProperties()",
        "static func composeProperties(", "static func derivedDraftProperties(",
        "private static func objectSchema(", "private static func stringProperty(",
        "private static func possiblyEmptyStringProperty(", "private static func dateInputProperty(",
        "private static func boolProperty(", "private static func integerProperty(",
        "private static func stringArrayProperty(", "private static func enumProperty(",
        "private static func ruleDefinitionSchema(", "private static func rulePatchSchema(",
        "private static func ruleConditionsSchema(", "private static func ruleActionsSchema(",
        "private static func taggedValueSchema(", "private static func taggedDateSchema(",
    ]
    helpers = "\n".join(declaration(tool, name) for name in helper_names)
    identifier_start = attachment.find("private static let identifierSchema")
    identifier_end = attachment.find("\n    private static func object", identifier_start)
    if identifier_start < 0 or identifier_end < 0: raise ValueError("missing attachment identifier schema")
    identifier = attachment[identifier_start:identifier_end].strip()
    attachment_enum = "enum MCPAttachmentResources {\n" + static_value(attachment, "static let inputSchema: MCPJSONValue") + "\n" + identifier + "\n}"
    return f'''import Foundation
indirect enum MCPJSONValue {{
 case string(String), number(Double), bool(Bool), array([MCPJSONValue]), object([String:MCPJSONValue]), null
 func any() -> Any {{ switch self {{ case .string(let v): return v; case .number(let v): return v; case .bool(let v): return v; case .array(let v): return v.map {{ $0.any() }}; case .object(let v): return v.mapValues {{ $0.any() }}; case .null: return NSNull() }} }}
}}
enum MailRuleModel {{
 static let maximumConditionCount = {max_conditions}
 static let maximumActionCount = {max_actions}
}}
{attachment_enum}
enum MCPToolCatalog {{
 {input_fn}
 {helpers}
}}
let names = {json.dumps(READ_ONLY_ORDER)}
let values = names.map {{ name in
    name == "list_message_attachments" ? MCPAttachmentResources.inputSchema.any()
                                     : MCPToolCatalog.inputSchema(for: name).any()
}}
let data = try JSONSerialization.data(withJSONObject: values, options: [.sortedKeys])
FileHandle.standardOutput.write(data)
'''

def description_and_annotations(source: str, name: str) -> dict:
    m = re.search(r'MCPToolDefinition\(name:\s*"' + re.escape(name) + r'"\s*,\s*description:\s*"((?:\\.|[^"\\])*)"\s*,\s*orientation:\s*\.read\s*,(?P<tail>[^\n]*)', source)
    if not m: raise ValueError(f"missing read-only definition: {name}")
    description = json.loads('"' + m.group(1) + '"')
    tail = m.group("tail")
    return {"description": description, "annotations": {
        "readOnlyHint": True,
        "destructiveHint": "destructive: true" in tail,
        "idempotentHint": "idempotent: true" in tail,
        "openWorldHint": "openWorld: true" in tail,
    }}

def build(repo: Path):
    mcp = repo / "Sources/CoveMail/MCP"
    paths = {name: (mcp / name if name != "MailRuleModel.swift" else repo / "Sources/CoveMail/Models/MailRuleModel.swift") for name in PINNED}
    for name, path in paths.items():
        if not path.is_file(): raise FileNotFoundError(path)
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != PINNED[name]:
            raise RuntimeError(f"pinned source changed: {path} ({actual})")
    tool = paths["MCPTool.swift"].read_text(encoding="utf-8")
    attachment = paths["MCPAttachmentResources.swift"].read_text(encoding="utf-8")
    rules = paths["MailRuleModel.swift"].read_text(encoding="utf-8")
    max_conditions = int(re.search(r"static let maximumConditionCount = (\d+)", rules).group(1))
    max_actions = int(re.search(r"static let maximumActionCount = (\d+)", rules).group(1))
    with tempfile.TemporaryDirectory(prefix="cove-catalog-") as td:
        tmp = Path(td)
        cache = tmp / "module-cache"; cache.mkdir()
        swift = tmp / "schema.swift"
        program = swift_program(tool, attachment, max_conditions, max_actions)
        swift.write_text(program, encoding="utf-8")
        binary = tmp / "schema"
        subprocess.run(["/usr/bin/swiftc", "-module-cache-path", str(cache), str(swift),
                        "-o", str(binary)], check=True)
        schemas = json.loads(subprocess.check_output([str(binary)], text=True))
        for name, schema in zip(READ_ONLY_ORDER, schemas):
            meta = description_and_annotations(tool, name)
            yield dict(meta, name=name, inputSchema=schema)


def verify(tools):
    """Refuse any catalog drift before exposing definitions to the model."""
    raw = json.dumps(tools, sort_keys=True, separators=(',', ':')).encode()
    expected = '39629b4a6a77504cbd6b5aab12482acf3230435338573e695a2711c7f86c57e8'
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('read-only Cove catalog changed')
    return tools


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if shutil.which("swiftc") is None: raise SystemExit("swiftc is required")
    tools = list(build(args.repo))
    expected = [x for x in re.findall(r'MCPToolDefinition\(name:\s*"([^"]+)"[^\n]*orientation:\s*\.read', (args.repo / "Sources/CoveMail/MCP/MCPTool.swift").read_text()) if x in READ_ONLY]
    actual = [x["name"] for x in tools]
    if actual != expected or set(actual) != READ_ONLY: raise RuntimeError(f"catalog mismatch: {actual} != {expected}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    verify(tools)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump({"tools": tools}, out, indent=2)
        out.write("\n")
    print(f"wrote {len(tools)} read-only tools to {args.output}")

if __name__ == "__main__": main()
