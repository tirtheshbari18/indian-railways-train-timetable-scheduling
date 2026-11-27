from datetime import date


def _login(client, email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_zones_categories_and_coverage_seeded(client):
    token = _login(client, "reviewer@railplan.demo", "Reviewer@123")
    headers = {"Authorization": f"Bearer {token}"}

    zones = client.get("/api/v1/zones", headers=headers).json()
    zone_codes = {z["code"] for z in zones}
    assert {"CR", "WR", "NR", "SR", "ER", "MRK", "KRCL"}.issubset(zone_codes)
    assert len(zones) >= 18

    cats = client.get("/api/v1/categories", headers=headers).json()
    cat_codes = {c["code"] for c in cats}
    assert {"SF", "RAJ", "VB", "EMU", "MEMU", "DEMU", "FEST_SPL"}.issubset(cat_codes)

    cov = client.get("/api/v1/coverage", headers=headers).json()
    assert cov["total_trains_imported"] >= 4
    assert cov["total_stations_imported"] >= 5
    assert cov["total_zones_loaded"] >= 18

    sources = client.get("/api/v1/data-sources", headers=headers).json()
    assert any("OpenRailwayMap" in s["name"] for s in sources)


def test_between_stations_direction_stopping_and_overnight_weekday(client):
    planner_token = _login(client, "planner@railplan.demo", "Planner@123")
    headers = {"Authorization": f"Bearer {planner_token}"}

    # Train 90205 runs Mon, Wed, Fri, Sun (1010101) departing SIM-A 22:30 (Day 0), reaching SIM-C 00:25 (+1d)
    # Boarding at SIM-C on Tuesday (2026-02-03, weekday=1) corresponds to Monday origin departure (weekday=0)!
    res = client.get(
        "/api/v1/search/between-stations?from_code=SIM-C&to_code=SIM-E&journey_date=2026-02-03",
        headers=headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    found_nos = {r["train_number"] for r in data["results"]}
    assert "90205" in found_nos
    assert "90101" in found_nos  # Daily

    # Reverse direction SIM-E -> SIM-C should NOT return 90101 or 90205
    rev = client.get(
        "/api/v1/search/between-stations?from_code=SIM-E&to_code=SIM-C&journey_date=2026-02-03",
        headers=headers,
    )
    assert rev.status_code == 200
    rev_nos = {r["train_number"] for r in rev.json()["results"]}
    assert "90101" not in rev_nos
    assert "90205" not in rev_nos
    assert "90102" in rev_nos


def test_station_platforms_distances_operations_and_live_adapter(client):
    admin_token = _login(client, "admin@railplan.demo", "Admin@123")
    headers = {"Authorization": f"Bearer {admin_token}"}

    stns = client.get("/api/v1/stations", headers=headers).json()
    sim_a = next(s for s in stns if s["code"] == "SIM-A")
    sim_b = next(s for s in stns if s["code"] == "SIM-B")

    detail = client.get(f"/api/v1/stations/{sim_a['id']}/detail", headers=headers).json()
    assert detail["platform_count"] == 6
    assert len(detail["platforms"]) >= 1

    # Add verified platform entry
    pf_res = client.post(
        f"/api/v1/stations/{sim_a['id']}/platforms",
        headers=headers,
        json={
            "platform_label": "PF-4",
            "platform_type": "main",
            "length_meters": 650,
            "electrified": True,
            "verification_status": "verified",
            "provenance": "USER_VERIFIED_TEST",
        },
    )
    assert pf_res.status_code == 201

    # Add railway chainage distance
    dist_res = client.post(
        "/api/v1/distances",
        headers=headers,
        json={
            "from_station_id": sim_a["id"],
            "to_station_id": sim_b["id"],
            "line_identifier": "ALT-CHORD",
            "distance_km": 81.4,
            "is_route_reversal": False,
            "source_name": "USER_TEST_CHAINAGE",
        },
    )
    assert dist_res.status_code == 201

    # Analyze timetable-derived operational possibilities on Draft V2
    vers = client.get("/api/v1/versions", headers=headers).json()
    v2 = next(v for v in vers if v["version_code"] == "TT-2026-DRAFT-V2")
    ops_res = client.post(f"/api/v1/operations/analyze/{v2['id']}", headers=headers)
    assert ops_res.status_code == 200
    events = ops_res.json()
    assert len(events) >= 1
    assert all(e["verification_status"] == "timetable_derived_possibility" for e in events)

    # Live status returns honest unconfigured adapter status (never simulated GPS)
    live_res = client.get(f"/api/v1/live-status/90101?journey_date={date.today().isoformat()}", headers=headers)
    assert live_res.status_code == 200
    live = live_res.json()
    assert live["is_live_verified"] is False
    assert live["running_status"] == "LIVE_PROVIDER_NOT_CONFIGURED"
