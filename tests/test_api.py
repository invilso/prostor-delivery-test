import pytest
from fastapi.testclient import TestClient

from app import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as client:
        yield client


def test_retries_conflicts_and_unexpected_skus(client):
    url = "/deliveries/D-101/scans"
    summary_url = "/deliveries/D-101/summary"
    scan = {"scan_id": "R1", "sku": "A1", "quantity": 3}

    first = client.post(url, json=scan)
    assert first.status_code == 201
    assert first.json() == {"accepted": True}
    before = client.get(summary_url).json()

    repeated = client.post(url, json=scan)
    assert repeated.status_code == 200
    assert repeated.json() == {"accepted": False}
    assert client.get(summary_url).json() == before

    conflict = client.post(url, json={**scan, "quantity": 4})
    assert conflict.status_code == 409
    assert client.get(summary_url).json() == before
    assert client.post(url, json={"scan_id": "R2", "sku": "X9", "quantity": 1}).status_code == 201

    assert client.get(summary_url).json() == {
        "complete": False,
        "items": [
            {"sku": "A1", "expected": 5, "received": 3, "delta": -2},
            {"sku": "B2", "expected": 2, "received": 0, "delta": -2},
            {"sku": "X9", "expected": 0, "received": 1, "delta": 1},
        ],
    }


def test_complete_after_multiple_scans(client):
    url = "/deliveries/D-101/scans"
    for scan in [
        {"scan_id": "R1", "sku": "A1", "quantity": 3},
        {"scan_id": "R2", "sku": "A1", "quantity": 2},
        {"scan_id": "R3", "sku": "B2", "quantity": 2},
    ]:
        assert client.post(url, json=scan).status_code == 201
    assert client.get("/deliveries/D-101/summary").json() == {
        "complete": True,
        "items": [
            {"sku": "A1", "expected": 5, "received": 5, "delta": 0},
            {"sku": "B2", "expected": 2, "received": 2, "delta": 0},
        ],
    }


def test_scan_ids_are_independent_between_deliveries(client):
    scan = {"scan_id": "R1", "sku": "A1", "quantity": 1}
    assert client.post("/deliveries/D-101/scans", json=scan).status_code == 201
    assert client.post("/deliveries/D-102/scans", json={**scan, "quantity": 2}).status_code == 201
    assert client.get("/deliveries/D-102/summary").json() == {
        "complete": False,
        "items": [{"sku": "A1", "expected": 1, "received": 2, "delta": 1}],
    }
    assert client.get("/deliveries/D-101/summary").json()["items"][0]["received"] == 1


@pytest.mark.parametrize("quantity", [True, False, 2.0, "2", 0, -1, None])
def test_invalid_quantity_does_not_change_summary(client, quantity):
    url = "/deliveries/D-101/scans"
    summary_url = "/deliveries/D-101/summary"
    before = client.get(summary_url).json()
    response = client.post(url, json={"scan_id": "R1", "sku": "A1", "quantity": quantity})
    assert response.status_code == 422
    assert client.get(summary_url).json() == before


@pytest.mark.parametrize("field,value", [
    ("scan_id", ""), ("scan_id", "a1"), ("scan_id", "A" * 33),
    ("sku", "A_1"), ("sku", "A1\n"), ("sku", "A" * 33),
])
def test_invalid_codes(client, field, value):
    scan = {"scan_id": "R1", "sku": "A1", "quantity": 1}
    scan[field] = value
    assert client.post("/deliveries/D-101/scans", json=scan).status_code == 422


@pytest.mark.parametrize("field", ["scan_id", "sku", "quantity"])
def test_required_fields(client, field):
    scan = {"scan_id": "R1", "sku": "A1", "quantity": 1}
    del scan[field]
    assert client.post("/deliveries/D-101/scans", json=scan).status_code == 422


def test_missing_delivery_and_conflicting_sku(client):
    scan = {"scan_id": "R1", "sku": "A1", "quantity": 1}
    assert client.post("/deliveries/UNKNOWN/scans", json=scan).status_code == 404
    assert client.get("/deliveries/UNKNOWN/summary").status_code == 404
    assert client.post("/deliveries/D-101/scans", json=scan).status_code == 201
    before = client.get("/deliveries/D-101/summary").json()
    assert client.post("/deliveries/D-101/scans", json={**scan, "sku": "B2"}).status_code == 409
    assert client.get("/deliveries/D-101/summary").json() == before


def test_initial_summary(client):
    assert client.get("/deliveries/D-101/summary").json() == {
        "complete": False,
        "items": [
            {"sku": "A1", "expected": 5, "received": 0, "delta": -5},
            {"sku": "B2", "expected": 2, "received": 0, "delta": -2},
        ],
    }


def test_summary_sorts_unexpected_skus(client):
    url = "/deliveries/D-101/scans"
    for scan_id, sku in [("R1", "Z9"), ("R2", "C3"), ("R3", "A0")]:
        assert client.post(url, json={"scan_id": scan_id, "sku": sku, "quantity": 1}).status_code == 201
    items = client.get("/deliveries/D-101/summary").json()["items"]
    assert [item["sku"] for item in items] == ["A0", "A1", "B2", "C3", "Z9"]


def test_codes_accept_maximum_length(client):
    scan = {"scan_id": "R" * 32, "sku": "S" * 32, "quantity": 1}
    response = client.post("/deliveries/D-101/scans", json=scan)
    assert response.status_code == 201
    assert client.post("/deliveries/D-101/scans", json=scan).status_code == 200
