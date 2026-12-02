"""mcp-dev-utils — a lightweight MCP server with everyday developer utilities.

Tools provided:
  - hash_text        MD5 / SHA-1 / SHA-256 / SHA-512 hashing
  - base64_encode    Encode text to Base64
  - base64_decode    Decode Base64 back to text
  - text_stats       Character / word / line / byte counts for a text
  - calculate        Safe arithmetic evaluation (AST-based, no eval)
  - timestamp_convert  Unix timestamp <-> ISO 8601 conversion
  - generate_uuid    Generate a random UUID4

Run:
    pip install -r requirements.txt
    python server.py            # stdio transport (for MCP clients)

Claude Code / Cursor / other MCP clients can register it as a stdio server:
    {
      "mcpServers": {
        "mcp-dev-utils": {
          "command": "python",
          "args": ["server.py"]
        }
      }
    }
"""

import ast
import base64
import binascii
import hashlib
import operator
import uuid
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("mcp-dev-utils")

_HASH_ALGOS = ("md5", "sha1", "sha256", "sha512")


@mcp.tool()
def hash_text(text: str, algorithm: str = "sha256") -> str:
    """Compute the hex digest of a text string.

    Args:
        text: The input text (UTF-8).
        algorithm: One of md5, sha1, sha256, sha512.
    """
    algo = algorithm.lower()
    if algo not in _HASH_ALGOS:
        return f"Error: unsupported algorithm '{algorithm}'. Use one of {_HASH_ALGOS}."
    return hashlib.new(algo, text.encode("utf-8")).hexdigest()


@mcp.tool()
def base64_encode(text: str) -> str:
    """Encode a text string to Base64 (UTF-8)."""
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


@mcp.tool()
def base64_decode(data: str) -> str:
    """Decode a Base64 string back to text (UTF-8)."""
    try:
        return base64.b64decode(data.strip(), validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        return f"Error: invalid Base64 input ({exc})."


@mcp.tool()
def text_stats(text: str) -> dict:
    """Return basic statistics about a text: characters, words, lines, bytes."""
    return {
        "characters": len(text),
        "characters_no_spaces": len(text.replace(" ", "").replace("\t", "")),
        "words": len(text.split()),
        "lines": text.count("\n") + 1 if text else 0,
        "bytes_utf8": len(text.encode("utf-8")),
    }


_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand))
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


@mcp.tool()
def calculate(expression: str) -> str:
    """Safely evaluate an arithmetic expression such as '2 * (3 + 4) ** 2'.

    Only numbers and the operators + - * / // % ** are allowed; the
    expression is evaluated by walking its AST, never with eval().
    """
    try:
        tree = ast.parse(expression, mode="eval")
        result = _eval_node(tree)
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError) as exc:
        return f"Error: cannot evaluate '{expression}' ({exc})."
    return str(result)


@mcp.tool()
def timestamp_convert(value: str) -> dict:
    """Convert between Unix timestamps and ISO 8601 datetimes (UTC).

    Pass a number (e.g. '1767225600') to convert timestamp -> ISO,
    or an ISO string (e.g. '2026-01-01T00:00:00') to convert ISO -> timestamp.
    """
    text = value.strip()
    try:
        ts = float(text)
    except ValueError:
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return {"error": f"Cannot parse '{value}' as a timestamp or ISO datetime."}
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return {"unix": int(dt.timestamp()), "iso_utc": dt.astimezone(timezone.utc).isoformat()}
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    return {"unix": int(ts), "iso_utc": dt.isoformat()}


@mcp.tool()
def generate_uuid() -> str:
    """Generate a random UUID4 string."""
    return str(uuid.uuid4())


if __name__ == "__main__":
    mcp.run(transport="stdio")
