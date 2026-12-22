import base64
import binascii
import html
import uuid
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.models.class_reporting import (
    ClassIssueReport,
    ComplaintAttachment,
    ComplaintFacultyResponse,
    ComplaintHistoryEvent,
    ComplaintReviewNote,
    IncidentStatus,
    ReportCategoryConfig,
    ReportPriority,
    ReportStatus,
    ResolutionCategory,
    SessionIncident,
)
from app.models.department import Department
from app.models.leave_sub import (
    LeaveAffectedSession,
    LeaveApplication,
    NotificationType,
    SubstituteAssignment,
)
from app.models.schedule_config import PeriodConfiguration, PeriodType
from app.models.section import Section
from app.models.staff import Staff
from app.models.student import Student
from app.models.timetable import Timetable, TimetableSession, TimetableStatus
from app.models.user import User, UserRole
from app.repositories.audit_log_repo import AuditLogRepository
from app.schemas.class_reporting import (
    AddInternalNoteRequest,
    AdditionalInfoSubmit,
    AnalyticsCountBucket,
    AnalyticsFacultySummary,
    AssignReviewerRequest,
    CloseReportRequest,
    ComplaintAttachmentOut,
    ComplaintFacultyResponseOut,
    ComplaintHistoryEventOut,
    ComplaintReviewNoteOut,
    FacultyClarificationCreate,
    FacultyReportOut,
    HodDashboardSummaryOut,
    HodIncidentDetailOut,
    HodIncidentOut,
    HodIncidentPageOut,
    HodReportAnalyticsOut,
    HodReportDetailOut,
    HodReportPageOut,
    HodReportRowOut,
    RejectReportRequest,
    ReopenReportRequest,
    ReportAttachmentPayload,
    ReportCategoryCreate,
    ReportCategoryOut,
    RequestInfoRequest,
    ResolveReportRequest,
    ShareWithFacultyRequest,
    StudentReportCreate,
    StudentReportDetailOut,
    StudentReportListOut,
    StudentReportOut,
    StudentReportableSessionOut,
    StudentReportingContextOut,
    VerificationEvidenceOut,
    VerifyReportRequest,
)
from app.services.leave_sub_service import LeaveSubService
from app.services.notification_service import NotificationService

UPLOAD_ROOT = Path(__file__).resolve().parents[2] / "uploads" / "complaints"
ALLOWED_ATTACHMENT_EXTS = {".pdf", ".png", ".jpg", ".jpeg"}
ALLOWED_ATTACHMENT_MIMES = {"application/pdf", "image/png", "image/jpeg", "image/jpg"}
MAX_ATTACHMENT_BYTES = 2 * 1024 * 1024  # 2 MB

DEFAULT_REPORT_CATEGORIES: list[tuple[str, str, str, bool]] = [
    (
        "CLASS_NOT_CONDUCTED",
        "Class Not Conducted",
        "Scheduled class did not take place during the allotted period.",
        True,
    ),
    (
        "FACULTY_DID_NOT_ARRIVE",
        "Faculty Did Not Arrive",
        "Assigned faculty member did not arrive for the scheduled session.",
        True,
    ),
    (
        "SUBSTITUTE_FACULTY_DID_NOT_ARRIVE",
        "Substitute Faculty Did Not Arrive",
        "Confirmed substitute faculty did not arrive for the scheduled session.",
        True,
    ),
    (
        "CLASS_CANCELLED_WITHOUT_NOTIFICATION",
        "Class Cancelled Without Notification",
        "Class was cancelled without prior official notification.",
        True,
    ),
    (
        "TIMETABLE_MISMATCH",
        "Timetable Mismatch",
        "Published timetable details do not match actual class schedule.",
        True,
    ),
    (
        "WRONG_CLASSROOM_OR_LAB",
        "Wrong Classroom or Laboratory",
        "Class was held in a different classroom or laboratory than scheduled.",
        True,
    ),
    (
        "CLASS_STARTED_LATE",
        "Class Started Late",
        "Scheduled class started significantly later than the timetable start time.",
        True,
    ),
    (
        "CLASS_ENDED_EARLY",
        "Class Ended Early",
        "Scheduled class ended significantly earlier than the timetable end time.",
        True,
    ),
    (
        "OTHER_ACADEMIC_ISSUE",
        "Other Academic Issue",
        "General academic or class scheduling issue not tied to a single period.",
        False,
    ),
]

SESSION_TIMING_ENFORCED_CATEGORIES = {
    "CLASS_NOT_CONDUCTED",
    "FACULTY_DID_NOT_ARRIVE",
    "SUBSTITUTE_FACULTY_DID_NOT_ARRIVE",
    "CLASS_STARTED_LATE",
    "CLASS_ENDED_EARLY",
}

ALLOWED_REPORT_TRANSITIONS: dict[ReportStatus, set[ReportStatus]] = {
    ReportStatus.SUBMITTED: {
        ReportStatus.PENDING_VERIFICATION,
        ReportStatus.UNDER_INVESTIGATION,
        ReportStatus.VERIFIED,
        ReportStatus.REJECTED,
        ReportStatus.RESOLVED,
    },
    ReportStatus.PENDING_VERIFICATION: {
        ReportStatus.UNDER_INVESTIGATION,
        ReportStatus.VERIFIED,
        ReportStatus.REJECTED,
        ReportStatus.RESOLVED,
    },
    ReportStatus.UNDER_INVESTIGATION: {
        ReportStatus.PENDING_VERIFICATION,
        ReportStatus.VERIFIED,
        ReportStatus.REJECTED,
        ReportStatus.RESOLVED,
    },
    ReportStatus.VERIFIED: {
        ReportStatus.UNDER_INVESTIGATION,
        ReportStatus.RESOLVED,
        ReportStatus.REJECTED,
    },
    ReportStatus.REJECTED: {
        ReportStatus.CLOSED,
        ReportStatus.REOPENED,
    },
    ReportStatus.RESOLVED: {
        ReportStatus.CLOSED,
        ReportStatus.REOPENED,
    },
    ReportStatus.CLOSED: {
        ReportStatus.REOPENED,
    },
    ReportStatus.REOPENED: {
        ReportStatus.PENDING_VERIFICATION,
        ReportStatus.UNDER_INVESTIGATION,
        ReportStatus.VERIFIED,
        ReportStatus.REJECTED,
        ReportStatus.RESOLVED,
    },
}


