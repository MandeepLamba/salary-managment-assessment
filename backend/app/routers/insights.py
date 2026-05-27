"""
routers/insights.py — Aggregated salary analytics endpoints.

All queries operate only on is_active=True employees unless noted.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    CountrySalaryStats,
    DepartmentPayroll,
    InsightsSummary,
    JobTitleCountrySalary,
    OrgKPIs,
    SalaryBandBucket,
)

router = APIRouter()


@router.get("/summary", response_model=InsightsSummary, summary="Full insights summary")
def get_insights_summary(db: Session = Depends(get_db)):
    """
    Returns all insight metrics in a single payload for dashboard load.
    Includes: org KPIs, per-country stats, job-title/country breakdown,
    salary band distribution, and department payroll totals.
    """
    raise NotImplementedError


@router.get("/kpis", response_model=OrgKPIs, summary="Organisation-level KPIs")
def get_org_kpis(db: Session = Depends(get_db)):
    """
    Org-level KPI cards:
    total_employees, active_employees, total_annual_payroll,
    avg_salary, median_salary, highest_salary, lowest_salary,
    num_departments, num_countries.
    """
    raise NotImplementedError


@router.get(
    "/by-country",
    response_model=list[CountrySalaryStats],
    summary="Salary stats per country",
)
def get_salary_by_country(db: Session = Depends(get_db)):
    """
    For each country with at least one active employee:
    count, min, max, avg, median, P25, P75 salary.
    """
    raise NotImplementedError


@router.get(
    "/by-job-title",
    response_model=list[JobTitleCountrySalary],
    summary="Average salary per job title per country",
)
def get_salary_by_job_title(
    country: str | None = Query(None, description="Filter to a specific country"),
    db: Session = Depends(get_db),
):
    """
    Average salary grouped by (job_title, country).
    Optional country filter.
    """
    raise NotImplementedError


@router.get(
    "/salary-bands",
    response_model=list[SalaryBandBucket],
    summary="Salary band distribution histogram",
)
def get_salary_bands(
    band_size: float = Query(25000, gt=0, description="Width of each band in salary units"),
    country: str | None = Query(None),
    department_id: int | None = Query(None),
    db: Session = Depends(get_db),
):
    """
    Salary distribution histogram with configurable band width.
    Optional filters: country, department_id.
    """
    raise NotImplementedError


@router.get(
    "/department-payroll",
    response_model=list[DepartmentPayroll],
    summary="Total payroll per department",
)
def get_department_payroll(db: Session = Depends(get_db)):
    """
    Per-department: headcount, total_payroll, avg_salary.
    Ordered by total_payroll descending.
    """
    raise NotImplementedError
