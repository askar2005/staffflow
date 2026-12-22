import base64
import uuid
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Department,
    Notification,
    Section,
    Staff,
    Student,
    TimetableSession,
    TimetableSessionSection,
    User,
    UserRole,
)
from app.models.class_reporting import ReportPriority, ReportStatus, SessionIncident
from tests.integration.test_notifications_phase5 import (
    _setup_published_timetable_with_two_faculty,
)
from tests.integration.test_leavesub_phase4 import auth_headers


def _past_monday() -> date:
    today = date.today()
    days_since_monday = today.weekday()
    # Always pick a Monday at least 7 days ago (or today if Monday) so it is <= today
    return today - timedelta(days=days_since_monday + 7)


def test_student_reporting_context_validation_snapshot_and_attachments(
    client: TestClient,
    db_session: Session,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    ctx = _setup_published_timetable_with_two_faculty(
        client, db_session, hod_user, seed_academic_context
    )
    student_user: User = seed_academic_context["student_user"]
    report_day = _past_monday()

    # 1. Context resolution returns student's scheduled sessions for that Monday
    ctx_resp = client.get(
        f"/api/v1/student/reports/context?target_date={report_day.isoformat()}",
        headers=auth_headers(student_user),
    )
    assert ctx_resp.status_code == 200
    body = ctx_resp.json()
    assert body["can_report_session"] is True
    assert len(body["sessions"]) >= 1
    assert len(body["categories"]) >= 9
    sess = body["sessions"][0]

    # 2. Future date context & submission must be rejected
    future_day = date.today() + timedelta(days=5)
    fut_ctx = client.get(
        f"/api/v1/student/reports/context?target_date={future_day.isoformat()}",
        headers=auth_headers(student_user),
    )
    assert fut_ctx.status_code == 200
    assert fut_ctx.json()["can_report_session"] is False

    fut_sub = client.post(
        "/api/v1/student/reports",
        headers=auth_headers(student_user),
        json={
            "report_date": future_day.isoformat(),
            "timetable_session_id": sess["timetable_session_id"],
            "category_code": "CLASS_NOT_CONDUCTED",
            "description": "Future date should not be accepted.",
        },
    )
    assert fut_sub.status_code == 400

    # 3. Invalid attachment extension rejected
    bad_att = client.post(
        "/api/v1/student/reports",
        headers=auth_headers(student_user),
        json={
            "report_date": report_day.isoformat(),
            "timetable_session_id": sess["timetable_session_id"],
            "category_code": "CLASS_NOT_CONDUCTED",
            "description": "Class was not conducted during period.",
            "attachment": {
                "file_name": "script.exe",
                "mime_type": "application/octet-stream",
                "content_base64": base64.b64encode(b"bad").decode(),
            },
        },
    )
    assert bad_att.status_code == 400

    # 4. Valid submission with PDF attachment
    valid_pdf = base64.b64encode(b"%PDF-1.4 sample evidence").decode()
    sub_resp = client.post(
        "/api/v1/student/reports",
        headers=auth_headers(student_user),
        json={
            "report_date": report_day.isoformat(),
            "timetable_session_id": sess["timetable_session_id"],
            "category_code": "CLASS_NOT_CONDUCTED",
            "description": "Scheduled class was not conducted and no prior notice was given.",
            "attachment": {
                "file_name": "classroom_photo.pdf",
                "mime_type": "application/pdf",
                "content_base64": valid_pdf,
            },
        },
    )
    assert sub_resp.status_code == 201
    rep = sub_resp.json()
    assert rep["report_code"].startswith("REP-")
    assert rep["status"] == "PENDING_VERIFICATION"
    assert rep["subject_code"] == sess["subject_code"]
    assert rep["original_staff_name"] == sess["original_staff_name"]
    assert len(rep["attachments"]) == 1
    att_id = rep["attachments"][0]["id"]

    # 5. Duplicate submission by same student for same session & category blocked
    dup_resp = client.post(
        "/api/v1/student/reports",
        headers=auth_headers(student_user),
        json={
            "report_date": report_day.isoformat(),
            "timetable_session_id": sess["timetable_session_id"],
            "category_code": "CLASS_NOT_CONDUCTED",
            "description": "Trying to submit duplicate report for the same session.",
        },
    )
    assert dup_resp.status_code == 409

    # 6. Student cannot report a session belonging to another section
    other_sec = Section(
        department_id=seed_academic_context["department"].id,
        academic_year_id=seed_academic_context["academic_year"].id,
        semester_id=seed_academic_context["semester"].id,
        name="Z",
        year_of_study=2,
        student_strength=40,
        is_active=True,
    )
    db_session.add(other_sec)
    db_session.flush()
    other_stu_user = User(
        email="othersec.stu@staffflow.edu",
        full_name="Other Section Student",
        password_hash=hash_password("Pass@123"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(other_stu_user)
    db_session.flush()
    db_session.add(
        Student(
            user_id=other_stu_user.id,
            department_id=seed_academic_context["department"].id,
            academic_year_id=seed_academic_context["academic_year"].id,
            semester_id=seed_academic_context["semester"].id,
            register_number="24CSZ01",
            full_name="Other Section Student",
            email="othersec.stu@staffflow.edu",
            phone="9000000001",
            current_year=2,
            section="Z",
            admission_year=2024,
            is_active=True,
        )
    )
    db_session.commit()

    cross_sec_resp = client.post(
        "/api/v1/student/reports",
        headers=auth_headers(other_stu_user),
        json={
            "report_date": report_day.isoformat(),
            "timetable_session_id": sess["timetable_session_id"],
            "category_code": "CLASS_NOT_CONDUCTED",
            "description": "Trying to report another section's class.",
        },
    )
    assert cross_sec_resp.status_code == 403

    # 7. Other student cannot view or download original student's report or attachment
    assert (
        client.get(
            f"/api/v1/student/reports/{rep['id']}",
            headers=auth_headers(other_stu_user),
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/report-attachments/{att_id}",
            headers=auth_headers(other_stu_user),
        ).status_code
        == 403
    )
    # Original student and HOD CAN download
    assert (
        client.get(
            f"/api/v1/report-attachments/{att_id}",
            headers=auth_headers(student_user),
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/report-attachments/{att_id}",
            headers=auth_headers(hod_user),
        ).status_code
        == 200
    )

    # 8. Student receives acknowledgement notification
    stu_notifs = list(
        db_session.scalars(
            select(Notification).where(Notification.recipient_user_id == student_user.id)
        ).all()
    )
    assert any(rep["report_code"] in n.title for n in stu_notifs)


def test_combined_lab_incident_grouping_and_priority_escalation(
    client: TestClient,
    db_session: Session,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    ctx = _setup_published_timetable_with_two_faculty(
        client, db_session, hod_user, seed_academic_context
    )
    tt_id = uuid.UUID(ctx["tt_id"])
    lab_sess = db_session.scalar(
        select(TimetableSession).where(
            TimetableSession.timetable_id == tt_id,
            TimetableSession.is_combined_lab.is_(True),
        )
    )
    assert lab_sess is not None
    # Find participating sections (A and B)
    sec_links = list(
        db_session.scalars(
            select(TimetableSessionSection).where(TimetableSessionSection.session_id == lab_sess.id)
        ).all()
    )
    assert len(sec_links) >= 2
    sec_a = db_session.get(Section, sec_links[0].section_id)
    sec_b = db_session.get(Section, sec_links[1].section_id)
    assert sec_a is not None and sec_b is not None

    # Create 2 more students: one in Section A, one in Section B
    stu_a1 = seed_academic_context["student_user"]
    extra_users: list[User] = []
    for idx, (sec_obj, reg) in enumerate(
        [
            (sec_a, "24CSA99"),
            (sec_b, "24CSB99"),
        ]
    ):
        u = User(
            email=f"lab.stu{idx}@staffflow.edu",
            full_name=f"Lab Student {idx}",
            password_hash=hash_password("Pass@123"),
            role=UserRole.STUDENT,
            is_active=True,
        )
        db_session.add(u)
        db_session.flush()
        db_session.add(
            Student(
                user_id=u.id,
                department_id=seed_academic_context["department"].id,
                academic_year_id=seed_academic_context["academic_year"].id,
                semester_id=seed_academic_context["semester"].id,
                register_number=reg,
                full_name=f"Lab Student {idx}",
                email=u.email,
                phone=f"911111110{idx}",
                current_year=sec_obj.year_of_study,
                section=sec_obj.name,
                admission_year=2024,
                is_active=True,
            )
        )
        extra_users.append(u)
    db_session.commit()

    report_day = _past_monday()
    all_reporters = [stu_a1, *extra_users]
    report_ids: list[str] = []
    for u in all_reporters:
        resp = client.post(
            "/api/v1/student/reports",
            headers=auth_headers(u),
            json={
                "report_date": report_day.isoformat(),
                "timetable_session_id": str(lab_sess.id),
                "category_code": "FACULTY_DID_NOT_ARRIVE",
                "description": "Combined lab faculty did not arrive for the session.",
            },
        )
        assert resp.status_code == 201
        report_ids.append(resp.json()["id"])

    # All 3 reports (across Section A and Section B) must be grouped into ONE SessionIncident
    incidents = list(
        db_session.scalars(
            select(SessionIncident).where(SessionIncident.timetable_session_id == lab_sess.id)
        ).all()
    )
    assert len(incidents) == 1
    inc = incidents[0]
    assert inc.report_count == 3
    assert inc.priority == ReportPriority.HIGH
    assert inc.is_combined_lab is True

    # HOD incident detail lists all 3 individual reports
    inc_detail = client.get(
        f"/api/v1/hod/incidents/{inc.id}",
        headers=auth_headers(hod_user),
    )
    assert inc_detail.status_code == 200
    assert len(inc_detail.json()["reports"]) == 3


def test_hod_verification_faculty_response_privacy_and_analytics(
    client: TestClient,
    db_session: Session,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    ctx = _setup_published_timetable_with_two_faculty(
        client, db_session, hod_user, seed_academic_context
    )
    student_user: User = seed_academic_context["student_user"]
    fac1_user: User = seed_academic_context["faculty_user"]
    fac2_user: User = ctx["staff2"].user
    assert fac2_user is not None

    report_day = _past_monday()
    ctx_resp = client.get(
        f"/api/v1/student/reports/context?target_date={report_day.isoformat()}",
        headers=auth_headers(student_user),
    )
    sess = ctx_resp.json()["sessions"][0]

    sub = client.post(
        "/api/v1/student/reports",
        headers=auth_headers(student_user),
        json={
            "report_date": report_day.isoformat(),
            "timetable_session_id": sess["timetable_session_id"],
            "category_code": "CLASS_STARTED_LATE",
            "description": "Class started 20 minutes after the scheduled time.",
        },
    )
    assert sub.status_code == 201
    rep_id = sub.json()["id"]

    # Create a second department + HOD -> verify cross-department HOD isolation
    dept2 = Department(code="ECE", name="Electronics", is_active=True)
    db_session.add(dept2)
    db_session.flush()
    hod_ece = User(
        email="hod.ece@staffflow.edu",
        full_name="ECE HOD",
        password_hash=hash_password("Pass@123"),
        role=UserRole.HOD,
        is_active=True,
    )
    db_session.add(hod_ece)
    db_session.flush()
    dept2.hod_user_id = hod_ece.id
    db_session.commit()

    assert (
        client.get(
            f"/api/v1/hod/reports/{rep_id}",
            headers=auth_headers(hod_ece),
        ).status_code
        == 403
    )

    # HOD adds internal note & requests additional info from student + shares with faculty
    note_resp = client.post(
        f"/api/v1/hod/reports/{rep_id}/notes",
        headers=auth_headers(hod_user),
        json={"note": "CONFIDENTIAL_HOD_NOTE: Check CCTV / lab register."},
    )
    assert note_resp.status_code == 200

    req_info = client.post(
        f"/api/v1/hod/reports/{rep_id}/request-information",
        headers=auth_headers(hod_user),
        json={
            "prompt": "Please confirm exact arrival time.",
            "share_with_faculty": True,
        },
    )
    assert req_info.status_code == 200
    assert req_info.json()["status"] == "UNDER_INVESTIGATION"

    # Student submits additional info, and CANNOT see CONFIDENTIAL_HOD_NOTE
    add_info = client.post(
        f"/api/v1/student/reports/{rep_id}/additional-information",
        headers=auth_headers(student_user),
        json={"additional_info": "Faculty arrived at 09:20 AM due to lab setup."},
    )
    assert add_info.status_code == 200
    assert "CONFIDENTIAL_HOD_NOTE" not in str(add_info.json())

    # Target faculty can view shared report & submit clarification; unrelated faculty is blocked
    shared_staff_id = req_info.json()["shared_with_staff_id"]
    target_fac = fac1_user if str(seed_academic_context["staff"].id) == shared_staff_id else fac2_user
    other_fac = fac2_user if target_fac == fac1_user else fac1_user

    fac_detail = client.get(
        f"/api/v1/faculty/reports/{rep_id}",
        headers=auth_headers(target_fac),
    )
    assert fac_detail.status_code == 200
    assert "CONFIDENTIAL_HOD_NOTE" not in str(fac_detail.json())

    assert (
        client.get(
            f"/api/v1/faculty/reports/{rep_id}",
            headers=auth_headers(other_fac),
        ).status_code
        == 403
    )

    fac_resp = client.post(
        f"/api/v1/faculty/reports/{rep_id}/response",
        headers=auth_headers(target_fac),
        json={"explanation": "Hardware projection issue delayed class start by 15 minutes."},
    )
    assert fac_resp.status_code == 200
    assert len(fac_resp.json()["responses"]) == 1

    # HOD verifies, resolves, closes, and reopens -> check audit history
    assert (
        client.post(
            f"/api/v1/hod/reports/{rep_id}/verify",
            headers=auth_headers(hod_user),
            json={"public_note": "Verified delay."},
        ).json()["status"]
        == "VERIFIED"
    )
    res_resp = client.post(
        f"/api/v1/hod/reports/{rep_id}/resolve",
        headers=auth_headers(hod_user),
        json={
            "resolution_category": "FACULTY_EXPLANATION_ACCEPTED",
            "resolution_description": "Projector issue confirmed; extra 15 mins covered at end.",
        },
    )
    assert res_resp.status_code == 200
    assert res_resp.json()["status"] == "RESOLVED"

    assert (
        client.post(
            f"/api/v1/hod/reports/{rep_id}/close",
            headers=auth_headers(hod_user),
            json={"note": "Closed after resolution."},
        ).json()["status"]
        == "CLOSED"
    )
    assert (
        client.post(
            f"/api/v1/hod/reports/{rep_id}/reopen",
            headers=auth_headers(hod_user),
            json={"reason": "Follow-up check requested."},
        ).json()["status"]
        == "REOPENED"
    )

    # Summary, History & Analytics
    summary = client.get("/api/v1/hod/reports/summary", headers=auth_headers(hod_user))
    assert summary.status_code == 200
    assert summary.json()["total_reports"] == 1

    history = client.get(f"/api/v1/hod/reports/{rep_id}/history", headers=auth_headers(hod_user))
    assert history.status_code == 200
    actions = [ev["action"] for ev in history.json()]
    assert "REPORT_SUBMITTED" in actions
    assert "FACULTY_RESPONSE_RECEIVED" in actions
    assert "REPORT_RESOLVED" in actions
    assert "REPORT_REOPENED" in actions

    analytics = client.get("/api/v1/hod/reports/analytics", headers=auth_headers(hod_user))
    assert analytics.status_code == 200
    assert analytics.json()["total_reports"] == 1
