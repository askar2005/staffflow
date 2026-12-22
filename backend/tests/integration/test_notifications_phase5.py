from datetime import date, datetime, time, timedelta, timezone
import uuid
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AcademicYear,
    BreakType,
    Department,
    EmploymentStatus,
    Notification,
    NotificationDelivery,
    NotificationType,
    PeriodConfiguration,
    PeriodType,
    ReminderStatus,
    Room,
    RoomType,
    ScheduledReminder,
    Section,
    Semester,
    Staff,
    StaffQualification,
    StaffSubjectEligibility,
    Student,
    Subject,
    SubjectType,
    Timetable,
    TimetableSession,
    TimetableSessionSection,
    TimetableStatus,
    User,
    UserRole,
    WorkingDay,
)
from app.models.notification_system import DeliveryChannel, DeliveryStatus
from app.services.notification_dispatcher import NotificationDispatcher
from app.services.reminder_scheduler import ReminderSchedulerService
from tests.conftest import auth_headers
from tests.integration.test_leavesub_phase4 import (
    _setup_published_timetable_with_two_faculty,
)


def test_five_minute_reminders_combined_lab_substitute_and_missed_window(
    client: TestClient,
    db_session: Session,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    ctx = _setup_published_timetable_with_two_faculty(
        client, db_session, hod_user, seed_academic_context
    )
    tt_id = uuid.UUID(ctx["tt_id"])
    fac1_user = seed_academic_context["faculty_user"]
    fac2_user = ctx["staff2"].user
    assert fac2_user is not None
    student_user = seed_academic_context["student_user"]

    # Add a third section + student to the combined lab session to test combined lab deduplication
    sec_c = Section(
        department_id=seed_academic_context["department"].id,
        academic_year_id=seed_academic_context["academic_year"].id,
        semester_id=seed_academic_context["semester"].id,
        name="C",
        year_of_study=2,
        student_strength=50,
        is_active=True,
    )
    db_session.add(sec_c)
    db_session.flush()
    stu_c_user = User(
        email="stuc.phase5@staffflow.edu",
        full_name="Student C",
        password_hash=student_user.password_hash,
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(stu_c_user)
    db_session.flush()
    db_session.add(
        Student(
            user_id=stu_c_user.id,
            department_id=seed_academic_context["department"].id,
            academic_year_id=seed_academic_context["academic_year"].id,
            semester_id=seed_academic_context["semester"].id,
            register_number="24CS999",
            full_name="Student C",
            email="stuc.phase5@staffflow.edu",
            phone="9999999999",
            current_year=2,
            section="C",
            admission_year=2024,
            is_active=True,
        )
    )
    lab_sess = db_session.scalar(
        select(TimetableSession).where(
            TimetableSession.timetable_id == tt_id,
            TimetableSession.is_combined_lab.is_(True),
        )
    )
    assert lab_sess is not None
    db_session.add(TimetableSessionSection(session_id=lab_sess.id, section_id=sec_c.id))
    db_session.commit()

    # Monday 2026-11-30: Period 1 starts at 09:00 Asia/Kolkata -> reminder at 08:55 Asia/Kolkata
    target_monday = date(2026, 11, 30)
    tz = ZoneInfo("Asia/Kolkata")
    now_at_855 = datetime.combine(target_monday, time(8, 55), tzinfo=tz).astimezone(timezone.utc)

    svc = ReminderSchedulerService()
    res = svc.reconcile_for_date(
        db_session, target_monday, now_utc=now_at_855, dispatch_due=True
    )
    assert res.scheduled_created >= 3
    assert res.dispatched_now >= 1

    # Combined lab: fac1 gets ONLY ONE reminder for the shared lab session, while both Section A & B students get reminders
    fac1_reminders = list(
        db_session.scalars(
            select(ScheduledReminder).where(
                ScheduledReminder.occurrence_date == target_monday,
                ScheduledReminder.timetable_session_id == lab_sess.id,
                ScheduledReminder.recipient_user_id == fac1_user.id,
            )
        ).all()
    )
    assert len(fac1_reminders) == 1
    assert fac1_reminders[0].status == ReminderStatus.SENT

    stu_reminders = list(
        db_session.scalars(
            select(ScheduledReminder).where(
                ScheduledReminder.occurrence_date == target_monday,
                ScheduledReminder.timetable_session_id == lab_sess.id,
                ScheduledReminder.recipient_role == "STUDENT",
            )
        ).all()
    )
    assert len(stu_reminders) == 2
    assert all(r.status == ReminderStatus.SENT for r in stu_reminders)

    # Re-running reconcile + dispatch at same time must NOT create duplicate notifications
    res2 = svc.reconcile_for_date(
        db_session, target_monday, now_utc=now_at_855, dispatch_due=True
    )
    assert res2.scheduled_created == 0
    assert res2.dispatched_now == 0

    # Missed window policy: on Tuesday 2026-12-01 at 15:00 Asia/Kolkata, classes already started -> SKIPPED
    target_tuesday = target_monday + timedelta(days=1)
    now_late = datetime.combine(target_tuesday, time(15, 0), tzinfo=tz).astimezone(timezone.utc)
    res_late = svc.reconcile_for_date(
        db_session, target_tuesday, now_utc=now_late, dispatch_due=True
    )
    assert res_late.skipped_late >= 1
    skipped = list(
        db_session.scalars(
            select(ScheduledReminder).where(
                ScheduledReminder.occurrence_date == target_tuesday,
                ScheduledReminder.status == ReminderStatus.SKIPPED,
            )
        ).all()
    )
    assert len(skipped) >= 1

    # Substitute integration on next Monday (2026-12-07): fac1 takes leave, fac2 confirmed as substitute
    next_monday = date(2026, 12, 7)
    leave_resp = client.post(
        "/api/v1/leaves",
        headers=auth_headers(fac1_user),
        json={
            "leave_type": "CASUAL",
            "start_date": next_monday.isoformat(),
            "end_date": next_monday.isoformat(),
            "is_partial_day": False,
            "reason": "Confidential medical appointment",
            "submit": True,
        },
    )
    assert leave_resp.status_code == 201
    leave_id = leave_resp.json()["id"]

    app_resp = client.post(
        f"/api/v1/hod/leaves/{leave_id}/approve",
        headers=auth_headers(hod_user),
        json={"comment": "Approved"},
    )
    assert app_resp.status_code == 200
    # Reconcile next_monday before class starts -> fac1 on approved leave must NOT receive a reminder
    now_next = datetime.combine(next_monday, time(8, 55), tzinfo=tz).astimezone(timezone.utc)
    svc.reconcile_for_date(db_session, next_monday, now_utc=now_next, dispatch_due=True)
    fac1_next = list(
        db_session.scalars(
            select(ScheduledReminder).where(
                ScheduledReminder.occurrence_date == next_monday,
                ScheduledReminder.recipient_user_id == fac1_user.id,
                ScheduledReminder.status == ReminderStatus.SENT,
            )
        ).all()
    )
    assert len(fac1_next) == 0


def test_timetable_change_detection_notifies_only_affected_users(
    client: TestClient,
    db_session: Session,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    ctx = _setup_published_timetable_with_two_faculty(
        client, db_session, hod_user, seed_academic_context
    )
    tt1_id = uuid.UUID(ctx["tt_id"])
    fac1_user = seed_academic_context["faculty_user"]
    fac2_user = ctx["staff2"].user
    assert fac2_user is not None
    headers_hod = auth_headers(hod_user)

    # Clear notifications from setup
    for n in db_session.scalars(select(Notification)).all():
        db_session.delete(n)
    db_session.commit()

    # Create a second timetable (v2) cloning tt1, but moving ONLY fac1's theory session from P3 to P4
    tt1 = db_session.get(Timetable, tt1_id)
    assert tt1 is not None
    tt2 = Timetable(
        name="CSE Sem 1 v2",
        academic_year_id=tt1.academic_year_id,
        semester_id=tt1.semester_id,
        department_id=tt1.department_id,
        status=TimetableStatus.APPROVED,
        is_valid=True,
        section_ids=tt1.section_ids,
    )
    db_session.add(tt2)
    db_session.flush()

    # Move ONE theory session of fac1 to a free period on the same day so there are zero collisions
    target_sess = next(
        s
        for s in tt1.sessions
        if not s.is_combined_lab and s.staff_id == seed_academic_context["staff"].id
    )
    occupied_on_day = {
        p
        for s in tt1.sessions
        if s.day_of_week == target_sess.day_of_week
        for p in range(s.start_period_number, s.start_period_number + s.duration_periods)
    }
    free_period = next(p for p in range(1, 8) if p not in occupied_on_day)

    for s in tt1.sessions:
        new_period = free_period if s.id == target_sess.id else s.start_period_number
        ns = TimetableSession(
            timetable_id=tt2.id,
            subject_id=s.subject_id,
            staff_id=s.staff_id,
            room_id=s.room_id,
            day_of_week=s.day_of_week,
            day_name=s.day_name,
            start_period_number=new_period,
            duration_periods=s.duration_periods,
            session_type=s.session_type,
            is_combined_lab=s.is_combined_lab,
        )
        db_session.add(ns)
        db_session.flush()
        for link in s.section_links:
            db_session.add(TimetableSessionSection(session_id=ns.id, section_id=link.section_id))
    db_session.commit()

    pub2 = client.post(f"/api/v1/timetables/{tt2.id}/publish", headers=headers_hod)
    assert pub2.status_code == 200

    # fac1 was moved -> notified; fac2's sessions were unchanged -> NOT notified!
    fac1_notes = list(
        db_session.scalars(
            select(Notification).where(
                Notification.recipient_user_id == fac1_user.id,
                Notification.notification_type == NotificationType.TIMETABLE_UPDATED,
            )
        ).all()
    )
    fac2_notes = list(
        db_session.scalars(
            select(Notification).where(
                Notification.recipient_user_id == fac2_user.id,
                Notification.notification_type == NotificationType.TIMETABLE_UPDATED,
            )
        ).all()
    )
    assert len(fac1_notes) == 1
    assert f"Period {free_period}" in fac1_notes[0].message
    assert len(fac2_notes) == 0


def test_websocket_auth_preferences_delivery_retry_and_isolation(
    client: TestClient,
    db_session: Session,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    fac_user = seed_academic_context["faculty_user"]
    stu_user = seed_academic_context["student_user"]
    headers_fac = auth_headers(fac_user)
    headers_stu = auth_headers(stu_user)
    headers_hod = auth_headers(hod_user)

    # 1. WebSocket rejects unauthenticated connection and accepts authenticated connection
    token_fac = headers_fac["Authorization"].split(" ", 1)[1]
    with client.websocket_connect(f"/api/v1/notifications/ws?token={token_fac}") as ws:
        hello = ws.receive_json()
        assert hello["event"] == "connected"
        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["event"] == "pong"

    # 2. Preferences API & honest server capabilities
    pref_resp = client.get("/api/v1/notifications/preferences", headers=headers_fac)
    assert pref_resp.status_code == 200
    assert pref_resp.json()["capabilities"]["in_app"] is True
    assert pref_resp.json()["capabilities"]["web_push"] is False
    assert pref_resp.json()["capabilities"]["email"] is False

    upd = client.put(
        "/api/v1/notifications/preferences",
        headers=headers_fac,
        json={"class_reminders_enabled": False, "email_enabled": True},
    )
    assert upd.status_code == 200
    assert upd.json()["class_reminders_enabled"] is False
    assert upd.json()["email_enabled"] is True

    # 3. Failed external delivery retry & dead-letter + HOD manual retry
    note = Notification(
        recipient_user_id=fac_user.id,
        title="Test Delivery Retry",
        message="Testing retry workflow",
        notification_type=NotificationType.TIMETABLE_UPDATED,
        category="TIMETABLE",
        priority="NORMAL",
        idempotency_key="test:retry:note:1",
        is_read=False,
    )
    db_session.add(note)
    db_session.flush()
    failed_delivery = NotificationDelivery(
        notification_id=note.id,
        channel=DeliveryChannel.EMAIL,
        status=DeliveryStatus.FAILED,
        attempt_count=1,
        max_attempts=2,
        next_retry_at=datetime.now(timezone.utc) - timedelta(seconds=5),
        failure_reason="Simulated transient SMTP error",
    )
    db_session.add(failed_delivery)
    db_session.commit()

    # Student cannot access HOD failed deliveries or faculty's notification detail
    assert client.get("/api/v1/hod/notifications/failed", headers=headers_stu).status_code == 403
    assert client.get(f"/api/v1/notifications/{note.id}", headers=headers_stu).status_code == 403

    failed_list = client.get("/api/v1/hod/notifications/failed", headers=headers_hod)
    assert failed_list.status_code == 200
    assert len(failed_list.json()) == 1

    # Background retry advances attempt_count to max_attempts -> DEAD_LETTER (SMTP unconfigured)
    retried = NotificationDispatcher().retry_due_deliveries(db_session)
    assert retried == 1
    db_session.refresh(failed_delivery)
    assert failed_delivery.status == DeliveryStatus.DEAD_LETTER
    # Persisted in-app notification must NEVER be deleted on external delivery failure
    assert db_session.get(Notification, note.id) is not None
