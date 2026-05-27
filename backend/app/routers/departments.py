"""
routers/departments.py — Department CRUD with headcount & payroll aggregation.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Department, Employee
from app.schemas import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
    DepartmentWithHeadcount,
    PaginatedResponse,
)

router = APIRouter()


# ── helpers ────────────────────────────────────────────────────────────────────
def _headcount_and_payroll(db: Session, dept_id: int) -> tuple[int, float]:
    """Return (active_headcount, total_payroll) for a department."""
    row = db.execute(
        select(
            func.count(Employee.id).label("headcount"),
            func.coalesce(func.sum(Employee.current_salary), 0).label("payroll"),
        ).where(
            Employee.department_id == dept_id,
            Employee.is_active.is_(True),
        )
    ).one()
    return int(row.headcount), float(row.payroll)


def _to_with_headcount(db: Session, dept: Department) -> DepartmentWithHeadcount:
    headcount, payroll = _headcount_and_payroll(db, dept.id)
    return DepartmentWithHeadcount(
        id=dept.id,
        name=dept.name,
        description=dept.description,
        created_at=dept.created_at,
        updated_at=dept.updated_at,
        headcount=headcount,
        total_payroll=payroll,
        currency="USD",
    )


def _get_or_404(db: Session, dept_id: int) -> Department:
    dept = db.get(Department, dept_id)
    if dept is None:
        raise HTTPException(status_code=404, detail=f"Department {dept_id} not found")
    return dept


# ── routes ─────────────────────────────────────────────────────────────────────
@router.get("", response_model=PaginatedResponse[DepartmentWithHeadcount])
def list_departments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(Department)
    if search:
        q = q.filter(Department.name.ilike(f"%{search}%"))
    total = q.count()
    depts = q.order_by(Department.name).offset((page - 1) * page_size).limit(page_size).all()
    items = [_to_with_headcount(db, d) for d in depts]
    pages = max(1, (total + page_size - 1) // page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.post("", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db)):
    # Check for duplicate name before attempting insert
    if db.query(Department).filter(Department.name == payload.name).first():
        raise HTTPException(status_code=409, detail=f"Department '{payload.name}' already exists")
    dept = Department(**payload.model_dump())
    db.add(dept)
    try:
        db.commit()
        db.refresh(dept)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Department '{payload.name}' already exists")
    return dept


@router.get("/{department_id}", response_model=DepartmentWithHeadcount)
def get_department(department_id: int, db: Session = Depends(get_db)):
    dept = _get_or_404(db, department_id)
    return _to_with_headcount(db, dept)


@router.patch("/{department_id}", response_model=DepartmentResponse)
def update_department(
    department_id: int, payload: DepartmentUpdate, db: Session = Depends(get_db)
):
    dept = _get_or_404(db, department_id)
    update_data = payload.model_dump(exclude_unset=True)

    # Guard duplicate name
    if "name" in update_data and update_data["name"] != dept.name:
        if db.query(Department).filter(Department.name == update_data["name"]).first():
            raise HTTPException(status_code=409, detail=f"Department '{update_data['name']}' already exists")

    for key, value in update_data.items():
        setattr(dept, key, value)

    try:
        db.commit()
        db.refresh(dept)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Department name already exists")
    return dept


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(department_id: int, db: Session = Depends(get_db)):
    dept = _get_or_404(db, department_id)

    active_count = db.query(Employee).filter(
        Employee.department_id == department_id,
        Employee.is_active.is_(True),
    ).count()
    if active_count > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete department with {active_count} active employee(s)",
        )

    db.delete(dept)
    db.commit()
