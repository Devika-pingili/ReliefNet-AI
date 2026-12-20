
import os
import sqlite3
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient


# ==================================================
# TEST DATABASE CONFIGURATION
# ==================================================

_test_directory = tempfile.TemporaryDirectory(
    prefix="reliefnet-tests-"
)

TEST_DB_PATH = Path(_test_directory.name) / "test_reliefnet.db"

# Must be set before importing main.py
os.environ["RELIEFNET_DB_PATH"] = str(TEST_DB_PATH)

import main


# ==================================================
# TEST CLIENT AND DATABASE RESET
# ==================================================

@pytest.fixture
def client():
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def reset_database():

    conn = sqlite3.connect(main.DB_PATH)

    try:
        conn.execute("PRAGMA foreign_keys = ON")

        conn.execute("DROP TABLE IF EXISTS deliveries")
        conn.execute("DROP TABLE IF EXISTS volunteers")
        conn.execute("DROP TABLE IF EXISTS shelter_requests")
        conn.execute("DROP TABLE IF EXISTS inventory")
        conn.execute("DROP TABLE IF EXISTS collection_points")

        conn.commit()

    finally:
        conn.close()

    main.initialize_database()

    yield


# ==================================================
# HELPER FUNCTION
# ==================================================

def create_request(client, **overrides):

    data = {
        "shelter": "Test Emergency Shelter",
        "item": "Blankets",
        "quantity": 20,
        "urgency": "Critical",
        "latitude": 17.385,
        "longitude": 78.486
    }

    data.update(overrides)

    return client.post("/requests", json=data)


# ==================================================
# BASIC API TESTS
# ==================================================

def test_home_endpoint(client):

    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == "ReliefNet AI API is running"


def test_health_endpoint(client):

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_inventory_endpoint(client):

    response = client.get("/inventory")

    assert response.status_code == 200

    inventory = response.json()

    assert isinstance(inventory, dict)
    assert inventory["Blankets"] == 850
    assert inventory["Winter Jackets"] == 320
    assert inventory["Sweaters"] == 180


# ==================================================
# SHELTER REQUEST TESTS
# ==================================================

def test_create_shelter_request(client):

    response = create_request(client)

    assert response.status_code == 200

    result = response.json()

    assert result["shelter"] == "Test Emergency Shelter"
    assert result["item"] == "Blankets"
    assert result["quantity"] == 20
    assert result["status"] == "Pending"


