# QR Code Resolver API

**Endpoint:** `GET /r/{slug}/`

Public redirection engine that resolves a QR code slug to its destination URL, records an anonymous scan event, and issues a temporary HTTP redirect.

---

## Resolve QR Code

### `GET /r/{slug}/`

**Auth:** Public / None.

| Parameter | Location | Type | Required | Description |
|-----------|----------|------|----------|-------------|
| `slug` | Path | `string` | Yes | Unique QR code slug (max 25 chars). |

### Behavior

1. Validates `slug` against `^[A-Za-z0-9]{1,25}$`. Invalid slugs redirect immediately (`302 Found`) to `{FRONTEND_URL}/?error=qr_not_found` without querying the database.
2. Looks up `(id, destination)` in `qr_codes` by `slug`.
3. **Found:** Inserts an anonymous scan row (`qr_id`, server `scanned_at`) into `qr_scans` without storing IP addresses, user agents, or visitor cookies — deduplicating repeat hits from the same client (in-memory salted HMAC of client IP, 10s fixed window per `(client, qr_id)`, single-process) — and responds with `302 Found` (`Location: {destination}`). Duplicate hits still redirect normally without adding an extra scan row.
4. **Not Found:** Redirects (`302 Found`) to `{FRONTEND_URL}/?error=qr_not_found`.

*(Uses `302 Found` rather than `301 Moved Permanently` so browsers and mobile scanners do not cache destination URLs permanently, keeping destination updates and scan tracking accurate.)*

### Responses

- **`302 Found` (Resolved):**
  ```http
  HTTP/1.1 302 Found
  Location: https://inovuslabs.org/events
  ```
- **`302 Found` (Missing Slug):**
  ```http
  HTTP/1.1 302 Found
  Location: https://qr.inovuslabs.org/?error=qr_not_found
  ```
- **`500 INTERNAL_SERVER_ERROR`:** Standardized JSON error if a database/runtime failure occurs.
