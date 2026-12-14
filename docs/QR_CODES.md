# QR Codes API

**Base Path:** `/api/v1/qrs`

All QR code endpoints require authentication (`401 UNAUTHORIZED` when unauthenticated) and scope access strictly to the authenticated user's resources.

---

## Endpoints

| Method | Path | Status | Description |
|--------|------|--------|-------------|
| `POST` | `/api/v1/qrs/` | `201` | Create a dynamic QR code. |
| `GET` | `/api/v1/qrs/` | `200` | List QR codes with total scan counts. |
| `GET` | `/api/v1/qrs/{qr_id}/` | `200` | Retrieve a single QR code's metadata. |
| `PATCH` | `/api/v1/qrs/{qr_id}/` | `200` | Update destination URL or folder assignment. |
| `DELETE` | `/api/v1/qrs/{qr_id}/` | `204` | Delete a QR code and its scan history. |

---

## 1. Create QR Code

### `POST /api/v1/qrs/`

**Request Body:**

```json
{
  "destination": "https://inovuslabs.org/events",
  "folder_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `destination` | `HttpUrl` | Yes | Valid `http://` or `https://` URL. |
| `folder_id` | `UUID \| null` | No | Optional folder owned by the user (defaults to `null`). |

**Response (`201 Created`):**

```json
{
  "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "folder_id": "550e8400-e29b-41d4-a716-446655440000",
  "slug": "aB3xK9mQ",
  "destination": "https://inovuslabs.org/events",
  "resolver_url": "http://127.0.0.1:8000/r/aB3xK9mQ/",
  "created_at": "2026-12-14T10:00:00Z",
  "updated_at": "2026-12-14T10:00:00Z"
}
```

**Error Responses:**
- `404 NOT_FOUND` — `folder_id` does not exist or belongs to another user.
- `422 VALIDATION_ERROR` — Invalid destination URL or UUID.

---

## 2. List QR Codes

### `GET /api/v1/qrs/`

| Query Param | Type | Default | Constraints |
|-------------|------|---------|-------------|
| `page` | `integer` | `1` | `>= 1` |
| `page_size` | `integer` | `10` | `1–100` |
| `folder_id` | `UUID \| null` | `null` | Optional filter by folder ID. |

Ordered by `created_at` descending. Each item includes `total_scans` (all-time scan count).

**Response (`200 OK`):**

```json
{
  "items": [
    {
      "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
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
  "destination": "https://inovuslabs.org/new-target",
  "folder_id": null
}
```

- Both fields are optional.
- Omitting `folder_id` preserves the existing folder; passing `"folder_id": null` unassigns the QR code from its folder.
- Passing `"destination": null` is rejected with `422 VALIDATION_ERROR`.

**Responses:**
- `200 OK` — Updated QR code object (`total_scans` omitted).
- `404 NOT_FOUND` — QR code or non-null `folder_id` does not exist or belongs to another user.
- `422 VALIDATION_ERROR` — Invalid or explicit `null` `destination`.

---

## 5. Delete QR Code

### `DELETE /api/v1/qrs/{qr_id}/`

Deletes the QR code and cascades its `qr_scans` records.

**Responses:**
- `204 No Content`
- `404 NOT_FOUND` — QR code does not exist or belongs to another user.
