#!/usr/bin/env python3
"""Read-only MCP server for Agent Wiki.

Tools:
  search_objects: search by text, MPN, or GTIN
  get_object: fetch one part or manufacturer kit by id, MPN, or GTIN
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from awlib import iter_assemblies, iter_published_parts, load_json  # noqa: E402

SCORES = ROOT / "catalog" / "scores.json"


def catalog():
    scores = load_json(SCORES) if SCORES.exists() else {"parts": {}, "assemblies": {}}
    parts = []
    for _, part in iter_published_parts():
        rec = dict(part)
        rec["best_submission"] = (scores.get("parts") or {}).get(part["id"], {}).get("best")
        rec["scoreboard"] = (scores.get("parts") or {}).get(part["id"])
        parts.append(rec)
    assemblies = []
    for _, assembly in iter_assemblies():
        rec = dict(assembly)
        rec["best_submission"] = (scores.get("assemblies") or {}).get(assembly["id"], {}).get("best")
        assemblies.append(rec)
    return parts, assemblies


def match_part(parts, query: str):
    q = query.strip().lower()
    hits = []
    for part in parts:
        hay = " ".join(
            [
                part["id"],
                part["mpn"],
                part["model_name"],
                part["manufacturer"]["name"],
                " ".join(part.get("aliases") or []),
                str(part.get("gtin") or ""),
            ]
        ).lower()
        if q in hay:
            hits.append(part)
    return hits


def get_object(parts, assemblies, query: str):
    q = query.strip().lower()
    for part in parts:
        keys = {part["id"].lower(), part["mpn"].lower(), part["mpn_slug"].lower()}
        keys.update(a.lower() for a in part.get("aliases") or [])
        if part.get("gtin"):
            keys.add(str(part["gtin"]).lower())
        if q in keys:
            return part
    for assembly in assemblies:
        if q in {assembly["id"].lower(), assembly["slug"].lower()}:
            return assembly
    hits = match_part(parts, query)
    return hits[0] if len(hits) == 1 else {"matches": hits}


def handle(msg: dict):
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "agent-wiki", "version": "1.0.0"},
                "capabilities": {"tools": {}},
            },
        }
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "tools": [
                    {
                        "name": "search_objects",
                        "description": "Search parts by name, manufacturer, MPN, or GTIN.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"query": {"type": "string"}},
                            "required": ["query"],
                        },
                    },
                    {
                        "name": "get_object",
                        "description": "Get one part or manufacturer kit by id, MPN, or GTIN. Returns the best submission by default plus the full scoreboard.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"query": {"type": "string"}},
                            "required": ["query"],
                        },
                    },
                ]
            },
        }
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        query = ((params.get("arguments") or {}).get("query")) or ""
        parts, assemblies = catalog()
        if name == "search_objects":
            result = match_part(parts, query)
        elif name == "get_object":
            result = get_object(parts, assemblies, query)
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown tool {name}"}}
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]},
        }
    if method == "notifications/initialized":
        return None
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        reply = handle(msg)
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
