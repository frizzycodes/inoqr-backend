# InoQR Backend API Documentation

REST API for OAuth authentication, folder organization, dynamic QR code management, scan analytics, and public link resolution.

## Conventions

- **API Prefix:** `/api/v1` (except the public resolver at `/r/{slug}/`)
- **Trailing Slashes:** All endpoints include a trailing slash (`/`). Requests without one receive a `307 Temporary Redirect`.
- **Authentication:** Protected endpoints require the `__Host-inoqr_session_id` `HttpOnly` cookie issued during OAuth callback (in `DEBUG=True` local dev, the `__Host-` prefix is stripped to `inoqr_session_id` with `SameSite=lax; Secure=false`). Send cross-origin browser requests with credentials (`credentials: "include"` / `withCredentials: true`).
- **Timestamps:** All dates and timestamps are UTC (`ISO 8601`).
- **Pagination:** List endpoints accept `page` (default `1`, min `1`) and `page_size` (default `10`, range `1–100`) and return:

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 10
}
```

## Endpoints

| Module | Base Path | Reference |
|--------|-----------|-----------|
| Authentication | `/api/v1/auth` | [AUTH.md](AUTH.md) |
| Folders | `/api/v1/folders` | [FOLDERS.md](FOLDERS.md) |
| QR Codes | `/api/v1/qrs` | [QR_CODES.md](QR_CODES.md) |
| Analytics | `/api/v1/analytics` | [ANALYTICS.md](ANALYTICS.md) |
| Resolver | `/r/{slug}/` | [RESOLVER.md](RESOLVER.md) |

## Standard Error Format

All JSON error responses share this structure:

```json
{
  "error": {
    "code": "STRING_ERROR_CODE",
    "message": "Human-readable error summary",
    "details": null
  }
}
```

### Common Error Codes

| HTTP Status | `error.code` | Typical Cause |
|-------------|--------------|---------------|
| `401` | `UNAUTHORIZED` | Missing, invalid, or expired session cookie. |
| `403` | `FORBIDDEN` | Cross-site origin/referer rejected by CSRF guard on state-changing auth, folder, or QR mutations. |
| `404` | `NOT_FOUND` | Resource or route does not exist (or belongs to another user). |
| `405` | `METHOD_NOT_ALLOWED` | Unsupported HTTP method for the route. |
| `409` | `CONFLICT` | Unique constraint conflict (e.g., duplicate folder or QR code name). |
| `413` | `VALIDATION_ERROR` | Uploaded logo file exceeds the 2 MB limit. |
| `422` | `VALIDATION_ERROR` | Invalid query/body payload; `error.details` contains field messages. |
| `500` | `INTERNAL_SERVER_ERROR` | Unhandled server exception. |
