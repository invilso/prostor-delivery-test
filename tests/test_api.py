import pytest
from fastapi.testclient import TestClient

from app import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as client:
        yield client


def test_first_scan_and_repeat(client):
    url = "/deliveries/D-101/scans"
    scan = {"scan_id": "R1", "sku": "A1", "quantity": 3}
    first = client.post(url, json=scan)
    assert first.status_code == 201
    assert first.json() == {"accepted": True}
    repeat = client.post(url, json=scan)
    assert repeat.status_code == 200
    assert repeat.json() == {"accepted": False}


@pytest.mark.parametrize("field,value", [("sku", "B2"), ("quantity", 4)])
def test_conflicting_scan_id(client, field, value):
    url = "/deliveries/D-101/scans"
    scan = {"scan_id": "R1", "sku": "A1", "quantity": 3}
    assert client.post(url, json=scan).status_code == 201
    assert client.post(url, json={**scan, field: value}).status_code == 409
    assert client.post(url, json=scan).status_code == 200


def test_same_scan_id_in_another_delivery(client):
    scan = {"scan_id": "R1", "sku": "A1", "quantity": 1}
    assert client.post("/deliveries/D-101/scans", json=scan).status_code == 201
    assert client.post("/deliveries/D-102/scans", json={**scan, "quantity": 2}).status_code == 201


def test_unknown_delivery(client):
    scan = {"scan_id": "R1", "sku": "A1", "quantity": 1}
    assert client.post("/deliveries/UNKNOWN/scans", json=scan).status_code == 404


@pytest.mark.parametrize("quantity", [True, False, 2.0, "2", 0, -1, None])
def test_invalid_quantity(client, quantity):
    scan = {"scan_id": "R1", "sku": "A1", "quantity": quantity}
    assert client.post("/deliveries/D-101/scans", json=scan).status_code == 422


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
