from uuid import uuid4

from sqlalchemy import func, select

from app.models.qr_code import QrCode
from app.models.qr_scans import QrScans


async def test_folder_crud_and_counts(db, auth_client_a):
    create_res = await auth_client_a.post("/api/v1/folders/", json={"name": "Marketing"})
    assert create_res.status_code == 201
    folder = create_res.json()
    assert folder["qr_count"] == 0
    assert folder["total_scans"] == 0
    folder_id = folder["id"]

    qr_1 = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Q1", "destination": "https://example.com/1", "folder_id": folder_id},
        )
    ).json()
    qr_2 = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Q2", "destination": "https://example.com/2", "folder_id": folder_id},
        )
    ).json()
    # Add 2 scans to Q1, 1 scan to Q2 (total 3 scans across 2 QRs)
    db.add_all([QrScans(qr_id=qr_1["id"]), QrScans(qr_id=qr_1["id"]), QrScans(qr_id=qr_2["id"])])
    await db.commit()

    get_res = await auth_client_a.get(f"/api/v1/folders/{folder_id}/")
    assert get_res.status_code == 200
    assert get_res.json()["qr_count"] == 2
    assert get_res.json()["total_scans"] == 3

    list_res = await auth_client_a.get("/api/v1/folders/")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1
    assert list_res.json()["items"][0]["qr_count"] == 2
    assert list_res.json()["items"][0]["total_scans"] == 3

    patch_res = await auth_client_a.patch(
        f"/api/v1/folders/{folder_id}/", json={"name": "Campaigns"}
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "Campaigns"
    assert patch_res.json()["qr_count"] == 2
    assert patch_res.json()["total_scans"] == 3

    del_res = await auth_client_a.delete(f"/api/v1/folders/{folder_id}/")
    assert del_res.status_code == 204
    assert (await auth_client_a.get(f"/api/v1/folders/{folder_id}/")).status_code == 404


async def test_folder_name_validation_and_case_insensitive_unique(auth_client_a):
    assert (await auth_client_a.post("/api/v1/folders/", json={"name": "Menu"})).status_code == 201
    dup = await auth_client_a.post("/api/v1/folders/", json={"name": "menu"})
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CONFLICT"

    for bad_name in ("", "   ", "a" * 101):
        res = await auth_client_a.post("/api/v1/folders/", json={"name": bad_name})
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_deleting_folder_cascades_qrs_and_keeps_root(db, auth_client_a):
    folder_id = (
        await auth_client_a.post("/api/v1/folders/", json={"name": "Temp"})
    ).json()["id"]
    inside_qr = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Inside", "destination": "https://example.com/in", "folder_id": folder_id},
        )
    ).json()
    root_qr = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Root", "destination": "https://example.com/root"},
        )
    ).json()
    db.add(QrScans(qr_id=inside_qr["id"]))
    await db.commit()

    assert (await auth_client_a.delete(f"/api/v1/folders/{folder_id}/")).status_code == 204

    remaining_ids = (await db.execute(select(QrCode.id))).scalars().all()
    assert [str(i) for i in remaining_ids] == [root_qr["id"]]
    assert (await db.execute(select(func.count()).select_from(QrScans))).scalar_one() == 0


async def test_qr_crud_move_bulk_and_unique_names(auth_client_a):
    folder_id = (
        await auth_client_a.post("/api/v1/folders/", json={"name": "Events"})
    ).json()["id"]

    # Root QR + case-insensitive duplicate at root (NULLS NOT DISTINCT)
    create_1 = await auth_client_a.post(
        "/api/v1/qrs/", json={"name": "Poster", "destination": "https://example.com/1"}
    )
    assert create_1.status_code == 201
    qr_1 = create_1.json()
    assert "total_scans" not in qr_1

    dup_root = await auth_client_a.post(
        "/api/v1/qrs/", json={"name": "poster", "destination": "https://example.com/dup"}
    )
    assert dup_root.status_code == 409

    # Update name and destination
    patched = await auth_client_a.patch(
        f"/api/v1/qrs/{qr_1['id']}/",
        json={"name": "Poster v2", "destination": "https://example.com/updated"},
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Poster v2"
    assert patched.json()["destination"] == "https://example.com/updated"

    # Single move into folder
    moved = await auth_client_a.patch(
        f"/api/v1/qrs/move/{qr_1['id']}/", json={"folder_id": folder_id}
    )
    assert moved.status_code == 200
    assert moved.json()["folder_id"] == folder_id

    # Second QR + bulk move back to root
    qr_2 = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Flyer", "destination": "https://example.com/2", "folder_id": folder_id},
        )
    ).json()
    bulk_move = await auth_client_a.patch(
        "/api/v1/qrs/bulk-move/",
        json={"items": [qr_1["id"], qr_2["id"]], "folder_id": None},
    )
    assert bulk_move.status_code == 200
    assert bulk_move.json() == {"moved_count": 2}

    # Bulk delete
    bulk_del = await auth_client_a.post(
        "/api/v1/qrs/bulk-delete/",
        json={"items": [qr_1["id"], qr_2["id"]]},
    )
    assert bulk_del.status_code == 200
    assert bulk_del.json() == {"deleted_count": 2}