def test_reject_invalid_inventory_item(client):

    response = create_request(
        client,
        item="Food"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid inventory item"


def test_reject_zero_quantity(client):

    response = create_request(
        client,
        quantity=0
    )

    assert response.status_code == 422


def test_update_pending_request(client):

    created = create_request(client)

    assert created.status_code == 200

    request_id = created.json()["id"]

    response = client.put(
        f"/requests/{request_id}",
        json={
            "quantity": 35,
            "urgency": "High"
        }
    )

    assert response.status_code == 200
    assert response.json()["quantity"] == 35
    assert response.json()["urgency"] == "High"


# ==================================================
# INVENTORY ALLOCATION TESTS
# ==================================================

def test_allocate_inventory(client):

    created = create_request(client)

    request_id = created.json()["id"]

    response = client.post(
        f"/requests/{request_id}/allocate"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["message"] == "Inventory allocated successfully"
    assert result["delivery"]["status"] == "Available"

    details = result["allocation_details"]

    assert details["available_stock_before"] == 850
    assert details["allocated_quantity"] == 20
    assert details["remaining_stock"] == 830


def test_prevent_duplicate_allocation(client):

    created = create_request(client)

    request_id = created.json()["id"]

    first = client.post(
        f"/requests/{request_id}/allocate"
    )

    second = client.post(
        f"/requests/{request_id}/allocate"
    )

    assert first.status_code == 200
    assert second.status_code == 409


def test_reject_allocation_when_stock_is_insufficient(client):

    created = create_request(
        client,
        quantity=100000
    )

    request_id = created.json()["id"]

    response = client.post(
        f"/requests/{request_id}/allocate"
    )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "Insufficient inventory at all collection points"
    )


# ==================================================
# DELIVERY CLAIM AND COMPLETION TESTS
# ==================================================

def test_delivery_lifecycle(client):

    created = create_request(client)

    request_id = created.json()["id"]

    allocation = client.post(
        f"/requests/{request_id}/allocate"
    )

    assert allocation.status_code == 200

    delivery_id = allocation.json()["delivery"]["id"]

    # First volunteer claims delivery
    claim = client.post(
        f"/deliveries/{delivery_id}/claim",
        json={"volunteer": "Volunteer_A"}
    )

    assert claim.status_code == 200
    assert claim.json()["delivery"]["status"] == "Claimed"

    # Another volunteer cannot claim it
    duplicate_claim = client.post(
        f"/deliveries/{delivery_id}/claim",
        json={"volunteer": "Volunteer_B"}
    )

    assert duplicate_claim.status_code == 409

    # Wrong volunteer cannot complete it
    wrong_completion = client.post(
        f"/deliveries/{delivery_id}/complete",
        json={"volunteer": "Volunteer_B"}
    )

    assert wrong_completion.status_code == 403

    # Assigned volunteer completes delivery
    completion = client.post(
        f"/deliveries/{delivery_id}/complete",
        json={"volunteer": "Volunteer_A"}
    )

    assert completion.status_code == 200
    assert completion.json()["delivery"]["status"] == "Completed"

    # Cannot complete again
    repeated_completion = client.post(
        f"/deliveries/{delivery_id}/complete",
        json={"volunteer": "Volunteer_A"}
    )

    assert repeated_completion.status_code == 409


def test_claim_nonexistent_delivery(client):

    response = client.post(
        "/deliveries/99999/claim",
        json={"volunteer": "Volunteer_A"}
    )

    assert response.status_code == 404


# ==================================================
# VOLUNTEER TESTS
# ==================================================

def test_volunteer_registered_after_claim(client):

    created = create_request(client)

    request_id = created.json()["id"]

    allocation = client.post(
        f"/requests/{request_id}/allocate"
    )

    assert allocation.status_code == 200

    delivery_id = allocation.json()["delivery"]["id"]

    claim = client.post(
        f"/deliveries/{delivery_id}/claim",
        json={"volunteer": "TestVolunteer"}
    )

    assert claim.status_code == 200

    response = client.get("/volunteers")

    assert response.status_code == 200

    names = [
        volunteer["name"]
        for volunteer in response.json()
    ]

    assert "TestVolunteer" in names


# ==================================================
# REQUEST CANCELLATION TESTS
# ==================================================

def test_cancel_pending_request(client):

    created = create_request(client)

    request_id = created.json()["id"]

    response = client.delete(
        f"/requests/{request_id}"
    )

    assert response.status_code == 200

    assert response.json()["message"] == (
        "Request cancelled successfully"
    )

    requests = client.get("/requests").json()

    cancelled_request = next(
        request for request in requests
        if request["id"] == request_id
    )

    assert cancelled_request["status"] == "Cancelled"


def test_cannot_cancel_allocated_request(client):

    created = create_request(client)

    request_id = created.json()["id"]

    allocation = client.post(
        f"/requests/{request_id}/allocate"
    )

    assert allocation.status_code == 200

    response = client.delete(
        f"/requests/{request_id}"
    )

    assert response.status_code == 409


def test_cannot_cancel_request_twice(client):

    created = create_request(client)

    request_id = created.json()["id"]

    first = client.delete(
        f"/requests/{request_id}"
    )

    second = client.delete(
        f"/requests/{request_id}"
    )

    assert first.status_code == 200
    assert second.status_code == 409


def test_cancel_nonexistent_request(client):

    response = client.delete("/requests/99999")

    assert response.status_code == 404


# ==================================================
# INVENTORY CONSISTENCY TESTS
# ==================================================

def test_inventory_decreases_after_allocation(client):

    created = create_request(
        client,
        quantity=20
    )

    request_id = created.json()["id"]

    before = client.get("/inventory").json()

    allocation = client.post(
        f"/requests/{request_id}/allocate"
    )

    assert allocation.status_code == 200

    after = client.get("/inventory").json()

    assert before["Blankets"] == 850
    assert after["Blankets"] == 830

    assert before["Blankets"] - after["Blankets"] == 20


# ==================================================
# INVALID REQUEST UPDATE TESTS
# ==================================================

def test_reject_invalid_item_during_update(client):

    created = create_request(client)

    request_id = created.json()["id"]

    response = client.put(
        f"/requests/{request_id}",
        json={"item": "Food"}
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        "Invalid inventory item" in error["msg"]
        for error in errors
    )


def test_reject_invalid_urgency_during_update(client):

    created = create_request(client)

    request_id = created.json()["id"]

    response = client.put(
        f"/requests/{request_id}",
        json={"urgency": "Extreme"}
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        "Invalid urgency level" in error["msg"]
        for error in errors
    )


def test_reject_empty_request_update(client):

    created = create_request(client)

    request_id = created.json()["id"]

    response = client.put(
        f"/requests/{request_id}",
        json={}
    )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "No update fields provided"
    )


