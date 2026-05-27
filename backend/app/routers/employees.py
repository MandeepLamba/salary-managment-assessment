"""
routers/employees.py — Employee CRUD + salary-update endpoints.

All list endpoints are paginated. No application logic is implemented yet —
only the router skeleton with correct signatures, status codes, and docstrings.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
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


@router.get(
    "",
    response_model=PaginatedResponse[EmployeeResponse],
    summary="List employees",
)
def list_employees(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, description="Full-text search on name / email / job title"),
    department_id: int | None = Query(None),
    country: str | None = Query(None),
    employment_type: str | None = Query(None),
    is_active: bool | None = Query(None),
    db: Session = Depends(get_db),
):
    """
    Return a paginated list of employees.

    Filters: department_id, country, employment_type, is_active.
    Search: case-insensitive LIKE on first_name, last_name, email, job_title.
    """
    raise NotImplementedError


@router.post(
    "",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create employee",
)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db)):
    """
    Create a new employee.

    Business rules enforced:
    - email must be unique (409 if duplicate)
    - department_id must reference an existing department (404 if not found)
    - current_salary must be > 0 (422 from Pydantic)
    - A SalaryHistory row with reason='initial' is auto-created.
    """
    raise NotImplementedError


@router.get(
    "/{employee_id}",
    response_model=EmployeeDetailResponse,
    summary="Get employee by ID",
)
def get_employee(employee_id: int, db: Session = Depends(get_db)):
    """Return a single employee with full salary history."""
    raise NotImplementedError


@router.patch(
    "/{employee_id}",
    response_model=EmployeeResponse,
    summary="Update employee (partial)",
)
def update_employee(
    employee_id: int, payload: EmployeeUpdate, db: Session = Depends(get_db)
):
    """
    Partially update an employee record.

    Notes:
    - email changes must remain unique
    - salary changes must go through PATCH /employees/{id}/salary
    """
    raise NotImplementedError


@router.delete(
    "/{employee_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-delete employee",
)
def delete_employee(employee_id: int, db: Session = Depends(get_db)):
    """
    Soft-delete: sets is_active=False.
    Returns 204 on success, 404 if not found.
    """
    raise NotImplementedError


@router.patch(
    "/{employee_id}/salary",
    response_model=SalaryHistoryResponse,
    summary="Update employee salary",
)
def update_salary(
    employee_id: int, payload: SalaryUpdateRequest, db: Session = Depends(get_db)
):
    """
    Change the employee's current_salary and append a SalaryHistory row.

    Business rules:
    - new_salary must be > 0
    - effective_date must not be in the future beyond today
    - records reason and optional notes
    """
    raise NotImplementedError


@router.get(
    "/{employee_id}/salary-history",
    response_model=list[SalaryHistoryResponse],
    summary="Get salary history for an employee",
)
def get_salary_history(employee_id: int, db: Session = Depends(get_db)):
    """Return all salary history rows for an employee, newest first."""
    raise NotImplementedError
