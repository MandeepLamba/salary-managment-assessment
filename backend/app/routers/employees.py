"""
routers/employees.py — Employee CRUD, salary updates, meta endpoints.

Route order matters: /meta/* paths must be declared BEFORE /{employee_id}
so FastAPI does not try to coerce "meta" to an integer.
"""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, distinct, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Department, Employee, SalaryHistory, SalaryChangeReason
from app.schemas import (
    EmployeeCreate,
    EmployeeDetailResponse,
    EmployeeResponse,
    EmployeeUpdate,
    PaginatedResponse,
    SalaryHistoryResponse,
    SalaryUpdateRequest,
)

router = APIRouter()


# ── helpers ────────────────────────────────────────────────────────────────────
def _get_or_404(db: Session, emp_id: int) -> Employee:
    emp = db.get(Employee, emp_id, options=[joinedload(Employee.department)])
    if emp is None:
        raise HTTPException(status_code=404, detail=f"Employee {emp_id} not found")
    return emp


def _record_salary_history(
    db: Session,
    emp: Employee,
    new_salary: float,
    currency: str,
    effective_date: date,
    reason: SalaryChangeReason,
    notes: str | None = None,
) -> SalaryHistory:
    history = SalaryHistory(
        employee_id=emp.id,
        salary=new_salary,
        currency=currency,
        effective_date=effective_date,
        reason=reason,
        notes=notes,
    )
    db.add(history)
    return history


def _build_list_query(
    db: Session,
    search: str | None,
    department_id: int | None,
    country: str | None,
    job_title: str | None,
    employment_type: str | None,
    is_active: bool | None,
    min_salary: float | None,
    max_salary: float | None,
    sort_by: str | None,
    sort_dir: str,
):
    q = db.query(Employee).options(joinedload(Employee.department))

    if search:
        term = f"%{search}%"
        q = q.filter(
            or_(
                Employee.first_name.ilike(term),
                Employee.last_name.ilike(term),
                Employee.email.ilike(term),
                Employee.job_title.ilike(term),
            )
        )
    if department_id is not None:
        q = q.filter(Employee.department_id == department_id)
    if country is not None:
        q = q.filter(Employee.country == country)
    if job_title is not None:
        q = q.filter(Employee.job_title == job_title)
    if employment_type is not None:
        q = q.filter(Employee.employment_type == employment_type)
    if is_active is not None:
        q = q.filter(Employee.is_active.is_(is_active))
    if min_salary is not None:
        q = q.filter(Employee.current_salary >= min_salary)
    if max_salary is not None:
        q = q.filter(Employee.current_salary <= max_salary)

    # Sorting
    _sort_map = {
        "salary": Employee.current_salary,
        "email": Employee.email,
        "job_title": Employee.job_title,
        "country": Employee.country,
        "first_name": Employee.first_name,
        "last_name": Employee.last_name,
        "hire_date": Employee.hire_date,
        "created_at": Employee.created_at,
    }
    col = _sort_map.get(sort_by, Employee.id) if sort_by else Employee.id
    q = q.order_by(desc(col) if sort_dir == "desc" else asc(col))

    return q


# ════════════════════════════════════════════════════════════════════
# META endpoints (must come before /{employee_id})
# ════════════════════════════════════════════════════════════════════
@router.get("/meta/countries", response_model=list[str], summary="Distinct country values")
def get_meta_countries(db: Session = Depends(get_db)):
    """Return sorted list of distinct active-employee countries."""
    rows = (
        db.query(distinct(Employee.country))
        .filter(Employee.is_active.is_(True))
        .order_by(Employee.country)
        .all()
    )
    return [r[0] for r in rows]


@router.get("/meta/job-titles", response_model=list[str], summary="Distinct job title values")
def get_meta_job_titles(db: Session = Depends(get_db)):
    """Return sorted list of distinct active-employee job titles."""
    rows = (
        db.query(distinct(Employee.job_title))
        .filter(Employee.is_active.is_(True))
        .order_by(Employee.job_title)
        .all()
    )
    return [r[0] for r in rows]