# ==================================================
# CONCURRENT VOLUNTEER CLAIM TEST
# ==================================================

def test_only_one_volunteer_can_claim_delivery_concurrently(client):

    # Create a shelter request
    created = create_request(client)

    assert created.status_code == 200

    request_id = created.json()["id"]

    # Allocate inventory and create delivery
    allocation = client.post(
        f"/requests/{request_id}/allocate"
    )

    assert allocation.status_code == 200

    delivery_id = allocation.json()["delivery"]["id"]

    # Synchronize both volunteers before they send requests
    barrier = Barrier(2)

    def claim_delivery(test_client, volunteer_name):

        barrier.wait()

        return test_client.post(
            f"/deliveries/{delivery_id}/claim",
            json={"volunteer": volunteer_name}
        )

    # Use two independent API clients
    with (
        TestClient(main.app) as client_a,
        TestClient(main.app) as client_b
    ):

        with ThreadPoolExecutor(max_workers=2) as executor:

            future_a = executor.submit(
                claim_delivery,
                client_a,
                "Volunteer_A"
            )

            future_b = executor.submit(
                claim_delivery,
                client_b,
                "Volunteer_B"
            )

            response_a = future_a.result()
            response_b = future_b.result()

    # Exactly one volunteer must succeed
    status_codes = sorted([
        response_a.status_code,
        response_b.status_code
    ])

    assert status_codes == [200, 409]

    successful_responses = [
        response
        for response in [response_a, response_b]
        if response.status_code == 200
    ]

    assert len(successful_responses) == 1

    winner = successful_responses[0].json()

    assert winner["delivery"]["status"] == "Claimed"

    assert winner["delivery"]["volunteer"] in {
        "Volunteer_A",
        "Volunteer_B"
    }

    # Verify final database state
    conn = main.get_db()

    try:
        delivery = conn.execute(
            """
            SELECT status, volunteer
            FROM deliveries
            WHERE id = ?
            """,
            (delivery_id,)
        ).fetchone()

        assert delivery is not None
        assert delivery["status"] == "Claimed"

        assert delivery["volunteer"] in {
            "Volunteer_A",
            "Volunteer_B"
        }

    finally:
        conn.close()


# ==================================================
# REGRESSION TESTS FOR DASHBOARD CONSISTENCY
# ==================================================

