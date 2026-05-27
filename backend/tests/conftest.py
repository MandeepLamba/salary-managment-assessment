"""
conftest.py — pytest fixtures for the salary-management backend.

Strategy
--------
* Use an **in-memory SQLite** database so tests never need a real PostgreSQL
  instance.  SQLAlchemy renders the same ORM queries; only dialect-specific
  features (e.g. server-side JSON ops) might differ.
* Each test gets a **fresh schema** (create_all / drop_all around the session)
  to guarantee isolation.
* A TestClient fixture wires FastAPI's dependency-injection so the router
  uses the test DB session, not the production one.
* A seed fixture pre-populates one Department and three Employees so
  read-path tests don't have to set up data themselves.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.database import Base, get_db
from app.main import app
from app.models import Department, Employee, SalaryHistory, EmploymentType, SalaryChangeReason
from datetime import date


# ── In-memory SQLite engine ───────────────────────────────────────────────────
SQLITE_URL = "sqlite:///:memory:"

engine_test = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False},
    # Use a single connection so in-memory DB persists across multiple
    # sessionmaker sessions within the same test.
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


# ── DB session fixture ────────────────────────────────────────────────────────
@pytest.fixture(scope="function")
def db_session(setup_database) -> Session:
    """Yield a test DB session; rolls back after each test."""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


# ── TestClient fixture ────────────────────────────────────────────────────────
@pytest.fixture(scope="function")
def client(db_session: Session) -> TestClient:
    """
    FastAPI TestClient that overrides the get_db dependency so every
    route handler receives the same in-memory SQLite session.
    """

    def override_get_db():
        try:
            yield db_session
        finally:
            pass  # lifecycle managed by db_session fixture

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ── Seed fixtures ─────────────────────────────────────────────────────────────
@pytest.fixture(scope="function")
def sample_department(db_session: Session) -> Department:
    """Persist one Department and return the ORM object."""
    dept = Department(name="Engineering", description="Software engineering team")
    db_session.add(dept)
    db_session.commit()
    db_session.refresh(dept)
    return dept


@pytest.fixture(scope="function")
def sample_employees(db_session: Session, sample_department: Department) -> list[Employee]:
    """
    Persist three Employees with salary-history seeds.

    Employee 1 – Senior Engineer (high salary)
    Employee 2 – Junior Engineer (low salary)
    Employee 3 – Product Manager (mid salary, different job title)
    """
    employees_data = [
        dict(
            first_name="Alice",
            last_name="Smith",
            email="alice@example.com",
            job_title="Senior Engineer",
            country="USA",
            employment_type=EmploymentType.full_time,
            department_id=sample_department.id,
            hire_date=date(2020, 3, 1),
            is_active=True,
            current_salary=120_000.00,
            currency="USD",
        ),
        dict(
            first_name="Bob",
            last_name="Jones",
            email="bob@example.com",
            job_title="Junior Engineer",
            country="USA",
            employment_type=EmploymentType.full_time,
            department_id=sample_department.id,
            hire_date=date(2022, 7, 15),
            is_active=True,
            current_salary=65_000.00,
            currency="USD",
        ),
        dict(
            first_name="Carol",
            last_name="Kim",
            email="carol@example.com",
            job_title="Product Manager",
            country="Canada",
            employment_type=EmploymentType.full_time,
            department_id=sample_department.id,
            hire_date=date(2021, 1, 10),
            is_active=True,
            current_salary=95_000.00,
            currency="USD",
        ),
    ]

    created: list[Employee] = []
    for data in employees_data:
        emp = Employee(**data)
        db_session.add(emp)
        db_session.flush()  # get emp.id without committing

        # Seed initial salary-history row for each employee
        history = SalaryHistory(
            employee_id=emp.id,
            salary=emp.current_salary,
            currency=emp.currency,
            effective_date=emp.hire_date,
            reason=SalaryChangeReason.initial,
            notes="Initial salary on hire",
        )
        db_session.add(history)
        created.append(emp)

    db_session.commit()
    for emp in created:
        db_session.refresh(emp)

    return created
