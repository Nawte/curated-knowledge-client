# Curated Knowledge Pack API — client

Signed, read-only curated knowledge packs for coding agents, starting with **Rust**, **Go**, and **Python**.

A focused technical question returns bounded, provenance-tagged snippets from a compiled pack. The packs and the compiler stay on the operator's machine. This repository is only the client wrapper.

## Pricing

- **$5 / 1,000 calls**
- **7-day free trial**
- **$2.50 / 1,000 calls** if you opt in to 2× structured outcome sharing. Opt-in is optional. Quiet misses (chitchat or no match) come back `injected: false` and `billable: false`.

## Live check (local gateway, December 26, 2026)

Measured with `POST http://127.0.0.1:8080/v1/query` on the host machine. Latency is client-side elapsed time on loopback, not public-internet latency through the tunnel.

`GET /v1/health` on the same gateway reported `signature_ok: true` for all three loaded packs (`rust_v1.1`, `go_v1.1`, `python_v1.1`). `/v1/query` returns `pack_version` and `pack_sha256`; it does not return pack file size or chunk counts, so those are not listed here.

| Specialty | Query | HTTP | Latency | Pack | Snippets |
|---|---|---:|---:|---|---:|
| rust | Why must a type be Send + Sync before it can be shared across threads, and how does Pin interact with async futures? | 200 | 950.84 ms | rust_v1.1 | 2 |
| go | How does context.WithCancel prevent a goroutine leak when the caller gives up or times out? | 200 | 331.72 ms | go_v1.1 | 2 |
| python | How does asyncio.TaskGroup handle exceptions when one task fails, and does it cancel the remaining tasks? | 200 | 294.59 ms | python_v1.1 | 2 |

A repeat of the same three queries, still on loopback, returned HTTP 200 again: rust 1621.43 ms, go 381.92 ms, python 357.32 ms, each with 2 snippets and the same pack versions.

Short real excerpts from the first run (rank 1):

- **Rust** (`rust_v1.1`, https://www.rusttutorial.org/async-in-depth/): "Blocking the runtime. std::thread::sleep, heavy calculations, or big std::fs reads inside an async task freeze the whole worker thread..."
- **Go** (`go_v1.1`, https://kindsonthegenius.com/go/11-go-goroutines-and-channels/): "Ensure every goroutine has a way to exit — cancelled context, closed channel, or completed work. Goroutines blocked forever on channel operations leak memory."
- **Python** (`python_v1.1`, https://www.stanza.dev/concepts/python-asyncio): "Prefer `TaskGroup` which forces you to handle errors via `except*`."

Those rank-1 hits were labeled `unverified_commons_reference`. They are related reference text, not a guarantee that every returned snippet answers the question cleanly. A narrower live probe, `Send and Sync trait thread safety`, returned HTTP 200 in 1799.64 ms from `rust_v1.1` with 3 snippets. Rank 1 was "Send and Sync - The Rustonomicon" (https://doc.rust-lang.org/nightly/nomicon/send-and-sync.html): "Send and Sync are also automatically derived traits."

## Endpoint

The client reads `CURATED_API_URL`. If it is unset, the client defaults to `http://127.0.0.1:8080`.

For the soft launch, set:

```text
CURATED_API_URL=https://paper-plot-clarity-limitations.trycloudflare.com
```

That is a free Cloudflare Quick Tunnel. The hostname can change if the tunnel restarts or the host PC reboots. A custom domain is coming soon. There is no separate website.

`CURATED_API_BASE_URL` is not read by this client. Use `CURATED_API_URL`.

## 30-second quickstart

Health (no key):

```bash
curl -s https://paper-plot-clarity-limitations.trycloudflare.com/v1/health
```

Query (needs your API key):

```bash
curl -s https://paper-plot-clarity-limitations.trycloudflare.com/v1/query \
  -H "Authorization: Bearer $CURATED_API_KEY" \
  -H "Content-Type: application/json" \
  -d "{\"specialty\":\"rust\",\"query\":\"Send and Sync trait thread safety\",\"max_chars\":18000,\"top_k\":5}"
```

On Windows PowerShell, use `curl.exe` and pass the JSON body in a way that preserves quotes, or call the same URL from Python.

### Start a 7-day trial

```bash
curl -s https://paper-plot-clarity-limitations.trycloudflare.com/v1/billing/trial-checkout \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"you@example.com\"}"
```

The response includes a checkout URL and an API key. Store the key yourself. This client never prints it.

### Redeem promo code CURATED500

`CURATED500` is the public soft-launch drop: 500 free calls, at most 50 redemptions, single-use per account, 14-day redemption window.

New account, include the code at trial checkout:

```bash
curl -s https://paper-plot-clarity-limitations.trycloudflare.com/v1/billing/trial-checkout \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"you@example.com\",\"promo_code\":\"CURATED500\"}"
```

Existing account, redeem with your API key:

```bash
curl -s https://paper-plot-clarity-limitations.trycloudflare.com/v1/promo/redeem \
  -H "Authorization: Bearer $CURATED_API_KEY" \
  -H "Content-Type: application/json" \
  -d "{\"promo_code\":\"CURATED500\"}"
```

Check the grant:

```bash
curl -s https://paper-plot-clarity-limitations.trycloudflare.com/v1/promo/status \
  -H "Authorization: Bearer $CURATED_API_KEY"
```

### Opt in to the 2× data-share boost

Default is opted out. To opt in:

```bash
curl -s https://paper-plot-clarity-limitations.trycloudflare.com/v1/account/data-share \
  -H "Authorization: Bearer $CURATED_API_KEY" \
  -H "Content-Type: application/json" \
  -d "{\"opt_in\":true}"
```

Send `"opt_in": false` to opt back out. Read the current setting with `GET /v1/account/data-share`.

## MCP setup (Cursor / Claude Desktop)

`curated_knowledge_mcp.py` is a stdlib-only MCP stdio server. It exposes:

- `curated_search(specialty, query, max_chars=18000, top_k=5)`
- `curated_specialties()`
- `curated_health()`
- `curated_feedback(...)` only when `CURATED_FEEDBACK_OPT_IN=1`

Add this to your MCP config, and point `args` at the copy of `curated_knowledge_mcp.py` you cloned:

```json
{
  "mcpServers": {
    "curated-knowledge": {
      "command": "python",
      "args": ["curated_knowledge_mcp.py"],
      "env": {
        "CURATED_API_URL": "https://paper-plot-clarity-limitations.trycloudflare.com",
        "CURATED_API_KEY": "<YOUR_API_KEY>"
      }
    }
  }
}
```

## License

The client wrapper is MIT licensed. See `LICENSE`.
