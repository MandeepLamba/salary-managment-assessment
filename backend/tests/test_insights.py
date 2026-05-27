"""
test_insights.py — Tests for /api/v1/insights endpoints.
"""
import pytest
from fastapi.testclient import TestClient


class TestOrgKPIs:
    def test_returns_kpi_structure(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/kpis")
        assert resp.status_code == 200
        body = resp.json()
        expected_keys = {
            "total_employees",
            "active_employees",
            "total_annual_payroll",
            "avg_salary",
            "median_salary",
            "highest_salary",
            "lowest_salary",
            "num_departments",
            "num_countries",
        }
        assert expected_keys.issubset(body.keys())

    def test_employee_counts_match_seed(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/kpis")
        body = resp.json()
        assert body["total_employees"] == 3
        assert body["active_employees"] == 3

    def test_salary_values_are_correct(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/kpis")
        body = resp.json()
        # Seeded salaries: 120k, 65k, 95k
        assert body["highest_salary"] == pytest.approx(120_000.0)
        assert body["lowest_salary"] == pytest.approx(65_000.0)
        assert body["avg_salary"] == pytest.approx((120_000 + 65_000 + 95_000) / 3)

    def test_no_employees_returns_zeros(self, client: TestClient, setup_database):
        resp = client.get("/api/v1/insights/kpis")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_employees"] == 0


class TestSalaryByCountry:
    def test_returns_list(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/by-country")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_stats_keys_present(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/by-country")
        items = resp.json()
        assert len(items) >= 1
        for item in items:
            assert "country" in item
            assert "min_salary" in item
            assert "max_salary" in item
            assert "avg_salary" in item
            assert "median_salary" in item
            assert "p25_salary" in item
            assert "p75_salary" in item
            assert "count" in item

    def test_usa_stats(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/by-country")
        items = resp.json()
        usa = next((c for c in items if c["country"] == "USA"), None)
        assert usa is not None
        # Alice (120k) and Bob (65k) are in USA
        assert usa["count"] == 2
        assert usa["min_salary"] == pytest.approx(65_000.0)
        assert usa["max_salary"] == pytest.approx(120_000.0)

    def test_canada_stats(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/by-country")
        items = resp.json()
        canada = next((c for c in items if c["country"] == "Canada"), None)
        assert canada is not None
        assert canada["count"] == 1


class TestSalaryByJobTitle:
    def test_returns_list(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/by-job-title")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_country_filter(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/by-job-title?country=USA")
        assert resp.status_code == 200
        items = resp.json()
        assert all(i["country"] == "USA" for i in items)

    def test_structure(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/by-job-title")
        for item in resp.json():
            assert "job_title" in item
            assert "country" in item
            assert "avg_salary" in item
            assert "count" in item


class TestSalaryBands:
    def test_returns_list(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/salary-bands")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_bucket_structure(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/salary-bands")
        for bucket in resp.json():
            assert "band_label" in bucket
            assert "lower_bound" in bucket
            assert "upper_bound" in bucket
            assert "count" in bucket
            assert "percentage" in bucket

    def test_percentages_sum_to_100(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/salary-bands")
        buckets = [b for b in resp.json() if b["count"] > 0]
        total_pct = sum(b["percentage"] for b in buckets)
        assert total_pct == pytest.approx(100.0, abs=0.01)

    def test_custom_band_size(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/salary-bands?band_size=50000")
        assert resp.status_code == 200


class TestDepartmentPayroll:
    def test_returns_list(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/department-payroll")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_engineering_payroll(self, client: TestClient, sample_employees, sample_department):
        resp = client.get("/api/v1/insights/department-payroll")
        items = resp.json()
        eng = next((d for d in items if d["department_name"] == "Engineering"), None)
        assert eng is not None
        assert eng["headcount"] == 3
        assert eng["total_payroll"] == pytest.approx(120_000 + 65_000 + 95_000)

    def test_structure(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/department-payroll")
        for item in resp.json():
            assert "department_id" in item
            assert "department_name" in item
            assert "headcount" in item
            assert "total_payroll" in item
            assert "avg_salary" in item


class TestInsightsSummary:
    def test_returns_full_summary(self, client: TestClient, sample_employees):
        resp = client.get("/api/v1/insights/summary")
        assert resp.status_code == 200
        body = resp.json()
        assert "org_kpis" in body
        assert "by_country" in body
        assert "by_job_title_country" in body
        assert "salary_bands" in body
        assert "department_payroll" in body
