"""
conftest.py — pytest fixtures for the salary-management backend.

Strategy
--------
* In-memory SQLite database — no real Postgres needed.
* Fresh schema per test (create_all / drop_all).
* TestClient overrides get_db with the test session.
* Multiple seed fixtures with increasing richness.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from datetime import date

from app.database import Base, get_db
from app.main import app
from app.models import Department, Employee, SalaryHistory, EmploymentType, SalaryChangeReason


# ── In-memory SQLite engine (single shared connection for in-memory persistence)
SQLITE_URL = "sqlite:///:memory:"

engine_test = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False},
    # StaticPool: every engine.connect() returns the SAME underlying
    # connection, so the in-memory database is shared across all test
    # operations (create_all, sessions, inspector calls).
    poolclass=StaticPool,
    echo=False,
)

TestingSessionLocal = sessionmaker(
    bind=engine_test,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


# ── Schema lifecycle ──────────────────────────────────────────────────────────
@pytest.fixture(scope="function", autouse=True)
def setup_database():
    """Create all tables before each test, drop them after."""
    Base.metadata.create_all(bind=engine_test)
    yield
    Base.metadata.drop_all(bind=engine_test)


# ── DB session ────────────────────────────────────────────────────────────────
@pytest.fixture(scope="function")
def db_session(setup_database) -> Session:
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


# ── TestClient ────────────────────────────────────────────────────────────────
@pytest.fixture(scope="function")
def client(db_session: Session) -> TestClient:
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ── Seed: single department ────────────────────────────────────────────────────
@pytest.fixture(scope="function")
def sample_department(db_session: Session) -> Department:
    dept = Department(name="Engineering", description="Software engineering team")
    db_session.add(dept)
    db_session.commit()
    db_session.refresh(dept)
    return dept


# ── Seed: 3 employees in one department (for basic CRUD tests) ────────────────
@pytest.fixture(scope="function")
def sample_employees(db_session: Session, sample_department: Department) -> list[Employee]:
    """
    Alice  – Senior Engineer, USA,    $120 000
    Bob    – Junior Engineer, USA,    $ 65 000
    Carol  – Product Manager, Canada, $ 95 000
    """
    records = [
        dict(
            first_name="Alice", last_name="Smith",
            email="alice@example.com", job_title="Senior Engineer",
            country="USA", employment_type=EmploymentType.full_time,
            department_id=sample_department.id,
            hire_date=date(2020, 3, 1), is_active=True,
            current_salary=120_000.00, currency="USD",
        ),
        dict(
            first_name="Bob", last_name="Jones",
            email="bob@example.com", job_title="Junior Engineer",
            country="USA", employment_type=EmploymentType.full_time,
            department_id=sample_department.id,
            hire_date=date(2022, 7, 15), is_active=True,
            current_salary=65_000.00, currency="USD",
        ),
        dict(
            first_name="Carol", last_name="Kim",
            email="carol@example.com", job_title="Product Manager",
            country="Canada", employment_type=EmploymentType.full_time,
            department_id=sample_department.id,
            hire_date=date(2021, 1, 10), is_active=True,
            current_salary=95_000.00, currency="USD",
        ),
    ]

    created: list[Employee] = []
    for data in records:
        emp = Employee(**data)
        db_session.add(emp)
        db_session.flush()
        db_session.add(SalaryHistory(
            employee_id=emp.id,
            salary=emp.current_salary,
            currency=emp.currency,
            effective_date=emp.hire_date,
            reason=SalaryChangeReason.initial,
            notes="Initial salary on hire",
        ))
        created.append(emp)

    db_session.commit()
    for emp in created:
        db_session.refresh(emp)
    return created


# ── Seed: rich data for insights (2 depts, 2 countries, 4 job titles) ─────────
@pytest.fixture(scope="function")
def rich_seed(db_session: Session):
    """
    Engineering dept:
        Alice  – Senior Engineer, USA,    $120 000
        Bob    – Junior Engineer, USA,    $ 65 000
    Product dept:
        Carol  – Product Manager, Canada, $ 95 000
        Dave   – Data Scientist,  Canada, $110 000
        Eve    – Product Manager, USA,    $ 85 000

    Totals (all active):
        5 employees · 2 depts · 2 countries · 4 job titles
        Total payroll : 475 000
        Avg salary    : 95 000
        Median salary : 95 000 (sorted: 65k, 85k, 95k, 110k, 120k)
        Highest       : 120 000   Lowest : 65 000
    """
    dept_eng = Department(name="Engineering", description="Software engineering")
    dept_prod = Department(name="Product", description="Product management")
    db_session.add_all([dept_eng, dept_prod])
    db_session.flush()

    employees_data = [
        dict(
            first_name="Alice", last_name="Smith",
            email="alice@example.com", job_title="Senior Engineer",
            country="USA", employment_type=EmploymentType.full_time,
            department_id=dept_eng.id, hire_date=date(2020, 3, 1),
            is_active=True, current_salary=120_000.00, currency="USD",
        ),
        dict(
            first_name="Bob", last_name="Jones",
            email="bob@example.com", job_title="Junior Engineer",
            country="USA", employment_type=EmploymentType.full_time,
            department_id=dept_eng.id, hire_date=date(2022, 7, 15),
            is_active=True, current_salary=65_000.00, currency="USD",
        ),
        dict(
            first_name="Carol", last_name="Kim",
            email="carol@example.com", job_title="Product Manager",
            country="Canada", employment_type=EmploymentType.full_time,
            department_id=dept_prod.id, hire_date=date(2021, 1, 10),
            is_active=True, current_salary=95_000.00, currency="USD",
        ),
        dict(
            first_name="Dave", last_name="Brown",
            email="dave@example.com", job_title="Data Scientist",
            country="Canada", employment_type=EmploymentType.full_time,
            department_id=dept_prod.id, hire_date=date(2019, 6, 1),
            is_active=True, current_salary=110_000.00, currency="USD",
        ),
        dict(
            first_name="Eve", last_name="White",
            email="eve@example.com", job_title="Product Manager",
            country="USA", employment_type=EmploymentType.full_time,
            department_id=dept_prod.id, hire_date=date(2023, 3, 15),
            is_active=True, current_salary=85_000.00, currency="USD",
        ),
    ]

    created: list[Employee] = []
    for data in employees_data:
        emp = Employee(**data)
        db_session.add(emp)
        db_session.flush()
        db_session.add(SalaryHistory(
            employee_id=emp.id,
            salary=emp.current_salary,
            currency=emp.currency,
            effective_date=emp.hire_date,
            reason=SalaryChangeReason.initial,
            notes="Initial salary on hire",
        ))
        created.append(emp)

    db_session.commit()
    for emp in created:
        db_session.refresh(emp)

    return {"engineering": dept_eng, "product": dept_prod, "employees": created}