async def test_qr_list_filters(auth_client_a, auth_client_b):
    folder_a = (
        await auth_client_a.post("/api/v1/folders/", json={"name": "Folder A"})
    ).json()["id"]
    folder_b = (
        await auth_client_b.post("/api/v1/folders/", json={"name": "Folder B"})
    ).json()["id"]

    qr_in_folder = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Inside", "destination": "https://example.com/in", "folder_id": folder_a},
        )
    ).json()
    qr_root = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Unfiled", "destination": "https://example.com/root"},
        )
    ).json()

    by_folder = await auth_client_a.get(f"/api/v1/qrs/?folder_id={folder_a}")
    assert by_folder.status_code == 200
    assert [i["id"] for i in by_folder.json()["items"]] == [qr_in_folder["id"]]

    root_only = await auth_client_a.get("/api/v1/qrs/?root_only=true")
    assert root_only.status_code == 200
    assert [i["id"] for i in root_only.json()["items"]] == [qr_root["id"]]

    both = await auth_client_a.get(f"/api/v1/qrs/?folder_id={folder_a}&root_only=true")
    assert both.status_code == 422

    foreign = await auth_client_a.get(f"/api/v1/qrs/?folder_id={folder_b}")
    assert foreign.status_code == 404


async def test_qr_search_and_wildcard_escaping(auth_client_a):
    qr_menu = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Cafe Menu", "destination": "https://cafe.example.com/items"},
        )
    ).json()
    qr_discount = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "50%_Off", "destination": "https://shop.example.com/deal"},
        )
    ).json()

    # Matches name (case-insensitive)
    res_name = await auth_client_a.get("/api/v1/qrs/?search=cafe")
    assert [i["id"] for i in res_name.json()["items"]] == [qr_menu["id"]]

    # Matches slug
    res_slug = await auth_client_a.get(f"/api/v1/qrs/?search={qr_menu['slug'].lower()}")
    assert [i["id"] for i in res_slug.json()["items"]] == [qr_menu["id"]]

    # Matches destination
    res_dest = await auth_client_a.get("/api/v1/qrs/?search=shop.example")
    assert [i["id"] for i in res_dest.json()["items"]] == [qr_discount["id"]]

    # Escapes % and _ literally (must NOT match Cafe Menu)
    res_wild = await auth_client_a.get("/api/v1/qrs/", params={"search": "50%_"})
    assert [i["id"] for i in res_wild.json()["items"]] == [qr_discount["id"]]


async def test_bulk_bounds_and_atomicity(auth_client_a, auth_client_b):
    qr_a = (
        await auth_client_a.post(
            "/api/v1/qrs/", json={"name": "Mine", "destination": "https://example.com/a"}
        )
    ).json()
    qr_b = (
        await auth_client_b.post(
            "/api/v1/qrs/", json={"name": "Theirs", "destination": "https://example.com/b"}
        )
    ).json()
    folder_a = (
        await auth_client_a.post("/api/v1/folders/", json={"name": "Target"})
    ).json()["id"]

    # 0 and 101 items rejected
    for items in ([], [str(uuid4()) for _ in range(101)]):
        assert (
            await auth_client_a.post("/api/v1/qrs/bulk-delete/", json={"items": items})
        ).status_code == 422
        assert (
            await auth_client_a.patch(
                "/api/v1/qrs/bulk-move/", json={"items": items, "folder_id": None}
            )
        ).status_code == 422

    # Mixed ownership batch fails atomically (nothing deleted or moved)
    assert (
        await auth_client_a.post(
            "/api/v1/qrs/bulk-delete/", json={"items": [qr_a["id"], qr_b["id"]]}
        )
    ).status_code == 404
    assert (
        await auth_client_a.patch(
            "/api/v1/qrs/bulk-move/",
            json={"items": [qr_a["id"], qr_b["id"]], "folder_id": folder_a},
        )
    ).status_code == 404

    check = await auth_client_a.get(f"/api/v1/qrs/{qr_a['id']}/")
    assert check.status_code == 200
    assert check.json()["folder_id"] is None


async def test_idor_user_b_cannot_access_user_a_resources(auth_client_a, auth_client_b):
    folder_a = (
        await auth_client_a.post("/api/v1/folders/", json={"name": "Secret Folder"})
    ).json()["id"]
    qr_a = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Secret QR", "destination": "https://example.com/secret", "folder_id": folder_a},
        )
    ).json()["id"]

    assert (await auth_client_b.get(f"/api/v1/folders/{folder_a}/")).status_code == 404
    assert (
        await auth_client_b.patch(f"/api/v1/folders/{folder_a}/", json={"name": "Hacked"})
    ).status_code == 404
    assert (await auth_client_b.delete(f"/api/v1/folders/{folder_a}/")).status_code == 404

    assert (await auth_client_b.get(f"/api/v1/qrs/{qr_a}/")).status_code == 404
    assert (
        await auth_client_b.patch(f"/api/v1/qrs/{qr_a}/", json={"name": "Hacked"})
    ).status_code == 404
    assert (await auth_client_b.delete(f"/api/v1/qrs/{qr_a}/")).status_code == 404
    assert (
        await auth_client_b.patch(f"/api/v1/qrs/move/{qr_a}/", json={"folder_id": None})
    ).status_code == 404
    assert (await auth_client_b.get(f"/api/v1/analytics/{qr_a}/")).status_code == 404
