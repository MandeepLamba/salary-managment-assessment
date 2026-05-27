"""
routers/insights.py — Aggregated salary analytics.

All queries operate on is_active=True employees only.

Percentile strategy
-------------------
PostgreSQL has native PERCENTILE_CONT(); SQLite does not.
We fetch all salary values in Python and compute percentiles using
linear interpolation (identical to PERCENTILE_CONT in PostgreSQL).
"""
import math
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import asc, desc, distinct, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Department, Employee
from app.schemas import (
    CountrySalaryStats,
    DepartmentInsight,
    DepartmentPayroll,
    InsightsSummary,
    JobTitleCountrySalary,
    OrgKPIs,
    OrgOverview,
    SalaryBandBucket,
)

router = APIRouter()


# ── Percentile helper ─────────────────────────────────────────────────────────
def _percentile(sorted_values: list[float], p: float) -> float:
    """
    Compute percentile p∈[0,1] via linear interpolation on a sorted list.
    Matches PostgreSQL PERCENTILE_CONT(p) WITHIN GROUP (ORDER BY col).
    """
    n = len(sorted_values)
    if n == 0:
        return 0.0
    if n == 1:
        return sorted_values[0]
    idx = p * (n - 1)
    lower = int(idx)
    upper = lower + 1
    if upper >= n:
        return sorted_values[-1]
    frac = idx - lower
    return sorted_values[lower] + frac * (sorted_values[upper] - sorted_values[lower])


def _stats_for_salaries(salaries: list[float]) -> dict:
    if not salaries:
        return {}
    s = sorted(salaries)
    return {
        "count": len(s),
        "min_salary": s[0],
        "max_salary": s[-1],
        "avg_salary": sum(s) / len(s),
        "median_salary": _percentile(s, 0.5),
        "p25_salary": _percentile(s, 0.25),
        "p75_salary": _percentile(s, 0.75),
    }


# ── Active-employee base query ────────────────────────────────────────────────
def _active_employees(db: Session):
    return db.query(Employee).filter(Employee.is_active.is_(True))


# ════════════════════════════════════════════════════════════════════
# /overview   (task spec — condensed KPIs)
# ════════════════════════════════════════════════════════════════════
@router.get("/overview", response_model=OrgOverview, summary="Organisation overview KPIs")
def get_overview(db: Session = Depends(get_db)):
    row = db.execute(
        select(
            func.count(Employee.id).label("total"),
            func.sum(Employee.current_salary).label("payroll"),
            func.avg(Employee.current_salary).label("avg"),
            func.max(Employee.current_salary).label("highest"),
            func.min(Employee.current_salary).label("lowest"),
            func.count(distinct(Employee.country)).label("countries"),
            func.count(distinct(Employee.department_id)).label("depts"),
        ).where(Employee.is_active.is_(True))
    ).one()

    total_all = db.query(func.count(Employee.id)).scalar() or 0

    return OrgOverview(
        total_employees=int(total_all),
        active_employees=int(row.total or 0),
        total_payroll=float(row.payroll or 0),
        avg_salary=float(row.avg or 0),
        countries_count=int(row.countries or 0),
        departments_count=int(row.depts or 0),
        highest_paid=float(row.highest or 0),
        lowest_paid=float(row.lowest or 0),
    )


# ════════════════════════════════════════════════════════════════════
# /kpis   (SPECS.md full KPIs — kept for completeness)
# ════════════════════════════════════════════════════════════════════
@router.get("/kpis", response_model=OrgKPIs, summary="Full organisation KPIs")
def get_kpis(db: Session = Depends(get_db)):
    active_salaries = [
        float(e.current_salary) for e in _active_employees(db).all()
    ]
    total_all = db.query(func.count(Employee.id)).scalar() or 0

    if not active_salaries:
        return OrgKPIs(
            total_employees=int(total_all),
            active_employees=0,
            total_annual_payroll=0.0,
            avg_salary=0.0,
            median_salary=0.0,
            highest_salary=0.0,
            lowest_salary=0.0,
            num_departments=0,
            num_countries=0,
        )

    sorted_s = sorted(active_salaries)
    row = db.execute(
        select(
            func.count(distinct(Employee.department_id)).label("depts"),
            func.count(distinct(Employee.country)).label("countries"),
        ).where(Employee.is_active.is_(True))
    ).one()

    return OrgKPIs(
        total_employees=int(total_all),
        active_employees=len(active_salaries),
        total_annual_payroll=sum(active_salaries),
        avg_salary=sum(active_salaries) / len(active_salaries),
        median_salary=_percentile(sorted_s, 0.5),
        highest_salary=sorted_s[-1],
        lowest_salary=sorted_s[0],
        num_departments=int(row.depts),
        num_countries=int(row.countries),
    )


# ════════════════════════════════════════════════════════════════════
# /by-country
# ════════════════════════════════════════════════════════════════════
@router.get("/by-country", response_model=list[CountrySalaryStats])
def get_by_country(
    country: Optional[str] = Query(None, description="Filter to a specific country"),
    db: Session = Depends(get_db),
):
    q = _active_employees(db)
    if country:
        q = q.filter(Employee.country == country)
    employees = q.all()

    # Group by country
    groups: dict[str, list[float]] = {}
    for emp in employees:
        groups.setdefault(emp.country, []).append(float(emp.current_salary))

    result = []
    for ctry in sorted(groups.keys()):
        stats = _stats_for_salaries(groups[ctry])
        result.append(CountrySalaryStats(country=ctry, **stats))
    return result


