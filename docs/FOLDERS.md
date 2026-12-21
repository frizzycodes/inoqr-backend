# Folders API

**Base Path:** `/api/v1/folders`

All folder endpoints require authentication (`401 UNAUTHORIZED` when unauthenticated) and scope access strictly to the authenticated user's folders. Mutating endpoints (`POST`, `PATCH`, `DELETE`) enforce the CSRF origin check (`403 FORBIDDEN` on mismatched `Origin`/`Referer`).

---

## Endpoints

| Method | Path | Status | Description |
|--------|------|--------|-------------|
| `POST` | `/api/v1/folders/` | `201` | Create a new folder. |
| `GET` | `/api/v1/folders/` | `200` | List user's folders (paginated). |
| `GET` | `/api/v1/folders/{folder_id}/` | `200` | Retrieve a single folder. |
| `PATCH` | `/api/v1/folders/{folder_id}/` | `200` | Rename a folder. |
| `DELETE` | `/api/v1/folders/{folder_id}/` | `204` | Delete a folder and all QR codes inside it. |

---

## Folder Object

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": "123e4567-e89b-12d3-a456-426614174000",
  "name": "Marketing",
  "qr_count": 3,
  "total_scans": 42,
  "created_at": "2026-12-14T10:00:00Z",
  "updated_at": "2026-12-14T10:00:00Z"
}
```

- `qr_count` is the number of QR codes in the folder.
- `total_scans` is the all-time scan count across all QR codes in the folder.

---

## 1. Create Folder

### `POST /api/v1/folders/`

**Request Body:**

```json
{
  "name": "Marketing"
}
```

- Leading/trailing whitespace is trimmed.
- Name must be `1–100` characters.
- Folder names are unique per user (case-insensitive).

**Responses:**
- `201 Created` — Folder object (`qr_count: 0`, `total_scans: 0`).
- `409 CONFLICT` — Folder with the same name already exists for this user (case-insensitive).
- `422 VALIDATION_ERROR` — Name is missing, empty, whitespace-only, or exceeds 100 characters.

---

## 2. List Folders

### `GET /api/v1/folders/`

| Query Param | Type | Default | Constraints |
|-------------|------|---------|-------------|
| `page` | `integer` | `1` | `>= 1` |
| `page_size` | `integer` | `10` | `1–100` |

Ordered by `created_at` descending.

**Response (`200 OK`):**

```json
{
  "items": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "user_id": "123e4567-e89b-12d3-a456-426614174000",
      "name": "Marketing",
      "qr_count": 3,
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

## 3. Get Folder

### `GET /api/v1/folders/{folder_id}/`

**Responses:**
- `200 OK` — Folder object.
- `404 NOT_FOUND` — Folder does not exist or belongs to another user.

---

## 4. Update Folder

### `PATCH /api/v1/folders/{folder_id}/`

**Request Body:**

```json
{
  "name": "Events"
}
```

- `name` is optional; omitting it (`{}`) returns the unchanged folder.
- Passing `null`, `""`, whitespace-only, or a string exceeding 100 characters returns `422 VALIDATION_ERROR`.

**Responses:**
- `200 OK` — Updated folder object (`updated_at` refreshed on rename).
- `404 NOT_FOUND` — Folder does not exist or belongs to another user.
- `409 CONFLICT` — Another folder owned by this user already uses that name (case-insensitive).
- `422 VALIDATION_ERROR` — Invalid `name`.

---

## 5. Delete Folder

### `DELETE /api/v1/folders/{folder_id}/`

Deletes the folder and cascades deletion to all QR codes inside it (and their scan history). Root QR codes (`folder_id: null`) are unaffected.

**Responses:**
- `204 No Content`
- `404 NOT_FOUND` — Folder does not exist or belongs to another user.
