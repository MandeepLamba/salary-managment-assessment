"""
models.py — SQLAlchemy 2 ORM models.

Tables
------
departments     – organisational unit that employees belong to
employees       – core employee record (one row per person)
salary_history  – append-only log; every salary change creates a new row

Indexes
-------
See inline Index() declarations for composite DB indexes matching
the query patterns described in SPECS.md.
"""
import enum
from datetime import datetime, date

from sqlalchemy import (
    BigInteger, Boolean, Date, DateTime, Enum as SAEnum,
    ForeignKey, Index, Integer, Numeric, String, Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ── Enums ─────────────────────────────────────────────────────────────────────
class EmploymentType(str, enum.Enum):
    full_time = "full_time"
    part_time = "part_time"
    contract = "contract"
    intern = "intern"


class SalaryChangeReason(str, enum.Enum):
    initial = "initial"
    annual_review = "annual_review"
    promotion = "promotion"
    market_adjustment = "market_adjustment"
    correction = "correction"
    other = "other"


# ── Department ────────────────────────────────────────────────────────────────
class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationship
    employees: Mapped[list["Employee"]] = relationship(
        "Employee", back_populates="department", lazy="select"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Department id={self.id} name={self.name!r}>"


# ── Employee ──────────────────────────────────────────────────────────────────
class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True, index=True)
    job_title: Mapped[str] = mapped_column(String(120), nullable=False)
    country: Mapped[str] = mapped_column(String(80), nullable=False)
    employment_type: Mapped[EmploymentType] = mapped_column(
        SAEnum(EmploymentType, name="employment_type_enum"), nullable=False
    )
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    current_salary: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    department: Mapped["Department"] = relationship("Department", back_populates="employees")
    salary_history: Mapped[list["SalaryHistory"]] = relationship(
        "SalaryHistory", back_populates="employee"
        # ordering is applied explicitly in queries, not here
    )

    # ── Composite indexes for common query patterns ───────────────────────────
    __table_args__ = (
        Index("ix_employees_country_job_title", "country", "job_title"),
        Index("ix_employees_department_active", "department_id", "is_active"),
        Index("ix_employees_country_active", "country", "is_active"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Employee id={self.id} email={self.email!r}>"


# ── SalaryHistory ─────────────────────────────────────────────────────────────
class SalaryHistory(Base):
    """Append-only log — never UPDATE or DELETE rows here."""

    __tablename__ = "salary_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    salary: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[SalaryChangeReason] = mapped_column(
        SAEnum(SalaryChangeReason, name="salary_change_reason_enum"), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationship
    employee: Mapped["Employee"] = relationship("Employee", back_populates="salary_history")

    # Composite index for time-series queries per employee
    __table_args__ = (
        Index("ix_salary_history_employee_date", "employee_id", "effective_date"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<SalaryHistory id={self.id} employee_id={self.employee_id} salary={self.salary}>"
