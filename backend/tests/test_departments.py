"""
test_departments.py — TDD tests for /api/v1/departments endpoints.

Written RED first; implemented green in routers/departments.py.
"""
import pytest
from fastapi.testclient import TestClient


# ── Helpers ───────────────────────────────────────────────────────────────────
def mk_dept(name: str = "Finance", description: str = "Finance dept") -> dict:
    return {"name": name, "description": description}


# ════════════════════════════════════════════════════════════════════
# POST /api/v1/departments
# ════════════════════════════════════════════════════════════════════
class TestCreateDepartment:
    def test_creates_and_returns_201(self, client: TestClient):
        resp = client.post("/api/v1/departments", json=mk_dept())
        assert resp.status_code == 201
        body = resp.json()
        assert body["name"] == "Finance"
        assert body["description"] == "Finance dept"
        assert isinstance(body["id"], int)
        assert "created_at" in body
        assert "updated_at" in body

    def test_missing_name_returns_422(self, client: TestClient):
        resp = client.post("/api/v1/departments", json={"description": "No name"})
        assert resp.status_code == 422

    def test_duplicate_name_returns_409(self, client: TestClient, sample_department):
        resp = client.post("/api/v1/departments", json=mk_dept("Engineering"))
        assert resp.status_code == 409

    def test_blank_name_returns_422(self, client: TestClient):
        resp = client.post("/api/v1/departments", json={"name": ""})
        assert resp.status_code == 422


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/departments
# ════════════════════════════════════════════════════════════════════
class TestListDepartments:
    def test_returns_paginated_structure(self, client: TestClient, sample_department):
        resp = client.get("/api/v1/departments")
        assert resp.status_code == 200
        body = resp.json()
        assert "items" in body
        assert "total" in body
        assert "page" in body
        assert "page_size" in body
        assert "pages" in body

    def test_returns_all_departments(self, client: TestClient, sample_department):
        # seed has 1 dept; add a second
        client.post("/api/v1/departments", json=mk_dept("Finance"))
        resp = client.get("/api/v1/departments")
        assert resp.json()["total"] == 2

    def test_ordered_by_name(self, client: TestClient):
        client.post("/api/v1/departments", json=mk_dept("Zebra"))
        client.post("/api/v1/departments", json=mk_dept("Alpha"))
        resp = client.get("/api/v1/departments")
        names = [d["name"] for d in resp.json()["items"]]
        assert names == sorted(names)

    def test_search_by_name(self, client: TestClient, sample_department):
        client.post("/api/v1/departments", json=mk_dept("Finance"))
        resp = client.get("/api/v1/departments?search=fin")
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["name"] == "Finance"

    def test_items_include_headcount(self, client: TestClient, sample_department, sample_employees):
        resp = client.get("/api/v1/departments")
        eng = next(d for d in resp.json()["items"] if d["name"] == "Engineering")
        assert eng["headcount"] == 3  # 3 active employees seeded

    def test_items_include_total_payroll(self, client: TestClient, sample_department, sample_employees):
        resp = client.get("/api/v1/departments")
        eng = next(d for d in resp.json()["items"] if d["name"] == "Engineering")
        # Alice 120k + Bob 65k + Carol 95k = 280k
        assert eng["total_payroll"] == pytest.approx(280_000.0)

    def test_pagination_page_size(self, client: TestClient):
        for i in range(5):
            client.post("/api/v1/departments", json=mk_dept(f"Dept{i}"))
        resp = client.get("/api/v1/departments?page_size=2&page=1")
        assert len(resp.json()["items"]) == 2
        assert resp.json()["pages"] == 3

    def test_empty_db_returns_empty_list(self, client: TestClient):
        resp = client.get("/api/v1/departments")
        assert resp.status_code == 200
        assert resp.json()["total"] == 0
        assert resp.json()["items"] == []


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/departments/{id}
# ════════════════════════════════════════════════════════════════════
class TestGetDepartment:
    def test_returns_department(self, client: TestClient, sample_department):
        resp = client.get(f"/api/v1/departments/{sample_department.id}")
        assert resp.status_code == 200
        assert resp.json()["name"] == "Engineering"

    def test_includes_headcount(self, client: TestClient, sample_department, sample_employees):
        resp = client.get(f"/api/v1/departments/{sample_department.id}")
        assert resp.json()["headcount"] == 3

    def test_not_found_returns_404(self, client: TestClient):
        resp = client.get("/api/v1/departments/99999")
        assert resp.status_code == 404


# ════════════════════════════════════════════════════════════════════
# PATCH /api/v1/departments/{id}
# ════════════════════════════════════════════════════════════════════
class TestUpdateDepartment:
    def test_updates_description(self, client: TestClient, sample_department):
        resp = client.patch(
            f"/api/v1/departments/{sample_department.id}",
            json={"description": "Updated desc"},
        )
        assert resp.status_code == 200
        assert resp.json()["description"] == "Updated desc"

    def test_updates_name(self, client: TestClient, sample_department):
        resp = client.patch(
            f"/api/v1/departments/{sample_department.id}",
            json={"name": "Platform"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Platform"

    def test_duplicate_name_returns_409(self, client: TestClient, sample_department):
        client.post("/api/v1/departments", json=mk_dept("Finance"))
        resp = client.patch(
            f"/api/v1/departments/{sample_department.id}",
            json={"name": "Finance"},
        )
        assert resp.status_code == 409

    def test_not_found_returns_404(self, client: TestClient):
        resp = client.patch("/api/v1/departments/99999", json={"description": "x"})
        assert resp.status_code == 404


# ════════════════════════════════════════════════════════════════════
# DELETE /api/v1/departments/{id}
# ════════════════════════════════════════════════════════════════════
class TestDeleteDepartment:
    def test_delete_empty_dept_returns_204(self, client: TestClient):
        create_resp = client.post("/api/v1/departments", json=mk_dept())
        dept_id = create_resp.json()["id"]
        del_resp = client.delete(f"/api/v1/departments/{dept_id}")
        assert del_resp.status_code == 204

    def test_deleted_dept_not_found_after(self, client: TestClient):
        create_resp = client.post("/api/v1/departments", json=mk_dept())
        dept_id = create_resp.json()["id"]
        client.delete(f"/api/v1/departments/{dept_id}")
        get_resp = client.get(f"/api/v1/departments/{dept_id}")
        assert get_resp.status_code == 404

    def test_delete_with_active_employees_returns_409(
        self, client: TestClient, sample_department, sample_employees
    ):
        resp = client.delete(f"/api/v1/departments/{sample_department.id}")
        assert resp.status_code == 409

    def test_not_found_returns_404(self, client: TestClient):
        resp = client.delete("/api/v1/departments/99999")
        assert resp.status_code == 404
