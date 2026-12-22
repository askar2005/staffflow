import os
from collections.abc import Generator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Ensure test settings are available even before importing app
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-with-at-least-32-chars")
os.environ.setdefault("ENVIRONMENT", "test")

from app.core.database import get_db  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AcademicYear,
    Base,
    Department,
    EmploymentStatus,
    Semester,
    Staff,
    StaffQualification,
    StaffSubjectEligibility,
    Student,
    User,
    UserRole,
)

TEST_DB_URL = os.getenv("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:")

engine_kwargs: dict = {"future": True}
if TEST_DB_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
    engine_kwargs["poolclass"] = StaticPool

test_engine = create_engine(TEST_DB_URL, **engine_kwargs)

if TEST_DB_URL.startswith("sqlite"):

    @event.listens_for(test_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,
)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def hod_user(db_session: Session) -> User:
    user = User(
        email="hod@staffflow.edu",
        full_name="Dr. Meera Nair",
        password_hash=hash_password("HodPass@123"),
        role=UserRole.HOD,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def seed_academic_context(db_session: Session, hod_user: User) -> dict:
    dept = Department(
        code="CSE",
        name="Computer Science and Engineering",
        hod_user_id=hod_user.id,
        is_active=True,
    )
    year = AcademicYear(
        name="2026-2027",
        start_date=date(2026, 7, 1),
        end_date=date(2027, 5, 31),
        is_active=True,
    )
    db_session.add_all([dept, year])
    db_session.flush()

    sem = Semester(
        academic_year_id=year.id,
        number=3,
        name="Semester 3",
        is_active=True,
    )
    db_session.add(sem)
    db_session.flush()

    fac_user = User(
        email="faculty1@staffflow.edu",
        full_name="Prof. Arun Verma",
        password_hash=hash_password("FacultyPass@123"),
        role=UserRole.FACULTY,
        is_active=True,
    )
    stu_user = User(
        email="student1@staffflow.edu",
        full_name="Riya Sharma",
        password_hash=hash_password("StudentPass@123"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([fac_user, stu_user])
    db_session.flush()

    staff = Staff(
        user_id=fac_user.id,
        department_id=dept.id,
        staff_id="FAC-101",
        full_name="Prof. Arun Verma",
        email="faculty1@staffflow.edu",
        phone="+91-9876543210",
        designation="Associate Professor",
        employment_status=EmploymentStatus.PERMANENT,
        max_weekly_workload=16,
        is_active=True,
    )
    db_session.add(staff)
    db_session.flush()

    db_session.add(
        StaffQualification(
            staff_id=staff.id,
            qualification="Ph.D.",
            specialization="Distributed Systems",
            is_primary=True,
        )
    )
    db_session.add(
        StaffSubjectEligibility(
            staff_id=staff.id,
            subject_code="CS301",
            subject_name="Operating Systems",
            semester_number=3,
        )
    )

    student = Student(
        user_id=stu_user.id,
        department_id=dept.id,
        academic_year_id=year.id,
        semester_id=sem.id,
        register_number="24CSE001",
        full_name="Riya Sharma",
        email="student1@staffflow.edu",
        phone="+91-9123456780",
        current_year=2,
        section="A",
        admission_year=2024,
        is_active=True,
    )
    db_session.add(student)
    db_session.commit()

    return {
        "department": dept,
        "academic_year": year,
        "semester": sem,
        "faculty_user": fac_user,
        "staff": staff,
        "student_user": stu_user,
        "student": student,
    }


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(subject=str(user.id), role=user.role.value)
    return {"Authorization": f"Bearer {token}"}