# ════════════════════════════════════════════════════════════════════
# LIST + CREATE
# ════════════════════════════════════════════════════════════════════
@router.get("", response_model=PaginatedResponse[EmployeeResponse], summary="List employees")
def list_employees(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    department_id: int | None = Query(None),
    country: str | None = Query(None),
    job_title: str | None = Query(None),
    employment_type: str | None = Query(None),
    is_active: bool | None = Query(None),
    min_salary: float | None = Query(None, gt=0),
    max_salary: float | None = Query(None, gt=0),
    sort_by: str | None = Query(None, description="salary|email|job_title|country|first_name|last_name"),
    sort_dir: str = Query("asc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
):
    q = _build_list_query(
        db, search, department_id, country, job_title, employment_type,
        is_active, min_salary, max_salary, sort_by, sort_dir,
    )
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    pages = max(1, (total + page_size - 1) // page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.post("", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db)):
    # Validate department exists
    if not db.get(Department, payload.department_id):
        raise HTTPException(status_code=404, detail=f"Department {payload.department_id} not found")

    # Check email uniqueness
    if db.query(Employee).filter(Employee.email == str(payload.email)).first():
        raise HTTPException(status_code=409, detail=f"Email '{payload.email}' already in use")

    data = payload.model_dump()
    emp = Employee(**data)
    db.add(emp)
    try:
        db.flush()  # get emp.id
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Email '{payload.email}' already in use")

    # Auto-create initial salary history
    _record_salary_history(
        db, emp,
        new_salary=float(emp.current_salary),
        currency=emp.currency,
        effective_date=emp.hire_date,
        reason=SalaryChangeReason.initial,
        notes="Initial salary on hire",
    )
    db.commit()
    db.refresh(emp)
    # Re-load with department
    return db.get(Employee, emp.id, options=[joinedload(Employee.department)])


# ════════════════════════════════════════════════════════════════════
# GET / PATCH / DELETE  /{employee_id}
# ════════════════════════════════════════════════════════════════════
@router.get("/{employee_id}", response_model=EmployeeDetailResponse)
def get_employee(employee_id: int, db: Session = Depends(get_db)):
    emp = _get_or_404(db, employee_id)
    # Load salary history ordered newest first
    history = (
        db.query(SalaryHistory)
        .filter(SalaryHistory.employee_id == employee_id)
        .order_by(desc(SalaryHistory.effective_date), desc(SalaryHistory.recorded_at))
        .all()
    )
    # Build detail response manually to attach ordered history
    emp_dict = {
        col: getattr(emp, col)
        for col in [
            "id", "first_name", "last_name", "email", "job_title", "country",
            "employment_type", "department_id", "hire_date", "is_active",
            "current_salary", "currency", "created_at", "updated_at",
        ]
    }
    emp_dict["department"] = emp.department
    emp_dict["salary_history"] = history
    return EmployeeDetailResponse.model_validate(emp_dict)


@router.patch("/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: int, payload: EmployeeUpdate, db: Session = Depends(get_db)
):
    emp = _get_or_404(db, employee_id)
    update_data = payload.model_dump(exclude_unset=True)

    # Guard duplicate email
    new_email = update_data.get("email")
    if new_email and str(new_email) != emp.email:
        if db.query(Employee).filter(Employee.email == str(new_email)).first():
            raise HTTPException(status_code=409, detail=f"Email '{new_email}' already in use")

    # Handle salary change → auto-create history if value changed
    new_salary = update_data.pop("current_salary", None)
    if new_salary is not None:
        if float(new_salary) != float(emp.current_salary):
            _record_salary_history(
                db, emp,
                new_salary=float(new_salary),
                currency=update_data.get("currency", emp.currency),
                effective_date=date.today(),
                reason=SalaryChangeReason.other,
                notes="Salary updated via employee PATCH",
            )
            emp.current_salary = new_salary

    for key, value in update_data.items():
        setattr(emp, key, value)

    try:
        db.commit()
        db.refresh(emp)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already in use")

    return db.get(Employee, emp.id, options=[joinedload(Employee.department)])


@router.delete("/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee(employee_id: int, db: Session = Depends(get_db)):
    emp = _get_or_404(db, employee_id)
    emp.is_active = False
    db.commit()


# ════════════════════════════════════════════════════════════════════
# SALARY  /{employee_id}/salary
# ════════════════════════════════════════════════════════════════════
@router.patch("/{employee_id}/salary", response_model=SalaryHistoryResponse)
def update_salary(
    employee_id: int, payload: SalaryUpdateRequest, db: Session = Depends(get_db)
):
    emp = _get_or_404(db, employee_id)
    history = _record_salary_history(
        db, emp,
        new_salary=payload.new_salary,
        currency=payload.currency,
        effective_date=payload.effective_date,
        reason=payload.reason,
        notes=payload.notes,
    )
    emp.current_salary = payload.new_salary
    emp.currency = payload.currency
    db.commit()
    db.refresh(history)
    return history


@router.get("/{employee_id}/salary-history", response_model=list[SalaryHistoryResponse])
def get_salary_history(employee_id: int, db: Session = Depends(get_db)):
    _get_or_404(db, employee_id)  # raises 404 if missing
    return (
        db.query(SalaryHistory)
        .filter(SalaryHistory.employee_id == employee_id)
        .order_by(desc(SalaryHistory.effective_date), desc(SalaryHistory.recorded_at))
        .all()
    )