def _sanitize_text(text: str) -> str:
    cleaned = "".join(ch for ch in text if ch == "\n" or ch == "\t" or ord(ch) >= 32)
    return html.escape(cleaned.strip(), quote=False)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class ClassReportingService:
    """Phase 6: Student-HOD Communication, Class Reporting, Verification & Analytics."""

    def __init__(self) -> None:
        self.leave_sub = LeaveSubService()
        self.notifications = NotificationService()
        self.audit = AuditLogRepository()

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------
    def ensure_default_categories(self, db: Session) -> None:
        existing_codes = set(db.scalars(select(ReportCategoryConfig.code)).all())
        added = False
        for code, name, desc, req_sess in DEFAULT_REPORT_CATEGORIES:
            if code not in existing_codes:
                db.add(
                    ReportCategoryConfig(
                        code=code,
                        name=name,
                        description=desc,
                        requires_session=req_sess,
                        is_system=True,
                        is_active=True,
                    )
                )
                added = True
        if added:
            db.flush()

    def list_categories(self, db: Session, *, active_only: bool = True) -> list[ReportCategoryOut]:
        self.ensure_default_categories(db)
        stmt = select(ReportCategoryConfig).order_by(
            ReportCategoryConfig.is_system.desc(), ReportCategoryConfig.name.asc()
        )
        if active_only:
            stmt = stmt.where(ReportCategoryConfig.is_active.is_(True))
        return [ReportCategoryOut.model_validate(c) for c in db.scalars(stmt).all()]

    def create_category(
        self, db: Session, actor: User, payload: ReportCategoryCreate
    ) -> ReportCategoryOut:
        self.ensure_default_categories(db)
        code = payload.code.strip().upper()
        if db.scalar(select(ReportCategoryConfig).where(ReportCategoryConfig.code == code)):
            raise ConflictError(f"Report category '{code}' already exists.")
        cat = ReportCategoryConfig(
            code=code,
            name=_sanitize_text(payload.name),
            description=_sanitize_text(payload.description) if payload.description else None,
            requires_session=payload.requires_session,
            is_system=False,
            is_active=True,
        )
        db.add(cat)
        db.flush()
        self.audit.create(
            db,
            actor_user_id=actor.id,
            action="REPORT_CATEGORY_CREATED",
            entity_type="report_category",
            entity_id=str(cat.id),
            summary=f"Created report category {cat.code} ({cat.name})",
        )
        db.commit()
        db.refresh(cat)
        return ReportCategoryOut.model_validate(cat)

    # ------------------------------------------------------------------
    # Identity, Authorization & Timetable Context Helpers
    # ------------------------------------------------------------------
    def _get_student_and_section(self, db: Session, user: User) -> tuple[Student, Section | None]:
        student = db.scalar(select(Student).where(Student.user_id == user.id))
        if student is None:
            raise NotFoundError("Student profile not found for your account.")
        if not student.is_active:
            raise ForbiddenError("Your student profile is inactive.")
        section = db.scalar(
            select(Section).where(
                Section.department_id == student.department_id,
                Section.academic_year_id == student.academic_year_id,
                Section.semester_id == student.semester_id,
                Section.year_of_study == student.current_year,
                Section.name == student.section,
            )
        )
        return student, section

    def _get_hod_allowed_department_ids(self, db: Session, actor: User) -> set[uuid.UUID] | None:
        """
        If the HOD user is assigned to specific department(s) via Department.hod_user_id,
        restrict access to those departments. Otherwise (institutional HOD), allow departments
        that are not exclusively owned by a different HOD.
        """
        owned = list(
            db.scalars(select(Department.id).where(Department.hod_user_id == actor.id)).all()
        )
        if owned:
            return set(owned)
        return None

    def _assert_hod_department_access(
        self, db: Session, actor: User, department_id: uuid.UUID
    ) -> None:
        if actor.role != UserRole.HOD:
            raise ForbiddenError("Only HOD / Administrators can perform this action.")
        allowed = self._get_hod_allowed_department_ids(db, actor)
        if allowed is not None and department_id not in allowed:
            raise ForbiddenError(
                "You are not authorized to access reports from another department."
            )

    def _period_timing_map(
        self, db: Session, academic_year_id: uuid.UUID, semester_id: uuid.UUID
    ) -> dict[int, tuple[str, str]]:
        periods = list(
            db.scalars(
                select(PeriodConfiguration).where(
                    PeriodConfiguration.academic_year_id == academic_year_id,
                    PeriodConfiguration.semester_id == semester_id,
                    PeriodConfiguration.period_type == PeriodType.TEACHING,
                )
            ).all()
        )
        return {
            p.period_number: (p.start_time.strftime("%H:%M"), p.end_time.strftime("%H:%M"))
            for p in periods
        }

    def _session_time_window(
        self,
        timing_map: dict[int, tuple[str, str]],
        start_period: int,
        duration: int,
    ) -> tuple[str | None, str | None]:
        start_tuple = timing_map.get(start_period)
        end_tuple = timing_map.get(start_period + max(1, duration) - 1) or start_tuple
        return (
            start_tuple[0] if start_tuple else None,
            end_tuple[1] if end_tuple else None,
        )

    def _validate_and_save_attachment(
        self,
        owner_id: uuid.UUID,
        attachment: ReportAttachmentPayload | None,
    ) -> tuple[str, str, int, str] | None:
        if attachment is None:
            return None
        clean_name = Path(attachment.file_name).name.strip()
        ext = Path(clean_name).suffix.lower()
        if ext not in ALLOWED_ATTACHMENT_EXTS:
            raise BadRequestError(
                f"Unsupported attachment type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_ATTACHMENT_EXTS))}."
            )
        mime = attachment.mime_type.lower().strip()
        if mime not in ALLOWED_ATTACHMENT_MIMES:
            raise BadRequestError(f"Unsupported MIME type '{attachment.mime_type}'.")
        try:
            raw_bytes = base64.b64decode(attachment.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise BadRequestError("Invalid base64 encoding for evidence attachment.") from exc
        if len(raw_bytes) == 0:
            raise BadRequestError("Evidence attachment cannot be empty.")
        if len(raw_bytes) > MAX_ATTACHMENT_BYTES:
            raise BadRequestError("Evidence attachment exceeds 2 MB maximum file size.")

        target_dir = UPLOAD_ROOT / str(owner_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_storage = target_dir / f"{uuid.uuid4().hex}_{clean_name}"
        safe_storage.write_bytes(raw_bytes)
        return clean_name, mime, len(raw_bytes), str(safe_storage)

    def _next_code(self, db: Session, model: type[Any], field_name: str, prefix: str) -> str:
        year = date.today().year
        base_count = int(db.scalar(select(func.count(model.id))) or 0) + 1
        candidate = f"{prefix}-{year}-{base_count:04d}"
        col = getattr(model, field_name)
        while db.scalar(select(model.id).where(col == candidate)) is not None:
            base_count += 1
            candidate = f"{prefix}-{year}-{base_count:04d}"
        return candidate

    def _record_history(
        self,
        db: Session,
        *,
        action: str,
        previous_status: str | None,
        new_status: str | None,
        actor: User | None,
        reason_or_description: str | None = None,
        report_id: uuid.UUID | None = None,
        incident_id: uuid.UUID | None = None,
        metadata_json: dict[str, Any] | None = None,
    ) -> None:
        db.add(
            ComplaintHistoryEvent(
                report_id=report_id,
                incident_id=incident_id,
                action=action,
                previous_status=previous_status,
                new_status=new_status,
                actor_user_id=actor.id if actor else None,
                actor_role=actor.role.value if actor else "SYSTEM",
                reason_or_description=reason_or_description,
                metadata_json=metadata_json,
            )
        )

    # ------------------------------------------------------------------
    # Module 1 & 2: Student Context & Report Submission
    # ------------------------------------------------------------------
    def get_student_reporting_context(
        self, db: Session, actor: User, target_date: date
    ) -> StudentReportingContextOut:
        self.ensure_default_categories(db)
        student, section = self._get_student_and_section(db, actor)
        categories = self.list_categories(db, active_only=True)

        settings = get_settings()
        tz = ZoneInfo(settings.COLLEGE_TIMEZONE)
        today_local = datetime.now(tz).date()

        if target_date > today_local or section is None:
            reason_msg = (
                "Future dates cannot be reported for scheduled classes. "
                "You may only report classes on or before today."
                if target_date > today_local
                else (
                    f"No active section Y{student.current_year}-{student.section} is configured "
                    "in Academic Configuration yet. You can still submit a General Academic Issue."
                )
            )
            return StudentReportingContextOut(
                student_id=student.id,
                student_name=student.full_name,
                register_number=student.register_number,
                department_id=student.department_id,
                department_code=student.department.code,
                department_name=student.department.name,
                academic_year_id=student.academic_year_id,
                academic_year_name=student.academic_year.name,
                semester_id=student.semester_id,
                semester_number=student.semester.number,
                semester_name=student.semester.name,
                section_id=section.id if section else None,
                year_of_study=student.current_year,
                section_name=student.section,
                target_date=target_date,
                is_working_day=False,
                day_name=target_date.strftime("%A"),
                can_report_session=False,
                reason_if_unavailable=reason_msg,
                sessions=[],
                categories=categories,
            )

        effective = self.leave_sub.get_effective_section(db, section.id, target_date)
        timing_map = self._period_timing_map(db, student.academic_year_id, student.semester_id)

        existing_reports = list(
            db.scalars(
                select(ClassIssueReport).where(
                    ClassIssueReport.student_id == student.id,
                    ClassIssueReport.report_date == target_date,
                    ClassIssueReport.timetable_session_id.is_not(None),
                )
            ).all()
        )
        existing_by_sess = {r.timetable_session_id: r.report_code for r in existing_reports}

        tt_ids = {s.timetable_id for s in effective.sessions}
        tt_version_map: dict[uuid.UUID, int] = {}
        if tt_ids:
            for tt in db.scalars(select(Timetable).where(Timetable.id.in_(tt_ids))).all():
                tt_version_map[tt.id] = tt.current_version_number

        sessions_out: list[StudentReportableSessionOut] = []
        for s in effective.sessions:
            start_t, end_t = self._session_time_window(
                timing_map, s.start_period_number, s.duration_periods
            )
            sessions_out.append(
                StudentReportableSessionOut(
                    timetable_id=s.timetable_id,
                    timetable_version_number=tt_version_map.get(s.timetable_id, 1),
                    timetable_session_id=s.timetable_session_id,
                    subject_id=s.subject_id,
                    subject_code=s.subject_code,
                    subject_name=s.subject_name,
                    session_type=s.session_type,
                    is_combined_lab=s.is_combined_lab,
                    day_of_week=s.day_of_week,
                    day_name=s.day_name,
                    start_period_number=s.start_period_number,
                    duration_periods=s.duration_periods,
                    scheduled_start_time=start_t,
                    scheduled_end_time=end_t,
                    room_id=s.room_id,
                    room_code=s.room_code,
                    room_name=s.room_name,
                    original_staff_id=s.original_staff_id,
                    original_staff_name=s.original_staff_name,
                    effective_staff_id=s.effective_staff_id,
                    effective_staff_name=s.effective_staff_name,
                    substitute_assignment_id=s.substitute_assignment_id,
                    substitution_status=s.substitution_status,
                    section_names=s.section_names,
                    already_reported=s.timetable_session_id in existing_by_sess,
                    existing_report_code=existing_by_sess.get(s.timetable_session_id),
                )
            )

        can_report = effective.is_working_day and len(sessions_out) > 0
        reason: str | None = None
        if not effective.is_working_day:
            reason = (
                f"{target_date.strftime('%A')} is not configured as an active working day. "
                "You can still submit a general academic issue report."
            )
        elif len(sessions_out) == 0:
            reason = (
                "No published timetable sessions were found for your section on this date. "
                "You can submit a general academic issue if needed."
            )

        return StudentReportingContextOut(
            student_id=student.id,
            student_name=student.full_name,
            register_number=student.register_number,
            department_id=student.department_id,
            department_code=student.department.code,
            department_name=student.department.name,
            academic_year_id=student.academic_year_id,
            academic_year_name=student.academic_year.name,
            semester_id=student.semester_id,
            semester_number=student.semester.number,
            semester_name=student.semester.name,
            section_id=section.id if section else None,
            year_of_study=section.year_of_study if section else student.current_year,
            section_name=section.name if section else student.section,
            target_date=target_date,
            is_working_day=effective.is_working_day,
            day_name=effective.day_name,
            can_report_session=can_report,
            reason_if_unavailable=reason,
            sessions=sessions_out,
            categories=categories,
        )

    def create_student_report(
        self,
        db: Session,
        actor: User,
        payload: StudentReportCreate,
        *,
        ip_address: str | None = None,
    ) -> StudentReportDetailOut:
        self.ensure_default_categories(db)
        student, section = self._get_student_and_section(db, actor)

        cat_code = payload.category_code.strip().upper()
        category = db.scalar(
            select(ReportCategoryConfig).where(
                ReportCategoryConfig.code == cat_code,
                ReportCategoryConfig.is_active.is_(True),
            )
        )
        if category is None:
            raise BadRequestError(f"Invalid or inactive report category '{cat_code}'.")

        settings = get_settings()
        tz = ZoneInfo(settings.COLLEGE_TIMEZONE)
        now_local = datetime.now(tz)
        today_local = now_local.date()

        if payload.report_date > today_local:
            raise BadRequestError("Cannot submit a report for a future date.")
        if payload.report_date < today_local - timedelta(days=90):
            raise BadRequestError("Reports can only be submitted within 90 days of the class date.")

        sanitized_desc = _sanitize_text(payload.description)
        if len(sanitized_desc) < 10:
            raise BadRequestError("Description must be at least 10 characters.")

        now_utc = _utc_now()
        report_code = self._next_code(db, ClassIssueReport, "report_code", "REP")

        # Validate attachment before mutating DB state so invalid files fail cleanly
        saved_att = self._validate_and_save_attachment(uuid.uuid4(), payload.attachment)

        # Resolve timetable context if session is provided
        is_general = payload.timetable_session_id is None
        if is_general and category.requires_session:
            raise BadRequestError(
                f"Category '{category.name}' requires selecting a scheduled class session."
            )

        matched_session: StudentReportableSessionOut | None = None
        tt_sess_obj: TimetableSession | None = None
        if payload.timetable_session_id is not None:
            if section is None:
                raise NotFoundError(
                    f"Active section Y{student.current_year}-{student.section} not found for your profile."
                )
            tt_sess_obj = db.get(TimetableSession, payload.timetable_session_id)
            if tt_sess_obj is None:
                raise NotFoundError("Selected timetable session was not found.")
            if tt_sess_obj.timetable.status != TimetableStatus.PUBLISHED:
                raise BadRequestError("Selected session does not belong to a published timetable.")
            belongs_to_student_section = any(
                link.section_id == section.id for link in tt_sess_obj.section_links
            )
            if not belongs_to_student_section:
                raise ForbiddenError(
                    "You can only report sessions scheduled for your own assigned section."
                )

            ctx = self.get_student_reporting_context(db, actor, payload.report_date)
            if not ctx.is_working_day:
                raise BadRequestError("Selected date is not an active working day.")
            matched_session = next(
                (s for s in ctx.sessions if s.timetable_session_id == payload.timetable_session_id),
                None,
            )
            if matched_session is None:
                raise BadRequestError(
                    "Selected session is not scheduled for your section on the chosen date."
                )

            # Enforce reporting window for same-day class-conduct reports
            if (
                payload.report_date == today_local
                and cat_code in SESSION_TIMING_ENFORCED_CATEGORIES
                and matched_session.scheduled_start_time
                and settings.ENVIRONMENT != "test"
            ):
                hh, mm = map(int, matched_session.scheduled_start_time.split(":"))
                sched_dt = datetime.combine(payload.report_date, time(hh, mm), tzinfo=tz)
                if now_local < sched_dt:
                    raise BadRequestError(
                        f"Class {matched_session.subject_code} starts at {matched_session.scheduled_start_time}. "
                        "Please report after the class start time."
                    )

            dup_key = (
                f"{student.id}:{matched_session.timetable_session_id}:"
                f"{payload.report_date.isoformat()}:{cat_code}"
            )
            if db.scalar(
                select(ClassIssueReport.id).where(ClassIssueReport.duplicate_guard_key == dup_key)
            ):
                raise ConflictError(
                    "You have already submitted a report for this scheduled session and category."
                )
        else:
            dup_key = None

        snapshot_payload: dict[str, Any] | None = None
        if matched_session is not None:
            snapshot_payload = {
                "timetable_id": str(matched_session.timetable_id),
                "timetable_version_number": matched_session.timetable_version_number,
                "timetable_session_id": str(matched_session.timetable_session_id),
                "subject_id": str(matched_session.subject_id),
                "subject_code": matched_session.subject_code,
                "subject_name": matched_session.subject_name,
                "session_type": matched_session.session_type,
                "is_combined_lab": matched_session.is_combined_lab,
                "day_of_week": matched_session.day_of_week,
                "day_name": matched_session.day_name,
                "start_period_number": matched_session.start_period_number,
                "duration_periods": matched_session.duration_periods,
                "scheduled_start_time": matched_session.scheduled_start_time,
                "scheduled_end_time": matched_session.scheduled_end_time,
                "room_id": str(matched_session.room_id),
                "room_code": matched_session.room_code,
                "room_name": matched_session.room_name,
                "original_staff_id": str(matched_session.original_staff_id),
                "original_staff_name": matched_session.original_staff_name,
                "effective_staff_id": (
                    str(matched_session.effective_staff_id)
                    if matched_session.effective_staff_id
                    else None
                ),
                "effective_staff_name": matched_session.effective_staff_name,
                "substitute_assignment_id": (
                    str(matched_session.substitute_assignment_id)
                    if matched_session.substitute_assignment_id
                    else None
                ),
                "substitution_status": matched_session.substitution_status,
                "section_names": matched_session.section_names,
            }

        report = ClassIssueReport(
            report_code=report_code,
            duplicate_guard_key=dup_key,
            student_id=student.id,
            submitted_by_user_id=actor.id,
            department_id=student.department_id,
            academic_year_id=student.academic_year_id,
            semester_id=student.semester_id,
            section_id=section.id if section else None,
            year_of_study=section.year_of_study if section else student.current_year,
            section_name=section.name if section else student.section,
            report_date=payload.report_date,
            is_general_issue=is_general,
            timetable_id=matched_session.timetable_id if matched_session else None,
            timetable_version_number=(
                matched_session.timetable_version_number if matched_session else None
            ),
            timetable_session_id=(
                matched_session.timetable_session_id if matched_session else None
            ),
            substitute_assignment_id=(
                matched_session.substitute_assignment_id if matched_session else None
            ),
            subject_id=matched_session.subject_id if matched_session else None,
            subject_code=matched_session.subject_code if matched_session else None,
            subject_name=matched_session.subject_name if matched_session else None,
            session_type=matched_session.session_type if matched_session else None,
            is_combined_lab=matched_session.is_combined_lab if matched_session else False,
            day_of_week=matched_session.day_of_week if matched_session else None,
            day_name=(
                matched_session.day_name if matched_session else payload.report_date.strftime("%A")
            ),
            start_period_number=(
                matched_session.start_period_number if matched_session else None
            ),
            duration_periods=matched_session.duration_periods if matched_session else None,
            scheduled_start_time=(
                matched_session.scheduled_start_time if matched_session else None
            ),
            scheduled_end_time=matched_session.scheduled_end_time if matched_session else None,
            original_staff_id=matched_session.original_staff_id if matched_session else None,
            original_staff_name=matched_session.original_staff_name if matched_session else None,
            effective_staff_id=matched_session.effective_staff_id if matched_session else None,
            effective_staff_name=(
                matched_session.effective_staff_name if matched_session else None
            ),
            substitution_status_snapshot=(
                matched_session.substitution_status if matched_session else None
            ),
            room_id=matched_session.room_id if matched_session else None,
            room_code=matched_session.room_code if matched_session else None,
            room_name=matched_session.room_name if matched_session else None,
            timetable_snapshot=snapshot_payload,
            category_code=category.code,
            category_name=category.name,
            description=sanitized_desc,
            submitted_at=now_utc,
            status=ReportStatus.PENDING_VERIFICATION,
            priority=ReportPriority.NORMAL,
        )
        db.add(report)
        db.flush()

        # Optional evidence attachment (already validated & saved above)
        if saved_att is not None:
            fname, mime, size_b, path_str = saved_att
            db.add(
                ComplaintAttachment(
                    report_id=report.id,
                    uploaded_by_user_id=actor.id,
                    uploader_role="STUDENT",
                    file_name=fname,
                    mime_type=mime,
                    size_bytes=size_b,
                    storage_path=path_str,
                    is_internal_only=False,
                )
            )

        # Group into SessionIncident if tied to a timetable session
        incident: SessionIncident | None = None
        if matched_session is not None and tt_sess_obj is not None:
            incident = self._attach_report_to_incident(
                db, report=report, tt_session=tt_sess_obj, matched=matched_session, actor=actor
            )

        self._record_history(
            db,
            action="REPORT_SUBMITTED",
            previous_status=None,
            new_status=report.status.value,
            actor=actor,
            reason_or_description=f"Student submitted {category.name} report ({report.report_code})",
            report_id=report.id,
            incident_id=incident.id if incident else None,
            metadata_json={"category_code": category.code, "is_general_issue": is_general},
        )

        self.audit.create(
            db,
            actor_user_id=actor.id,
            action="CLASS_REPORT_SUBMITTED",
            entity_type="class_issue_report",
            entity_id=str(report.id),
            summary=f"Student {student.register_number} submitted {report.report_code} ({category.code})",
            details={"report_code": report.report_code, "incident_id": str(incident.id) if incident else None},
            ip_address=ip_address,
        )

        # Phase 5 Notifications
        self._notify_on_submission(db, report=report, incident=incident, student=student, actor=actor)

        db.commit()
        db.refresh(report)
        return self.get_student_report_detail(db, actor, report.id)

    def _attach_report_to_incident(
        self,
        db: Session,
        *,
        report: ClassIssueReport,
        tt_session: TimetableSession,
        matched: StudentReportableSessionOut,
        actor: User,
    ) -> SessionIncident:
        dedup_key = f"{matched.timetable_session_id}:{report.report_date.isoformat()}:{report.category_code}"
        incident = db.scalar(
            select(SessionIncident).where(SessionIncident.dedup_key == dedup_key)
        )
        section_ids = [str(link.section_id) for link in tt_session.section_links]
        if incident is None:
            inc_code = self._next_code(db, SessionIncident, "incident_code", "INC")
            incident = SessionIncident(
                incident_code=inc_code,
                dedup_key=dedup_key,
                department_id=report.department_id,
                academic_year_id=report.academic_year_id,
                semester_id=report.semester_id,
                section_id=None if matched.is_combined_lab else report.section_id,
                timetable_id=matched.timetable_id,
                timetable_session_id=matched.timetable_session_id,
                report_date=report.report_date,
                day_of_week=matched.day_of_week,
                start_period_number=matched.start_period_number,
                duration_periods=matched.duration_periods,
                subject_id=matched.subject_id,
                subject_code=matched.subject_code,
                subject_name=matched.subject_name,
                original_staff_id=matched.original_staff_id,
                original_staff_name=matched.original_staff_name,
                effective_staff_id=matched.effective_staff_id,
                effective_staff_name=matched.effective_staff_name,
                room_id=matched.room_id,
                room_code=matched.room_code,
                is_combined_lab=matched.is_combined_lab,
                participating_section_ids=section_ids,
                participating_section_names=matched.section_names,
                primary_category_code=report.category_code,
                primary_category_name=report.category_name,
                report_count=1,
                first_report_at=report.submitted_at,
                latest_report_at=report.submitted_at,
                priority=ReportPriority.NORMAL,
                status=IncidentStatus.PENDING_VERIFICATION,
            )
            db.add(incident)
            db.flush()
            self._record_history(
                db,
                action="INCIDENT_CREATED",
                previous_status=None,
                new_status=incident.status.value,
                actor=actor,
                reason_or_description=f"Session incident {inc_code} created from {report.report_code}",
                incident_id=incident.id,
            )
        else:
            incident.report_count += 1
            incident.latest_report_at = report.submitted_at
            sec_names = list(incident.participating_section_names or [])
            for sn in matched.section_names:
                if sn not in sec_names:
                    sec_names.append(sn)
            incident.participating_section_names = sec_names

            prev_prio = incident.priority
            if incident.report_count >= 5:
                incident.priority = ReportPriority.URGENT
            elif incident.report_count >= 3:
                incident.priority = ReportPriority.HIGH
            report.priority = incident.priority

            # Propagate priority to sibling reports in the same incident
            for sib in incident.reports:
                sib.priority = incident.priority

            self._record_history(
                db,
                action="INCIDENT_GROUPED",
                previous_status=incident.status.value,
                new_status=incident.status.value,
                actor=actor,
                reason_or_description=(
                    f"Grouped {report.report_code} into {incident.incident_code} "
                    f"(total reports: {incident.report_count})"
                ),
                incident_id=incident.id,
                metadata_json={
                    "report_code": report.report_code,
                    "report_count": incident.report_count,
                    "priority_changed": prev_prio != incident.priority,
                },
            )

        report.incident_id = incident.id
        db.flush()
        return incident

    def _notify_on_submission(
        self,
        db: Session,
        *,
        report: ClassIssueReport,
        incident: SessionIncident | None,
        student: Student,
        actor: User,
    ) -> None:
        # 1. Acknowledge student
        subj_label = report.subject_code or "General Academic Issue"
        self.notifications.create_idempotent(
            db,
            recipient_user_id=actor.id,
            title=f"Report {report.report_code} Submitted",
            message=(
                f"Your report for {subj_label} on {report.report_date.isoformat()} "
                "has been received and is pending HOD verification."
            ),
            notification_type=NotificationType.REPORT_SUBMITTED,
            idempotency_key=f"rep_stu_ack:{report.id}",
            related_entity_type="class_issue_report",
            related_entity_id=report.id,
            category="REPORT",
            action_url="/student/reports",
        )

        # 2. Notify HOD(s)
        hod_users = self.notifications._get_department_hod_users(db, report.department_id)
        for hod in hod_users:
            self.notifications.create_idempotent(
                db,
                recipient_user_id=hod.id,
                title=f"New Class Report: {report.report_code}",
                message=(
                    f"{student.full_name} ({student.register_number}, Y{report.year_of_study}-{report.section_name}) "
                    f"reported '{report.category_name}' for {subj_label} on {report.report_date.isoformat()}."
                ),
                notification_type=NotificationType.REPORT_SUBMITTED,
                idempotency_key=f"rep_hod_new:{report.id}:{hod.id}",
                related_entity_type="class_issue_report",
                related_entity_id=report.id,
                category="REPORT",
                action_url=f"/admin/communication/reports/{report.id}",
            )
            if incident is not None and incident.report_count == 2:
                self.notifications.create_idempotent(
                    db,
                    recipient_user_id=hod.id,
                    title=f"Multiple Reports Grouped: {incident.incident_code}",
                    message=(
                        f"2 student reports have been grouped under {incident.incident_code} "
                        f"({subj_label}, {report.report_date.isoformat()})."
                    ),
                    notification_type=NotificationType.INCIDENT_GROUPED,
                    idempotency_key=f"inc_grp:{incident.id}:{hod.id}",
                    related_entity_type="session_incident",
                    related_entity_id=incident.id,
                    category="REPORT",
                    priority="HIGH",
                    action_url=f"/admin/communication/incidents/{incident.id}",
                )
            if incident is not None and incident.report_count == 3:
                self.notifications.create_idempotent(
                    db,
                    recipient_user_id=hod.id,
                    title=f"High-Priority Incident: {incident.incident_code}",
                    message=(
                        f"Incident {incident.incident_code} ({subj_label}) reached {incident.report_count} "
                        "student reports and was escalated to HIGH priority."
                    ),
                    notification_type=NotificationType.INCIDENT_HIGH_PRIORITY,
                    idempotency_key=f"inc_hp:{incident.id}:{hod.id}",
                    related_entity_type="session_incident",
                    related_entity_id=incident.id,
                    category="REPORT",
                    priority="HIGH",
                    action_url=f"/admin/communication/incidents/{incident.id}",
                )

    # ------------------------------------------------------------------
    # Student My Reports & Additional Info
    # ------------------------------------------------------------------
    def _to_student_report_out(self, r: ClassIssueReport) -> StudentReportOut:
        return StudentReportOut(
            id=r.id,
            report_code=r.report_code,
            incident_id=r.incident_id,
            report_date=r.report_date,
            is_general_issue=r.is_general_issue,
            subject_code=r.subject_code,
            subject_name=r.subject_name,
            session_type=r.session_type,
            is_combined_lab=r.is_combined_lab,
            day_name=r.day_name,
            start_period_number=r.start_period_number,
            duration_periods=r.duration_periods,
            scheduled_start_time=r.scheduled_start_time,
            scheduled_end_time=r.scheduled_end_time,
            room_code=r.room_code,
            room_name=r.room_name,
            original_staff_name=r.original_staff_name,
            effective_staff_name=r.effective_staff_name,
            substitution_status_snapshot=r.substitution_status_snapshot,
            category_code=r.category_code,
            category_name=r.category_name,
            description=r.description,
            additional_student_info=r.additional_student_info,
            info_requested_prompt=r.info_requested_prompt,
            info_requested_at=r.info_requested_at,
            status=r.status,
            priority=r.priority,
            public_hod_response=r.public_hod_response,
            rejection_reason=r.rejection_reason,
            resolution_category=r.resolution_category,
            resolution_description=r.resolution_description,
            resolved_at=r.resolved_at,
            submitted_at=r.submitted_at,
            updated_at=r.updated_at,
            attachments=[
                ComplaintAttachmentOut.model_validate(a)
                for a in r.attachments
                if not a.is_internal_only and a.uploader_role == "STUDENT"
            ],
        )

    def list_student_reports(
        self,
        db: Session,
        actor: User,
        *,
        status_filter: ReportStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> StudentReportListOut:
        student, _ = self._get_student_and_section(db, actor)
        stmt = select(ClassIssueReport).where(ClassIssueReport.student_id == student.id)
        if status_filter is not None:
            stmt = stmt.where(ClassIssueReport.status == status_filter)
        total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = list(
            db.scalars(
                stmt.order_by(ClassIssueReport.submitted_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return StudentReportListOut(
            items=[self._to_student_report_out(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_student_report_detail(
        self, db: Session, actor: User, report_id: uuid.UUID
    ) -> StudentReportDetailOut:
        student, _ = self._get_student_and_section(db, actor)
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        if r.student_id != student.id:
            raise ForbiddenError("You are not authorized to view another student's report.")

        base = self._to_student_report_out(r)
        # Only public history events (exclude internal review note actions)
        public_events = [
            ComplaintHistoryEventOut(
                id=ev.id,
                report_id=ev.report_id,
                incident_id=ev.incident_id,
                action=ev.action,
                previous_status=ev.previous_status,
                new_status=ev.new_status,
                actor_user_id=None,
                actor_name="HOD / Administration" if ev.actor_role == "HOD" else ev.actor_role,
                actor_role=ev.actor_role,
                reason_or_description=ev.reason_or_description,
                metadata_json=None,
                created_at=ev.created_at,
            )
            for ev in r.history_events
            if ev.action != "INTERNAL_NOTE_ADDED"
        ]
        # Faculty responses are visible only after resolution if institution policy shares them;
        # keep them hidden while under investigation so students don't see raw staff explanations prematurely.
        visible_responses: list[ComplaintFacultyResponseOut] = []
        if r.status in (ReportStatus.RESOLVED, ReportStatus.CLOSED):
            visible_responses = [
                ComplaintFacultyResponseOut(
                    id=fr.id,
                    report_id=fr.report_id,
                    staff_id=fr.staff_id,
                    staff_name=fr.staff.full_name if fr.staff else None,
                    explanation=fr.explanation,
                    submitted_at=fr.submitted_at,
                    attachments=[],
                )
                for fr in r.faculty_responses
            ]
        return StudentReportDetailOut(
            **base.model_dump(),
            student_name=student.full_name,
            register_number=student.register_number,
            department_name=r.department.name,
            year_of_study=r.year_of_study,
            section_name=r.section_name,
            faculty_responses=visible_responses,
            history_events=public_events,
        )

    def submit_additional_information(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: AdditionalInfoSubmit,
    ) -> StudentReportDetailOut:
        student, _ = self._get_student_and_section(db, actor)
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        if r.student_id != student.id:
            raise ForbiddenError("You can only update your own report.")
        if r.status in (
            ReportStatus.VERIFIED,
            ReportStatus.REJECTED,
            ReportStatus.RESOLVED,
            ReportStatus.CLOSED,
        ):
            raise BadRequestError(
                "Additional information cannot be submitted after verification or resolution."
            )
        if r.status == ReportStatus.UNDER_INVESTIGATION and not r.info_requested_prompt:
            raise BadRequestError(
                "Reports under investigation can only be supplemented when the HOD requests additional information."
            )

        sanitized = _sanitize_text(payload.additional_info)
        if r.additional_student_info:
            r.additional_student_info = f"{r.additional_student_info}\n\n[Update] {sanitized}"
        else:
            r.additional_student_info = sanitized

        saved_att = self._validate_and_save_attachment(r.id, payload.attachment)
        if saved_att is not None:
            fname, mime, size_b, path_str = saved_att
            db.add(
                ComplaintAttachment(
                    report_id=r.id,
                    uploaded_by_user_id=actor.id,
                    uploader_role="STUDENT",
                    file_name=fname,
                    mime_type=mime,
                    size_bytes=size_b,
                    storage_path=path_str,
                    is_internal_only=False,
                )
            )

        self._record_history(
            db,
            action="ADDITIONAL_INFO_SUBMITTED",
            previous_status=r.status.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description="Student provided additional information.",
            report_id=r.id,
            incident_id=r.incident_id,
        )
        for hod in self.notifications._get_department_hod_users(db, r.department_id):
            self.notifications.create_idempotent(
                db,
                recipient_user_id=hod.id,
                title=f"Additional Info Received: {r.report_code}",
                message=f"Student {student.register_number} submitted additional details for {r.report_code}.",
                notification_type=NotificationType.REPORT_INFO_RECEIVED,
                idempotency_key=f"rep_info_rec:{r.id}:{len(r.additional_student_info or '')}:{hod.id}",
                related_entity_type="class_issue_report",
                related_entity_id=r.id,
                category="REPORT",
                action_url=f"/admin/communication/reports/{r.id}",
            )
        db.commit()
        db.refresh(r)
        return self.get_student_report_detail(db, actor, r.id)

    # ------------------------------------------------------------------
    # HOD Dashboard, Reports, Incidents & Workflow
    # ------------------------------------------------------------------
    def _to_hod_report_row(self, r: ClassIssueReport) -> HodReportRowOut:
        return HodReportRowOut(
            id=r.id,
            report_code=r.report_code,
            incident_id=r.incident_id,
            incident_code=r.incident.incident_code if r.incident else None,
            related_report_count=r.incident.report_count if r.incident else 1,
            student_id=r.student_id,
            student_name=r.student.full_name,
            register_number=r.student.register_number,
            department_id=r.department_id,
            department_code=r.department.code,
            year_of_study=r.year_of_study,
            section_name=r.section_name,
            report_date=r.report_date,
            is_general_issue=r.is_general_issue,
            subject_code=r.subject_code,
            subject_name=r.subject_name,
            start_period_number=r.start_period_number,
            duration_periods=r.duration_periods,
            scheduled_start_time=r.scheduled_start_time,
            scheduled_end_time=r.scheduled_end_time,
            original_staff_name=r.original_staff_name,
            effective_staff_name=r.effective_staff_name,
            room_code=r.room_code,
            category_code=r.category_code,
            category_name=r.category_name,
            priority=r.priority,
            status=r.status,
            is_shared_with_faculty=r.is_shared_with_faculty,
            submitted_at=r.submitted_at,
            updated_at=r.updated_at,
        )

    def _to_hod_incident_out(self, inc: SessionIncident) -> HodIncidentOut:
        return HodIncidentOut(
            id=inc.id,
            incident_code=inc.incident_code,
            department_id=inc.department_id,
            department_code=inc.department.code,
            section_id=inc.section_id,
            report_date=inc.report_date,
            start_period_number=inc.start_period_number,
            duration_periods=inc.duration_periods,
            subject_code=inc.subject_code,
            subject_name=inc.subject_name,
            original_staff_name=inc.original_staff_name,
            effective_staff_name=inc.effective_staff_name,
            room_code=inc.room_code,
            is_combined_lab=inc.is_combined_lab,
            participating_section_names=inc.participating_section_names or [],
            primary_category_code=inc.primary_category_code,
            primary_category_name=inc.primary_category_name,
            report_count=inc.report_count,
            first_report_at=inc.first_report_at,
            latest_report_at=inc.latest_report_at,
            priority=inc.priority,
            status=inc.status,
            assigned_reviewer_user_id=inc.assigned_reviewer_user_id,
            is_shared_with_faculty=inc.is_shared_with_faculty,
            resolution_category=inc.resolution_category,
            resolution_description=inc.resolution_description,
            resolved_at=inc.resolved_at,
        )

    def _hod_scoped_report_stmt(self, db: Session, actor: User):
        stmt = select(ClassIssueReport)
        allowed = self._get_hod_allowed_department_ids(db, actor)
        if allowed is not None:
            stmt = stmt.where(ClassIssueReport.department_id.in_(allowed))
        return stmt

    def get_hod_summary(
        self, db: Session, actor: User, *, department_id: uuid.UUID | None = None
    ) -> HodDashboardSummaryOut:
        if department_id is not None:
            self._assert_hod_department_access(db, actor, department_id)
        base = self._hod_scoped_report_stmt(db, actor)
        if department_id is not None:
            base = base.where(ClassIssueReport.department_id == department_id)
        rows = list(db.scalars(base).all())

        inc_stmt = select(SessionIncident)
        allowed = self._get_hod_allowed_department_ids(db, actor)
        if allowed is not None:
            inc_stmt = inc_stmt.where(SessionIncident.department_id.in_(allowed))
        if department_id is not None:
            inc_stmt = inc_stmt.where(SessionIncident.department_id == department_id)
        incidents = list(db.scalars(inc_stmt).all())

        tz = ZoneInfo(get_settings().COLLEGE_TIMEZONE)
        today_local = datetime.now(tz).date()

        return HodDashboardSummaryOut(
            total_reports=len(rows),
            new_reports=sum(1 for r in rows if r.status == ReportStatus.SUBMITTED),
            pending_verification=sum(
                1 for r in rows if r.status in (ReportStatus.SUBMITTED, ReportStatus.PENDING_VERIFICATION)
            ),
            under_investigation=sum(
                1 for r in rows if r.status in (ReportStatus.UNDER_INVESTIGATION, ReportStatus.REOPENED)
            ),
            verified_incidents=sum(1 for i in incidents if i.status == IncidentStatus.VERIFIED),
            resolved_reports=sum(1 for r in rows if r.status == ReportStatus.RESOLVED),
            rejected_reports=sum(1 for r in rows if r.status == ReportStatus.REJECTED),
            closed_reports=sum(1 for r in rows if r.status == ReportStatus.CLOSED),
            high_priority_incidents=sum(
                1
                for i in incidents
                if i.priority in (ReportPriority.HIGH, ReportPriority.URGENT)
                and i.status not in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED, IncidentStatus.REJECTED)
            ),
            reports_received_today=sum(
                1
                for r in rows
                if _as_utc(r.submitted_at).astimezone(tz).date() == today_local
            ),
        )

    def list_hod_reports(
        self,
        db: Session,
        actor: User,
        *,
        search: str | None = None,
        department_id: uuid.UUID | None = None,
        year_of_study: int | None = None,
        section_name: str | None = None,
        subject_code: str | None = None,
        faculty_name: str | None = None,
        category_code: str | None = None,
        status_filter: ReportStatus | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        sort_by: str = "latest",
        page: int = 1,
        page_size: int = 20,
    ) -> HodReportPageOut:
        if department_id is not None:
            self._assert_hod_department_access(db, actor, department_id)
        stmt = self._hod_scoped_report_stmt(db, actor).join(
            Student, ClassIssueReport.student_id == Student.id
        )
        if department_id is not None:
            stmt = stmt.where(ClassIssueReport.department_id == department_id)
        if year_of_study is not None:
            stmt = stmt.where(ClassIssueReport.year_of_study == year_of_study)
        if section_name:
            stmt = stmt.where(ClassIssueReport.section_name == section_name.strip().upper())
        if subject_code:
            stmt = stmt.where(ClassIssueReport.subject_code.ilike(f"%{subject_code.strip()}%"))
        if faculty_name:
            fn = f"%{faculty_name.strip()}%"
            stmt = stmt.where(
                or_(
                    ClassIssueReport.original_staff_name.ilike(fn),
                    ClassIssueReport.effective_staff_name.ilike(fn),
                )
            )
        if category_code:
            stmt = stmt.where(ClassIssueReport.category_code == category_code.strip().upper())
        if status_filter is not None:
            stmt = stmt.where(ClassIssueReport.status == status_filter)
        if date_from is not None:
            stmt = stmt.where(ClassIssueReport.report_date >= date_from)
        if date_to is not None:
            stmt = stmt.where(ClassIssueReport.report_date <= date_to)
        if search:
            q = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    ClassIssueReport.report_code.ilike(q),
                    Student.full_name.ilike(q),
                    Student.register_number.ilike(q),
                    ClassIssueReport.subject_code.ilike(q),
                    ClassIssueReport.subject_name.ilike(q),
                )
            )

        total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        if sort_by == "oldest":
            stmt = stmt.order_by(ClassIssueReport.submitted_at.asc())
        elif sort_by == "priority":
            stmt = stmt.order_by(ClassIssueReport.priority.desc(), ClassIssueReport.submitted_at.desc())
        else:
            stmt = stmt.order_by(ClassIssueReport.submitted_at.desc())

        rows = list(db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all())
        return HodReportPageOut(
            items=[self._to_hod_report_row(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_hod_report_detail(
        self, db: Session, actor: User, report_id: uuid.UUID
    ) -> HodReportDetailOut:
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        self._assert_hod_department_access(db, actor, r.department_id)

        row = self._to_hod_report_row(r)
        # Build neutral verification evidence summary without fabricating data
        sub_status: str | None = None
        leave_code: str | None = None
        if r.substitute_assignment_id:
            sa = db.get(SubstituteAssignment, r.substitute_assignment_id)
            if sa is not None:
                sub_status = sa.status.value
                lv = db.get(LeaveApplication, sa.leave_application_id)
                if lv is not None:
                    leave_code = lv.application_code
        elif r.timetable_session_id:
            aff = db.scalar(
                select(LeaveAffectedSession).where(
                    LeaveAffectedSession.timetable_session_id == r.timetable_session_id,
                    LeaveAffectedSession.session_date == r.report_date,
                )
            )
            if aff is not None:
                sub_status = aff.status.value
                lv = db.get(LeaveApplication, aff.leave_application_id)
                if lv is not None:
                    leave_code = lv.application_code

        tt_status_now: str | None = None
        if r.timetable_id:
            tt_obj = db.get(Timetable, r.timetable_id)
            tt_status_now = tt_obj.status.value if tt_obj else "ARCHIVED/REMOVED"

        evidence = VerificationEvidenceOut(
            timetable_snapshot_present=r.timetable_snapshot is not None,
            effective_timetable_status=tt_status_now,
            substitute_assignment_status=sub_status or r.substitution_status_snapshot,
            leave_application_code=leave_code,
            room_booking_summary=(
                f"{r.room_code} ({r.room_name})" if r.room_code else None
            ),
            faculty_attendance_status="UNAVAILABLE (No attendance system integration configured)",
            student_attachment_count=sum(1 for a in r.attachments if a.uploader_role == "STUDENT"),
            faculty_response_count=len(r.faculty_responses),
        )

        related = (
            [self._to_hod_report_row(sib) for sib in r.incident.reports if sib.id != r.id]
            if r.incident
            else []
        )

        return HodReportDetailOut(
            **row.model_dump(),
            department_name=r.department.name,
            timetable_id=r.timetable_id,
            timetable_version_number=r.timetable_version_number,
            timetable_session_id=r.timetable_session_id,
            substitute_assignment_id=r.substitute_assignment_id,
            session_type=r.session_type,
            is_combined_lab=r.is_combined_lab,
            day_name=r.day_name,
            room_name=r.room_name,
            substitution_status_snapshot=r.substitution_status_snapshot,
            timetable_snapshot=r.timetable_snapshot,
            description=r.description,
            additional_student_info=r.additional_student_info,
            info_requested_prompt=r.info_requested_prompt,
            info_requested_at=r.info_requested_at,
            assigned_reviewer_user_id=r.assigned_reviewer_user_id,
            assigned_reviewer_name=r.assigned_reviewer.full_name if r.assigned_reviewer else None,
            shared_with_staff_id=r.shared_with_staff_id,
            shared_with_staff_name=r.shared_with_staff.full_name if r.shared_with_staff else None,
            shared_with_faculty_at=r.shared_with_faculty_at,
            public_hod_response=r.public_hod_response,
            rejection_reason=r.rejection_reason,
            verified_by_name=r.verified_by_user.full_name if r.verified_by_user else None,
            verified_at=r.verified_at,
            resolution_category=r.resolution_category,
            resolution_description=r.resolution_description,
            resolved_by_name=r.resolved_by_user.full_name if r.resolved_by_user else None,
            resolved_at=r.resolved_at,
            closed_at=r.closed_at,
            verification_evidence=evidence,
            attachments=[ComplaintAttachmentOut.model_validate(a) for a in r.attachments],
            review_notes=[
                ComplaintReviewNoteOut(
                    id=n.id,
                    author_user_id=n.author_user_id,
                    author_name=n.author_user.full_name if n.author_user else None,
                    note=n.note,
                    is_internal=n.is_internal,
                    created_at=n.created_at,
                )
                for n in r.review_notes
            ],
            faculty_responses=[
                ComplaintFacultyResponseOut(
                    id=fr.id,
                    report_id=fr.report_id,
                    staff_id=fr.staff_id,
                    staff_name=fr.staff.full_name if fr.staff else None,
                    explanation=fr.explanation,
                    submitted_at=fr.submitted_at,
                    attachments=[
                        ComplaintAttachmentOut.model_validate(a) for a in fr.attachments
                    ],
                )
                for fr in r.faculty_responses
            ],
            related_reports=related,
            history_events=[
                ComplaintHistoryEventOut(
                    id=ev.id,
                    report_id=ev.report_id,
                    incident_id=ev.incident_id,
                    action=ev.action,
                    previous_status=ev.previous_status,
                    new_status=ev.new_status,
                    actor_user_id=ev.actor_user_id,
                    actor_name=ev.actor_user.full_name if ev.actor_user else None,
                    actor_role=ev.actor_role,
                    reason_or_description=ev.reason_or_description,
                    metadata_json=ev.metadata_json,
                    created_at=ev.created_at,
                )
                for ev in r.history_events
            ],
        )

    def _transition_report_status(
        self, r: ClassIssueReport, target_status: ReportStatus
    ) -> ReportStatus:
        if r.status == target_status:
            return r.status
        allowed = ALLOWED_REPORT_TRANSITIONS.get(r.status, set())
        if target_status not in allowed:
            raise BadRequestError(
                f"Cannot transition report from {r.status.value} to {target_status.value}."
            )
        prev = r.status
        r.status = target_status
        return prev

    def verify_report(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: VerifyReportRequest,
    ) -> HodReportDetailOut:
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        self._assert_hod_department_access(db, actor, r.department_id)

        target_status = (
            ReportStatus.UNDER_INVESTIGATION
            if payload.mark_under_investigation
            else ReportStatus.VERIFIED
        )
        prev = self._transition_report_status(r, target_status)
        if target_status == ReportStatus.VERIFIED:
            r.verified_by_user_id = actor.id
            r.verified_at = _utc_now()
        if payload.public_note:
            r.public_hod_response = _sanitize_text(payload.public_note)
        if payload.internal_note:
            db.add(
                ComplaintReviewNote(
                    report_id=r.id,
                    incident_id=r.incident_id,
                    author_user_id=actor.id,
                    note=_sanitize_text(payload.internal_note),
                    is_internal=True,
                )
            )
        if r.incident is not None:
            r.incident.status = (
                IncidentStatus.UNDER_INVESTIGATION
                if payload.mark_under_investigation
                else IncidentStatus.VERIFIED
            )

        self._record_history(
            db,
            action="VERIFICATION_STARTED" if payload.mark_under_investigation else "REPORT_VERIFIED",
            previous_status=prev.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description=payload.public_note or f"Marked as {r.status.value}",
            report_id=r.id,
            incident_id=r.incident_id,
        )
        self.audit.create(
            db,
            actor_user_id=actor.id,
            action=f"CLASS_REPORT_{r.status.value}",
            entity_type="class_issue_report",
            entity_id=str(r.id),
            summary=f"HOD marked {r.report_code} as {r.status.value}",
        )
        if r.status == ReportStatus.VERIFIED:
            self.notifications.create_idempotent(
                db,
                recipient_user_id=r.submitted_by_user_id,
                title=f"Report {r.report_code} Verified",
                message=(
                    f"Your report {r.report_code} ({r.subject_code or 'Academic Issue'}) "
                    "has been verified by the HOD and is queued for resolution."
                ),
                notification_type=NotificationType.REPORT_VERIFIED,
                idempotency_key=f"rep_ver:{r.id}:{int(r.verified_at.timestamp()) if r.verified_at else 0}",
                related_entity_type="class_issue_report",
                related_entity_id=r.id,
                category="REPORT",
                action_url=f"/student/reports/{r.id}",
            )
        db.commit()
        db.refresh(r)
        return self.get_hod_report_detail(db, actor, r.id)

    def reject_report(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: RejectReportRequest,
    ) -> HodReportDetailOut:
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        self._assert_hod_department_access(db, actor, r.department_id)

        prev = self._transition_report_status(r, ReportStatus.REJECTED)
        clean_reason = _sanitize_text(payload.reason)
        r.rejection_reason = clean_reason
        r.public_hod_response = clean_reason
        if payload.internal_note:
            db.add(
                ComplaintReviewNote(
                    report_id=r.id,
                    incident_id=r.incident_id,
                    author_user_id=actor.id,
                    note=_sanitize_text(payload.internal_note),
                    is_internal=True,
                )
            )

        self._record_history(
            db,
            action="REPORT_REJECTED",
            previous_status=prev.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description=clean_reason,
            report_id=r.id,
            incident_id=r.incident_id,
        )
        self.audit.create(
            db,
            actor_user_id=actor.id,
            action="CLASS_REPORT_REJECTED",
            entity_type="class_issue_report",
            entity_id=str(r.id),
            summary=f"HOD rejected {r.report_code}",
            details={"reason": clean_reason},
        )
        self.notifications.create_idempotent(
            db,
            recipient_user_id=r.submitted_by_user_id,
            title=f"Report {r.report_code} Rejected",
            message=f"Your report {r.report_code} was closed/rejected: {clean_reason}",
            notification_type=NotificationType.REPORT_REJECTED,
            idempotency_key=f"rep_rej:{r.id}:{prev.value}",
            related_entity_type="class_issue_report",
            related_entity_id=r.id,
            category="REPORT",
            action_url=f"/student/reports/{r.id}",
        )
        db.commit()
        db.refresh(r)
        return self.get_hod_report_detail(db, actor, r.id)

    def request_information(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: RequestInfoRequest,
    ) -> HodReportDetailOut:
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        self._assert_hod_department_access(db, actor, r.department_id)

        if r.status in (ReportStatus.CLOSED, ReportStatus.REJECTED):
            raise BadRequestError("Cannot request information on a closed or rejected report.")

        prev = r.status
        if r.status in (ReportStatus.SUBMITTED, ReportStatus.PENDING_VERIFICATION):
            r.status = ReportStatus.UNDER_INVESTIGATION
        clean_prompt = _sanitize_text(payload.prompt)
        r.info_requested_prompt = clean_prompt
        r.info_requested_at = _utc_now()

        if payload.internal_note:
            db.add(
                ComplaintReviewNote(
                    report_id=r.id,
                    incident_id=r.incident_id,
                    author_user_id=actor.id,
                    note=_sanitize_text(payload.internal_note),
                    is_internal=True,
                )
            )

        self._record_history(
            db,
            action="INFORMATION_REQUESTED",
            previous_status=prev.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description=clean_prompt,
            report_id=r.id,
            incident_id=r.incident_id,
        )

        self.notifications.create_idempotent(
            db,
            recipient_user_id=r.submitted_by_user_id,
            title=f"Additional Information Requested: {r.report_code}",
            message=f"HOD requested clarification on {r.report_code}: {clean_prompt}",
            notification_type=NotificationType.REPORT_INFO_REQUESTED,
            idempotency_key=f"rep_req_info:{r.id}:{int(r.info_requested_at.timestamp())}",
            related_entity_type="class_issue_report",
            related_entity_id=r.id,
            category="REPORT",
            action_url=f"/student/reports/{r.id}",
        )

        if payload.share_with_faculty:
            self._share_report_with_faculty_internal(db, r=r, actor=actor, staff_id=None, note=clean_prompt)

        db.commit()
        db.refresh(r)
        return self.get_hod_report_detail(db, actor, r.id)

    def _share_report_with_faculty_internal(
        self,
        db: Session,
        *,
        r: ClassIssueReport,
        actor: User,
        staff_id: uuid.UUID | None,
        note: str | None = None,
    ) -> None:
        target_staff_id = staff_id or r.effective_staff_id or r.original_staff_id
        if target_staff_id is None:
            raise BadRequestError("No faculty member is associated with this report.")
        staff = db.get(Staff, target_staff_id)
        if staff is None:
            raise NotFoundError("Target faculty member not found.")
        r.is_shared_with_faculty = True
        r.shared_with_staff_id = staff.id
        r.shared_with_faculty_at = _utc_now()
        if r.incident is not None:
            r.incident.is_shared_with_faculty = True
            r.incident.shared_with_staff_id = staff.id

        self._record_history(
            db,
            action="SHARED_WITH_FACULTY",
            previous_status=r.status.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description=f"Shared with {staff.full_name} for clarification"
            + (f": {note}" if note else ""),
            report_id=r.id,
            incident_id=r.incident_id,
        )
        if staff.user_id is not None:
            self.notifications.create_idempotent(
                db,
                recipient_user_id=staff.user_id,
                title=f"Clarification Requested: {r.report_code}",
                message=(
                    f"HOD requested your clarification regarding {r.subject_code or 'a scheduled class'} "
                    f"on {r.report_date.isoformat()} ({r.category_name})."
                ),
                notification_type=NotificationType.REPORT_CLARIFICATION_REQUESTED,
                idempotency_key=f"rep_fac_share:{r.id}:{staff.id}",
                related_entity_type="class_issue_report",
                related_entity_id=r.id,
                category="REPORT",
                action_url=f"/faculty/reports/{r.id}",
            )

    def share_with_faculty(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: ShareWithFacultyRequest,
    ) -> HodReportDetailOut:
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        self._assert_hod_department_access(db, actor, r.department_id)
        if r.status in (ReportStatus.SUBMITTED, ReportStatus.PENDING_VERIFICATION):
            r.status = ReportStatus.UNDER_INVESTIGATION
        self._share_report_with_faculty_internal(
            db, r=r, actor=actor, staff_id=payload.staff_id, note=payload.note
        )
        db.commit()
        db.refresh(r)
        return self.get_hod_report_detail(db, actor, r.id)

    def resolve_report(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: ResolveReportRequest,
    ) -> HodReportDetailOut:
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        self._assert_hod_department_access(db, actor, r.department_id)

        prev = self._transition_report_status(r, ReportStatus.RESOLVED)
        now_utc = _utc_now()
        clean_desc = _sanitize_text(payload.resolution_description)
        r.resolution_category = payload.resolution_category
        r.resolution_description = clean_desc
        r.resolved_by_user_id = actor.id
        r.resolved_at = now_utc
        r.public_hod_response = (
            _sanitize_text(payload.public_response) if payload.public_response else clean_desc
        )
        if payload.internal_note:
            db.add(
                ComplaintReviewNote(
                    report_id=r.id,
                    incident_id=r.incident_id,
                    author_user_id=actor.id,
                    note=_sanitize_text(payload.internal_note),
                    is_internal=True,
                )
            )

        self._record_history(
            db,
            action="REPORT_RESOLVED",
            previous_status=prev.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description=f"[{payload.resolution_category.value}] {clean_desc}",
            report_id=r.id,
            incident_id=r.incident_id,
        )
        self.audit.create(
            db,
            actor_user_id=actor.id,
            action="CLASS_REPORT_RESOLVED",
            entity_type="class_issue_report",
            entity_id=str(r.id),
            summary=f"HOD resolved {r.report_code} ({payload.resolution_category.value})",
        )
        self.notifications.create_idempotent(
            db,
            recipient_user_id=r.submitted_by_user_id,
            title=f"Report {r.report_code} Resolved",
            message=(
                f"Your report {r.report_code} has been resolved "
                f"({payload.resolution_category.value.replace('_', ' ').title()}): {clean_desc}"
            ),
            notification_type=NotificationType.REPORT_RESOLVED,
            idempotency_key=f"rep_res:{r.id}:{int(now_utc.timestamp())}",
            related_entity_type="class_issue_report",
            related_entity_id=r.id,
            category="REPORT",
            action_url=f"/student/reports/{r.id}",
        )
        if r.is_shared_with_faculty and r.shared_with_staff and r.shared_with_staff.user_id:
            self.notifications.create_idempotent(
                db,
                recipient_user_id=r.shared_with_staff.user_id,
                title=f"Investigation Completed: {r.report_code}",
                message=(
                    f"Report {r.report_code} has been resolved as "
                    f"{payload.resolution_category.value.replace('_', ' ').title()}."
                ),
                notification_type=NotificationType.REPORT_RESOLVED,
                idempotency_key=f"rep_res_fac:{r.id}:{int(now_utc.timestamp())}",
                related_entity_type="class_issue_report",
                related_entity_id=r.id,
                category="REPORT",
                action_url=f"/faculty/reports/{r.id}",
            )
        db.commit()
        db.refresh(r)
        return self.get_hod_report_detail(db, actor, r.id)

    def reopen_report(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: ReopenReportRequest,
    ) -> HodReportDetailOut:
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        self._assert_hod_department_access(db, actor, r.department_id)

        prev = self._transition_report_status(r, ReportStatus.REOPENED)
        clean_reason = _sanitize_text(payload.reason)
        if r.incident is not None:
            r.incident.status = IncidentStatus.REOPENED

        self._record_history(
            db,
            action="REPORT_REOPENED",
            previous_status=prev.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description=clean_reason,
            report_id=r.id,
            incident_id=r.incident_id,
        )
        self.notifications.create_idempotent(
            db,
            recipient_user_id=r.submitted_by_user_id,
            title=f"Report {r.report_code} Reopened",
            message=f"Your report {r.report_code} has been reopened for further review: {clean_reason}",
            notification_type=NotificationType.REPORT_REOPENED,
            idempotency_key=f"rep_reopen:{r.id}:{int(_utc_now().timestamp())}",
            related_entity_type="class_issue_report",
            related_entity_id=r.id,
            category="REPORT",
            action_url=f"/student/reports/{r.id}",
        )
        db.commit()
        db.refresh(r)
        return self.get_hod_report_detail(db, actor, r.id)

    def close_report(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: CloseReportRequest,
    ) -> HodReportDetailOut:
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        self._assert_hod_department_access(db, actor, r.department_id)

        prev = self._transition_report_status(r, ReportStatus.CLOSED)
        r.closed_by_user_id = actor.id
        r.closed_at = _utc_now()
        self._record_history(
            db,
            action="REPORT_CLOSED",
            previous_status=prev.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description=_sanitize_text(payload.note) if payload.note else "Case closed by HOD.",
            report_id=r.id,
            incident_id=r.incident_id,
        )
        db.commit()
        db.refresh(r)
        return self.get_hod_report_detail(db, actor, r.id)

    def add_internal_note(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: AddInternalNoteRequest,
    ) -> HodReportDetailOut:
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        self._assert_hod_department_access(db, actor, r.department_id)
        clean_note = _sanitize_text(payload.note)
        db.add(
            ComplaintReviewNote(
                report_id=r.id,
                incident_id=r.incident_id,
                author_user_id=actor.id,
                note=clean_note,
                is_internal=True,
            )
        )
        self._record_history(
            db,
            action="INTERNAL_NOTE_ADDED",
            previous_status=r.status.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description="Internal investigation note recorded.",
            report_id=r.id,
            incident_id=r.incident_id,
        )
        db.commit()
        db.refresh(r)
        return self.get_hod_report_detail(db, actor, r.id)

    # ------------------------------------------------------------------
    # Session Incidents (Grouped Reports)
    # ------------------------------------------------------------------
    def list_hod_incidents(
        self,
        db: Session,
        actor: User,
        *,
        department_id: uuid.UUID | None = None,
        status_filter: IncidentStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> HodIncidentPageOut:
        if department_id is not None:
            self._assert_hod_department_access(db, actor, department_id)
        stmt = select(SessionIncident)
        allowed = self._get_hod_allowed_department_ids(db, actor)
        if allowed is not None:
            stmt = stmt.where(SessionIncident.department_id.in_(allowed))
        if department_id is not None:
            stmt = stmt.where(SessionIncident.department_id == department_id)
        if status_filter is not None:
            stmt = stmt.where(SessionIncident.status == status_filter)
        total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = list(
            db.scalars(
                stmt.order_by(SessionIncident.priority.desc(), SessionIncident.latest_report_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return HodIncidentPageOut(
            items=[self._to_hod_incident_out(i) for i in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_hod_incident_detail(
        self, db: Session, actor: User, incident_id: uuid.UUID
    ) -> HodIncidentDetailOut:
        inc = db.get(SessionIncident, incident_id)
        if inc is None:
            raise NotFoundError("Session incident not found.")
        self._assert_hod_department_access(db, actor, inc.department_id)
        base = self._to_hod_incident_out(inc)
        return HodIncidentDetailOut(
            **base.model_dump(),
            timetable_session_id=inc.timetable_session_id,
            reports=[self._to_hod_report_row(r) for r in inc.reports],
            review_notes=[
                ComplaintReviewNoteOut(
                    id=n.id,
                    author_user_id=n.author_user_id,
                    author_name=n.author_user.full_name if n.author_user else None,
                    note=n.note,
                    is_internal=n.is_internal,
                    created_at=n.created_at,
                )
                for n in inc.review_notes
            ],
            history_events=[
                ComplaintHistoryEventOut(
                    id=ev.id,
                    report_id=ev.report_id,
                    incident_id=ev.incident_id,
                    action=ev.action,
                    previous_status=ev.previous_status,
                    new_status=ev.new_status,
                    actor_user_id=ev.actor_user_id,
                    actor_name=ev.actor_user.full_name if ev.actor_user else None,
                    actor_role=ev.actor_role,
                    reason_or_description=ev.reason_or_description,
                    metadata_json=ev.metadata_json,
                    created_at=ev.created_at,
                )
                for ev in inc.history_events
            ],
        )

    def assign_incident_reviewer(
        self,
        db: Session,
        actor: User,
        incident_id: uuid.UUID,
        payload: AssignReviewerRequest,
    ) -> HodIncidentDetailOut:
        inc = db.get(SessionIncident, incident_id)
        if inc is None:
            raise NotFoundError("Session incident not found.")
        self._assert_hod_department_access(db, actor, inc.department_id)
        reviewer_id = payload.reviewer_user_id or actor.id
        inc.assigned_reviewer_user_id = reviewer_id
        for r in inc.reports:
            r.assigned_reviewer_user_id = reviewer_id
        if payload.internal_note:
            db.add(
                ComplaintReviewNote(
                    incident_id=inc.id,
                    author_user_id=actor.id,
                    note=_sanitize_text(payload.internal_note),
                    is_internal=True,
                )
            )
        self._record_history(
            db,
            action="REVIEWER_ASSIGNED",
            previous_status=inc.status.value,
            new_status=inc.status.value,
            actor=actor,
            reason_or_description=f"Reviewer assigned for {inc.incident_code}",
            incident_id=inc.id,
        )
        db.commit()
        db.refresh(inc)
        return self.get_hod_incident_detail(db, actor, inc.id)

    def verify_incident(
        self,
        db: Session,
        actor: User,
        incident_id: uuid.UUID,
        payload: VerifyReportRequest,
    ) -> HodIncidentDetailOut:
        inc = db.get(SessionIncident, incident_id)
        if inc is None:
            raise NotFoundError("Session incident not found.")
        self._assert_hod_department_access(db, actor, inc.department_id)
        prev = inc.status
        inc.status = (
            IncidentStatus.UNDER_INVESTIGATION
            if payload.mark_under_investigation
            else IncidentStatus.VERIFIED
        )
        for r in inc.reports:
            if r.status not in (ReportStatus.REJECTED, ReportStatus.RESOLVED, ReportStatus.CLOSED):
                r.status = (
                    ReportStatus.UNDER_INVESTIGATION
                    if payload.mark_under_investigation
                    else ReportStatus.VERIFIED
                )
                if r.status == ReportStatus.VERIFIED:
                    r.verified_by_user_id = actor.id
                    r.verified_at = _utc_now()
        if payload.internal_note:
            db.add(
                ComplaintReviewNote(
                    incident_id=inc.id,
                    author_user_id=actor.id,
                    note=_sanitize_text(payload.internal_note),
                    is_internal=True,
                )
            )
        self._record_history(
            db,
            action="INCIDENT_VERIFIED" if not payload.mark_under_investigation else "INCIDENT_INVESTIGATION_STARTED",
            previous_status=prev.value,
            new_status=inc.status.value,
            actor=actor,
            reason_or_description=payload.public_note or f"Incident marked {inc.status.value}",
            incident_id=inc.id,
        )
        db.commit()
        db.refresh(inc)
        return self.get_hod_incident_detail(db, actor, inc.id)

    def resolve_incident(
        self,
        db: Session,
        actor: User,
        incident_id: uuid.UUID,
        payload: ResolveReportRequest,
    ) -> HodIncidentDetailOut:
        inc = db.get(SessionIncident, incident_id)
        if inc is None:
            raise NotFoundError("Session incident not found.")
        self._assert_hod_department_access(db, actor, inc.department_id)
        prev = inc.status
        now_utc = _utc_now()
        clean_desc = _sanitize_text(payload.resolution_description)
        inc.status = IncidentStatus.RESOLVED
        inc.resolution_category = payload.resolution_category
        inc.resolution_description = clean_desc
        inc.resolved_by_user_id = actor.id
        inc.resolved_at = now_utc

        for r in inc.reports:
            if r.status not in (ReportStatus.REJECTED, ReportStatus.CLOSED):
                r_prev = r.status
                r.status = ReportStatus.RESOLVED
                r.resolution_category = payload.resolution_category
                r.resolution_description = clean_desc
                r.resolved_by_user_id = actor.id
                r.resolved_at = now_utc
                r.public_hod_response = (
                    _sanitize_text(payload.public_response) if payload.public_response else clean_desc
                )
                self._record_history(
                    db,
                    action="REPORT_RESOLVED_VIA_INCIDENT",
                    previous_status=r_prev.value,
                    new_status=r.status.value,
                    actor=actor,
                    reason_or_description=f"[{payload.resolution_category.value}] {clean_desc}",
                    report_id=r.id,
                    incident_id=inc.id,
                )
                self.notifications.create_idempotent(
                    db,
                    recipient_user_id=r.submitted_by_user_id,
                    title=f"Report {r.report_code} Resolved",
                    message=f"Incident {inc.incident_code} resolved: {clean_desc}",
                    notification_type=NotificationType.REPORT_RESOLVED,
                    idempotency_key=f"inc_res:{inc.id}:{r.id}:{int(now_utc.timestamp())}",
                    related_entity_type="class_issue_report",
                    related_entity_id=r.id,
                    category="REPORT",
                    action_url=f"/student/reports/{r.id}",
                )

        self._record_history(
            db,
            action="INCIDENT_RESOLVED",
            previous_status=prev.value,
            new_status=inc.status.value,
            actor=actor,
            reason_or_description=f"[{payload.resolution_category.value}] {clean_desc}",
            incident_id=inc.id,
        )
        db.commit()
        db.refresh(inc)
        return self.get_hod_incident_detail(db, actor, inc.id)

    # ------------------------------------------------------------------
    # Faculty Clarification Workflow
    # ------------------------------------------------------------------
    def _get_staff_for_user(self, db: Session, actor: User) -> Staff:
        staff = db.scalar(select(Staff).where(Staff.user_id == actor.id))
        if staff is None:
            raise NotFoundError("Faculty profile not found for your account.")
        return staff

    def _to_faculty_report_out(self, r: ClassIssueReport) -> FacultyReportOut:
        return FacultyReportOut(
            id=r.id,
            report_code=r.report_code,
            report_date=r.report_date,
            subject_code=r.subject_code,
            subject_name=r.subject_name,
            session_type=r.session_type,
            is_combined_lab=r.is_combined_lab,
            day_name=r.day_name,
            start_period_number=r.start_period_number,
            duration_periods=r.duration_periods,
            scheduled_start_time=r.scheduled_start_time,
            scheduled_end_time=r.scheduled_end_time,
            room_code=r.room_code,
            section_name=r.section_name,
            year_of_study=r.year_of_study,
            category_code=r.category_code,
            category_name=r.category_name,
            description=r.description,
            status=r.status,
            resolution_category=r.resolution_category,
            resolution_description=r.resolution_description,
            shared_with_faculty_at=r.shared_with_faculty_at,
            submitted_at=r.submitted_at,
            responses=[
                ComplaintFacultyResponseOut(
                    id=fr.id,
                    report_id=fr.report_id,
                    staff_id=fr.staff_id,
                    staff_name=fr.staff.full_name if fr.staff else None,
                    explanation=fr.explanation,
                    submitted_at=fr.submitted_at,
                    attachments=[
                        ComplaintAttachmentOut.model_validate(a) for a in fr.attachments
                    ],
                )
                for fr in r.faculty_responses
            ],
        )

    def list_faculty_reports(self, db: Session, actor: User) -> list[FacultyReportOut]:
        staff = self._get_staff_for_user(db, actor)
        rows = list(
            db.scalars(
                select(ClassIssueReport)
                .where(
                    ClassIssueReport.is_shared_with_faculty.is_(True),
                    ClassIssueReport.shared_with_staff_id == staff.id,
                )
                .order_by(ClassIssueReport.shared_with_faculty_at.desc())
            ).all()
        )
        return [self._to_faculty_report_out(r) for r in rows]

    def get_faculty_report_detail(
        self, db: Session, actor: User, report_id: uuid.UUID
    ) -> FacultyReportOut:
        staff = self._get_staff_for_user(db, actor)
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        if not r.is_shared_with_faculty or r.shared_with_staff_id != staff.id:
            raise ForbiddenError(
                "You can only view reports formally shared with you by the HOD."
            )
        return self._to_faculty_report_out(r)

    def submit_faculty_response(
        self,
        db: Session,
        actor: User,
        report_id: uuid.UUID,
        payload: FacultyClarificationCreate,
    ) -> FacultyReportOut:
        staff = self._get_staff_for_user(db, actor)
        r = db.get(ClassIssueReport, report_id)
        if r is None:
            raise NotFoundError("Report not found.")
        if not r.is_shared_with_faculty or r.shared_with_staff_id != staff.id:
            raise ForbiddenError(
                "You can only respond to reports formally shared with you by the HOD."
            )

        now_utc = _utc_now()
        clean_expl = _sanitize_text(payload.explanation)
        resp = ComplaintFacultyResponse(
            report_id=r.id,
            incident_id=r.incident_id,
            staff_id=staff.id,
            user_id=actor.id,
            explanation=clean_expl,
            submitted_at=now_utc,
        )
        db.add(resp)
        db.flush()

        saved_att = self._validate_and_save_attachment(r.id, payload.attachment)
        if saved_att is not None:
            fname, mime, size_b, path_str = saved_att
            db.add(
                ComplaintAttachment(
                    report_id=r.id,
                    response_id=resp.id,
                    uploaded_by_user_id=actor.id,
                    uploader_role="FACULTY",
                    file_name=fname,
                    mime_type=mime,
                    size_bytes=size_b,
                    storage_path=path_str,
                    is_internal_only=False,
                )
            )

        self._record_history(
            db,
            action="FACULTY_RESPONSE_RECEIVED",
            previous_status=r.status.value,
            new_status=r.status.value,
            actor=actor,
            reason_or_description=f"Faculty {staff.full_name} submitted clarification.",
            report_id=r.id,
            incident_id=r.incident_id,
        )

        for hod in self.notifications._get_department_hod_users(db, r.department_id):
            self.notifications.create_idempotent(
                db,
                recipient_user_id=hod.id,
                title=f"Faculty Clarification Received: {r.report_code}",
                message=f"{staff.full_name} submitted a response for report {r.report_code}.",
                notification_type=NotificationType.REPORT_FACULTY_RESPONDED,
                idempotency_key=f"rep_fac_resp:{resp.id}:{hod.id}",
                related_entity_type="class_issue_report",
                related_entity_id=r.id,
                category="REPORT",
                action_url=f"/admin/communication/reports/{r.id}",
            )

        db.commit()
        db.refresh(r)
        return self._to_faculty_report_out(r)

    # ------------------------------------------------------------------
    # Attachments Download (Strict RBAC)
    # ------------------------------------------------------------------
    def get_attachment_file(
        self, db: Session, actor: User, attachment_id: uuid.UUID
    ) -> tuple[bytes, str, str]:
        att = db.get(ComplaintAttachment, attachment_id)
        if att is None:
            raise NotFoundError("Attachment not found.")
        r = att.report
        if actor.role == UserRole.STUDENT:
            student, _ = self._get_student_and_section(db, actor)
            if r.student_id != student.id or att.is_internal_only:
                raise ForbiddenError("You are not authorized to access this attachment.")
        elif actor.role == UserRole.FACULTY:
            staff = self._get_staff_for_user(db, actor)
            if not r.is_shared_with_faculty or r.shared_with_staff_id != staff.id or att.is_internal_only:
                raise ForbiddenError("You are not authorized to access this attachment.")
        elif actor.role == UserRole.HOD:
            self._assert_hod_department_access(db, actor, r.department_id)
        else:
            raise ForbiddenError("Unauthorized.")

        p = Path(att.storage_path)
        if not p.is_file():
            raise NotFoundError("Stored attachment file could not be located.")
        return p.read_bytes(), att.file_name, att.mime_type

    # ------------------------------------------------------------------
    # History & Analytics
    # ------------------------------------------------------------------
    def list_hod_history(
        self,
        db: Session,
        actor: User,
        *,
        department_id: uuid.UUID | None = None,
        status_filter: ReportStatus | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 100,
    ) -> list[ComplaintHistoryEventOut]:
        if department_id is not None:
            self._assert_hod_department_access(db, actor, department_id)
        allowed = self._get_hod_allowed_department_ids(db, actor)
        stmt = (
            select(ComplaintHistoryEvent)
            .outerjoin(ClassIssueReport, ComplaintHistoryEvent.report_id == ClassIssueReport.id)
            .outerjoin(SessionIncident, ComplaintHistoryEvent.incident_id == SessionIncident.id)
        )
        if allowed is not None:
            stmt = stmt.where(
                or_(
                    ClassIssueReport.department_id.in_(allowed),
                    SessionIncident.department_id.in_(allowed),
                )
            )
        if department_id is not None:
            stmt = stmt.where(
                or_(
                    ClassIssueReport.department_id == department_id,
                    SessionIncident.department_id == department_id,
                )
            )
        if status_filter is not None:
            stmt = stmt.where(ComplaintHistoryEvent.new_status == status_filter.value)
        if date_from is not None:
            stmt = stmt.where(
                ComplaintHistoryEvent.created_at
                >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
            )
        if date_to is not None:
            stmt = stmt.where(
                ComplaintHistoryEvent.created_at
                <= datetime.combine(date_to, time.max, tzinfo=timezone.utc)
            )

        events = list(
            db.scalars(
                stmt.order_by(ComplaintHistoryEvent.created_at.desc()).limit(limit)
            ).all()
        )
        return [
            ComplaintHistoryEventOut(
                id=ev.id,
                report_id=ev.report_id,
                incident_id=ev.incident_id,
                action=ev.action,
                previous_status=ev.previous_status,
                new_status=ev.new_status,
                actor_user_id=ev.actor_user_id,
                actor_name=ev.actor_user.full_name if ev.actor_user else None,
                actor_role=ev.actor_role,
                reason_or_description=ev.reason_or_description,
                metadata_json=ev.metadata_json,
                created_at=ev.created_at,
            )
            for ev in events
        ]

    def get_hod_analytics(
        self,
        db: Session,
        actor: User,
        *,
        department_id: uuid.UUID | None = None,
    ) -> HodReportAnalyticsOut:
        if department_id is not None:
            self._assert_hod_department_access(db, actor, department_id)
        stmt = self._hod_scoped_report_stmt(db, actor)
        if department_id is not None:
            stmt = stmt.where(ClassIssueReport.department_id == department_id)
        rows = list(db.scalars(stmt).all())

        verified_statuses = {ReportStatus.VERIFIED, ReportStatus.RESOLVED, ReportStatus.CLOSED}
        ver_hours: list[float] = []
        res_hours: list[float] = []

        month_map: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        cat_map: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        sec_map: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        subj_map: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        status_map: dict[str, int] = defaultdict(int)
        fac_map: dict[uuid.UUID, dict[str, Any]] = {}

        for r in rows:
            is_ver = r.status in verified_statuses or r.verified_at is not None
            if r.verified_at is not None:
                ver_hours.append(
                    max(0.0, (_as_utc(r.verified_at) - _as_utc(r.submitted_at)).total_seconds() / 3600.0)
                )
            if r.resolved_at is not None:
                res_hours.append(
                    max(0.0, (_as_utc(r.resolved_at) - _as_utc(r.submitted_at)).total_seconds() / 3600.0)
                )

            m_key = r.report_date.strftime("%Y-%m")
            month_map[m_key][0] += 1
            if is_ver:
                month_map[m_key][1] += 1

            cat_map[r.category_name][0] += 1
            if is_ver:
                cat_map[r.category_name][1] += 1

            sec_label = f"Y{r.year_of_study}-{r.section_name}"
            sec_map[sec_label][0] += 1
            if is_ver:
                sec_map[sec_label][1] += 1

            subj_label = r.subject_code or "General"
            subj_map[subj_label][0] += 1
            if is_ver:
                subj_map[subj_label][1] += 1

            status_map[r.status.value] += 1

            fac_id = r.effective_staff_id or r.original_staff_id
            fac_name = r.effective_staff_name or r.original_staff_name
            if fac_id is not None and fac_name:
                if fac_id not in fac_map:
                    fac_map[fac_id] = {
                        "staff_id": fac_id,
                        "staff_name": fac_name,
                        "total": 0,
                        "verified": 0,
                        "resolved": 0,
                        "rejected": 0,
                    }
                fac_map[fac_id]["total"] += 1
                if is_ver:
                    fac_map[fac_id]["verified"] += 1
                if r.status in (ReportStatus.RESOLVED, ReportStatus.CLOSED):
                    fac_map[fac_id]["resolved"] += 1
                if r.status == ReportStatus.REJECTED:
                    fac_map[fac_id]["rejected"] += 1

        inc_stmt = select(SessionIncident).where(SessionIncident.report_count >= 2)
        allowed = self._get_hod_allowed_department_ids(db, actor)
        if allowed is not None:
            inc_stmt = inc_stmt.where(SessionIncident.department_id.in_(allowed))
        if department_id is not None:
            inc_stmt = inc_stmt.where(SessionIncident.department_id == department_id)
        repeated = [
            self._to_hod_incident_out(i)
            for i in db.scalars(
                inc_stmt.order_by(SessionIncident.report_count.desc()).limit(10)
            ).all()
        ]

        return HodReportAnalyticsOut(
            total_reports=len(rows),
            verified_reports=sum(
                1 for r in rows if r.status in verified_statuses or r.verified_at is not None
            ),
            unverified_or_pending_reports=sum(
                1
                for r in rows
                if r.status in (ReportStatus.SUBMITTED, ReportStatus.PENDING_VERIFICATION, ReportStatus.UNDER_INVESTIGATION)
            ),
            class_not_conducted_reports=sum(
                1 for r in rows if r.category_code == "CLASS_NOT_CONDUCTED"
            ),
            pending_report_count=sum(
                1
                for r in rows
                if r.status in (ReportStatus.SUBMITTED, ReportStatus.PENDING_VERIFICATION, ReportStatus.UNDER_INVESTIGATION, ReportStatus.REOPENED)
            ),
            average_verification_hours=round(sum(ver_hours) / len(ver_hours), 2)
            if ver_hours
            else None,
            average_resolution_hours=round(sum(res_hours) / len(res_hours), 2)
            if res_hours
            else None,
            by_month=[
                AnalyticsCountBucket(label=k, count=v[0], verified_count=v[1])
                for k, v in sorted(month_map.items())
            ],
            by_category=[
                AnalyticsCountBucket(label=k, count=v[0], verified_count=v[1])
                for k, v in sorted(cat_map.items(), key=lambda item: item[1][0], reverse=True)
            ],
            by_section=[
                AnalyticsCountBucket(label=k, count=v[0], verified_count=v[1])
                for k, v in sorted(sec_map.items())
            ],
            by_subject=[
                AnalyticsCountBucket(label=k, count=v[0], verified_count=v[1])
                for k, v in sorted(subj_map.items(), key=lambda item: item[1][0], reverse=True)
            ],
            by_status=[
                AnalyticsCountBucket(label=k, count=v)
                for k, v in sorted(status_map.items())
            ],
            by_faculty=[
                AnalyticsFacultySummary(
                    staff_id=v["staff_id"],
                    staff_name=v["staff_name"],
                    total_reports=v["total"],
                    verified_count=v["verified"],
                    resolved_count=v["resolved"],
                    rejected_count=v["rejected"],
                )
                for v in sorted(fac_map.values(), key=lambda item: item["total"], reverse=True)
            ],
            repeated_incidents=repeated,
        )
