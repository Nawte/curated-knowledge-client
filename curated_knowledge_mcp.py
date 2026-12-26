"""Thin MCP stdio wrapper for the Curated Knowledge Pack API (stdlib only).

Exposes:
  - curated_search(specialty, query, max_chars=18000, top_k=5)
  - curated_specialties()
  - curated_health()

Config via environment variables:
  CURATED_API_URL  (default: http://127.0.0.1:8080)
  CURATED_API_KEY  (required for curated_search and curated_specialties)

Zero local data stored; never prints or logs CURATED_API_KEY.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlparse

MCP_PROTOCOL_VERSION = "2024-11-05"
CLIENT_VERSION = "curated-knowledge-mcp/0.1.0"
_ALLOWED_SCHEMES = frozenset({"http", "https"})
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

TOOLS: list[dict[str, Any]] = [
    {
        "name": "curated_search",
        "description": (
            "Retrieve bounded, provenance-tagged, read-only reference snippets from a curated "
            "programming knowledge pack (rust, go, python). Returns injected=false on quiet/chitchat queries."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "specialty": {
                    "type": "string",
                    "description": "Specialty pack to query: rust, go, or python.",
                },
                "query": {
                    "type": "string",
                    "description": "Focused technical search query.",
                },
                "max_chars": {
                    "type": "integer",
                    "description": "Maximum total characters returned (default 18000, hard max 60000).",
                    "default": 18000,
                },
                "top_k": {
                    "type": "integer",
                    "description": "Maximum number of snippets (default 5, max 20).",
                    "default": 5,
                },
            },
            "required": ["specialty", "query"],
        },
    },
    {
        "name": "curated_specialties",
        "description": "List available curated knowledge packs, freshness timestamps, counts, and your API key's entitlements.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "curated_health",
        "description": "Check Curated Knowledge Pack API liveness and loaded signed pack status (no auth required).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "curated_feedback",
        "description": (
            "Submit structured-only sanitized feedback for a recent curated_search request_id to earn 2x call quota. "
            "Requires local CURATED_FEEDBACK_OPT_IN=1 AND server-side account opt-in."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "request_id": {"type": "string"},
                "specialty": {"type": "string"},
                "pack_version": {"type": "string"},
                "pack_sha256": {"type": "string"},
                "outcome": {"type": "string"},
                "snippet_ranks_used": {"type": "array", "items": {"type": "integer"}},
                "model_family": {"type": "string"},
            },
            "required": ["request_id", "specialty", "pack_version", "pack_sha256", "outcome", "snippet_ranks_used"],
        },
    },
]


def _api_request(
    base_url: str,
    method: str,
    path: str,
    *,
    api_key: str = "",
    body: dict[str, Any] | None = None,
    require_auth: bool = True,
) -> dict[str, Any]:
    parsed = urlparse(base_url)
    if parsed.scheme not in _ALLOWED_SCHEMES:
        raise ValueError(f"Unsupported CURATED_API_URL scheme: {parsed.scheme!r}")
    if require_auth and not api_key:
        raise ValueError("CURATED_API_KEY environment variable is not set.")

    url = base_url.rstrip("/") + path
    headers = {"Accept": "application/json"}
    if require_auth:
        headers["Authorization"] = f"Bearer {api_key}"
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    # Bypass HTTP_PROXY env vars for local loopback gateways.
    opener = (
        urllib.request.build_opener(urllib.request.ProxyHandler({}))
        if parsed.hostname in _LOOPBACK_HOSTS
        else urllib.request.build_opener()
    )
    try:
        with opener.open(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            err = json.loads(raw)
        except Exception:
            err = {"error": f"http_{exc.code}", "message": raw[:240]}
        raise RuntimeError(f"API HTTP {exc.code}: {err.get('message', err)}") from exc


def _call_tool(name: str, args: dict[str, Any], *, base_url: str, api_key: str) -> dict[str, Any]:
    if name == "curated_health":
        return _api_request(base_url, "GET", "/v1/health", require_auth=False)
    if name == "curated_specialties":
        return _api_request(base_url, "GET", "/v1/specialties", api_key=api_key, require_auth=True)
    if name == "curated_search":
        specialty = str(args.get("specialty") or "").strip().lower()
        query = str(args.get("query") or "").strip()
        if not specialty or not query:
            raise ValueError("Both 'specialty' and 'query' are required.")
        max_chars = max(0, min(int(args.get("max_chars", 18000)), 60000))
        top_k = max(1, min(int(args.get("top_k", 5)), 20))
        return _api_request(
            base_url,
            "POST",
            "/v1/query",
            api_key=api_key,
            body={"specialty": specialty, "query": query, "max_chars": max_chars, "top_k": top_k},
            require_auth=True,
        )
    if name == "curated_feedback":
        if os.environ.get("CURATED_FEEDBACK_OPT_IN", "0").strip() != "1":
            raise PermissionError("Local feedback opt-in is OFF (set CURATED_FEEDBACK_OPT_IN=1 to enable).")
        payload: dict[str, Any] = {
            "request_id": str(args.get("request_id") or "").strip(),
            "specialty": str(args.get("specialty") or "").strip().lower(),
            "pack_version": str(args.get("pack_version") or "").strip(),
            "pack_sha256": str(args.get("pack_sha256") or "").strip(),
            "outcome": str(args.get("outcome") or "").strip().lower(),
            "snippet_ranks_used": list(args.get("snippet_ranks_used") or []),
            "client_redacted": True,
        }
        if args.get("model_family"):
            payload["model_family"] = str(args["model_family"]).strip()
        return _api_request(
            base_url,
            "POST",
            "/v1/feedback",
            api_key=api_key,
            body=payload,
            require_auth=True,
        )
    raise KeyError(f"Unknown tool: {name!r}")


def handle_rpc_message(
    msg: Any,
    *,
    base_url: str,
    api_key: str,
) -> dict[str, Any] | None:
    """Handle one JSON-RPC 2.0 MCP message; return response dict or None for notifications."""
    if not isinstance(msg, dict):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid Request: JSON-RPC message must be an object."},
        }
    method = str(msg.get("method") or "")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    # Notifications have no id and expect no response.
    if msg_id is None:
        return None

    try:
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "curated-knowledge-mcp", "version": CLIENT_VERSION},
                },
            }
        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        if method == "tools/list":
            tools = TOOLS if os.environ.get("CURATED_FEEDBACK_OPT_IN", "0").strip() == "1" else [t for t in TOOLS if t["name"] != "curated_feedback"]
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": tools}}
        if method == "tools/call":
            tool_name = str(params.get("name") or "")
            tool_args = params.get("arguments") or {}
            if not isinstance(tool_args, dict):
                raise ValueError("Tool arguments must be an object.")
            res = _call_tool(tool_name, tool_args, base_url=base_url, api_key=api_key)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                    "isError": False,
                },
            }
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    except Exception as exc:
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps({"error": type(exc).__name__, "message": str(exc)})}],
                "isError": True,
            },
        }


def main() -> int:
    base_url = os.environ.get("CURATED_API_URL", "http://127.0.0.1:8080").strip()
    api_key = os.environ.get("CURATED_API_KEY", "").strip()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_rpc_message(msg, base_url=base_url, api_key=api_key)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
