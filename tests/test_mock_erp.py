import pytest
from fastapi.testclient import TestClient

from src.mock_erp.app import app

client = TestClient(app)
pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("path", "params", "key", "value"),
    [
        ("/api/suppliers/page", {"supplierCode": "SUP-201", "status": 1}, "id", 201),
        ("/api/parts/page", {"partCode": "PART-301", "supplierId": 201}, "id", 301),
        (
            "/api/inventory/page",
            {"partCode": "PART-301", "warehouseCode": "SH", "warehouseLocation": "SH-A01"},
            "currentQuantity",
            12,
        ),
        (
            "/api/orders/page",
            {"supplierId": 201, "status": 0, "startDate": "2026-11-20", "endDate": "2026-11-20"},
            "orderNumber",
            "PO20261120001",
        ),
    ],
)
def test_paginated_lookup(path, params, key, value):
    response = client.get(path, params=params)
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 200
    assert body["data"]["total"] == 1
    assert [row[key] for row in body["data"]["records"]] == [value]


def test_warehouse_lookup():
    response = client.get("/api/warehouses", params={"warehouseCode": "SH"})
    assert response.status_code == 200
    assert [row["warehouseCode"] for row in response.json()["data"]] == ["SH"]


@pytest.mark.parametrize(
    ("domain", "name", "code_key", "expected_code"),
    [
        ("suppliers", "华东", "supplierCode", "SUP-201"),
        ("parts", "火花塞", "partCode", "PART-301"),
    ],
)
def test_name_search_uses_paginated_endpoints(domain, name, code_key, expected_code):
    response = client.get(f"/api/{domain}/page", params={"name": f"  {name}  ", "size": 1})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["pages"] == 1
    assert [record[code_key] for record in data["records"]] == [expected_code]
    assert client.get(f"/api/{domain}/search", params={"name": name}).status_code == 404


def test_openapi_has_22_business_operations():
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert sum(method in {"get", "post", "put", "patch", "delete"} for route in paths.values() for method in route) == 22
    assert "get" in paths["/api/warehouses"]
    assert "get" in paths["/api/parts/supplier/{supplier_id}"]
    assert "/api/suppliers/search" not in paths
    assert "/api/parts/search" not in paths


def test_filtering_and_pagination_preserve_total():
    data = client.get("/api/parts/page", params={"current": 2, "size": 1}).json()["data"]
    assert data["total"] == 2
    assert data["pages"] == 2
    assert [row["partCode"] for row in data["records"]] == ["PART-302"]

    data = client.get(
        "/api/inventory/page", params={"partCode": "PART-301", "warehouseCode": "GZ"}
    ).json()["data"]
    assert data == {"records": [], "total": 0, "current": 1, "size": 10, "pages": 0}


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("/api/suppliers/page", {"creditRating": "E"}),
        ("/api/suppliers/page", {"name": "  "}),
        ("/api/parts/page", {"size": 101}),
        ("/api/inventory/page", {"warehouse_code": "SH"}),
        ("/api/orders/page", {"startDate": "2026-11-30", "endDate": "2026-11-01"}),
    ],
)
def test_invalid_queries(path, params):
    assert client.get(path, params=params).status_code == 422
