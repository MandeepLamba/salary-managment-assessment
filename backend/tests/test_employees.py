"""
test_employees.py — TDD tests for /api/v1/employees endpoints.

Written RED first; implemented green in routers/employees.py.
"""
import pytest
from fastapi.testclient import TestClient
from datetime import date


# ── Helpers ───────────────────────────────────────────────────────────────────
def emp_payload(department_id: int, overrides: dict | None = None) -> dict:
    base = {
        "first_name": "Test",
        "last_name": "User",
        "email": "test.user@example.com",
        "job_title": "Engineer",
        "country": "USA",
        "employment_type": "full_time",
        "department_id": department_id,
        "hire_date": "2024-01-15",
        "current_salary": 80_000.00,
        "currency": "USD",
    }
    if overrides:
        base.update(overrides)
    return base


# ════════════════════════════════════════════════════════════════════
# POST /api/v1/employees
# ════════════════════════════════════════════════════════════════════
class TestCreateEmployee:
    def test_creates_returns_201_with_all_fields(self, client, sample_department):
        resp = client.post("/api/v1/employees", json=emp_payload(sample_department.id))
        assert resp.status_code == 201
        body = resp.json()
        assert body["email"] == "test.user@example.com"
        assert body["first_name"] == "Test"
        assert body["current_salary"] == 80_000.0
        assert body["is_active"] is True
        assert isinstance(body["id"], int)
        assert "created_at" in body
        assert "department" in body

    def test_department_nested_in_response(self, client, sample_department):
        resp = client.post("/api/v1/employees", json=emp_payload(sample_department.id))
        assert resp.status_code == 201
        assert resp.json()["department"]["name"] == "Engineering"

    def test_auto_creates_initial_salary_history(self, client, sample_department):
        resp = client.post("/api/v1/employees", json=emp_payload(sample_department.id))
        emp_id = resp.json()["id"]
        hist = client.get(f"/api/v1/employees/{emp_id}/salary-history").json()
        assert len(hist) == 1
        assert hist[0]["reason"] == "initial"
        assert hist[0]["salary"] == 80_000.0

    def test_duplicate_email_returns_409(self, client, sample_employees, sample_department):
        resp = client.post(
            "/api/v1/employees",
            json=emp_payload(sample_department.id, {"email": "alice@example.com"}),
        )
        assert resp.status_code == 409

    def test_invalid_department_returns_404(self, client):
        resp = client.post("/api/v1/employees", json=emp_payload(99999))
        assert resp.status_code == 404

    def test_missing_required_field_returns_422(self, client, sample_department):
        payload = emp_payload(sample_department.id)
        del payload["email"]
        resp = client.post("/api/v1/employees", json=payload)
        assert resp.status_code == 422

    def test_salary_zero_returns_422(self, client, sample_department):
        resp = client.post(
            "/api/v1/employees",
            json=emp_payload(sample_department.id, {"current_salary": 0}),
        )
        assert resp.status_code == 422

    def test_salary_negative_returns_422(self, client, sample_department):
        resp = client.post(
            "/api/v1/employees",
            json=emp_payload(sample_department.id, {"current_salary": -100}),
        )
        assert resp.status_code == 422


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/employees
# ════════════════════════════════════════════════════════════════════
class TestListEmployees:
    def test_returns_paginated_structure(self, client, sample_employees):
        resp = client.get("/api/v1/employees")
        assert resp.status_code == 200
        body = resp.json()
        for key in ("items", "total", "page", "page_size", "pages"):
            assert key in body

    def test_returns_correct_total(self, client, sample_employees):
        resp = client.get("/api/v1/employees")
        assert resp.json()["total"] == 3

    def test_search_by_first_name(self, client, sample_employees):
        resp = client.get("/api/v1/employees?search=Alice")
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["first_name"] == "Alice"

    def test_search_by_email(self, client, sample_employees):
        resp = client.get("/api/v1/employees?search=bob@example")
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["email"] == "bob@example.com"

    def test_search_by_job_title(self, client, sample_employees):
        resp = client.get("/api/v1/employees?search=Product Manager")
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["job_title"] == "Product Manager"

    def test_filter_by_country(self, client, sample_employees):
        resp = client.get("/api/v1/employees?country=Canada")
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["country"] == "Canada"

    def test_filter_by_job_title_exact(self, client, sample_employees):
        resp = client.get("/api/v1/employees?job_title=Senior Engineer")
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["job_title"] == "Senior Engineer"

    def test_filter_by_min_max_salary(self, client, sample_employees):
        # Salaries: 120k, 65k, 95k  →  50k–100k bracket: Bob(65k) + Carol(95k)
        resp = client.get("/api/v1/employees?min_salary=50000&max_salary=100000")
        items = resp.json()["items"]
        assert len(items) == 2
        for e in items:
            assert 50_000 <= e["current_salary"] <= 100_000

    def test_sort_by_salary_desc(self, client, sample_employees):
        resp = client.get("/api/v1/employees?sort_by=salary&sort_dir=desc")
        salaries = [e["current_salary"] for e in resp.json()["items"]]
        assert salaries == sorted(salaries, reverse=True)

    def test_sort_by_salary_asc(self, client, sample_employees):
        resp = client.get("/api/v1/employees?sort_by=salary&sort_dir=asc")
        salaries = [e["current_salary"] for e in resp.json()["items"]]
        assert salaries == sorted(salaries)

    def test_pagination_page_size_1(self, client, sample_employees):
        resp = client.get("/api/v1/employees?page_size=1&page=1")
        assert len(resp.json()["items"]) == 1
        assert resp.json()["total"] == 3
        assert resp.json()["pages"] == 3

    def test_filter_by_department(self, client, sample_employees, sample_department):
        resp = client.get(f"/api/v1/employees?department_id={sample_department.id}")
        assert resp.json()["total"] == 3

    def test_filter_by_is_active(self, client, sample_employees):
        resp = client.get("/api/v1/employees?is_active=true")
        assert resp.json()["total"] == 3

    def test_filter_is_active_false_returns_none_initially(self, client, sample_employees):
        resp = client.get("/api/v1/employees?is_active=false")
        assert resp.json()["total"] == 0

    def test_empty_db_returns_empty_list(self, client):
        resp = client.get("/api/v1/employees")
        assert resp.json()["total"] == 0


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/employees/{id}
# ════════════════════════════════════════════════════════════════════
class TestGetEmployee:
    def test_returns_employee_with_department_nested(self, client, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.get(f"/api/v1/employees/{emp_id}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == emp_id
        assert "department" in body
        assert body["department"]["name"] == "Engineering"

    def test_returns_salary_history(self, client, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.get(f"/api/v1/employees/{emp_id}")
        assert "salary_history" in resp.json()
        assert len(resp.json()["salary_history"]) >= 1

    def test_not_found_returns_404(self, client):
        resp = client.get("/api/v1/employees/99999")
        assert resp.status_code == 404


# ════════════════════════════════════════════════════════════════════
# PATCH /api/v1/employees/{id}
# ════════════════════════════════════════════════════════════════════
class TestUpdateEmployee:
    def test_updates_only_provided_fields(self, client, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.patch(
            f"/api/v1/employees/{emp_id}", json={"job_title": "Staff Engineer"}
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["job_title"] == "Staff Engineer"
        assert body["email"] == "alice@example.com"  # unchanged

    def test_new_salary_creates_salary_history(self, client, sample_employees):
        emp_id = sample_employees[0].id
        # Alice starts at 120k; change to 130k
        resp = client.patch(
            f"/api/v1/employees/{emp_id}", json={"current_salary": 130_000.0}
        )
        assert resp.status_code == 200
        assert resp.json()["current_salary"] == 130_000.0

        hist = client.get(f"/api/v1/employees/{emp_id}/salary-history").json()
        # Should have initial + 1 new record
        assert len(hist) == 2
        most_recent = hist[0]
        assert most_recent["salary"] == 130_000.0

    def test_same_salary_does_not_create_history(self, client, sample_employees):
        emp_id = sample_employees[0].id
        # Alice is at 120k; PATCH with the same value
        resp = client.patch(
            f"/api/v1/employees/{emp_id}", json={"current_salary": 120_000.0}
        )
        assert resp.status_code == 200
        hist = client.get(f"/api/v1/employees/{emp_id}/salary-history").json()
        # Still only 1 (the initial) — no extra record
        assert len(hist) == 1

    def test_duplicate_email_returns_409(self, client, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.patch(
            f"/api/v1/employees/{emp_id}", json={"email": "bob@example.com"}
        )
        assert resp.status_code == 409

    def test_not_found_returns_404(self, client):
        resp = client.patch("/api/v1/employees/99999", json={"job_title": "X"})
        assert resp.status_code == 404


# ════════════════════════════════════════════════════════════════════
# DELETE /api/v1/employees/{id}  (soft-delete)
# ════════════════════════════════════════════════════════════════════
class TestDeleteEmployee:
    def test_returns_204(self, client, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.delete(f"/api/v1/employees/{emp_id}")
        assert resp.status_code == 204

    def test_employee_is_inactive_after_delete(self, client, sample_employees):
        emp_id = sample_employees[0].id
        client.delete(f"/api/v1/employees/{emp_id}")
        get_resp = client.get(f"/api/v1/employees/{emp_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["is_active"] is False

    def test_not_found_returns_404(self, client):
        resp = client.delete("/api/v1/employees/99999")
        assert resp.status_code == 404


# ════════════════════════════════════════════════════════════════════
# PATCH /api/v1/employees/{id}/salary
# ════════════════════════════════════════════════════════════════════
class TestUpdateSalary:
    def test_updates_salary_and_returns_history_row(self, client, sample_employees):
        emp_id = sample_employees[0].id
        payload = {
            "new_salary": 130_000.0,
            "currency": "USD",
            "effective_date": "2025-06-01",
            "reason": "annual_review",
            "notes": "Merit increase",
        }
        resp = client.patch(f"/api/v1/employees/{emp_id}/salary", json=payload)
        assert resp.status_code == 200
        body = resp.json()
        assert body["salary"] == 130_000.0
        assert body["reason"] == "annual_review"
        assert body["employee_id"] == emp_id

    def test_current_salary_updated_on_employee(self, client, sample_employees):
        emp_id = sample_employees[0].id
        client.patch(
            f"/api/v1/employees/{emp_id}/salary",
            json={"new_salary": 140_000.0, "currency": "USD",
                  "effective_date": "2025-06-01", "reason": "promotion"},
        )
        emp = client.get(f"/api/v1/employees/{emp_id}").json()
        assert emp["current_salary"] == 140_000.0

    def test_salary_history_grows(self, client, sample_employees):
        emp_id = sample_employees[0].id
        client.patch(
            f"/api/v1/employees/{emp_id}/salary",
            json={"new_salary": 125_000.0, "currency": "USD",
                  "effective_date": "2025-01-01", "reason": "correction"},
        )
        hist = client.get(f"/api/v1/employees/{emp_id}/salary-history").json()
        assert len(hist) == 2

    def test_negative_salary_returns_422(self, client, sample_employees):
        emp_id = sample_employees[0].id
        resp = client.patch(
            f"/api/v1/employees/{emp_id}/salary",
            json={"new_salary": -5000, "currency": "USD",
                  "effective_date": "2025-01-01", "reason": "correction"},
        )
        assert resp.status_code == 422

    def test_not_found_returns_404(self, client):
        resp = client.patch(
            "/api/v1/employees/99999/salary",
            json={"new_salary": 100_000.0, "currency": "USD",
                  "effective_date": "2025-01-01", "reason": "other"},
        )
        assert resp.status_code == 404


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/employees/{id}/salary-history
# ════════════════════════════════════════════════════════════════════
class TestSalaryHistory:
    def test_returns_list_ordered_newest_first(self, client, sample_employees):
        emp_id = sample_employees[0].id
        # Add a second salary event
        client.patch(
            f"/api/v1/employees/{emp_id}/salary",
            json={"new_salary": 130_000.0, "currency": "USD",
                  "effective_date": "2025-06-01", "reason": "annual_review"},
        )
        hist = client.get(f"/api/v1/employees/{emp_id}/salary-history").json()
        assert len(hist) == 2
        # Most recent effective_date first
        dates = [h["effective_date"] for h in hist]
        assert dates == sorted(dates, reverse=True)

    def test_not_found_returns_404(self, client):
        resp = client.get("/api/v1/employees/99999/salary-history")
        assert resp.status_code == 404


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/employees/meta/countries
# ════════════════════════════════════════════════════════════════════
class TestMetaCountries:
    def test_returns_distinct_countries(self, client, sample_employees):
        resp = client.get("/api/v1/employees/meta/countries")
        assert resp.status_code == 200
        countries = resp.json()
        assert isinstance(countries, list)
        assert "USA" in countries
        assert "Canada" in countries
        assert len(countries) == len(set(countries))  # no duplicates

    def test_sorted_alphabetically(self, client, sample_employees):
        resp = client.get("/api/v1/employees/meta/countries")
        countries = resp.json()
        assert countries == sorted(countries)

    def test_empty_db_returns_empty_list(self, client):
        resp = client.get("/api/v1/employees/meta/countries")
        assert resp.json() == []


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/employees/meta/job-titles
# ════════════════════════════════════════════════════════════════════
class TestMetaJobTitles:
    def test_returns_distinct_job_titles(self, client, sample_employees):
        resp = client.get("/api/v1/employees/meta/job-titles")
        assert resp.status_code == 200
        titles = resp.json()
        assert isinstance(titles, list)
        assert "Senior Engineer" in titles
        assert "Product Manager" in titles
        assert len(titles) == len(set(titles))  # no duplicates

    def test_sorted_alphabetically(self, client, sample_employees):
        resp = client.get("/api/v1/employees/meta/job-titles")
        titles = resp.json()
        assert titles == sorted(titles)

    def test_empty_db_returns_empty_list(self, client):
        resp = client.get("/api/v1/employees/meta/job-titles")
        assert resp.json() == []
