# mcp-use-when-auditor

Prove every tool in an MCP server tells an agent **when** to use it — not
just what it returns.

An agent picking between dozens of similar tools at selection time can
only choose well if each description carries its trigger conditions. A
tool whose description never says when to call it gets picked wrong, or
never. This auditor makes that property a checkable gate:

- coverage reported as **N/N**, with every offending tool **named**;
- **exit 1 below threshold** (default 100%), so it drops into CI;
- stdlib only, no server import, no network needed for file/source modes.

Born from a real rollout: one MCP server's 100 tools and a 1,047-endpoint
paid API catalog were swept line by line until every single description
carried an explicit "Use when…" sentence — verified 100/100 and
1,047/1,047. This is that sweep, generalised into a tool anyone can run.

## Usage

```bash
# audit a saved tools/list response
python3 use-when-audit.py --file tools-list.json

# audit a live MCP endpoint (streamable HTTP tools/list)
python3 use-when-audit.py --url https://example.com/mcp

# audit a Python MCP server without running it (static parse of
# @tool registrations, docstrings, and description= kwargs)
python3 use-when-audit.py --server-py server.py

# audit an x402-style endpoint catalog instead of an MCP tool list
python3 use-when-audit.py --file catalog.json --kind catalog

# options
--marker "Use when"     marker sentence to look for (case-insensitive)
--threshold 100         minimum coverage % to pass (exit 0)
--json                  machine-readable report
```

Exit codes: `0` coverage ≥ threshold · `1` below threshold ·
`2` input/usage error (missing file, unparseable response, zero tools).

## What counts as covered

The description contains the marker (default `Use when`,
case-insensitive) anywhere in the text. The convention that works in
practice is one appended sentence:

> "…exact figures are a paid lookup; this is the lite preview. **Use when**
> a rough band is enough and you don't need the exact value."

Keep the sentence honest: describe what the tool actually returns and
the situation where that's sufficient — never claim a limited tool does
the full job just to pass the check.

## Tests

```bash
python3 tests/test_use_when_audit.py
```

Fixtures cover: a fully-covered tool list (passes), a list with a vague
and an empty description (fails, names both), catalog mode, static
server-source parsing, threshold relaxation, and JSON output.

## Limits

- The check is lexical, not semantic: a description can contain the
  marker and still be useless ("Use when you want data"). Treat 100%
  coverage as a floor, then spot-read the sentences.
- `--url` speaks minimal streamable-HTTP JSON-RPC (`tools/list`) with no
  auth and no session handshake; servers that require OAuth or a strict
  initialize dance should be audited via a saved `--file` capture instead.
- `--server-py` recognises the common registration shapes (FastMCP-style
  decorators, `Tool(name=..., description=...)` calls). Exotic dynamic
  registration (loops, factories) can be missed — the file/url modes see
  the final tool list and are the ground truth.

## License

MIT

---
<!-- manteclaw-funnel -->
**More from Manteclaw:** free MCP server with 100 tools (no API key) — add `https://manteclaw-mcp-lite.fly.dev/mcp` to your MCP client. Paid per-call x402 APIs (signed receipts, five chains): https://manteclaw-x402.fly.dev/ · Offline dev-tool bundles: [Signatures, Hashes & Encoding Toolkit](https://payhip.com/b/jqvT4) and more at https://payhip.com/Manteclaw
