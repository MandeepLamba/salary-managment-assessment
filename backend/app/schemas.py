"""
schemas.py — Pydantic v2 request / response schemas.

Naming convention
-----------------
<Model>Base      – shared fields used for both create and update
<Model>Create    – fields required on creation (POST body)
<Model>Update    – all fields optional (PATCH body)
<Model>Response  – full shape returned to the client
<Model>List      – paginated list wrapper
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
    """
    current_salary is required on creation.
    A SalaryHistory row with reason='initial' is automatically created.
    """
    current_salary: float = Field(..., gt=0)

    @field_validator("current_salary")
    @classmethod
    def salary_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Salary must be positive")
        return v


class EmployeeUpdate(BaseModel):
    """All fields optional — only supplied fields are updated (PATCH semantics)."""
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


class SalaryUpdateRequest(BaseModel):
    """Used to change an employee's salary.  Always records a SalaryHistory row."""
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
    """Descriptive salary statistics for a cohort."""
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
    """A single bucket in a salary distribution histogram."""
    band_label: str          # e.g. "50k–75k"
    lower_bound: float
    upper_bound: float
    count: int
    percentage: float


class DepartmentPayroll(BaseModel):
    department_id: int
    department_name: str
    headcount: int
    total_payroll: float
    avg_salary: float
    currency: str


class OrgKPIs(BaseModel):
    """Organisation-level summary cards shown at the top of the Insights page."""
    total_employees: int
    active_employees: int
    total_annual_payroll: float
    avg_salary: float
    median_salary: float
    highest_salary: float
    lowest_salary: float
    num_departments: int
    num_countries: int


class InsightsSummary(BaseModel):
    org_kpis: OrgKPIs
    by_country: list[CountrySalaryStats]
    by_job_title_country: list[JobTitleCountrySalary]
    salary_bands: list[SalaryBandBucket]
    department_payroll: list[DepartmentPayroll]
