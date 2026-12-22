# QR Codes API

**Base Path:** `/api/v1/qrs`

All QR code endpoints require authentication (`401 UNAUTHORIZED` when unauthenticated) and scope access strictly to the authenticated user's resources. Mutating endpoints (`POST`, `PATCH`, `DELETE`) enforce the CSRF origin check (`403 FORBIDDEN` on mismatched `Origin`/`Referer`).

---

## Endpoints

| Method | Path | Status | Description |
|--------|------|--------|-------------|
| `POST` | `/api/v1/qrs/` | `201` | Create a dynamic QR code. |
| `GET` | `/api/v1/qrs/` | `200` | List QR codes with total scan counts. |
| `GET` | `/api/v1/qrs/{qr_id}/` | `200` | Retrieve a single QR code's metadata. |
| `PATCH` | `/api/v1/qrs/{qr_id}/` | `200` | Update QR code name or destination URL. |
| `DELETE` | `/api/v1/qrs/{qr_id}/` | `204` | Delete a QR code and its scan history. |
| `POST` | `/api/v1/qrs/bulk-delete/` | `200` | Delete multiple QR codes atomically. |
| `PATCH` | `/api/v1/qrs/move/{qr_id}/` | `200` | Move a QR code to a folder or root. |
| `PATCH` | `/api/v1/qrs/bulk-move/` | `200` | Move multiple QR codes to a folder or root. |
| `POST` | `/api/v1/qrs/logo/` | `201` | Upload a custom QR center logo (PNG/JPEG/WebP, max 2 MB) to object storage. |
| `GET` | `/api/v1/qrs/logo/{filename}` | `200` | Publicly serve an uploaded QR center logo (immutable cache). |

---

## 1. Create QR Code

### `POST /api/v1/qrs/`

**Request Body:**

```json
{
  "name": "Events QR",
  "destination": "https://inovuslabs.org/events",
  "folder_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | `string` | Yes | QR code display name (`1–100` chars, trimmed; unique per user per folder including root, case-insensitive). |
| `destination` | `HttpUrl` | Yes | Valid `http://` or `https://` URL. |
| `folder_id` | `UUID \| null` | No | Optional folder owned by the user (defaults to `null`). |
| `design` | `QrDesign \| null` | No | Optional QR styling JSON mirroring frontend `QRCustomization` (defaults to `null`). Uses `logoUrl` (`http`/`https`) for custom uploaded logos — base64 `uploadedLogo` is rejected. |

**Response (`201 Created`):**

```json
{
  "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "name": "Events QR",
  "folder_id": "550e8400-e29b-41d4-a716-446655440000",
  "slug": "aB3xK9mQ",
  "destination": "https://inovuslabs.org/events",
  "resolver_url": "http://127.0.0.1:8000/r/aB3xK9mQ/",
  "design": null,
  "created_at": "2026-12-14T10:00:00Z",
  "updated_at": "2026-12-14T10:00:00Z"
}
```

**Error Responses:**
- `404 NOT_FOUND` — `folder_id` does not exist or belongs to another user.
- `409 CONFLICT` — QR code with this name already exists in this folder or root (case-insensitive).
- `422 VALIDATION_ERROR` — Empty/whitespace-only `name`, `name` exceeding 100 characters, invalid destination URL, or invalid UUID.

---

## 2. List QR Codes

### `GET /api/v1/qrs/`

| Query Param | Type | Default | Constraints |
|-------------|------|---------|-------------|
| `page` | `integer` | `1` | `>= 1` |
| `page_size` | `integer` | `10` | `1–100` |
| `folder_id` | `UUID \| null` | `null` | Optional filter by folder ID. |
| `root_only` | `boolean` | `false` | When `true`, returns only unfiled/root QR codes (`folder_id: null`). Cannot be combined with `folder_id` (`422`). |
| `search` | `string \| null` | `null` | Optional case-insensitive substring match against `name`, `slug`, or `destination` (max 100 chars). |

Ordered by `created_at` descending. Each item includes `total_scans` (all-time scan count).

**Error Responses:**
- `404 NOT_FOUND` — `folder_id` does not exist or belongs to another user.
- `422 VALIDATION_ERROR` — Both `folder_id` and `root_only=true` supplied, or invalid query parameters.

**Response (`200 OK`):**

```json
{
  "items": [
    {
      "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
      "name": "Events QR",
      "folder_id": null,
      "slug": "aB3xK9mQ",
      "destination": "https://inovuslabs.org/events",
      "resolver_url": "http://127.0.0.1:8000/r/aB3xK9mQ/",
      "total_scans": 42,
      "created_at": "2026-12-14T10:00:00Z",
      "updated_at": "2026-12-14T10:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 10
}
```

---

## 3. Get QR Code

### `GET /api/v1/qrs/{qr_id}/`

Returns QR code metadata (without `total_scans`; use [ANALYTICS.md](ANALYTICS.md) for scan analytics).

