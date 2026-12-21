# Authentication API

**Base Path:** `/api/v1/auth`

InoQR authenticates users via OAuth 2.0 (Google OIDC and GitHub) with PKCE (`S256`) and issues an opaque 32-byte random session token stored server-side as a SHA-256 hash. Accounts are partitioned by `(provider, provider_user_id)` and `(provider, email)` without cross-provider linking.

---

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/api/v1/auth/login/google/` | Public | Redirects to Google OAuth consent screen. |
| `GET` | `/api/v1/auth/google/callback/` | Public | Completes Google login and sets session cookie. |
| `GET` | `/api/v1/auth/login/github/` | Public | Redirects to GitHub OAuth consent screen. |
| `GET` | `/api/v1/auth/github/callback/` | Public | Completes GitHub login and sets session cookie. |
| `GET` | `/api/v1/auth/me/` | Cookie | Returns the authenticated user's profile. |
| `POST` | `/api/v1/auth/logout/` | Optional Cookie | Invalidates current session and clears cookie. |
| `DELETE` | `/api/v1/auth/account/` | Cookie | Deletes user account, data, and active sessions. |

---

## 1. Initiate OAuth Login

### `GET /api/v1/auth/login/google/`
### `GET /api/v1/auth/login/github/`

| Query Param | Type | Default | Behavior |
|-------------|------|---------|----------|
| `return_to` | `string` | `"/"` | Relative frontend path stored in the temporary OAuth cookie. Must start with `/` and not `//`; invalid values silently fall back to `"/"`. |

- **Google:** Requests scopes `openid email profile` with PKCE (`S256`).
- **GitHub:** Requests scope `user:email` with PKCE (`S256`).
- **Response:** `302 Found` redirecting to the provider authorization URL.

---

## 2. OAuth Callbacks

### `GET /api/v1/auth/google/callback/`
### `GET /api/v1/auth/github/callback/`

Exchanges the provider authorization `code` (verifying `state` and PKCE), provisions or looks up the user, creates a 7-day session, and redirects to the frontend.

- **GitHub email rule:** Requires a primary verified email from `GET /user/emails`; otherwise fails authentication. If `name` is blank on GitHub, it falls back to `login` (and then `"InoQR User"`). On Google, blank `name` falls back to `"InoQR User"`.
- **Success Response:** `302 Found` to `{FRONTEND_URL}{return_to}` with cookie:
  - Name: `__Host-inoqr_session_id` (`inoqr_session_id` when `DEBUG=True`)
  - Flags: `HttpOnly; Secure; SameSite=none; Path=/; Max-Age=604800` (when `DEBUG=True`: `HttpOnly; SameSite=lax; Path=/; Max-Age=604800`)
- **Failure Redirects (`302 Found`):**
  - `{FRONTEND_URL}/?error=authentication_failed` — State mismatch, OAuth error, database integrity conflict, or missing primary verified GitHub email.
  - `{FRONTEND_URL}/?error=server_error` — Provider API HTTP error, database failure, or unexpected server error.

---

## 3. Get Current User

### `GET /api/v1/auth/me/`

**Auth:** Required (`401 UNAUTHORIZED` if missing or invalid/expired).

**Response (`200 OK`):**

```json
{
  "name": "Jane Doe",
  "email": "jane.doe@example.com",
  "image_url": "https://lh3.googleusercontent.com/a/...",
  "provider": "google"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `name` | `string` | Display name from provider profile. |
| `email` | `string` | Account email address. |
| `image_url` | `string \| null` | Avatar URL, or `null` if unavailable. |
| `provider` | `string` | `"google"` or `"github"`. |

---

## 4. Logout

### `POST /api/v1/auth/logout/`

**Auth:** Reads `__Host-inoqr_session_id` if present (idempotent if missing or already expired). Protected by CSRF origin check (`403 FORBIDDEN` on mismatched `Origin`/`Referer`).

Deletes the matching session record, clears the session cookie (`Max-Age=0; Path=/; HttpOnly`, matching the active `Secure`/`SameSite` flags), and responds with `200 OK`:

```json
{
  "message": "Logged out successfully"
}
```

---

## 5. Delete Account

### `DELETE /api/v1/auth/account/`

**Auth:** Required (`401 UNAUTHORIZED` JSON error if unauthenticated). Protected by CSRF origin check (`403 FORBIDDEN` on mismatched `Origin`/`Referer`).

Permanently deletes the user (cascading all sessions, folders, QR codes, and scan records), clears the session cookie, and responds with `200 OK`:

```json
{
  "message": "Account deleted successfully"
}
```
