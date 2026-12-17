"""Fixture MCP server source for the --server-py static parse test.

Not a runnable server — just the registration shapes the parser reads.
"""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("fixture")


@mcp.tool()
def alpha_lookup(symbol: str) -> str:
    """Spot data for a symbol. Use when you need the current value fast."""
    return symbol


@mcp.tool()
def beta_report(address: str) -> str:
    """A report with no guidance on when to pick it."""
    return address


@mcp.tool(description="Explicit description. Use when the docstring is absent.")
def gamma_check() -> str:
    return "ok"