def test_collection_points_include_inventory_summing_to_total(client):

    points_res = client.get("/collection-points")
    assert points_res.status_code == 200
    points = points_res.json()
    assert len(points) >= 1

    inv_res = client.get("/inventory")
    assert inv_res.status_code == 200
    total_inv = inv_res.json()

    summed = {item: 0 for item in total_inv}
    for point in points:
        assert "inventory" in point
        for item, qty in point["inventory"].items():
            if item in summed:
                summed[item] += qty

    assert summed == total_inv


def test_inventory_alerts_include_frontend_fields(client):

    res = client.get("/inventory/alerts")
    assert res.status_code == 200
    data = res.json()

    assert data["total_items_monitored"] == data["total"]
    assert data["critical_items"] == data["critical"]
    assert data["low_stock_items"] == data["low"]
    assert data["healthy_items"] == data["healthy"]


def test_volunteer_stats_reflect_actual_deliveries(client):

    req = create_request(client)
    assert req.status_code == 200
    req_id = req.json()["id"]

    alloc = client.post(f"/requests/{req_id}/allocate")
    assert alloc.status_code == 200
    delivery_id = alloc.json()["delivery"]["id"]

    claim = client.post(
        f"/deliveries/{delivery_id}/claim",
        json={"volunteer": "Test_Volunteer_Stats"}
    )
    assert claim.status_code == 200

    vol_res = client.get("/volunteers")
    assert vol_res.status_code == 200
    vols = {v["name"]: v for v in vol_res.json()}
    assert "Test_Volunteer_Stats" in vols
    assert vols["Test_Volunteer_Stats"]["total_deliveries"] == 1
    assert vols["Test_Volunteer_Stats"]["completed_deliveries"] == 0

    comp = client.post(
        f"/deliveries/{delivery_id}/complete",
        json={"volunteer": "Test_Volunteer_Stats"}
    )
    assert comp.status_code == 200

    vol_res2 = client.get("/volunteers")
    assert vol_res2.status_code == 200
    vols2 = {v["name"]: v for v in vol_res2.json()}
    assert vols2["Test_Volunteer_Stats"]["total_deliveries"] == 1
    assert vols2["Test_Volunteer_Stats"]["completed_deliveries"] == 1


# ==================================================
# AI DEMAND FORECASTING TESTS
# ==================================================

def test_forecast_empty_requests_returns_insufficient_history(client):

    res = client.get("/forecast/demand")
    assert res.status_code == 200
    data = res.json()
    assert len(data["forecast_results"]) == 3

    for entry in data["forecast_results"]:
        assert entry["status"] == "insufficient_history"
        assert entry["forecast_method"] == "cold_start_baseline"
        assert entry["forecast"] == []
        assert entry["total_predicted_demand"] == 0


def test_forecast_cold_start_baseline_with_pending_request(client):

    created = client.post(
        "/requests",
        json={
            "shelter": "Cold Start Shelter",
            "item": "Blankets",
            "quantity": 35,
            "urgency": "Critical",
        },
    )
    assert created.status_code == 200

    res = client.get("/forecast/demand")
    assert res.status_code == 200
    results = {r["item"]: r for r in res.json()["forecast_results"]}

    blankets = results["Blankets"]
    assert blankets["status"] == "forecast_available"
    assert blankets["forecast_method"] == "cold_start_baseline"
    assert blankets["confidence"] in {"low", "medium"}
    assert len(blankets["forecast"]) == 7
    assert all(
        isinstance(day["predicted_demand"], int) and day["predicted_demand"] >= 0
        for day in blankets["forecast"]
    )
    assert blankets["total_predicted_demand"] > 0

    # Other items with no requests remain insufficient_history
    assert results["Winter Jackets"]["status"] == "insufficient_history"
    assert results["Sweaters"]["status"] == "insufficient_history"