**Responses:**
- `200 OK` — QR code object (`total_scans` omitted).
- `404 NOT_FOUND` — QR code does not exist or belongs to another user.

---

## 4. Update QR Code

### `PATCH /api/v1/qrs/{qr_id}/`

**Request Body:**

```json
{
  "name": "Updated Events QR",
  "destination": "https://inovuslabs.org/new-target"
}
```

- Both fields are optional; omitting both (`{}`) returns the unchanged QR code.
- `name` is trimmed (`1–100` chars); passing `null`, `""`, whitespace-only, or >100 characters returns `422 VALIDATION_ERROR`.
- Passing `"destination": null` is rejected with `422 VALIDATION_ERROR`.
- `design` is optional; omitting it leaves the saved design unchanged, passing an object replaces it, and passing `"design": null` clears it back to `null`.

**Responses:**
- `200 OK` — Updated QR code object (`total_scans` omitted).
- `404 NOT_FOUND` — QR code does not exist or belongs to another user.
- `409 CONFLICT` — QR code with this name already exists in this folder or root (case-insensitive).
- `422 VALIDATION_ERROR` — Invalid, empty/whitespace-only, or >100-char `name`, or explicit `null` `name`/`destination`.

---

## 5. Delete QR Code

### `DELETE /api/v1/qrs/{qr_id}/`

Deletes the QR code and cascades its `qr_scans` records.

**Responses:**
- `204 No Content`
- `404 NOT_FOUND` — QR code does not exist or belongs to another user.

---

## 6. Bulk Delete QR Codes

### `POST /api/v1/qrs/bulk-delete/`

Deletes `1–100` owned QR codes atomically (cascading their `qr_scans`). Duplicate IDs in `items` are deduplicated. If any ID does not exist or belongs to another user, nothing is deleted.

**Request Body:**

```json
{
  "items": [
    "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed"
  ]
}
```

**Responses:**
- `200 OK` — `{"deleted_count": 2}`
- `404 NOT_FOUND` — One or more QR codes not found (or belong to another user).
- `422 VALIDATION_ERROR` — Empty `items`, more than 100 items, or invalid UUID.

---

## 7. Move QR Code

### `PATCH /api/v1/qrs/move/{qr_id}/`

Moves a single QR code into a target folder or to root (`"folder_id": null`).

**Request Body:**

```json
{
  "folder_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

- `folder_id` is **required** (pass `null` explicitly to move to root).

**Responses:**
- `200 OK` — Updated QR code object (`total_scans` omitted).
- `404 NOT_FOUND` — QR code or non-null `folder_id` does not exist or belongs to another user.
- `409 CONFLICT` — A QR code with this name already exists in the destination folder or root (case-insensitive).
- `422 VALIDATION_ERROR` — Missing `folder_id` key or invalid UUID.

---

## 8. Bulk Move QR Codes

### `PATCH /api/v1/qrs/bulk-move/`

Moves `1–100` owned QR codes atomically into a target folder or to root (`"folder_id": null`). Duplicate IDs in `items` are deduplicated.

**Request Body:**

```json
{
  "items": [
    "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed"
  ],
  "folder_id": null
}
```

- `folder_id` is **required** (pass `null` explicitly to move to root).

**Responses:**
- `200 OK` — `{"moved_count": 2}`
- `404 NOT_FOUND` — One or more QR codes or non-null `folder_id` not found (or belong to another user).
- `409 CONFLICT` — One or more QR codes share a name that already exists in the destination or collide with each other (case-insensitive).
- `422 VALIDATION_ERROR` — Empty `items`, more than 100 items, missing `folder_id` key, or invalid UUID.

---

## 9. Upload QR Logo

### `POST /api/v1/qrs/logo/`

Accepts `multipart/form-data` with field `file` (`image/png`, `image/jpeg`, or `image/webp`, max 2 MB). Verifies real image magic bytes, stores it in the S3-compatible object storage bucket under a random UUID filename, and returns the URL to embed in `design.logoUrl` (with `logoType: "upload"`).

**Response (`201 Created`):**

```json
{
  "logo_url": "http://127.0.0.1:8000/api/v1/qrs/logo/a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4.png"
}
```

**Error Responses:**
- `413 CONTENT_TOO_LARGE` — File exceeds 2 MB.
- `422 VALIDATION_ERROR` — Unsupported MIME type, empty file, or file bytes do not match declared type.

---

## 10. Serve QR Logo

### `GET /api/v1/qrs/logo/{filename}`

**Auth:** Public / None.

Validates `filename` strictly against `^[a-f0-9]{32}\.(png|jpg|webp)$`, streams the image from object storage with `Cache-Control: public, max-age=31536000, immutable`.

**Responses:**
- `200 OK` — Raw image bytes with matching `Content-Type`.
- `404 NOT_FOUND` — Invalid filename or object not found.
