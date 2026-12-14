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

1. Looks up `(id, destination)` in `qr_codes` by `slug`.
2. **Found:** Inserts a scan row (`qr_id`, server `scanned_at`) into `qr_scans` without logging IP addresses, user agents, or visitor cookies, and responds with `302 Found` (`Location: {destination}`).
3. **Not Found:** Redirects (`302 Found`) to `{FRONTEND_URL}/?error=qr_not_found`.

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
