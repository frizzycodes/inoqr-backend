# Analytics API

**Base Path:** `/api/v1/analytics`

Provides privacy-preserving, time-bucketed scan analytics per QR code. Only scan timestamps (`qr_id`, `scanned_at`) are stored — no IP addresses, user agents, or visitor identifiers are collected.

---

## Get QR Code Analytics

### `GET /api/v1/analytics/{qr_id}/`

**Auth:** Required (`401 UNAUTHORIZED` when unauthenticated).

| Parameter | Location | Type | Default | Constraints | Description |
|-----------|----------|------|---------|-------------|-------------|
| `qr_id` | Path | `UUID` | Required | Valid UUID | Target QR code ID owned by the user. |
| `days` | Query | `integer` | `30` | `1–365` | Number of UTC calendar days to include (today + preceding `days - 1` days). |

### Behavior

- Buckets are grouped by **UTC date** (`YYYY-MM-DD`) and ordered newest-first.
- `daily_scans` includes only days that had at least 1 scan (returns `[]` when there are no scans in the window).
- `total_scans` is the total number of scans within the requested `period_days` window.

### Responses

**`200 OK` (with scans):**

```json
{
  "qr_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "total_scans": 14,
  "period_days": 30,
  "daily_scans": [
    { "date": "2026-12-14", "count": 9 },
    { "date": "2026-12-12", "count": 5 }
  ]
}
```

**`200 OK` (valid QR code with 0 scans in window):**

```json
{
  "qr_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "total_scans": 0,
  "period_days": 30,
  "daily_scans": []
}
```

**`404 NOT_FOUND`:** QR code does not exist or belongs to another user.
