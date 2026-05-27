"""
test_departments.py — Tests for /api/v1/departments endpoints.
"""
import pytest
from fastapi.testclient import TestClient


def dept_payload(overrides: dict | None = None) -> dict:
    base = {"name": "Marketing", "description": "Marketing department"}
    if overrides:
        base.update(overrides)
    return base


class TestListDepartments:
    def test_returns_paginated_response(self, client: TestClient, sample_department):
        resp = client.get("/api/v1/departments")
        assert resp.status_code == 200
        body = resp.json()
        assert "items" in body
        assert body["total"] >= 1

    def test_includes_headcount(self, client: TestClient, sample_department, sample_employees):
        resp = client.get("/api/v1/departments")
        assert resp.status_code == 200
        items = resp.json()["items"]
        eng = next((d for d in items if d["name"] == "Engineering"), None)
        assert eng is not None
        assert eng["headcount"] == 3


class TestCreateDepartment:
    def test_creates_returns_201(self, client: TestClient):
        resp = client.post("/api/v1/departments", json=dept_payload())
        assert resp.status_code == 201
        body = resp.json()
        assert body["name"] == "Marketing"
        assert body["id"] is not None

    def test_duplicate_name_returns_409(self, client: TestClient, sample_department):
        resp = client.post("/api/v1/departments", json=dept_payload({"name": "Engineering"}))
        assert resp.status_code == 409

    def test_missing_name_returns_422(self, client: TestClient):
        resp = client.post("/api/v1/departments", json={"description": "No name"})
        assert resp.status_code == 422


class TestGetDepartment:
    def test_returns_department(self, client: TestClient, sample_department):
        resp = client.get(f"/api/v1/departments/{sample_department.id}")
        assert resp.status_code == 200
        assert resp.json()["name"] == "Engineering"

    def test_not_found_returns_404(self, client: TestClient):
        resp = client.get("/api/v1/departments/99999")
        assert resp.status_code == 404


class TestUpdateDepartment:
    def test_partial_update(self, client: TestClient, sample_department):
        resp = client.patch(
            f"/api/v1/departments/{sample_department.id}",
            json={"description": "Updated description"},
        )
        assert resp.status_code == 200
        assert resp.json()["description"] == "Updated description"

    def test_not_found_returns_404(self, client: TestClient):
        resp = client.patch("/api/v1/departments/99999", json={"name": "X"})
        assert resp.status_code == 404


class TestDeleteDepartment:
    def test_delete_empty_department(self, client: TestClient):
        # Create a department with no employees, then delete it
        create_resp = client.post("/api/v1/departments", json=dept_payload())
        dept_id = create_resp.json()["id"]
        del_resp = client.delete(f"/api/v1/departments/{dept_id}")
        assert del_resp.status_code == 204

    def test_delete_with_active_employees_returns_409(
        self, client: TestClient, sample_department, sample_employees
    ):
        resp = client.delete(f"/api/v1/departments/{sample_department.id}")
        assert resp.status_code == 409

    def test_not_found_returns_404(self, client: TestClient):
        resp = client.delete("/api/v1/departments/99999")
        assert resp.status_code == 404
