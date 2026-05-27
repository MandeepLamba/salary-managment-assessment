"""
schemas.py — Pydantic v2 request / response schemas.
"""
from datetime import date, datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models import EmploymentType, SalaryChangeReason


# ── Generic paginated list ────────────────────────────────────────────────────
T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


# ── Department ────────────────────────────────────────────────────────────────
class DepartmentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str | None = Field(None, max_length=1000)


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = None


class DepartmentResponse(DepartmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class DepartmentWithHeadcount(DepartmentResponse):
    headcount: int = 0
    total_payroll: float = 0.0
    currency: str = "USD"


# ── Salary History ────────────────────────────────────────────────────────────
class SalaryHistoryBase(BaseModel):
    salary: float = Field(..., gt=0, description="Must be a positive number")
    currency: str = Field("USD", min_length=3, max_length=3)
    effective_date: date
    reason: SalaryChangeReason
    notes: str | None = Field(None, max_length=500)


class SalaryHistoryCreate(SalaryHistoryBase):
    pass


class SalaryHistoryResponse(SalaryHistoryBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    recorded_at: datetime


# ── Employee ──────────────────────────────────────────────────────────────────
class EmployeeBase(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=80)
    last_name: str = Field(..., min_length=1, max_length=80)
    email: EmailStr
    job_title: str = Field(..., min_length=1, max_length=120)
    country: str = Field(..., min_length=1, max_length=80)
    employment_type: EmploymentType
    department_id: int
    hire_date: date
    currency: str = Field("USD", min_length=3, max_length=3)


class EmployeeCreate(EmployeeBase):
    """current_salary required on creation; auto-creates initial SalaryHistory row."""
    current_salary: float = Field(..., gt=0)

    @field_validator("current_salary")
    @classmethod
    def salary_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Salary must be positive")
        return v


class EmployeeUpdate(BaseModel):
    """
    PATCH semantics — all fields optional.
    If current_salary is supplied and differs from the stored value,
    the router auto-creates a SalaryHistory record.
    """
    first_name: str | None = Field(None, min_length=1, max_length=80)
    last_name: str | None = Field(None, min_length=1, max_length=80)
    email: EmailStr | None = None
    job_title: str | None = Field(None, min_length=1, max_length=120)
    country: str | None = Field(None, min_length=1, max_length=80)
    employment_type: EmploymentType | None = None
    department_id: int | None = None
    hire_date: date | None = None
    is_active: bool | None = None
    currency: str | None = Field(None, min_length=3, max_length=3)
    current_salary: float | None = Field(None, gt=0)


class SalaryUpdateRequest(BaseModel):
    """Dedicated salary-change endpoint — always records a SalaryHistory row."""
    new_salary: float = Field(..., gt=0)
    currency: str = Field("USD", min_length=3, max_length=3)
    effective_date: date
    reason: SalaryChangeReason
    notes: str | None = Field(None, max_length=500)


class EmployeeResponse(EmployeeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    current_salary: float
    created_at: datetime
    updated_at: datetime
    department: DepartmentResponse | None = None


class EmployeeDetailResponse(EmployeeResponse):
    salary_history: list[SalaryHistoryResponse] = []


# ── Insight schemas ───────────────────────────────────────────────────────────
class SalaryStats(BaseModel):
    count: int
    min_salary: float
    max_salary: float
    avg_salary: float
    median_salary: float
    p25_salary: float
    p75_salary: float


class CountrySalaryStats(SalaryStats):
    country: str


class JobTitleCountrySalary(BaseModel):
    job_title: str
    country: str
    avg_salary: float
    count: int


class SalaryBandBucket(BaseModel):
    band_label: str
    lower_bound: float
    upper_bound: float
    count: int
    percentage: float


class DepartmentPayroll(BaseModel):
    """Used by SPECS.md /insights/department-payroll endpoint."""
    department_id: int
    department_name: str
    headcount: int
    total_payroll: float
    avg_salary: float
    currency: str


class DepartmentInsight(BaseModel):
    """Used by /insights/by-department endpoint (task spec)."""
    department_id: int
    department_name: str
    employee_count: int
    avg_salary: float
    total_payroll: float


class OrgKPIs(BaseModel):
    """Full KPI set from SPECS.md /insights/kpis."""
    total_employees: int
    active_employees: int
    total_annual_payroll: float
    avg_salary: float
    median_salary: float
    highest_salary: float
    lowest_salary: float
    num_departments: int
    num_countries: int


class OrgOverview(BaseModel):
    """Condensed overview for /insights/overview (task spec)."""
    total_employees: int
    active_employees: int
    total_payroll: float
    avg_salary: float
    countries_count: int
    departments_count: int
    highest_paid: float
    lowest_paid: float


class InsightsSummary(BaseModel):
    org_kpis: OrgKPIs
    by_country: list[CountrySalaryStats]
    by_job_title_country: list[JobTitleCountrySalary]
    salary_bands: list[SalaryBandBucket]
    department_payroll: list[DepartmentPayroll]
