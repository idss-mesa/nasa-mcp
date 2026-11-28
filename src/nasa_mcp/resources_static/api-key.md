# The api.nasa.gov key

Only the NeoWs (`nasa_neo_*`) and InSight (`nasa_insight_weather`) tools call the api.nasa.gov
gateway and spend its quota. Every other service is reached on its own keyless host.

## Setting the key (operators)

1. Get a free key at <https://api.nasa.gov/> (name and e-mail address only).
2. Export it in the environment the server starts in, never in a file in the repository:

   ```sh
   export NASA_MCP_NASA__API_KEY=...   # your key
   ```

   In an MCP client config, put it in the server's `env` block. nasa-mcp never reads `.env`
   files, and an `api_key` in the YAML config is rejected.
3. Check with `nasa_ping`: `apiKey.mode` is `personal` (the value is never shown).

## Without a key

The server falls back to `DEMO_KEY`: documented as 30 requests/hour and 50/day per IP, observed
in November 2026 as **10 per hour**, followed by a block of about 22 hours. When the quota is
exhausted, tools return `rate_limited` at once (the server does not wait out a long
`Retry-After`). Set `nasa.demo_key_fallback: false` to send no key at all.

## HTTP mode

Over the Streamable HTTP transport, callers are anonymous. The operator's key is used only when
`nasa.allow_key_in_http_mode: true`. Otherwise HTTP callers get DEMO_KEY.

## Safety

The key travels as the `api_key` query parameter, only to `api.nasa.gov`, and never follows a
redirect to another host. It is registered as a secret: URLs, logs, error messages, cache keys
and test fixtures are redacted (`api_key=***`).
