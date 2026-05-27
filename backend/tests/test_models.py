"""
test_models.py — Verify that all tables, columns, and indexes are declared
exactly as documented in SPECS.md §1.

We inspect Base.metadata (the ORM's source of truth) rather than querying a
live database, so these tests are dialect-independent and never have caching
issues.
"""
import pytest
from sqlalchemy import inspect as sa_inspect

from app.database import Base
from app.models import Department, Employee, SalaryHistory, EmploymentType, SalaryChangeReason


def col_names(table_name: str) -> set[str]:
    return {c.name for c in Base.metadata.tables[table_name].columns}


def idx_names(table_name: str) -> set[str]:
    return {i.name for i in Base.metadata.tables[table_name].indexes}


# ── departments table ─────────────────────────────────────────────────────────
class TestDepartmentsTable:
    def test_table_registered_in_metadata(self):
        assert "departments" in Base.metadata.tables

    def test_required_columns(self):
        required = {"id", "name", "description", "created_at", "updated_at"}
        assert required.issubset(col_names("departments"))

    def test_name_is_unique(self):
        name_col = Base.metadata.tables["departments"].c["name"]
        assert name_col.unique is True or any(
            "name" in [c.name for c in idx.columns]
            for idx in Base.metadata.tables["departments"].indexes
            if idx.unique
        )

    def test_id_is_primary_key(self):
        pk = Base.metadata.tables["departments"].primary_key
        assert "id" in {c.name for c in pk.columns}


# ── employees table ───────────────────────────────────────────────────────────
class TestEmployeesTable:
    def test_table_registered_in_metadata(self):
        assert "employees" in Base.metadata.tables

    def test_required_columns(self):
        required = {
            "id", "first_name", "last_name", "email", "job_title",
            "country", "employment_type", "department_id", "hire_date",
            "is_active", "current_salary", "currency",
            "created_at", "updated_at",
        }
        assert required.issubset(col_names("employees"))

    def test_email_unique_index_declared(self):
        # email column itself has unique=True OR there is a unique index on it
        email_col = Base.metadata.tables["employees"].c["email"]
        has_col_unique = email_col.unique is True
        has_idx_unique = any(
            "email" in {c.name for c in idx.columns} and idx.unique
            for idx in Base.metadata.tables["employees"].indexes
        )
        assert has_col_unique or has_idx_unique

    def test_composite_index_country_job_title(self):
        assert "ix_employees_country_job_title" in idx_names("employees")

    def test_composite_index_department_active(self):
        assert "ix_employees_department_active" in idx_names("employees")

    def test_composite_index_country_active(self):
        assert "ix_employees_country_active" in idx_names("employees")

    def test_department_fk_declared(self):
        fks = list(Base.metadata.tables["employees"].foreign_keys)
        fk_targets = {fk.target_fullname for fk in fks}
        assert "departments.id" in fk_targets

    def test_id_is_primary_key(self):
        pk = Base.metadata.tables["employees"].primary_key
        assert "id" in {c.name for c in pk.columns}


# ── salary_history table ──────────────────────────────────────────────────────
class TestSalaryHistoryTable:
    def test_table_registered_in_metadata(self):
        assert "salary_history" in Base.metadata.tables

    def test_required_columns(self):
        required = {
            "id", "employee_id", "salary", "currency",
            "effective_date", "reason", "notes", "recorded_at",
        }
        assert required.issubset(col_names("salary_history"))

    def test_composite_index_employee_date(self):
        assert "ix_salary_history_employee_date" in idx_names("salary_history")

    def test_employee_fk_cascades(self):
        fks = list(Base.metadata.tables["salary_history"].foreign_keys)
        for fk in fks:
            if fk.target_fullname == "employees.id":
                assert fk.ondelete.upper() == "CASCADE"
                return
        pytest.fail("No FK to employees.id found in salary_history")


# ── Enum correctness ──────────────────────────────────────────────────────────
class TestEnums:
    def test_employment_type_values(self):
        assert {e.value for e in EmploymentType} == {
            "full_time", "part_time", "contract", "intern",
        }

    def test_salary_change_reason_values(self):
        assert {e.value for e in SalaryChangeReason} == {
            "initial", "annual_review", "promotion",
            "market_adjustment", "correction", "other",
        }


# ── Relationship sanity (ORM level) ──────────────────────────────────────────
class TestRelationships:
    def test_department_has_employees_relationship(self):
        assert hasattr(Department, "employees")

    def test_employee_has_department_relationship(self):
        assert hasattr(Employee, "department")

    def test_employee_has_salary_history_relationship(self):
        assert hasattr(Employee, "salary_history")

    def test_salary_history_has_employee_relationship(self):
        assert hasattr(SalaryHistory, "employee")
