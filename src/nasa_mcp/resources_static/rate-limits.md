# Rate limits and caching

## api.nasa.gov

* Personal key: 1,000 requests per hour, rolling, shared by every api.nasa.gov API.
* DEMO_KEY: documented 30/hour and 50/day per IP; observed 10/hour.
* Responses carry `X-RateLimit-Limit` and `X-RateLimit-Remaining`. nasa-mcp copies them into
  each result's `_meta["io.nasa-mcp/upstream"].apiNasaGovRateLimit`, and `nasa_ping` reports them.

## Other services

They publish no limits for these endpoints. nasa-mcp applies a local politeness limit per service
(default 2 requests/s and 2 in flight; JPL SSD, the Exoplanet Archive and SSCWeb get 1/s and 1).
Operators can override it with `rate.overrides.<service>`.

## Retries

* A 429 with a `Retry-After` of at most 10 s is retried. A longer one is reported immediately as
  `rate_limited` with `retryAfterS`.
* 5xx responses and transport errors back off 0.5 s, then 1 s (plus jitter), for at most 3 attempts.

## Cache

Responses are cached in memory (TTL + LRU, single-flight, stale-if-error for 1 day):

| Class | TTL | Used for |
| --- | --- | --- |
| `default` | 1 h | current data (feeds, latest images, searches) |
| `static` | 1 day | catalogs, capabilities, object lookups |
| `archive` | 7 days | past-dated records (an old APOD, a past DONKI window) |

Scout (`nasa_ssd_scout`) is never cached. An optional gzip-JSON disk cache is enabled with
`cache.disk_dir`.