def test_forecast_random_forest_with_sufficient_history(client):

    from datetime import date, timedelta

    conn = main.get_db()
    try:
        base_date = date.today() - timedelta(days=25)
        for day_offset in range(25):
            req_date = (base_date + timedelta(days=day_offset)).isoformat() + "T10:00:00+00:00"
            conn.execute(
                """
                INSERT INTO shelter_requests
                (shelter, item, quantity, urgency, latitude, longitude, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, NULL, NULL, 'Pending', ?, ?)
                """,
                ("RF Shelter", "Blankets", 20 + (day_offset % 5) * 3, "Normal", req_date, req_date),
            )
        conn.commit()
    finally:
        conn.close()

    res = client.get("/forecast/demand")
    assert res.status_code == 200
    results = {r["item"]: r for r in res.json()["forecast_results"]}

    blankets = results["Blankets"]
    assert blankets["status"] == "forecast_available"
    assert blankets["forecast_method"] == "random_forest"
    assert blankets["model"] == "RandomForestRegressor"
    assert blankets["history_days"] >= 21
    assert blankets["days_with_requests"] >= 5
    assert len(blankets["forecast"]) == 7
    assert all(
        isinstance(day["predicted_demand"], int) and day["predicted_demand"] >= 0
        for day in blankets["forecast"]
    )


# ==================================================
# ALLOCATION RECOMMENDATIONS & LAMBDA FALLBACK TESTS
# ==================================================

def test_recommendations_in_process_fallback_empty_pending(client, monkeypatch):

    monkeypatch.delenv("RELIEFNET_LAMBDA_URL", raising=False)
    res = client.get("/aws/relief-recommendations")
    assert res.status_code == 200
    data = res.json()
    assert data["engine"] == "in_process_fallback"
    assert data["total_pending_requests"] == 0
    assert data["recommended"] == 0
    assert data["insufficient_stock"] == 0
    assert data["recommendations"] == []


def test_recommendations_in_process_fallback_with_pending_and_insufficient(client, monkeypatch):

    monkeypatch.delenv("RELIEFNET_LAMBDA_URL", raising=False)

    # 1) Request within available stock
    r1 = client.post(
        "/requests",
        json={
            "shelter": "Rec Shelter A",
            "item": "Blankets",
            "quantity": 20,
            "urgency": "Critical",
        },
    )
    assert r1.status_code == 200

    # 2) Request exceeding all available stock
    r2 = client.post(
        "/requests",
        json={
            "shelter": "Rec Shelter B",
            "item": "Sweaters",
            "quantity": 999999,
            "urgency": "High",
        },
    )
    assert r2.status_code == 200

    res = client.get("/aws/relief-recommendations")
    assert res.status_code == 200
    data = res.json()
    assert data["engine"] == "in_process_fallback"
    assert data["total_pending_requests"] == 2
    assert data["recommended"] == 1
    assert data["insufficient_stock"] == 1
    assert len(data["recommendations"]) == 2


def test_recommendations_configured_remote_lambda(client, monkeypatch):

    import io
    import json
    import urllib.request

    monkeypatch.setenv("RELIEFNET_LAMBDA_URL", "https://example.lambda.local/rec")

    class FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=20):
        payload = {
            "total_pending_requests": 0,
            "recommended": 0,
            "insufficient_stock": 0,
            "recommendations": [],
        }
        return FakeResponse(json.dumps(payload).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    res = client.get("/aws/relief-recommendations")
    assert res.status_code == 200
    data = res.json()
    assert data["engine"] == "aws_lambda"
    assert data["total_pending_requests"] == 0


def test_recommendations_invalid_remote_lambda_response(client, monkeypatch):

    import io
    import urllib.request

    monkeypatch.setenv("RELIEFNET_LAMBDA_URL", "https://example.lambda.local/rec")

    class FakeBadResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=20):
        return FakeBadResponse(b"not-valid-json")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    res = client.get("/aws/relief-recommendations")
    assert res.status_code == 502
