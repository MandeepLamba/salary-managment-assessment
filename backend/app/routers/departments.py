"""
routers/departments.py — Department CRUD endpoints.
"""
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
    DepartmentWithHeadcount,
    PaginatedResponse,
)

router = APIRouter()


@router.get(
    "",
    response_model=PaginatedResponse[DepartmentWithHeadcount],
    summary="List departments",
)
def list_departments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """
    Return paginated list of departments.
    Each item includes headcount (active employees) and total payroll.
    """
    raise NotImplementedError


@router.post(
    "",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create department",
)
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db)):
    """
    Create a new department.
    name must be unique (409 if duplicate).
    """
    raise NotImplementedError


@router.get(
    "/{department_id}",
    response_model=DepartmentWithHeadcount,
    summary="Get department by ID",
)
def get_department(department_id: int, db: Session = Depends(get_db)):
    """Return a single department with headcount and payroll totals."""
    raise NotImplementedError


@router.patch(
    "/{department_id}",
    response_model=DepartmentResponse,
    summary="Update department (partial)",
)
def update_department(
    department_id: int, payload: DepartmentUpdate, db: Session = Depends(get_db)
):
    """Partially update a department. name must remain unique."""
    raise NotImplementedError


@router.delete(
    "/{department_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete department",
)
def delete_department(department_id: int, db: Session = Depends(get_db)):
    """
    Hard-delete a department.
    Returns 409 if active employees are still assigned to it.
    """
    raise NotImplementedError
