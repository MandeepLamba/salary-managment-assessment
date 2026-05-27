"""
test_insights.py — TDD tests for /api/v1/insights endpoints.

Seed data (rich_seed fixture):
    Engineering dept: Alice (Senior Engineer, USA, $120 000)
                      Bob   (Junior Engineer, USA, $ 65 000)
    Product dept:     Carol (Product Manager, Canada, $ 95 000)
                      Dave  (Data Scientist,  Canada, $110 000)
                      Eve   (Product Manager, USA,    $ 85 000)

Derived numbers used in assertions:
    total / active employees : 5
    total payroll            : 475 000
    avg salary               : 95 000
    sorted salaries          : 65k, 85k, 95k, 110k, 120k
    median (P50)             : 95 000
    P25                      : 85 000   (idx=1.0 → salaries[1]=85k)
    P75                      : 110 000  (idx=3.0 → salaries[3]=110k)
    highest                  : 120 000
    lowest                   :  65 000
    countries                : USA, Canada
    departments              : Engineering, Product

USA salaries (sorted): 65k, 85k, 120k
    count=3, min=65k, max=120k, avg=90k, median=85k, p25=75k, p75=102.5k

Canada salaries (sorted): 95k, 110k
    count=2, min=95k, max=110k, avg=102.5k, median=102.5k, p25=98.75k, p75=106.25k

Engineering payroll: 120k + 65k = 185k, count=2, avg=92 500
Product payroll    : 95k+110k+85k = 290k, count=3, avg=96 666.67

Salary bands (band_size=25 000):
    50k – 75k  : Bob (65k)               count=1  pct=20%
    75k –100k  : Eve (85k), Carol (95k)  count=2  pct=40%
   100k –125k  : Dave(110k), Alice(120k) count=2  pct=40%
"""
import pytest


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/insights/overview
# ════════════════════════════════════════════════════════════════════
class TestOverview:
    def test_returns_expected_keys(self, client, rich_seed):
        resp = client.get("/api/v1/insights/overview")
        assert resp.status_code == 200
        body = resp.json()
        expected = {
            "total_employees", "active_employees", "total_payroll",
            "avg_salary", "countries_count", "departments_count",
            "highest_paid", "lowest_paid",
        }
        assert expected.issubset(body.keys())

    def test_employee_counts(self, client, rich_seed):
        body = client.get("/api/v1/insights/overview").json()
        assert body["total_employees"] == 5
        assert body["active_employees"] == 5

    def test_payroll_and_avg(self, client, rich_seed):
        body = client.get("/api/v1/insights/overview").json()
        assert body["total_payroll"] == pytest.approx(475_000.0)
        assert body["avg_salary"] == pytest.approx(95_000.0)

    def test_countries_and_departments_count(self, client, rich_seed):
        body = client.get("/api/v1/insights/overview").json()
        assert body["countries_count"] == 2
        assert body["departments_count"] == 2

    def test_highest_and_lowest_paid(self, client, rich_seed):
        body = client.get("/api/v1/insights/overview").json()
        assert body["highest_paid"] == pytest.approx(120_000.0)
        assert body["lowest_paid"] == pytest.approx(65_000.0)

    def test_empty_db_returns_zeros(self, client):
        body = client.get("/api/v1/insights/overview").json()
        assert body["total_employees"] == 0
        assert body["active_employees"] == 0
        assert body["total_payroll"] == 0.0
        assert body["avg_salary"] == 0.0
        assert body["highest_paid"] == 0.0
        assert body["lowest_paid"] == 0.0


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/insights/by-country
# ════════════════════════════════════════════════════════════════════
class TestByCountry:
    def test_returns_list(self, client, rich_seed):
        resp = client.get("/api/v1/insights/by-country")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_each_item_has_required_keys(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-country").json()
        required = {"country", "count", "min_salary", "max_salary",
                    "avg_salary", "median_salary", "p25_salary", "p75_salary"}
        for item in items:
            assert required.issubset(item.keys())

    def test_usa_stats(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-country").json()
        usa = next(c for c in items if c["country"] == "USA")
        assert usa["count"] == 3
        assert usa["min_salary"] == pytest.approx(65_000.0)
        assert usa["max_salary"] == pytest.approx(120_000.0)
        assert usa["avg_salary"] == pytest.approx(90_000.0)
        assert usa["median_salary"] == pytest.approx(85_000.0)
        assert usa["p25_salary"] == pytest.approx(75_000.0)
        assert usa["p75_salary"] == pytest.approx(102_500.0)

    def test_canada_stats(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-country").json()
        can = next(c for c in items if c["country"] == "Canada")
        assert can["count"] == 2
        assert can["min_salary"] == pytest.approx(95_000.0)
        assert can["max_salary"] == pytest.approx(110_000.0)
        assert can["median_salary"] == pytest.approx(102_500.0)

    def test_filter_by_country_usa(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-country?country=USA").json()
        assert len(items) == 1
        assert items[0]["country"] == "USA"

    def test_filter_by_country_canada(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-country?country=Canada").json()
        assert len(items) == 1
        assert items[0]["country"] == "Canada"

    def test_empty_db_returns_empty_list(self, client):
        assert client.get("/api/v1/insights/by-country").json() == []


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/insights/by-job-title
# ════════════════════════════════════════════════════════════════════
class TestByJobTitle:
    def test_returns_list(self, client, rich_seed):
        resp = client.get("/api/v1/insights/by-job-title")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_each_item_has_required_keys(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-job-title").json()
        for item in items:
            assert {"job_title", "country", "avg_salary", "count"}.issubset(item.keys())

    def test_correct_number_of_groups(self, client, rich_seed):
        # (Senior Engineer, USA), (Junior Engineer, USA),
        # (Product Manager, Canada), (Data Scientist, Canada), (Product Manager, USA)
        items = client.get("/api/v1/insights/by-job-title").json()
        assert len(items) == 5

    def test_filter_by_country_usa(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-job-title?country=USA").json()
        assert all(i["country"] == "USA" for i in items)
        # USA has: Senior Eng, Junior Eng, Product Manager → 3 groups
        assert len(items) == 3

    def test_product_manager_canada(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-job-title?country=Canada").json()
        pm = next(i for i in items if i["job_title"] == "Product Manager")
        assert pm["count"] == 1
        assert pm["avg_salary"] == pytest.approx(95_000.0)


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/insights/by-department
# ════════════════════════════════════════════════════════════════════
class TestByDepartment:
    def test_returns_list(self, client, rich_seed):
        resp = client.get("/api/v1/insights/by-department")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_each_item_has_required_keys(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-department").json()
        required = {"department_id", "department_name", "employee_count",
                    "avg_salary", "total_payroll"}
        for item in items:
            assert required.issubset(item.keys())

    def test_engineering_payroll(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-department").json()
        eng = next(d for d in items if d["department_name"] == "Engineering")
        assert eng["employee_count"] == 2
        assert eng["total_payroll"] == pytest.approx(185_000.0)
        assert eng["avg_salary"] == pytest.approx(92_500.0)

    def test_product_payroll(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-department").json()
        prod = next(d for d in items if d["department_name"] == "Product")
        assert prod["employee_count"] == 3
        assert prod["total_payroll"] == pytest.approx(290_000.0)

    def test_ordered_by_total_payroll_desc(self, client, rich_seed):
        items = client.get("/api/v1/insights/by-department").json()
        payrolls = [d["total_payroll"] for d in items]
        assert payrolls == sorted(payrolls, reverse=True)


# ════════════════════════════════════════════════════════════════════
# GET /api/v1/insights/salary-bands
# ════════════════════════════════════════════════════════════════════
class TestSalaryBands:
    def test_returns_list(self, client, rich_seed):
        resp = client.get("/api/v1/insights/salary-bands")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_each_bucket_has_required_keys(self, client, rich_seed):
        buckets = client.get("/api/v1/insights/salary-bands").json()
        required = {"band_label", "lower_bound", "upper_bound", "count", "percentage"}
        for b in buckets:
            assert required.issubset(b.keys())

    def test_non_empty_buckets_only(self, client, rich_seed):
        buckets = client.get("/api/v1/insights/salary-bands").json()
        assert all(b["count"] > 0 for b in buckets)

    def test_counts_sum_to_total_employees(self, client, rich_seed):
        buckets = client.get("/api/v1/insights/salary-bands").json()
        assert sum(b["count"] for b in buckets) == 5

    def test_percentages_sum_to_100(self, client, rich_seed):
        buckets = client.get("/api/v1/insights/salary-bands").json()
        assert sum(b["percentage"] for b in buckets) == pytest.approx(100.0, abs=0.1)

    def test_correct_bands_with_default_25k_width(self, client, rich_seed):
        # Salaries: 65k, 85k, 95k, 110k, 120k
        # floor(65k/25k)*25k = 50k  → bands: 50-75, 75-100, 100-125
        buckets = client.get("/api/v1/insights/salary-bands").json()
        labels = [b["band_label"] for b in buckets]
        assert "50k–75k" in labels    # Bob
        assert "75k–100k" in labels   # Eve + Carol
        assert "100k–125k" in labels  # Dave + Alice

    def test_custom_band_size(self, client, rich_seed):
        buckets = client.get("/api/v1/insights/salary-bands?band_size=10000").json()
        assert len(buckets) >= 3  # wider spread with smaller bands
        assert sum(b["count"] for b in buckets) == 5

    def test_filter_by_country(self, client, rich_seed):
        buckets = client.get("/api/v1/insights/salary-bands?country=Canada").json()
        # Canada: 95k, 110k → sum = 2
        assert sum(b["count"] for b in buckets) == 2

    def test_empty_db_returns_empty_list(self, client):
        assert client.get("/api/v1/insights/salary-bands").json() == []
