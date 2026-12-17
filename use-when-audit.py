#!/usr/bin/env python3
"""Audit MCP tool descriptions for explicit "Use when..." guidance.

An agent choosing between dozens of similar tools at selection time can
only pick well if each tool's description says *when* to use it, not just
what it returns. This auditor checks that property mechanically:

  * load a tools/list result from a live MCP endpoint (--url), a saved
    JSON file (--file), or a Python MCP server source file (--server-py,
    static parse of @tool registrations and their docstrings);
  * check every tool description for the marker sentence (default
    "Use when", case-insensitive, configurable with --marker);
  * print coverage as N/N, name every tool that lacks the marker, and
    exit 1 when coverage is below --threshold percent (default 100).

Catalog mode (--kind catalog) applies the same check to an x402-style
endpoint catalog: a JSON array of {"name"|"path", "description"} objects
(or an object with an "endpoints"/"routes" list). Same rule: an endpoint
whose description never says when to call it is an endpoint agents will
misroute or ignore.

Stdlib only. Exit codes: 0 = coverage >= threshold, 1 = below threshold,
2 = input/usage error.
"""
import argparse
import ast
import json
import re
import sys
import urllib.request

DEFAULT_MARKER = "use when"


# ---------------------------------------------------------------- input

def load_json_file(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fetch_tools_list(url, timeout=30):
    """Minimal MCP streamable-HTTP tools/list call (JSON-RPC over POST).

    Handles plain JSON responses and simple SSE-framed responses whose
    data: lines carry the JSON-RPC result.
    """
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", "replace")
    body = body.strip()
    if body.startswith("{"):
        return json.loads(body)
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            chunk = line[5:].strip()
            if chunk.startswith("{"):
                return json.loads(chunk)
    raise ValueError("could not parse tools/list response from %s" % url)


def tools_from_mcp_result(data):
    """Extract [{name, description}] from a tools/list result or a bare list."""
    if isinstance(data, dict) and "result" in data:
        data = data["result"]
    if isinstance(data, dict):
        data = data.get("tools", [])
    out = []
    for t in data:
        if isinstance(t, dict) and t.get("name"):
            out.append({"name": str(t["name"]),
                        "description": str(t.get("description") or "")})
    return out


def endpoints_from_catalog(data):
    """Extract [{name, description}] from a catalog JSON document."""
    if isinstance(data, dict):
        for key in ("endpoints", "routes", "tools", "items"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            data = [data]
    out = []
    for e in data:
        if not isinstance(e, dict):
            continue
        name = e.get("name") or e.get("path") or e.get("route") or e.get("url")
        if name:
            out.append({"name": str(name),
                        "description": str(e.get("description") or "")})
    return out


def tools_from_server_source(path):
    """Statically parse a Python MCP server file for tool descriptions.

    Recognises the common registration shapes:
      * @mcp.tool() / @server.tool(...) decorated functions — the
        description is the explicit description= kwarg if present,
        otherwise the function docstring;
      * Tool(name=..., description=...) constructor calls.
    Returns [{name, description}]. Pure ast — the server is never imported.
    """
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=path)
    tools = []

    def kwarg_str(call, key):
        for kw in call.keywords:
            if kw.arg == key and isinstance(kw.value, ast.Constant) \
                    and isinstance(kw.value.value, str):
                return kw.value.value
        return None

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for dec in node.decorator_list:
                call = dec if isinstance(dec, ast.Call) else None
                func = call.func if call else dec
                attr = getattr(func, "attr", None) or getattr(func, "id", None)
                if attr != "tool":
                    continue
                desc = kwarg_str(call, "description") if call else None
                if desc is None:
                    desc = ast.get_docstring(node) or ""
                name = (kwarg_str(call, "name") if call else None) or node.name
                tools.append({"name": name, "description": desc})
        elif isinstance(node, ast.Call):
            func = node.func
            attr = getattr(func, "attr", None) or getattr(func, "id", None)
            if attr == "Tool":
                name = kwarg_str(node, "name")
                if name:
                    tools.append({"name": name,
                                  "description": kwarg_str(node, "description") or ""})
    return tools


# ---------------------------------------------------------------- audit

def audit(items, marker=DEFAULT_MARKER):
    """Return (covered, missing) lists for items with name/description."""
    needle = marker.strip().lower()
    covered, missing = [], []
    for item in items:
        desc = (item.get("description") or "").lower()
        (covered if needle in desc else missing).append(item["name"])
    return covered, missing


def coverage_pct(covered, total):
    return 100.0 if total == 0 else round(100.0 * len(covered) / total, 2)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--file", help="saved tools/list JSON (or catalog JSON)")
    src.add_argument("--url", help="live MCP endpoint URL (streamable HTTP)")
    src.add_argument("--server-py", help="Python MCP server source file")
    ap.add_argument("--kind", choices=("mcp", "catalog"), default="mcp",
                    help="input shape when using --file (default: mcp)")
    ap.add_argument("--marker", default=DEFAULT_MARKER,
                    help='marker sentence to look for (default: "Use when")')
    ap.add_argument("--threshold", type=float, default=100.0,
                    help="minimum coverage percent to pass (default: 100)")
    ap.add_argument("--json", action="store_true", help="print JSON report")
    args = ap.parse_args(argv)

    try:
        if args.url:
            items = tools_from_mcp_result(fetch_tools_list(args.url))
        elif args.server_py:
            items = tools_from_server_source(args.server_py)
        else:
            data = load_json_file(args.file)
            items = (endpoints_from_catalog(data) if args.kind == "catalog"
                     else tools_from_mcp_result(data))
    except Exception as exc:  # input errors are exit 2, never a fake pass
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if not items:
        print("error: no tools/endpoints found in input", file=sys.stderr)
        return 2

    covered, missing = audit(items, args.marker)
    pct = coverage_pct(covered, len(items))
    report = {
        "total": len(items),
        "covered": len(covered),
        "coverage_pct": pct,
        "threshold_pct": args.threshold,
        "marker": args.marker,
        "missing": missing,
        "pass": pct >= args.threshold,
    }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("use-when coverage: %d/%d (%.2f%%, threshold %.2f%%)"
              % (len(covered), len(items), pct, args.threshold))
        for name in missing:
            print("  MISSING use-when line: %s" % name)
        print("PASS" if report["pass"] else "FAIL")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
