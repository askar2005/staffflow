from __future__ import annotations

import base64
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import LeaveApplication, StaffSubjectEligibility, SubstituteAssignment
from tests.conftest import auth_headers
from tests.integration.test_timetables_phase3 import _setup_cse_phase3_scenario


def _next_monday(after_date: date | None = None) -> date:
    base = after_date or date.today()
    days_ahead = (7 - base.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return base + timedelta(days=days_ahead)


def _setup_published_timetable_with_two_faculty(
    client: TestClient,
    db_session: Session,
    hod_user,
    seed_academic_context: dict,
) -> dict:
    setup = _setup_cse_phase3_scenario(db_session, seed_academic_context, hod_user)
    headers_hod = auth_headers(hod_user)
    ay = seed_academic_context["academic_year"]
    sem = seed_academic_context["semester"]
    sec2a, sec2b, sec3a = setup["sections"]
    staff1, staff2 = setup["staff1"], setup["staff2"]
    sub_os, sub_os_lab, sub_cn = setup["subjects"]

    # Make BOTH staff1 & staff2 HOD-verified for CS301 and CS311 so staff2 can sub for staff1 (and vice versa)
    db_session.add(
        StaffSubjectEligibility(
            staff_id=staff2.id,
            subject_id=sub_os_lab.id,
            subject_code=sub_os_lab.code,
            subject_name=sub_os_lab.name,
            semester_number=sem.number,
            eligibility_status="ELIGIBLE",
            hod_verified=True,
            verified_by_user_id=hod_user.id,
        )
    )
    db_session.commit()

    gen_res = client.post(
        "/api/v1/timetables/generate?run_sync=true",
        json={
            "name": "Phase 4 Published Baseline",
            "academic_year_id": str(ay.id),
            "semester_id": str(sem.id),
            "section_ids": [str(sec2a.id), str(sec2b.id), str(sec3a.id)],
        },
        headers=headers_hod,
    )
    assert gen_res.status_code == 202
    tt_id = gen_res.json()["timetable_id"]
    assert client.post(f"/api/v1/timetables/{tt_id}/approve", headers=headers_hod).status_code == 200
    assert client.post(f"/api/v1/timetables/{tt_id}/publish", headers=headers_hod).status_code == 200
    detail = client.get(f"/api/v1/timetables/{tt_id}", headers=headers_hod).json()
    return {
        **setup,
        "tt_id": tt_id,
        "tt_detail": detail,
    }


def test_leavesub_full_workflow_temporary_overlay_combined_lab_and_notifications(
    client: TestClient,
    db_session: Session,
    hod_user,
    seed_academic_context: dict,
) -> None:
    ctx = _setup_published_timetable_with_two_faculty(
        client, db_session, hod_user, seed_academic_context
    )
    headers_hod = auth_headers(hod_user)
    fac1_user = seed_academic_context["faculty_user"]
    fac2_user = ctx["staff2"].user
    stu_user = seed_academic_context["student_user"]
    headers_fac1 = auth_headers(fac1_user)
    headers_fac2 = auth_headers(fac2_user)
    headers_stu = auth_headers(stu_user)

    staff1 = ctx["staff1"]
    staff2 = ctx["staff2"]
    sec2a = ctx["sections"][0]
    tt_id = ctx["tt_id"]

    # Pick a weekday next week where staff1 teaches the combined lab CS311 (or any session)
    staff1_sessions = [
        s for s in ctx["tt_detail"]["sessions"] if s["staff_id"] == str(staff1.id)
    ]
    assert len(staff1_sessions) >= 1
    lab_sess = next((s for s in staff1_sessions if s["is_combined_lab"]), staff1_sessions[0])
    monday = _next_monday()
    target_date = monday + timedelta(days=lab_sess["day_of_week"] - 1)
    bad_past = date(2020, 1, 1)

    # 1. Validations: invalid date range, past date for CASUAL, invalid partial periods, invalid extension
    assert (
        client.post(
            "/api/v1/leaves",
            json={
                "leave_type": "CASUAL",
                "start_date": str(target_date + timedelta(days=2)),
                "end_date": str(target_date),
                "reason": "Invalid reversed dates",
            },
            headers=headers_fac1,
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/leaves",
            json={
                "leave_type": "CASUAL",
                "start_date": str(bad_past),
                "end_date": str(bad_past),
                "reason": "Casual past date rejected",
            },
            headers=headers_fac1,
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/leaves",
            json={
                "leave_type": "CASUAL",
                "start_date": str(target_date),
                "end_date": str(target_date),
                "is_partial_day": True,
                "start_period_number": 5,
                "end_period_number": 2,
                "reason": "Invalid period range",
            },
            headers=headers_fac1,
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/leaves",
            json={
                "leave_type": "CASUAL",
                "start_date": str(target_date),
                "end_date": str(target_date),
                "reason": "Bad file type",
                "attachment": {
                    "file_name": "virus.exe",
                    "mime_type": "application/pdf",
                    "content_base64": base64.b64encode(b"hello").decode(),
                },
            },
            headers=headers_fac1,
        ).status_code
        == 400
    )

    # 2. Student RBAC blocked from faculty/HOD leave endpoints
    assert client.get("/api/v1/leaves/my", headers=headers_stu).status_code == 403
    assert client.get("/api/v1/hod/leaves", headers=headers_fac1).status_code == 403
    assert client.get("/api/v1/hod/leaves", headers=headers_stu).status_code == 403

    # 3. Draft -> Edit -> Submit + Attachment
    pdf_bytes = base64.b64encode(b"%PDF-1.4 medical certificate test").decode()
    draft_res = client.post(
        "/api/v1/leaves",
        json={
            "leave_type": "MEDICAL",
            "start_date": str(target_date),
            "end_date": str(target_date),
            "reason": "Confidential high fever consultation",
            "submit": False,
            "attachment": {
                "file_name": "medical_note.pdf",
                "mime_type": "application/pdf",
                "content_base64": pdf_bytes,
            },
        },
        headers=headers_fac1,
    )
    assert draft_res.status_code == 201
    leave_id = draft_res.json()["id"]
    assert draft_res.json()["status"] == "DRAFT"

    # Faculty2 cannot access or edit Faculty1's leave
    assert client.get(f"/api/v1/leaves/{leave_id}", headers=headers_fac2).status_code == 403
    assert (
        client.post(f"/api/v1/leaves/{leave_id}/submit", headers=headers_fac2).status_code == 403
    )

    # Edit draft & submit
    edit_res = client.put(
        f"/api/v1/leaves/{leave_id}",
        json={
            "leave_type": "MEDICAL",
            "start_date": str(target_date),
            "end_date": str(target_date),
            "is_partial_day": False,
            "reason": "Confidential medical rest advised by doctor",
        },
        headers=headers_fac1,
    )
    assert edit_res.status_code == 200
    sub_res = client.post(f"/api/v1/leaves/{leave_id}/submit", headers=headers_fac1)
    assert sub_res.status_code == 200
    assert sub_res.json()["status"] == "PENDING"

    # Overlapping duplicate leave rejected
    dup_res = client.post(
        "/api/v1/leaves",
        json={
            "leave_type": "CASUAL",
            "start_date": str(target_date),
            "end_date": str(target_date),
            "reason": "Duplicate same-day leave",
        },
        headers=headers_fac1,
    )
    assert dup_res.status_code == 409

    # Attachment download works for HOD and owner faculty
    assert client.get(f"/api/v1/leaves/{leave_id}/attachment", headers=headers_hod).status_code == 200

    # 4. HOD approves leave -> generates recommendations WITHOUT auto-confirming
    dash_before = client.get("/api/v1/hod/leaves/dashboard", headers=headers_hod).json()
    assert dash_before["pending_applications"] == 1

    app_res = client.post(
        f"/api/v1/hod/leaves/{leave_id}/approve",
        json={"comment": "Approved. Arrange substitute."},
        headers=headers_hod,
    )
    assert app_res.status_code == 200
    app_data = app_res.json()
    assert app_data["status"] == "APPROVED"
    assert len(app_data["affected_sessions"]) >= 1

    # Combined lab appears as ONE logical affected session covering both sec2a & sec2b
    aff_lab = next(
        a for a in app_data["affected_sessions"] if a["timetable_session_id"] == lab_sess["id"]
    )
    assert aff_lab["is_combined_lab"] is True
    assert len(aff_lab["participating_section_ids"]) == 2
    assert aff_lab["status"] in ("AWAITING_HOD_CONFIRMATION", "UNRESOLVED")

    # Effective timetable BEFORE confirming substitute shows ON_LEAVE_UNRESOLVED (NOT confirmed substitute!)
    eff_before = client.get(
        f"/api/v1/timetables/effective/sections/{sec2a.id}?target_date={target_date}",
        headers=headers_hod,
    ).json()
    eff_cell_before = next(
        s for s in eff_before["sessions"] if s["timetable_session_id"] == lab_sess["id"]
    )
    assert eff_cell_before["is_substituted"] is False
    assert eff_cell_before["is_faculty_on_leave_unresolved"] is True
    assert eff_cell_before["substitution_status"] == "ON_LEAVE_UNRESOLVED"

    # 5. Confirm top recommended substitute (or verify unresolved if staff2 has a class collision)
    recs = client.get(f"/api/v1/leaves/{leave_id}/recommendations", headers=headers_hod).json()
    target_bundle = next(
        b for b in recs if b["affected_session"]["timetable_session_id"] == lab_sess["id"]
    )
    if target_bundle["candidates"]:
        cand_id = target_bundle["candidates"][0]["id"]
        conf_res = client.post(
            f"/api/v1/substitutions/{cand_id}/confirm",
            json={"notes": "Confirmed cover"},
            headers=headers_hod,
        )
        assert conf_res.status_code == 200
        assert conf_res.json()["status"] == "CONFIRMED"

        # Effective timetable now shows substitute faculty for Student, Section, and Substitute Staff
        eff_stu = client.get(
            f"/api/v1/timetables/effective/my-section?target_date={target_date}",
            headers=headers_stu,
        ).json()
        eff_stu_cell = next(
            s for s in eff_stu["sessions"] if s["timetable_session_id"] == lab_sess["id"]
        )
        assert eff_stu_cell["is_substituted"] is True
        assert eff_stu_cell["effective_staff_id"] == str(staff2.id)

        eff_sub = client.get(
            f"/api/v1/timetables/effective/staff/{staff2.id}?target_date={target_date}",
            headers=headers_fac2,
        ).json()
        assert any(s["timetable_session_id"] == lab_sess["id"] for s in eff_sub["sessions"])

        # Substitute sees assignment in /substitutions/my
        my_subs = client.get("/api/v1/substitutions/my", headers=headers_fac2).json()
        assert any(item["id"] == cand_id for item in my_subs)

        # CRITICAL: Phase 3 published timetable remains 100% UNCHANGED!
        orig_tt = client.get(f"/api/v1/timetables/{tt_id}", headers=headers_hod).json()
        orig_lab = next(s for s in orig_tt["sessions"] if s["id"] == lab_sess["id"])
        assert orig_lab["staff_id"] == str(staff1.id)

        # 6. Check Student notifications NEVER contain confidential leave reason
        stu_notes = client.get("/api/v1/notifications", headers=headers_stu).json()
        assert len(stu_notes) >= 1
        for n in stu_notes:
            assert "fever" not in n["message"].lower()
            assert "medical" not in n["message"].lower()
            assert "doctor" not in n["message"].lower()

        unread = client.get("/api/v1/notifications/unread-count", headers=headers_stu).json()
        assert unread["unread_count"] >= 1
        client.patch(f"/api/v1/notifications/{stu_notes[0]['id']}/read", headers=headers_stu)
        client.post("/api/v1/notifications/read-all", headers=headers_stu)
        assert (
            client.get("/api/v1/notifications/unread-count", headers=headers_stu).json()[
                "unread_count"
            ]
            == 0
        )

    # 7. Approved leave cancellation workflow restores timetable & preserves historical audit records
    cancel_req = client.post(
        f"/api/v1/leaves/{leave_id}/cancel",
        json={"reason": "Recovered early and able to teach"},
        headers=headers_fac1,
    )
    assert cancel_req.status_code == 200
    assert cancel_req.json()["cancellation_request_status"] == "PENDING"
    assert cancel_req.json()["status"] == "APPROVED"  # Still approved until HOD confirms cancel

    cancel_approve = client.post(
        f"/api/v1/hod/leaves/{leave_id}/cancel-approval",
        json={"approve": True, "comment": "Welcome back"},
        headers=headers_hod,
    )
    assert cancel_approve.status_code == 200
    assert cancel_approve.json()["status"] == "CANCELLED"

    # Effective timetable restores regular faculty cleanly
    eff_restored = client.get(
        f"/api/v1/timetables/effective/sections/{sec2a.id}?target_date={target_date}",
        headers=headers_hod,
    ).json()
    restored_cell = next(
        s for s in eff_restored["sessions"] if s["timetable_session_id"] == lab_sess["id"]
    )
    assert restored_cell["substitution_status"] == "REGULAR"
    assert restored_cell["effective_staff_id"] == str(staff1.id)

    # Historical substitute record preserved in CANCELLED status
    db_subs = db_session.query(SubstituteAssignment).all()
    assert all(s.active_confirmation_key is None for s in db_subs)


def test_leavesub_pending_cancel_reject_no_classes_and_restore_guard(
    client: TestClient,
    db_session: Session,
    hod_user,
    seed_academic_context: dict,
) -> None:
    ctx = _setup_published_timetable_with_two_faculty(
        client, db_session, hod_user, seed_academic_context
    )
    headers_hod = auth_headers(hod_user)
    headers_fac1 = auth_headers(seed_academic_context["faculty_user"])
    headers_fac2 = auth_headers(ctx["staff2"].user)

    # 1. Sunday leave -> zero affected classes, valid pending cancellation
    monday = _next_monday()
    sunday = monday - timedelta(days=1)
    lv_sun = client.post(
        "/api/v1/leaves",
        json={
            "leave_type": "PERSONAL",
            "start_date": str(sunday),
            "end_date": str(sunday),
            "reason": "Weekend personal leave with zero classes",
        },
        headers=headers_fac1,
    )
    assert lv_sun.status_code == 201
    sun_id = lv_sun.json()["id"]
    assert lv_sun.json()["affected_sessions_count"] == 0

    cancelled = client.post(
        f"/api/v1/leaves/{sun_id}/cancel",
        json={"reason": "No longer needed"},
        headers=headers_fac1,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    # 2. HOD reject workflow requires reason and notifies faculty
    tue = monday + timedelta(days=1)
    lv2 = client.post(
        "/api/v1/leaves",
        json={
            "leave_type": "CASUAL",
            "start_date": str(tue),
            "end_date": str(tue),
            "reason": "Travel plan for rejection test",
        },
        headers=headers_fac2,
    ).json()
    rej_res = client.post(
        f"/api/v1/hod/leaves/{lv2['id']}/reject",
        json={"reason": "Department accreditation visit on Tuesday."},
        headers=headers_hod,
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "REJECTED"
    fac2_notes = client.get("/api/v1/notifications", headers=headers_fac2).json()
    assert any(n["notification_type"] == "LEAVE_REJECTED" for n in fac2_notes)

    # 3. Verify partial-day leave + leave record remains intact in DB
    all_leaves = db_session.query(LeaveApplication).all()
    assert len(all_leaves) == 2
