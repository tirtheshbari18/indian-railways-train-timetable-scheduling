from pathlib import Path


def _login(client, email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_rbac_permissions_and_auth(client):
    # Unauthenticated access rejected
    assert client.get("/api/v1/versions").status_code == 401

    reviewer_token = _login(client, "reviewer@railplan.demo", "Reviewer@123")
    planner_token = _login(client, "planner@railplan.demo", "Planner@123")
    admin_token = _login(client, "admin@railplan.demo", "Admin@123")

    # Reviewer cannot create stations or mutate schedules
    res_stn = client.post(
        "/api/v1/stations",
        headers={"Authorization": f"Bearer {reviewer_token}"},
        json={"code": "SIM-Z", "name": "Blocked Station", "platform_count": 2},
    )
    assert res_stn.status_code == 403

    # Planner cannot create users
    res_user = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {planner_token}"},
        json={"email": "new@railplan.demo", "full_name": "New User", "password": "User@123", "role": "reviewer"},
    )
    assert res_user.status_code == 403

    # Admin can list users
    res_list = client.get("/api/v1/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_list.status_code == 200
    assert len(res_list.json()) >= 3


def test_version_compare_validation_and_exports(client):
    admin_token = _login(client, "admin@railplan.demo", "Admin@123")
    headers = {"Authorization": f"Bearer {admin_token}"}

    versions = client.get("/api/v1/versions", headers=headers).json()
    by_code = {v["version_code"]: v for v in versions}
    v1 = by_code["TT-2026-BASE"]
    v2 = by_code["TT-2026-DRAFT-V2"]

    # Compare base vs draft v2
    cmp_res = client.get(f"/api/v1/versions/compare?base_id={v1['id']}&target_id={v2['id']}", headers=headers)
    assert cmp_res.status_code == 200
    cmp_data = cmp_res.json()
    assert cmp_data["added_trains"] == 1
    assert cmp_data["modified_trains"] == 1

    # Validate v2 (contains intentional planning warnings)
    val_res = client.get(f"/api/v1/versions/{v2['id']}/validate", headers=headers)
    assert val_res.status_code == 200
    val_data = val_res.json()
    assert val_data["warning_count"] >= 2
    assert "PLANNING CHECK ONLY" in val_data["disclaimer"]

    # CSV export
    csv_res = client.get(f"/api/v1/versions/{v1['id']}/export/csv", headers=headers)
    assert csv_res.status_code == 200
    assert "train_number,train_name" in csv_res.text
    assert "90101" in csv_res.text

    # PDF export
    pdf_res = client.get(f"/api/v1/versions/{v1['id']}/export/pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"


def test_clone_bulk_import_and_review_workflow(client):
    planner_token = _login(client, "planner@railplan.demo", "Planner@123")
    reviewer_token = _login(client, "reviewer@railplan.demo", "Reviewer@123")
    planner_headers = {"Authorization": f"Bearer {planner_token}"}
    reviewer_headers = {"Authorization": f"Bearer {reviewer_token}"}

    versions = client.get("/api/v1/versions", headers=planner_headers).json()
    base_v = next(v for v in versions if v["version_code"] == "TT-2026-BASE")

    # Clone to a new draft
    clone_res = client.post(
        "/api/v1/versions",
        headers=planner_headers,
        json={
            "version_code": "TT-2026-IMPORT-TEST",
            "title": "Import & Review Flow Test",
            "clone_from_version_id": base_v["id"],
        },
    )
    assert clone_res.status_code == 201
    draft = clone_res.json()
    assert draft["status"] == "draft"

    # Dry-run CSV import
    sample_csv = Path(__file__).resolve().parents[1] / "sample_data" / "sample_timetable_import.csv"
    with sample_csv.open("rb") as fh:
        dry_res = client.post(
            f"/api/v1/versions/{draft['id']}/import",
            headers=planner_headers,
            data={"fmt": "csv", "dry_run": "true"},
            files={"file": ("sample.csv", fh, "text/csv")},
        )
    assert dry_res.status_code == 200
    assert dry_res.json()["imported_trains"] == 1
    assert dry_res.json()["errors"] == []

    # Actual commit CSV import
    with sample_csv.open("rb") as fh:
        commit_res = client.post(
            f"/api/v1/versions/{draft['id']}/import",
            headers=planner_headers,
            data={"fmt": "csv", "dry_run": "false"},
            files={"file": ("sample.csv", fh, "text/csv")},
        )
    assert commit_res.status_code == 200
    assert commit_res.json()["dry_run"] is False

    # Planner submits for review
    sub_res = client.post(
        f"/api/v1/versions/{draft['id']}/status",
        headers=planner_headers,
        json={"status": "in_review", "review_notes": "Ready for study review"},
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["status"] == "in_review"

    # Reviewer approves to published
    pub_res = client.post(
        f"/api/v1/versions/{draft['id']}/status",
        headers=reviewer_headers,
        json={"status": "published", "review_notes": "Approved for planning study"},
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"

    # Audit log captures history
    audit_res = client.get(f"/api/v1/audit-logs?version_id={draft['id']}", headers=reviewer_headers)
    assert audit_res.status_code == 200
    actions = {a["action"] for a in audit_res.json()}
    assert {"clone", "import", "status_change"}.issubset(actions)


def test_master_bulk_import_stations_and_trains_with_provenance(client):
    planner_token = _login(client, "planner@railplan.demo", "Planner@123")
    headers = {"Authorization": f"Bearer {planner_token}"}

    sample_stns = Path(__file__).resolve().parents[1] / "sample_data" / "sample_stations_import.csv"
    with sample_stns.open("rb") as fh:
        res_dry = client.post(
            "/api/v1/stations/import",
            headers=headers,
            data={"fmt": "csv", "dry_run": "true", "provenance": "USER_IMPORTED_OGD_TEST"},
            files={"file": ("stations.csv", fh, "text/csv")},
        )
    assert res_dry.status_code == 200
    assert res_dry.json()["created_count"] == 2
    assert res_dry.json()["errors"] == []

    with sample_stns.open("rb") as fh:
        res_commit = client.post(
            "/api/v1/stations/import",
            headers=headers,
            data={"fmt": "csv", "dry_run": "false", "provenance": "USER_IMPORTED_OGD_TEST"},
            files={"file": ("stations.csv", fh, "text/csv")},
        )
    assert res_commit.status_code == 200
    assert res_commit.json()["created_count"] == 2

    sample_trains = Path(__file__).resolve().parents[1] / "sample_data" / "sample_trains_import.csv"
    with sample_trains.open("rb") as fh:
        res_tr = client.post(
            "/api/v1/trains/import",
            headers=headers,
            data={"fmt": "csv", "dry_run": "false", "provenance": "USER_IMPORTED_OGD_TEST"},
            files={"file": ("trains.csv", fh, "text/csv")},
        )
    assert res_tr.status_code == 200
    assert res_tr.json()["created_count"] == 2
    assert res_tr.json()["errors"] == []

    # Check coordinates persisted on imported stations
    stations = client.get("/api/v1/stations", headers=headers).json()
    imported_stn = next(s for s in stations if s["code"] == "STN-01")
    assert imported_stn["platform_count"] == 4
    assert imported_stn["latitude"] == 28.6419
