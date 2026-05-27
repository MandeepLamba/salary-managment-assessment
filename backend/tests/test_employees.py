"""
test_employees.py — Tests for /api/v1/employees endpoints.

Test categories
---------------
happy_path   – valid inputs return the correct response shape + status code
validation   – invalid inputs are rejected with 422
business     – business rules are enforced (duplicate email, positive salary…)
"""
import pytest
from fastapi.testclient import TestClient

from app.models import Employee


# ── Helpers ───────────────────────────────────────────────────────────────────
def employee_payload(department_id: int, overrides: dict | None = None) -> dict:
    base = {
        "first_name": "Test",
        "last_name": "User",
        "email": "test.user@example.com",
        "job_title": "Engineer",
        "country": "USA",
        "employment_type": "full_time",
        "department_id": department_id,
        "hire_date": "2024-01-15",
        "current_salary": 80000.00,
        "currency": "USD",
    }
    if overrides:
        base.update(overrides)
    return base


# ── GET /api/v1/employees ─────────────────────────────────────────────────────
class TestListEmployees:
    def test_returns_paginated_response(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/employees")
        assert resp.status_code == 200
        body = resp.json()
        assert "items" in body
        assert "total" in body
        assert "page" in body
        assert "page_size" in body
        assert "pages" in body

    def test_default_page_size(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/employees")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 3

    def test_pagination_page_size(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/employees?page_size=2&page=1")
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 2

    def test_filter_by_country(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/employees?country=Canada")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert all(e["country"] == "Canada" for e in items)

    def test_filter_by_department(self, client: TestClient, sample_employees, sample_department):
        resp = client.get(f"/api/v1/employees?department_id={sample_department.id}")
        assert resp.status_code == 200
        assert resp.json()["total"] == 3

    def test_search_by_name(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/employees?search=Alice")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) >= 1
        assert any("Alice" in e["first_name"] for e in items)


# ── POST /api/v1/employees ────────────────────────────────────────────────────
class TestCreateEmployee:
    def test_creates_employee_returns_201(self, client: TestClient, sample_department):
        payload = employee_payload(sample_department.id)
        resp = client.post("/api/v1/employees", json=payload)
        assert resp.status_code == 201
        body = resp.json()
        assert body["email"] == payload["email"]
        assert body["id"] is not None

    def test_duplicate_email_returns_409(self, client: TestClient, sample_department, sample_employees):
        payload = employee_payload(sample_department.id, {"email": "alice@example.com"})
        resp = client.post("/api/v1/employees", json=payload)
        assert resp.status_code == 409

    def test_invalid_department_returns_404(self, client: TestClient):
        payload = employee_payload(99999)
        resp = client.post("/api/v1/employees", json=payload)
        assert resp.status_code == 404

    def test_negative_salary_returns_422(self, client: TestClient, sample_department):
        payload = employee_payload(sample_department.id, {"current_salary": -1000})
        resp = client.post("/api/v1/employees", json=payload)
        assert resp.status_code == 422

    def test_zero_salary_returns_422(self, client: TestClient, sample_department):
        payload = employee_payload(sample_department.id, {"current_salary": 0})
        resp = client.post("/api/v1/employees", json=payload)
        assert resp.status_code == 422

    def test_creates_initial_salary_history(self, client: TestClient, sample_department):
        payload = employee_payload(sample_department.id)
        create_resp = client.post("/api/v1/employees", json=payload)
        assert create_resp.status_code == 201
        emp_id = create_resp.json()["id"]

        hist_resp = client.get(f"/api/v1/employees/{emp_id}/salary-history")
        assert hist_resp.status_code == 200
        history = hist_resp.json()
        assert len(history) == 1
        assert history[0]["reason"] == "initial"


# ── GET /api/v1/employees/{id} ────────────────────────────────────────────────
class TestGetEmployee:
    def test_returns_employee_with_history(self, client: TestClient, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.get(f"/api/v1/employees/{emp_id}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == emp_id
        assert "salary_history" in body

    def test_not_found_returns_404(self, client: TestClient):
        resp = client.get("/api/v1/employees/99999")
        assert resp.status_code == 404


# ── PATCH /api/v1/employees/{id} ─────────────────────────────────────────────
class TestUpdateEmployee:
    def test_partial_update_succeeds(self, client: TestClient, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.patch(f"/api/v1/employees/{emp_id}", json={"job_title": "Staff Engineer"})
        assert resp.status_code == 200
        assert resp.json()["job_title"] == "Staff Engineer"

    def test_duplicate_email_returns_409(self, client: TestClient, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.patch(
            f"/api/v1/employees/{emp_id}", json={"email": "bob@example.com"}
        )
        assert resp.status_code == 409

    def test_not_found_returns_404(self, client: TestClient):
        resp = client.patch("/api/v1/employees/99999", json={"job_title": "X"})
        assert resp.status_code == 404


# ── DELETE /api/v1/employees/{id} ────────────────────────────────────────────
class TestDeleteEmployee:
    def test_soft_delete_returns_204(self, client: TestClient, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.delete(f"/api/v1/employees/{emp_id}")
        assert resp.status_code == 204

    def test_deleted_employee_is_inactive(self, client: TestClient, sample_employees):
        emp_id = sample_employees[0].id
        client.delete(f"/api/v1/employees/{emp_id}")
        get_resp = client.get(f"/api/v1/employees/{emp_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["is_active"] is False

    def test_not_found_returns_404(self, client: TestClient):
        resp = client.delete("/api/v1/employees/99999")
        assert resp.status_code == 404


# ── PATCH /api/v1/employees/{id}/salary ──────────────────────────────────────
class TestUpdateSalary:
    def test_salary_update_records_history(self, client: TestClient, sample_employees):
        emp_id = sample_employees[0].id
        payload = {
            "new_salary": 130000.00,
            "currency": "USD",
            "effective_date": "2025-01-01",
            "reason": "annual_review",
            "notes": "Merit increase",
        }
        resp = client.patch(f"/api/v1/employees/{emp_id}/salary", json=payload)
        assert resp.status_code == 200
        assert resp.json()["salary"] == 130000.00
        assert resp.json()["reason"] == "annual_review"

    def test_negative_salary_update_returns_422(self, client: TestClient, sample_employees):
        emp_id = sample_employees[0].id
        payload = {
            "new_salary": -5000,
            "currency": "USD",
            "effective_date": "2025-01-01",
            "reason": "correction",
        }
        resp = client.patch(f"/api/v1/employees/{emp_id}/salary", json=payload)
        assert resp.status_code == 422