# ════════════════════════════════════════════════════════════════════
# /by-job-title
# ════════════════════════════════════════════════════════════════════
@router.get("/by-job-title", response_model=list[JobTitleCountrySalary])
def get_by_job_title(
    country: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    q = _active_employees(db)
    if country:
        q = q.filter(Employee.country == country)
    employees = q.all()

    # Group by (job_title, country)
    groups: dict[tuple[str, str], list[float]] = {}
    for emp in employees:
        key = (emp.job_title, emp.country)
        groups.setdefault(key, []).append(float(emp.current_salary))

    return [
        JobTitleCountrySalary(
            job_title=title,
            country=ctry,
            avg_salary=sum(salaries) / len(salaries),
            count=len(salaries),
        )
        for (title, ctry), salaries in sorted(groups.items())
    ]


# ════════════════════════════════════════════════════════════════════
# /by-department
# ════════════════════════════════════════════════════════════════════
@router.get("/by-department", response_model=list[DepartmentInsight])
def get_by_department(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            Department.id.label("dept_id"),
            Department.name.label("dept_name"),
            func.count(Employee.id).label("emp_count"),
            func.sum(Employee.current_salary).label("payroll"),
            func.avg(Employee.current_salary).label("avg_sal"),
        )
        .join(Employee, Employee.department_id == Department.id)
        .where(Employee.is_active.is_(True))
        .group_by(Department.id, Department.name)
        .order_by(desc(func.sum(Employee.current_salary)))
    ).all()

    return [
        DepartmentInsight(
            department_id=r.dept_id,
            department_name=r.dept_name,
            employee_count=int(r.emp_count),
            total_payroll=float(r.payroll),
            avg_salary=float(r.avg_sal),
        )
        for r in rows
    ]


# ════════════════════════════════════════════════════════════════════
# /salary-bands
# ════════════════════════════════════════════════════════════════════
@router.get("/salary-bands", response_model=list[SalaryBandBucket])
def get_salary_bands(
    band_size: float = Query(25_000, gt=0, description="Histogram bucket width"),
    country: Optional[str] = Query(None),
    department_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    q = _active_employees(db)
    if country:
        q = q.filter(Employee.country == country)
    if department_id is not None:
        q = q.filter(Employee.department_id == department_id)

    salaries = [float(e.current_salary) for e in q.all()]
    if not salaries:
        return []

    total = len(salaries)
    min_s = min(salaries)
    max_s = max(salaries)

    # Compute bands
    lower_start = math.floor(min_s / band_size) * band_size
    buckets: list[SalaryBandBucket] = []
    lower = lower_start
    while lower <= max_s:
        upper = lower + band_size
        count = sum(1 for s in salaries if lower <= s < upper)
        # Include the final upper bound in the last bucket
        if upper > max_s:
            count = sum(1 for s in salaries if lower <= s <= upper)
        if count > 0:
            def _k_label(v: float) -> str:
                return f"{int(v // 1000)}k" if v % 1000 == 0 else f"{v / 1000:.1f}k"

            buckets.append(SalaryBandBucket(
                band_label=f"{_k_label(lower)}–{_k_label(upper)}",
                lower_bound=lower,
                upper_bound=upper,
                count=count,
                percentage=round(count / total * 100, 2),
            ))
        lower = upper

    return buckets


# ════════════════════════════════════════════════════════════════════
# /department-payroll   (SPECS.md endpoint — detailed version)
# ════════════════════════════════════════════════════════════════════
@router.get("/department-payroll", response_model=list[DepartmentPayroll])
def get_department_payroll(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            Department.id.label("dept_id"),
            Department.name.label("dept_name"),
            func.count(Employee.id).label("headcount"),
            func.sum(Employee.current_salary).label("payroll"),
            func.avg(Employee.current_salary).label("avg_sal"),
        )
        .join(Employee, Employee.department_id == Department.id)
        .where(Employee.is_active.is_(True))
        .group_by(Department.id, Department.name)
        .order_by(desc(func.sum(Employee.current_salary)))
    ).all()

    return [
        DepartmentPayroll(
            department_id=r.dept_id,
            department_name=r.dept_name,
            headcount=int(r.headcount),
            total_payroll=float(r.payroll),
            avg_salary=float(r.avg_sal),
            currency="USD",
        )
        for r in rows
    ]


# ════════════════════════════════════════════════════════════════════
# /summary   (SPECS.md full dashboard payload)
# ════════════════════════════════════════════════════════════════════
@router.get("/summary", response_model=InsightsSummary)
def get_summary(db: Session = Depends(get_db)):
    return InsightsSummary(
        org_kpis=get_kpis(db),
        by_country=get_by_country(None, db),
        by_job_title_country=get_by_job_title(None, db),
        salary_bands=get_salary_bands(25_000, None, None, db),
        department_payroll=get_department_payroll(db),
    )
