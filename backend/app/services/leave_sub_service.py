import base64
import binascii
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.engine.leavesub_engine import (
    AffectedClassTask,
    CandidateStaffSnapshot,
    LeaveSubRecommendationEngine,
    _max_consecutive_run_for_day,
)
from app.models.leave_sub import (
    CancellationRequestStatus,
    LeaveAffectedSession,
    LeaveApplication,
    LeaveApplicationStatus,
    LeaveApprovalHistory,
    LeaveTypeConfig,
    SubstituteAssignment,
    SubstituteAssignmentHistory,
    SubstituteAssignmentStatus,
)
from app.models.section import Section
from app.models.staff import Staff
from app.models.student import Student
from app.models.timetable import Timetable, TimetableSession
from app.models.user import User, UserRole
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.leave_sub_repo import LeaveSubRepository
from app.repositories.timetable_repo import TimetableRepository
from app.schemas.leave_sub import (
    ConfirmSubstituteRequest,
    EffectiveSessionOut,
    EffectiveTimetableResponse,
    HodCancelDecisionRequest,
    HodLeaveApproveRequest,
    HodLeaveDashboardOut,
    HodLeaveRejectRequest,
    LeaveAffectedSessionOut,
    LeaveApplicationOut,
    LeaveApprovalHistoryOut,
    LeaveAttachmentPayload,
    LeaveCancelRequest,
    LeaveCreateRequest,
    LeaveDetailOut,
    LeaveTypeConfigOut,
    LeaveTypeUpdateRequest,
    LeaveUpdateRequest,
    ManualSubstituteSelectRequest,
    RejectedCandidateOut,
    SubstituteCandidateOut,
    SubstituteDecisionRequest,
    SubstituteRecommendationBundleOut,
)
from app.services.notification_service import NotificationService

DAY_NAMES = {
    1: "Monday",
    2: "Tuesday",
    3: "Wednesday",
    4: "Thursday",
    5: "Friday",
    6: "Saturday",
    7: "Sunday",
}

ALLOWED_ATTACHMENT_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".doc", ".docx"}
ALLOWED_ATTACHMENT_MIMES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
MAX_ATTACHMENT_BYTES = 2 * 1024 * 1024  # 2 MB
UPLOAD_ROOT = Path(__file__).resolve().parents[2] / "uploads" / "leaves"


def _iso_week_bounds(d: date) -> tuple[date, date]:
    start = d - timedelta(days=d.weekday())
    return start, start + timedelta(days=6)


class LeaveSubService:
    def __init__(self) -> None:
        self.repo = LeaveSubRepository()
        self.tt_repo = TimetableRepository()
        self.audit_repo = AuditLogRepository()
        self.notify = NotificationService()
        self.engine = LeaveSubRecommendationEngine(require_same_department=True)

    # ------------------------------------------------------------------
    # Staff & Attachment Helpers
    # ------------------------------------------------------------------

    def _get_staff_for_user(self, db: Session, actor: User) -> Staff:
        staff = db.scalar(
            select(Staff)
            .where(Staff.user_id == actor.id)
            .options(selectinload(Staff.department))
        )
        if staff is None:
            raise ForbiddenError("Only registered faculty members can perform this action.")
        if not staff.is_active:
            raise ForbiddenError("Your faculty profile is currently inactive.")
        return staff

    def _validate_and_save_attachment(
        self,
        leave_id: uuid.UUID,
        attachment: LeaveAttachmentPayload | None,
    ) -> tuple[str | None, str | None, int | None, str | None]:
        if attachment is None:
            return None, None, None, None
        clean_name = Path(attachment.file_name).name.strip()
        ext = Path(clean_name).suffix.lower()
        if ext not in ALLOWED_ATTACHMENT_EXTS:
            raise BadRequestError(
                f"Unsupported attachment type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_ATTACHMENT_EXTS))}."
            )
        if attachment.mime_type.lower() not in ALLOWED_ATTACHMENT_MIMES:
            raise BadRequestError(f"Unsupported MIME type '{attachment.mime_type}'.")
        try:
            raw_bytes = base64.b64decode(attachment.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise BadRequestError("Invalid base64 encoding for supporting document.") from exc
        if len(raw_bytes) == 0:
            raise BadRequestError("Supporting document cannot be empty.")
        if len(raw_bytes) > MAX_ATTACHMENT_BYTES:
            raise BadRequestError("Supporting document exceeds 2 MB maximum file size.")

        target_dir = UPLOAD_ROOT / str(leave_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_storage = target_dir / f"{uuid.uuid4().hex}_{clean_name}"
        safe_storage.write_bytes(raw_bytes)
        return clean_name, attachment.mime_type.lower(), len(raw_bytes), str(safe_storage)

    def _validate_leave_dates_and_periods(
        self,
        db: Session,
        *,
        staff_id: uuid.UUID,
        leave_type_code: str,
        start_date: date,
        end_date: date,
        is_partial_day: bool,
        start_period: int | None,
        end_period: int | None,
        exclude_leave_id: uuid.UUID | None = None,
    ) -> LeaveTypeConfig:
        if end_date < start_date:
            raise BadRequestError("Leave end date cannot be before start date.")

        lt_cfg = self.repo.get_leave_type_by_code(db, leave_type_code)
        if lt_cfg is None or not lt_cfg.is_active:
            raise BadRequestError(f"Leave type '{leave_type_code}' is not active or configured.")

        if start_date < date.today() and not lt_cfg.allow_past_dates:
            raise BadRequestError(
                f"Past dates are not permitted for {lt_cfg.name}."
            )

        if is_partial_day:
            if start_period is None or end_period is None or end_period < start_period:
                raise BadRequestError(
                    "Partial-day leave requires a valid start and end period range (start <= end)."
                )
            # Ensure selected periods match active working periods in published timetable or working-day config
            pub_tts = self.repo.get_published_timetables(db)
            valid_periods: set[int] = set()
            valid_working_dows: set[int] = set()
            if pub_tts:
                wds = self.tt_repo.load_working_days(
                    db,
                    academic_year_id=pub_tts[0].academic_year_id,
                    semester_id=pub_tts[0].semester_id,
                )
                for wd in wds:
                    if wd.is_working:
                        valid_working_dows.add(wd.day_of_week)
                        for p in wd.periods:
                            if p.is_active and p.period_type.value in ("TEACHING", "LAB"):
                                valid_periods.add(p.period_number)

            if valid_working_dows:
                has_working = any(
                    (start_date + timedelta(days=i)).isoweekday() in valid_working_dows
                    for i in range((end_date - start_date).days + 1)
                )
                if not has_working:
                    raise BadRequestError(
                        "Selected date range does not include any configured working day."
                    )
            if valid_periods and (
                start_period not in valid_periods or end_period not in valid_periods
            ):
                raise BadRequestError(
                    f"Selected period range ({start_period}-{end_period}) falls outside configured teaching periods ({min(valid_periods)}-{max(valid_periods)})."
                )

        # Overlap check against active PENDING / APPROVED applications
        active_leaves = list(
            db.scalars(
                select(LeaveApplication).where(
                    LeaveApplication.staff_id == staff_id,
                    LeaveApplication.status.in_(
                        [LeaveApplicationStatus.PENDING, LeaveApplicationStatus.APPROVED]
                    ),
                    LeaveApplication.end_date >= start_date,
                    LeaveApplication.start_date <= end_date,
                )
            ).all()
        )
        for other in active_leaves:
            if exclude_leave_id and other.id == exclude_leave_id:
                continue
            if not is_partial_day or not other.is_partial_day:
                raise ConflictError(
                    f"Overlapping active leave application ({other.application_code}: {other.start_date} to {other.end_date}) already exists."
                )
            # Both partial day -> check period intersection
            o_start = other.start_period_number or 1
            o_end = other.end_period_number or 99
            if not (end_period < o_start or start_period > o_end):  # type: ignore[operator]
                raise ConflictError(
                    f"Overlapping partial-day periods with leave ({other.application_code}, P{o_start}-P{o_end})."
                )

        return lt_cfg

    def _generate_app_code(self, db: Session, start_date: date) -> str:
        cnt = db.scalar(select(func.count()).select_from(LeaveApplication)) or 0
        return f"LV-{start_date.year}-{int(cnt) + 1:04d}-{uuid.uuid4().hex[:4].upper()}"

    def _record_leave_history(
        self,
        db: Session,
        leave: LeaveApplication,
        *,
        action: str,
        from_status: str | None,
        to_status: str,
        comment: str | None,
        actor: User,
    ) -> None:
        db.add(
            LeaveApprovalHistory(
                leave_application_id=leave.id,
                action=action,
                from_status=from_status,
                to_status=to_status,
                comment=comment,
                actor_user_id=actor.id,
            )
        )

    def _detect_affected_sessions_preview(
        self,
        db: Session,
        *,
        staff_id: uuid.UUID,
        start_date: date,
        end_date: date,
        is_partial_day: bool,
        start_period: int | None,
        end_period: int | None,
    ) -> list[tuple[date, Timetable, TimetableSession]]:
        pub_tts = self.repo.get_published_timetables(db)
        if not pub_tts:
            return []

        results: list[tuple[date, Timetable, TimetableSession]] = []
        seen_keys: set[tuple[date, uuid.UUID]] = set()
        working_cache: dict[tuple[uuid.UUID, uuid.UUID], set[int]] = {}

        total_days = (end_date - start_date).days + 1
        for tt in pub_tts:
            key = (tt.academic_year_id, tt.semester_id)
            if key not in working_cache:
                wds = self.tt_repo.load_working_days(
                    db, academic_year_id=tt.academic_year_id, semester_id=tt.semester_id
                )
                working_cache[key] = {wd.day_of_week for wd in wds if wd.is_working}
            active_dows = working_cache[key]

            for sess in tt.sessions:
                if sess.staff_id != staff_id:
                    continue
                if active_dows and sess.day_of_week not in active_dows:
                    continue
                sess_end = sess.start_period_number + sess.duration_periods - 1
                if is_partial_day and start_period is not None and end_period is not None:
                    if sess_end < start_period or sess.start_period_number > end_period:
                        continue

                for offset in range(total_days):
                    d = start_date + timedelta(days=offset)
                    if d.isoweekday() != sess.day_of_week:
                        continue
                    if (d, sess.id) not in seen_keys:
                        seen_keys.add((d, sess.id))
                        results.append((d, tt, sess))

        results.sort(key=lambda x: (x[0], x[2].start_period_number))
        return results

    def _sync_affected_sessions(
        self,
        db: Session,
        leave: LeaveApplication,
    ) -> list[LeaveAffectedSession]:
        if leave.affected_sessions:
            return list(leave.affected_sessions)

        matches = self._detect_affected_sessions_preview(
            db,
            staff_id=leave.staff_id,
            start_date=leave.start_date,
            end_date=leave.end_date,
            is_partial_day=leave.is_partial_day,
            start_period=leave.start_period_number,
            end_period=leave.end_period_number,
        )
        created: list[LeaveAffectedSession] = []
        for d, tt, sess in matches:
            sec_ids = [str(link.section_id) for link in sess.section_links]
            aff = LeaveAffectedSession(
                leave_application_id=leave.id,
                timetable_id=tt.id,
                timetable_session_id=sess.id,
                original_staff_id=leave.staff_id,
                subject_id=sess.subject_id,
                room_id=sess.room_id,
                session_date=d,
                day_of_week=sess.day_of_week,
                day_name=sess.day_name,
                start_period_number=sess.start_period_number,
                duration_periods=sess.duration_periods,
                session_type=sess.session_type,
                is_combined_lab=sess.is_combined_lab,
                participating_section_ids=sec_ids,
                status=SubstituteAssignmentStatus.PENDING_RECOMMENDATION,
            )
            db.add(aff)
            created.append(aff)
        db.flush()
        return created

    # ------------------------------------------------------------------
    # Serialization Helpers
    # ------------------------------------------------------------------

    def _section_names_map(self, db: Session, section_ids: list[str]) -> dict[str, str]:
        if not section_ids:
            return {}
        uuids = [uuid.UUID(s) for s in section_ids]
        secs = list(
            db.scalars(
                select(Section)
                .where(Section.id.in_(uuids))
                .options(selectinload(Section.department))
            ).all()
        )
        return {
            str(s.id): f"{s.department.code if s.department else ''} Y{s.year_of_study}-{s.name}".strip()
            for s in secs
        }

    def _to_assignment_out(
        self,
        a: SubstituteAssignment,
        sec_map: dict[str, str],
    ) -> SubstituteCandidateOut:
        sec_names = [sec_map.get(sid, sid) for sid in a.participating_section_ids]
        sub_wl = a.substitute_staff.workload_config if a.substitute_staff else None
        max_hrs = (
            sub_wl.max_weekly_hours
            if sub_wl and sub_wl.is_active
            else (a.substitute_staff.max_weekly_workload if a.substitute_staff else None)
        )
        return SubstituteCandidateOut(
            id=a.id,
            affected_session_id=a.affected_session_id,
            leave_application_id=a.leave_application_id,
            timetable_session_id=a.timetable_session_id,
            session_date=a.session_date,
            day_name=DAY_NAMES.get(a.session_date.isoweekday(), ""),
            start_period_number=a.start_period_number,
            duration_periods=a.duration_periods,
            subject_id=a.subject_id,
            subject_code=a.subject.code if a.subject else "",
            subject_name=a.subject.name if a.subject else "",
            room_code=a.room.code if a.room else "",
            section_names=sec_names,
            original_staff_id=a.original_staff_id,
            original_staff_name=a.original_staff.full_name if a.original_staff else "",
            substitute_staff_id=a.substitute_staff_id,
            substitute_staff_code=a.substitute_staff.staff_id if a.substitute_staff else None,
            substitute_staff_name=a.substitute_staff.full_name if a.substitute_staff else None,
            status=a.status,
            recommendation_score=a.recommendation_score,
            recommendation_rank=a.recommendation_rank,
            current_weekly_hours=(
                int(a.score_breakdown["current_weekly_hours"])
                if a.score_breakdown and "current_weekly_hours" in a.score_breakdown
                else None
            ),
            max_weekly_hours=max_hrs,
            remaining_capacity_hours=(
                int(a.score_breakdown["remaining_capacity_hours"])
                if a.score_breakdown and "remaining_capacity_hours" in a.score_breakdown
                else None
            ),
            reasoning=list(a.reasoning or []),
            score_breakdown=a.score_breakdown,
            assigned_at=a.assigned_at,
            cancelled_at=a.cancelled_at,
            notes=a.notes,
        )

    def _to_affected_session_out(
        self,
        aff: LeaveAffectedSession,
        sec_map: dict[str, str],
    ) -> LeaveAffectedSessionOut:
        sec_names = [sec_map.get(sid, sid) for sid in aff.participating_section_ids]
        confirmed = next(
            (a for a in aff.assignments if a.status == SubstituteAssignmentStatus.CONFIRMED),
            None,
        )
        cands = [
            self._to_assignment_out(a, sec_map)
            for a in aff.assignments
            if a.substitute_staff_id is not None
        ]
        return LeaveAffectedSessionOut(
            id=aff.id,
            leave_application_id=aff.leave_application_id,
            timetable_id=aff.timetable_id,
            timetable_session_id=aff.timetable_session_id,
            session_date=aff.session_date,
            day_of_week=aff.day_of_week,
            day_name=aff.day_name,
            start_period_number=aff.start_period_number,
            duration_periods=aff.duration_periods,
            session_type=aff.session_type,
            is_combined_lab=aff.is_combined_lab,
            subject_id=aff.subject_id,
            subject_code=aff.subject.code if aff.subject else "",
            subject_name=aff.subject.name if aff.subject else "",
            room_id=aff.room_id,
            room_code=aff.room.code if aff.room else "",
            original_staff_id=aff.original_staff_id,
            original_staff_name=aff.original_staff.full_name if aff.original_staff else "",
            participating_section_ids=list(aff.participating_section_ids),
            section_names=sec_names,
            status=aff.status,
            confirmed_substitute_staff_id=(
                confirmed.substitute_staff_id if confirmed else None
            ),
            confirmed_substitute_name=(
                confirmed.substitute_staff.full_name
                if confirmed and confirmed.substitute_staff
                else None
            ),
            candidates=cands,
        )

    def _to_leave_out(self, leave: LeaveApplication) -> LeaveApplicationOut:
        aff_count = len(leave.affected_sessions)
        conf_count = sum(
            1
            for aff in leave.affected_sessions
            if aff.status == SubstituteAssignmentStatus.CONFIRMED
        )
        unres_count = sum(
            1
            for aff in leave.affected_sessions
            if aff.status == SubstituteAssignmentStatus.UNRESOLVED
        )
        return LeaveApplicationOut(
            id=leave.id,
            application_code=leave.application_code,
            staff_id=leave.staff_id,
            staff_code=leave.staff.staff_id if leave.staff else "",
            staff_name=leave.staff.full_name if leave.staff else "",
            department_id=leave.department_id,
            department_code=leave.department.code if leave.department else "",
            department_name=leave.department.name if leave.department else "",
            leave_type=leave.leave_type,
            start_date=leave.start_date,
            end_date=leave.end_date,
            is_partial_day=leave.is_partial_day,
            start_period_number=leave.start_period_number,
            end_period_number=leave.end_period_number,
            reason=leave.reason,
            attachment_name=leave.attachment_name,
            attachment_mime_type=leave.attachment_mime_type,
            attachment_size_bytes=leave.attachment_size_bytes,
            status=leave.status,
            cancellation_request_status=leave.cancellation_request_status,
            cancellation_reason=leave.cancellation_reason,
            hod_comment=leave.hod_comment,
            submitted_at=leave.submitted_at,
            reviewed_at=leave.reviewed_at,
            cancelled_at=leave.cancelled_at,
            affected_sessions_count=aff_count,
            confirmed_substitutes_count=conf_count,
            unresolved_sessions_count=unres_count,
            created_at=leave.created_at,
            updated_at=leave.updated_at,
        )

    def _to_leave_detail_out(self, db: Session, leave: LeaveApplication) -> LeaveDetailOut:
        all_sec_ids = [
            sid
            for aff in leave.affected_sessions
            for sid in aff.participating_section_ids
        ]
        sec_map = self._section_names_map(db, list(set(all_sec_ids)))
        base = self._to_leave_out(leave)
        hist = [
            LeaveApprovalHistoryOut(
                id=h.id,
                action=h.action,
                from_status=h.from_status,
                to_status=h.to_status,
                comment=h.comment,
                actor_name=h.actor_user.full_name if h.actor_user else None,
                created_at=h.created_at,
            )
            for h in leave.approval_history
        ]
        affs = [self._to_affected_session_out(aff, sec_map) for aff in leave.affected_sessions]
        return LeaveDetailOut(**base.model_dump(), approval_history=hist, affected_sessions=affs)

    # ------------------------------------------------------------------
    # Leave Types Configuration
    # ------------------------------------------------------------------

    def list_leave_types(
        self, db: Session, *, active_only: bool = False
    ) -> list[LeaveTypeConfigOut]:
        items = self.repo.list_leave_types(db, active_only=active_only)
        db.commit()
        return [LeaveTypeConfigOut.model_validate(item) for item in items]

    def update_leave_type(
        self,
        db: Session,
        leave_type_id: uuid.UUID,
        payload: LeaveTypeUpdateRequest,
        *,
        actor: User,
    ) -> LeaveTypeConfigOut:
        self.repo.ensure_default_leave_types(db)
        cfg = db.get(LeaveTypeConfig, leave_type_id)
        if cfg is None:
            raise NotFoundError("Leave type configuration not found.")
        for field, val in payload.model_dump(exclude_unset=True).items():
            setattr(cfg, field, val)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="LEAVE_TYPE_UPDATED",
            entity_type="leave_types",
            entity_id=str(cfg.id),
            summary=f"Updated leave type {cfg.code}",
        )
        db.commit()
        db.refresh(cfg)
        return LeaveTypeConfigOut.model_validate(cfg)

    # ------------------------------------------------------------------
    # Module 1 — Faculty Leave Application
    # ------------------------------------------------------------------

    def create_leave(
        self,
        db: Session,
        payload: LeaveCreateRequest,
        *,
        actor: User,
    ) -> LeaveDetailOut:
        staff = self._get_staff_for_user(db, actor)
        lt_cfg = self._validate_leave_dates_and_periods(
            db,
            staff_id=staff.id,
            leave_type_code=payload.leave_type,
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_partial_day=payload.is_partial_day,
            start_period=payload.start_period_number,
            end_period=payload.end_period_number,
        )

        leave_id = uuid.uuid4()
        att_name, att_mime, att_size, att_path = self._validate_and_save_attachment(
            leave_id, payload.attachment
        )
        now = datetime.now(timezone.utc)
        initial_status = (
            LeaveApplicationStatus.PENDING if payload.submit else LeaveApplicationStatus.DRAFT
        )

        leave = LeaveApplication(
            id=leave_id,
            application_code=self._generate_app_code(db, payload.start_date),
            staff_id=staff.id,
            department_id=staff.department_id,
            leave_type_id=lt_cfg.id,
            leave_type=lt_cfg.code,
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_partial_day=payload.is_partial_day,
            start_period_number=payload.start_period_number if payload.is_partial_day else None,
            end_period_number=payload.end_period_number if payload.is_partial_day else None,
            reason=payload.reason.strip(),
            attachment_name=att_name,
            attachment_mime_type=att_mime,
            attachment_size_bytes=att_size,
            attachment_storage_path=att_path,
            status=initial_status,
            submitted_at=now if payload.submit else None,
        )
        db.add(leave)
        db.flush()

        self._record_leave_history(
            db,
            leave,
            action="SUBMITTED" if payload.submit else "SAVED_DRAFT",
            from_status=None,
            to_status=initial_status.value,
            comment="Initial leave application created.",
            actor=actor,
        )
        self._sync_affected_sessions(db, leave)

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="LEAVE_SUBMITTED" if payload.submit else "LEAVE_DRAFT_SAVED",
            entity_type="leave_applications",
            entity_id=str(leave.id),
            summary=f"{staff.full_name} {'submitted' if payload.submit else 'saved draft'} {leave.application_code}",
        )
        if payload.submit:
            loaded = self.repo.get_leave_by_id(db, leave.id)
            if loaded is not None:
                self.notify.notify_leave_submitted(db, loaded, staff.full_name)

        db.commit()
        refreshed = self.repo.get_leave_by_id(db, leave.id)
        return self._to_leave_detail_out(db, refreshed or leave)

    def list_my_leaves(self, db: Session, *, actor: User) -> list[LeaveApplicationOut]:
        staff = self._get_staff_for_user(db, actor)
        items = self.repo.list_leaves(db, staff_id=staff.id)
        return [self._to_leave_out(x) for x in items]

    def get_faculty_leave_detail(
        self, db: Session, leave_id: uuid.UUID, *, actor: User
    ) -> LeaveDetailOut:
        staff = self._get_staff_for_user(db, actor)
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if leave.staff_id != staff.id:
            raise ForbiddenError("You can only view your own leave applications.")
        return self._to_leave_detail_out(db, leave)

    def update_draft_leave(
        self,
        db: Session,
        leave_id: uuid.UUID,
        payload: LeaveUpdateRequest,
        *,
        actor: User,
    ) -> LeaveDetailOut:
        staff = self._get_staff_for_user(db, actor)
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if leave.staff_id != staff.id:
            raise ForbiddenError("You can only edit your own leave applications.")
        if leave.status != LeaveApplicationStatus.DRAFT:
            raise BadRequestError("Only DRAFT leave applications can be edited.")

        lt_cfg = self._validate_leave_dates_and_periods(
            db,
            staff_id=staff.id,
            leave_type_code=payload.leave_type,
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_partial_day=payload.is_partial_day,
            start_period=payload.start_period_number,
            end_period=payload.end_period_number,
            exclude_leave_id=leave.id,
        )

        leave.leave_type_id = lt_cfg.id
        leave.leave_type = lt_cfg.code
        leave.start_date = payload.start_date
        leave.end_date = payload.end_date
        leave.is_partial_day = payload.is_partial_day
        leave.start_period_number = payload.start_period_number if payload.is_partial_day else None
        leave.end_period_number = payload.end_period_number if payload.is_partial_day else None
        leave.reason = payload.reason.strip()

        if payload.remove_attachment:
            leave.attachment_name = None
            leave.attachment_mime_type = None
            leave.attachment_size_bytes = None
            leave.attachment_storage_path = None
        elif payload.attachment is not None:
            att_name, att_mime, att_size, att_path = self._validate_and_save_attachment(
                leave.id, payload.attachment
            )
            leave.attachment_name = att_name
            leave.attachment_mime_type = att_mime
            leave.attachment_size_bytes = att_size
            leave.attachment_storage_path = att_path

        # Rebuild affected sessions preview cleanly for updated draft
        for old_aff in list(leave.affected_sessions):
            db.delete(old_aff)
        db.flush()
        leave.affected_sessions.clear()
        self._sync_affected_sessions(db, leave)

        self._record_leave_history(
            db,
            leave,
            action="DRAFT_UPDATED",
            from_status=LeaveApplicationStatus.DRAFT.value,
            to_status=LeaveApplicationStatus.DRAFT.value,
            comment="Draft leave details updated.",
            actor=actor,
        )
        db.commit()
        refreshed = self.repo.get_leave_by_id(db, leave.id)
        return self._to_leave_detail_out(db, refreshed or leave)

    def submit_draft_leave(
        self, db: Session, leave_id: uuid.UUID, *, actor: User
    ) -> LeaveDetailOut:
        staff = self._get_staff_for_user(db, actor)
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if leave.staff_id != staff.id:
            raise ForbiddenError("You can only submit your own leave applications.")
        if leave.status == LeaveApplicationStatus.PENDING:
            return self._to_leave_detail_out(db, leave)
        if leave.status != LeaveApplicationStatus.DRAFT:
            raise BadRequestError("Only DRAFT applications can be submitted.")

        self._validate_leave_dates_and_periods(
            db,
            staff_id=staff.id,
            leave_type_code=leave.leave_type,
            start_date=leave.start_date,
            end_date=leave.end_date,
            is_partial_day=leave.is_partial_day,
            start_period=leave.start_period_number,
            end_period=leave.end_period_number,
            exclude_leave_id=leave.id,
        )

        leave.status = LeaveApplicationStatus.PENDING
        leave.submitted_at = datetime.now(timezone.utc)
        self._sync_affected_sessions(db, leave)
        self._record_leave_history(
            db,
            leave,
            action="SUBMITTED",
            from_status=LeaveApplicationStatus.DRAFT.value,
            to_status=LeaveApplicationStatus.PENDING.value,
            comment="Submitted for HOD approval.",
            actor=actor,
        )
        self.notify.notify_leave_submitted(db, leave, staff.full_name)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="LEAVE_SUBMITTED",
            entity_type="leave_applications",
            entity_id=str(leave.id),
            summary=f"Submitted leave {leave.application_code}",
        )
        db.commit()
        refreshed = self.repo.get_leave_by_id(db, leave.id)
        return self._to_leave_detail_out(db, refreshed or leave)

    def cancel_leave(
        self,
        db: Session,
        leave_id: uuid.UUID,
        payload: LeaveCancelRequest,
        *,
        actor: User,
    ) -> LeaveDetailOut:
        staff = self._get_staff_for_user(db, actor)
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if leave.staff_id != staff.id:
            raise ForbiddenError("You can only cancel your own leave applications.")

        if leave.status in (LeaveApplicationStatus.DRAFT, LeaveApplicationStatus.PENDING):
            prev = leave.status.value
            leave.status = LeaveApplicationStatus.CANCELLED
            leave.cancelled_at = datetime.now(timezone.utc)
            leave.cancellation_reason = payload.reason.strip()
            for aff in leave.affected_sessions:
                aff.status = SubstituteAssignmentStatus.CANCELLED
            self._record_leave_history(
                db,
                leave,
                action="CANCELLED",
                from_status=prev,
                to_status=LeaveApplicationStatus.CANCELLED.value,
                comment=payload.reason.strip(),
                actor=actor,
            )
            self.audit_repo.create(
                db,
                actor_user_id=actor.id,
                action="LEAVE_CANCELLED",
                entity_type="leave_applications",
                entity_id=str(leave.id),
                summary=f"Applicant cancelled leave {leave.application_code}",
            )
            db.commit()
        elif leave.status == LeaveApplicationStatus.APPROVED:
            if leave.cancellation_request_status == CancellationRequestStatus.PENDING:
                return self._to_leave_detail_out(db, leave)
            leave.cancellation_request_status = CancellationRequestStatus.PENDING
            leave.cancellation_reason = payload.reason.strip()
            self._record_leave_history(
                db,
                leave,
                action="CANCELLATION_REQUESTED",
                from_status=LeaveApplicationStatus.APPROVED.value,
                to_status=LeaveApplicationStatus.APPROVED.value,
                comment=payload.reason.strip(),
                actor=actor,
            )
            self.notify.notify_cancellation_requested(db, leave, staff.full_name)
            self.audit_repo.create(
                db,
                actor_user_id=actor.id,
                action="LEAVE_CANCELLATION_REQUESTED",
                entity_type="leave_applications",
                entity_id=str(leave.id),
                summary=f"{staff.full_name} requested cancellation of {leave.application_code}",
            )
            db.commit()
        else:
            raise BadRequestError(
                f"Cannot cancel a leave application in '{leave.status.value}' status."
            )

        refreshed = self.repo.get_leave_by_id(db, leave.id)
        return self._to_leave_detail_out(db, refreshed or leave)

    def get_affected_sessions_for_leave(
        self, db: Session, leave_id: uuid.UUID, *, actor: User
    ) -> list[LeaveAffectedSessionOut]:
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if actor.role == UserRole.FACULTY:
            staff = self._get_staff_for_user(db, actor)
            if leave.staff_id != staff.id:
                raise ForbiddenError("You cannot access another faculty member's sessions.")
        all_sec_ids = list(
            {sid for aff in leave.affected_sessions for sid in aff.participating_section_ids}
        )
        sec_map = self._section_names_map(db, all_sec_ids)
        return [self._to_affected_session_out(a, sec_map) for a in leave.affected_sessions]

    def get_leave_attachment_file(
        self, db: Session, leave_id: uuid.UUID, *, actor: User
    ) -> tuple[bytes, str, str]:
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if actor.role == UserRole.FACULTY:
            staff = self._get_staff_for_user(db, actor)
            if leave.staff_id != staff.id:
                raise ForbiddenError("You cannot download another faculty member's attachment.")
        elif actor.role != UserRole.HOD:
            raise ForbiddenError("Only HOD or the applicant faculty can access attachments.")
        if not leave.attachment_storage_path or not leave.attachment_name:
            raise NotFoundError("No supporting document is attached to this leave application.")
        path = Path(leave.attachment_storage_path)
        if not path.is_file():
            raise NotFoundError("Stored attachment file could not be located.")
        return (
            path.read_bytes(),
            leave.attachment_name,
            leave.attachment_mime_type or "application/octet-stream",
        )

    # ------------------------------------------------------------------
    # Module 2 — HOD Leave Management & Approval
    # ------------------------------------------------------------------

    def get_hod_dashboard(self, db: Session) -> HodLeaveDashboardOut:
        today = date.today()
        total = db.scalar(select(func.count()).select_from(LeaveApplication)) or 0
        pending = (
            db.scalar(
                select(func.count())
                .select_from(LeaveApplication)
                .where(LeaveApplication.status == LeaveApplicationStatus.PENDING)
            )
            or 0
        )
        approved = (
            db.scalar(
                select(func.count())
                .select_from(LeaveApplication)
                .where(LeaveApplication.status == LeaveApplicationStatus.APPROVED)
            )
            or 0
        )
        rejected = (
            db.scalar(
                select(func.count())
                .select_from(LeaveApplication)
                .where(LeaveApplication.status == LeaveApplicationStatus.REJECTED)
            )
            or 0
        )
        today_abs = (
            db.scalar(
                select(func.count())
                .select_from(LeaveApplication)
                .where(
                    LeaveApplication.status == LeaveApplicationStatus.APPROVED,
                    LeaveApplication.start_date <= today,
                    LeaveApplication.end_date >= today,
                )
            )
            or 0
        )
        upcoming = (
            db.scalar(
                select(func.count())
                .select_from(LeaveApplication)
                .where(
                    LeaveApplication.status == LeaveApplicationStatus.APPROVED,
                    LeaveApplication.start_date > today,
                )
            )
            or 0
        )
        classes_req = (
            db.scalar(
                select(func.count())
                .select_from(LeaveAffectedSession)
                .join(
                    LeaveApplication,
                    LeaveAffectedSession.leave_application_id == LeaveApplication.id,
                )
                .where(
                    LeaveApplication.status == LeaveApplicationStatus.APPROVED,
                    LeaveAffectedSession.status.in_(
                        [
                            SubstituteAssignmentStatus.PENDING_RECOMMENDATION,
                            SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION,
                            SubstituteAssignmentStatus.UNRESOLVED,
                        ]
                    ),
                )
            )
            or 0
        )
        awaiting_conf = (
            db.scalar(
                select(func.count())
                .select_from(SubstituteAssignment)
                .where(
                    SubstituteAssignment.status
                    == SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION
                )
            )
            or 0
        )
        unresolved = (
            db.scalar(
                select(func.count())
                .select_from(LeaveAffectedSession)
                .join(
                    LeaveApplication,
                    LeaveAffectedSession.leave_application_id == LeaveApplication.id,
                )
                .where(
                    LeaveApplication.status == LeaveApplicationStatus.APPROVED,
                    LeaveAffectedSession.status == SubstituteAssignmentStatus.UNRESOLVED,
                )
            )
            or 0
        )
        return HodLeaveDashboardOut(
            total_applications=int(total),
            pending_applications=int(pending),
            approved_applications=int(approved),
            rejected_applications=int(rejected),
            today_absences=int(today_abs),
            upcoming_approved_leaves=int(upcoming),
            classes_requiring_substitute=int(classes_req),
            substitutes_awaiting_confirmation=int(awaiting_conf),
            unresolved_sessions=int(unresolved),
        )

    def list_hod_leaves(
        self,
        db: Session,
        *,
        staff_id: uuid.UUID | None = None,
        department_id: uuid.UUID | None = None,
        leave_type: str | None = None,
        status: LeaveApplicationStatus | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        search: str | None = None,
    ) -> list[LeaveApplicationOut]:
        items = self.repo.list_leaves(
            db,
            staff_id=staff_id,
            department_id=department_id,
            leave_type=leave_type,
            status=status,
            date_from=date_from,
            date_to=date_to,
            search=search,
        )
        return [self._to_leave_out(x) for x in items]

    def get_hod_leave_detail(self, db: Session, leave_id: uuid.UUID) -> LeaveDetailOut:
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        return self._to_leave_detail_out(db, leave)

    def approve_leave(
        self,
        db: Session,
        leave_id: uuid.UUID,
        payload: HodLeaveApproveRequest,
        *,
        actor: User,
    ) -> LeaveDetailOut:
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if leave.status == LeaveApplicationStatus.APPROVED:
            return self._to_leave_detail_out(db, leave)
        if leave.status != LeaveApplicationStatus.PENDING:
            raise BadRequestError(
                f"Only PENDING leave applications can be approved (current: {leave.status.value})."
            )

        leave.status = LeaveApplicationStatus.APPROVED
        leave.hod_comment = payload.comment.strip() if payload.comment else None
        leave.reviewed_by_user_id = actor.id
        leave.reviewed_at = datetime.now(timezone.utc)
        self._record_leave_history(
            db,
            leave,
            action="APPROVED",
            from_status=LeaveApplicationStatus.PENDING.value,
            to_status=LeaveApplicationStatus.APPROVED.value,
            comment=leave.hod_comment,
            actor=actor,
        )

        # Step 2-4: Identify affected published sessions and generate substitute recommendations
        self._sync_affected_sessions(db, leave)
        bundles = self._generate_and_persist_recommendations(db, leave, actor=actor)
        unresolved_count = sum(1 for b in bundles if b.is_unresolved)

        refreshed = self.repo.get_leave_by_id(db, leave.id) or leave
        self.notify.notify_leave_approved(
            db, refreshed, list(refreshed.affected_sessions), unresolved_count
        )
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="LEAVE_APPROVED",
            entity_type="leave_applications",
            entity_id=str(leave.id),
            summary=f"Approved leave {leave.application_code} ({len(refreshed.affected_sessions)} affected classes, {unresolved_count} unresolved)",
        )
        db.commit()
        from app.services.reminder_scheduler import ReminderSchedulerService

        for d in sorted({a.session_date for a in refreshed.affected_sessions}):
            ReminderSchedulerService().reconcile_for_date(db, d)
        final = self.repo.get_leave_by_id(db, leave.id)
        return self._to_leave_detail_out(db, final or leave)

    def reject_leave(
        self,
        db: Session,
        leave_id: uuid.UUID,
        payload: HodLeaveRejectRequest,
        *,
        actor: User,
    ) -> LeaveDetailOut:
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if leave.status == LeaveApplicationStatus.REJECTED:
            return self._to_leave_detail_out(db, leave)
        if leave.status != LeaveApplicationStatus.PENDING:
            raise BadRequestError(
                f"Only PENDING leave applications can be rejected (current: {leave.status.value})."
            )

        leave.status = LeaveApplicationStatus.REJECTED
        leave.hod_comment = payload.reason.strip()
        leave.reviewed_by_user_id = actor.id
        leave.reviewed_at = datetime.now(timezone.utc)
        for aff in leave.affected_sessions:
            aff.status = SubstituteAssignmentStatus.REJECTED
        self._record_leave_history(
            db,
            leave,
            action="REJECTED",
            from_status=LeaveApplicationStatus.PENDING.value,
            to_status=LeaveApplicationStatus.REJECTED.value,
            comment=leave.hod_comment,
            actor=actor,
        )
        self.notify.notify_leave_rejected(db, leave)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="LEAVE_REJECTED",
            entity_type="leave_applications",
            entity_id=str(leave.id),
            summary=f"Rejected leave {leave.application_code}: {leave.hod_comment}",
        )
        db.commit()
        final = self.repo.get_leave_by_id(db, leave.id)
        return self._to_leave_detail_out(db, final or leave)

    def decide_cancellation_request(
        self,
        db: Session,
        leave_id: uuid.UUID,
        payload: HodCancelDecisionRequest,
        *,
        actor: User,
    ) -> LeaveDetailOut:
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if leave.status != LeaveApplicationStatus.APPROVED:
            raise BadRequestError("Cancellation approval applies only to APPROVED leaves.")

        if not payload.approve:
            leave.cancellation_request_status = CancellationRequestStatus.REJECTED
            if payload.comment:
                leave.hod_comment = payload.comment.strip()
            self._record_leave_history(
                db,
                leave,
                action="CANCELLATION_REJECTED",
                from_status=LeaveApplicationStatus.APPROVED.value,
                to_status=LeaveApplicationStatus.APPROVED.value,
                comment=payload.comment,
                actor=actor,
            )
            if leave.staff and leave.staff.user_id:
                from app.models.leave_sub import NotificationType

                self.notify.create_idempotent(
                    db,
                    recipient_user_id=leave.staff.user_id,
                    title="Leave Cancellation Request Rejected",
                    message=f"HOD declined cancellation of {leave.application_code}.",
                    notification_type=NotificationType.LEAVE_CANCEL_REJECTED,
                    idempotency_key=f"leave:{leave.id}:cancel_rejected:{leave.updated_at.isoformat() if leave.updated_at else 'now'}",
                    related_leave_id=leave.id,
                    action_url="/faculty/leaves",
                )
            db.commit()
            return self._to_leave_detail_out(db, self.repo.get_leave_by_id(db, leave.id) or leave)

        # Approving cancellation: verify original faculty has not taken a conflicting confirmed substitute slot!
        sub_user_ids: list[uuid.UUID] = []
        for aff in leave.affected_sessions:
            needed_periods = set(
                range(aff.start_period_number, aff.start_period_number + aff.duration_periods)
            )
            conflicting_sub = list(
                db.scalars(
                    select(SubstituteAssignment).where(
                        SubstituteAssignment.substitute_staff_id == leave.staff_id,
                        SubstituteAssignment.session_date == aff.session_date,
                        SubstituteAssignment.status == SubstituteAssignmentStatus.CONFIRMED,
                    )
                ).all()
            )
            for cs in conflicting_sub:
                cs_periods = set(
                    range(cs.start_period_number, cs.start_period_number + cs.duration_periods)
                )
                if needed_periods.intersection(cs_periods):
                    raise ConflictError(
                        f"Cannot automatically restore session on {aff.session_date.isoformat()} P{aff.start_period_number}: original faculty already covers a confirmed substitution during that slot. Cancel that substitution first or review manually."
                    )

            for assn in aff.assignments:
                if assn.status in (
                    SubstituteAssignmentStatus.CONFIRMED,
                    SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION,
                    SubstituteAssignmentStatus.PENDING_RECOMMENDATION,
                ):
                    prev_st = assn.status.value
                    if (
                        assn.status == SubstituteAssignmentStatus.CONFIRMED
                        and assn.substitute_staff
                        and assn.substitute_staff.user_id
                    ):
                        sub_user_ids.append(assn.substitute_staff.user_id)
                    assn.status = SubstituteAssignmentStatus.CANCELLED
                    assn.active_confirmation_key = None
                    assn.cancelled_at = datetime.now(timezone.utc)
                    db.add(
                        SubstituteAssignmentHistory(
                            substitute_assignment_id=assn.id,
                            affected_session_id=aff.id,
                            action="RESTORED",
                            from_status=prev_st,
                            to_status=SubstituteAssignmentStatus.CANCELLED.value,
                            notes="Leave cancelled by HOD approval; regular timetable allocation restored.",
                            actor_user_id=actor.id,
                        )
                    )
            aff.status = SubstituteAssignmentStatus.CANCELLED

        leave.status = LeaveApplicationStatus.CANCELLED
        leave.cancellation_request_status = CancellationRequestStatus.APPROVED
        leave.cancelled_at = datetime.now(timezone.utc)
        if payload.comment:
            leave.hod_comment = payload.comment.strip()
        self._record_leave_history(
            db,
            leave,
            action="CANCELLATION_APPROVED",
            from_status=LeaveApplicationStatus.APPROVED.value,
            to_status=LeaveApplicationStatus.CANCELLED.value,
            comment=payload.comment or "Leave cancelled and timetable restored.",
            actor=actor,
        )
        self.notify.notify_leave_cancelled(
            db, leave, list(leave.affected_sessions), sub_user_ids
        )
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="LEAVE_CANCELLATION_APPROVED",
            entity_type="leave_applications",
            entity_id=str(leave.id),
            summary=f"Approved cancellation of {leave.application_code} and restored regular classes",
        )
        db.commit()
        from app.services.reminder_scheduler import ReminderSchedulerService

        for d in sorted({a.session_date for a in leave.affected_sessions}):
            ReminderSchedulerService().reconcile_for_date(db, d)
        return self._to_leave_detail_out(db, self.repo.get_leave_by_id(db, leave.id) or leave)

    # ------------------------------------------------------------------
    # Module 3 — Intelligent Substitute Recommendation & Confirmation
    # ------------------------------------------------------------------

    def _build_staff_snapshots(
        self, db: Session, *, exclude_leave_id: uuid.UUID | None = None
    ) -> tuple[list[CandidateStaffSnapshot], dict[str, Staff]]:
        pub_tts = self.repo.get_published_timetables(db)
        staff_orm = self.tt_repo.load_active_staff(db)
        staff_map = {str(st.id): st for st in staff_orm}

        busy_map: dict[str, set[tuple[int, int]]] = defaultdict(set)
        base_hours_map: dict[str, int] = defaultdict(int)
        day_hours_map: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
        section_fam_map: dict[str, set[str]] = defaultdict(set)
        subjects_by_code: dict[str, uuid.UUID] = {}

        for tt in pub_tts:
            for sess in tt.sessions:
                if sess.subject:
                    subjects_by_code[sess.subject.code.upper()] = sess.subject.id
                st_id = str(sess.staff_id)
                base_hours_map[st_id] += sess.duration_periods
                day_hours_map[st_id][sess.day_of_week] += sess.duration_periods
                for link in sess.section_links:
                    section_fam_map[st_id].add(str(link.section_id))
                for off in range(sess.duration_periods):
                    busy_map[st_id].add((sess.day_of_week, sess.start_period_number + off))

        # Active leaves across faculty (APPROVED + PENDING block conflicts)
        active_leaves = list(
            db.scalars(
                select(LeaveApplication).where(
                    LeaveApplication.status.in_(
                        [LeaveApplicationStatus.APPROVED, LeaveApplicationStatus.PENDING]
                    )
                )
            ).all()
        )
        leave_slots: dict[str, set[tuple[date, int]]] = defaultdict(set)
        for lv in active_leaves:
            if exclude_leave_id and lv.id == exclude_leave_id:
                continue
            st_id = str(lv.staff_id)
            p_start = lv.start_period_number if lv.is_partial_day and lv.start_period_number else 1
            p_end = lv.end_period_number if lv.is_partial_day and lv.end_period_number else 12
            for off in range((lv.end_date - lv.start_date).days + 1):
                d = lv.start_date + timedelta(days=off)
                for p in range(p_start, p_end + 1):
                    leave_slots[st_id].add((d, p))

        # Existing confirmed substitute bookings
        confirmed_subs = list(
            db.scalars(
                select(SubstituteAssignment).where(
                    SubstituteAssignment.status == SubstituteAssignmentStatus.CONFIRMED
                )
            ).all()
        )
        sub_slots: dict[str, set[tuple[date, int]]] = defaultdict(set)
        sub_wk_hours: dict[str, dict[tuple[int, int], int]] = defaultdict(lambda: defaultdict(int))
        prior_counts: dict[str, int] = defaultdict(int)
        for cs in confirmed_subs:
            if not cs.substitute_staff_id:
                continue
            sub_id = str(cs.substitute_staff_id)
            prior_counts[sub_id] += 1
            iso = cs.session_date.isocalendar()
            sub_wk_hours[sub_id][(iso.year, iso.week)] += cs.duration_periods
            for off in range(cs.duration_periods):
                sub_slots[sub_id].add((cs.session_date, cs.start_period_number + off))

        snapshots: list[CandidateStaffSnapshot] = []
        for st in staff_orm:
            sid = str(st.id)
            verified_ids: set[str] = set()
            for elig in st.subject_eligibilities:
                if not elig.hod_verified or elig.eligibility_status != "ELIGIBLE":
                    continue
                if elig.subject_id is not None:
                    verified_ids.add(str(elig.subject_id))
                elif elig.subject_code and elig.subject_code.upper() in subjects_by_code:
                    verified_ids.add(str(subjects_by_code[elig.subject_code.upper()]))

            wl = st.workload_config
            max_hrs = wl.max_weekly_hours if wl and wl.is_active else st.max_weekly_workload
            max_consec = wl.max_consecutive_periods if wl and wl.is_active else None
            pref_days = (
                tuple(int(d) for d in wl.preferred_working_days)
                if wl and wl.is_active and wl.preferred_working_days
                else (1, 2, 3, 4, 5, 6)
            )
            snapshots.append(
                CandidateStaffSnapshot(
                    staff_id=sid,
                    staff_code=st.staff_id,
                    full_name=st.full_name,
                    department_id=str(st.department_id),
                    is_active=st.is_active,
                    max_weekly_hours=max_hrs,
                    max_consecutive_periods=max_consec,
                    preferred_working_days=pref_days,
                    verified_subject_ids=frozenset(verified_ids),
                    qualifications=tuple(q.qualification for q in st.qualifications),
                    busy_day_periods=busy_map[sid],
                    leave_date_periods=leave_slots[sid],
                    confirmed_sub_date_periods=sub_slots[sid],
                    weekly_base_hours=base_hours_map[sid],
                    weekly_confirmed_sub_hours_by_week=dict(sub_wk_hours[sid]),
                    day_base_hours=dict(day_hours_map[sid]),
                    section_familiarity_ids=section_fam_map[sid],
                    prior_substitute_count=prior_counts[sid],
                )
            )
        return snapshots, staff_map

    def _generate_and_persist_recommendations(
        self,
        db: Session,
        leave: LeaveApplication,
        *,
        actor: User,
    ) -> list[SubstituteRecommendationBundleOut]:
        aff_sessions = [
            aff
            for aff in leave.affected_sessions
            if aff.status != SubstituteAssignmentStatus.CONFIRMED
        ]
        if not aff_sessions:
            return []

        all_sec_ids = list(
            {sid for aff in aff_sessions for sid in aff.participating_section_ids}
        )
        sec_map = self._section_names_map(db, all_sec_ids)
        snapshots, staff_map = self._build_staff_snapshots(db, exclude_leave_id=leave.id)

        tasks = [
            AffectedClassTask(
                affected_session_id=str(aff.id),
                timetable_id=str(aff.timetable_id),
                timetable_session_id=str(aff.timetable_session_id),
                original_staff_id=str(aff.original_staff_id),
                subject_id=str(aff.subject_id),
                subject_code=aff.subject.code if aff.subject else "",
                subject_name=aff.subject.name if aff.subject else "",
                department_id=str(leave.department_id),
                section_ids=tuple(aff.participating_section_ids),
                section_names=tuple(sec_map.get(sid, sid) for sid in aff.participating_section_ids),
                room_id=str(aff.room_id),
                room_code=aff.room.code if aff.room else "",
                session_date=aff.session_date,
                day_of_week=aff.day_of_week,
                day_name=aff.day_name,
                start_period_number=aff.start_period_number,
                duration_periods=aff.duration_periods,
                session_type=aff.session_type,
                is_combined_lab=aff.is_combined_lab,
            )
            for aff in aff_sessions
        ]

        bundles = self.engine.recommend(tasks, snapshots, top_k=5)
        aff_by_id = {str(a.id): a for a in aff_sessions}
        out_bundles: list[SubstituteRecommendationBundleOut] = []

        for bundle in bundles:
            aff = aff_by_id[bundle.task.affected_session_id]
            # Remove prior unconfirmed/unresolved suggestions before storing fresh ranked candidates
            for old in list(aff.assignments):
                if old.status in (
                    SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION,
                    SubstituteAssignmentStatus.UNRESOLVED,
                    SubstituteAssignmentStatus.PENDING_RECOMMENDATION,
                ):
                    db.delete(old)
            db.flush()

            created_rows: list[SubstituteAssignment] = []
            if bundle.is_unresolved:
                aff.status = SubstituteAssignmentStatus.UNRESOLVED
                unres_row = SubstituteAssignment(
                    affected_session_id=aff.id,
                    leave_application_id=leave.id,
                    timetable_id=aff.timetable_id,
                    timetable_session_id=aff.timetable_session_id,
                    original_staff_id=aff.original_staff_id,
                    substitute_staff_id=None,
                    subject_id=aff.subject_id,
                    room_id=aff.room_id,
                    session_date=aff.session_date,
                    start_period_number=aff.start_period_number,
                    duration_periods=aff.duration_periods,
                    participating_section_ids=aff.participating_section_ids,
                    status=SubstituteAssignmentStatus.UNRESOLVED,
                    recommendation_score=0.0,
                    recommendation_rank=None,
                    reasoning=[
                        "No active same-department faculty with HOD-verified eligibility is free and within workload bounds."
                    ],
                )
                db.add(unres_row)
                db.flush()
                db.add(
                    SubstituteAssignmentHistory(
                        substitute_assignment_id=unres_row.id,
                        affected_session_id=aff.id,
                        action="MARKED_UNRESOLVED",
                        from_status=None,
                        to_status=SubstituteAssignmentStatus.UNRESOLVED.value,
                        notes="No eligible substitute found.",
                        actor_user_id=actor.id,
                    )
                )
            else:
                aff.status = SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION
                for cand in bundle.candidates:
                    sb = dict(cand.score_breakdown)
                    sb["current_weekly_hours"] = cand.current_weekly_hours
                    sb["remaining_capacity_hours"] = cand.remaining_capacity_hours
                    row = SubstituteAssignment(
                        affected_session_id=aff.id,
                        leave_application_id=leave.id,
                        timetable_id=aff.timetable_id,
                        timetable_session_id=aff.timetable_session_id,
                        original_staff_id=aff.original_staff_id,
                        substitute_staff_id=uuid.UUID(cand.staff_id),
                        subject_id=aff.subject_id,
                        room_id=aff.room_id,
                        session_date=aff.session_date,
                        start_period_number=aff.start_period_number,
                        duration_periods=aff.duration_periods,
                        participating_section_ids=aff.participating_section_ids,
                        status=SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION,
                        recommendation_score=cand.recommendation_score,
                        recommendation_rank=cand.rank,
                        reasoning=cand.reasoning,
                        score_breakdown=sb,
                    )
                    db.add(row)
                    db.flush()
                    row.substitute_staff = staff_map.get(cand.staff_id)
                    row.subject = aff.subject
                    row.room = aff.room
                    row.original_staff = aff.original_staff
                    db.add(
                        SubstituteAssignmentHistory(
                            substitute_assignment_id=row.id,
                            affected_session_id=aff.id,
                            action="RECOMMENDED",
                            from_status=None,
                            to_status=SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION.value,
                            notes=f"Ranked #{cand.rank} with score {cand.recommendation_score}",
                            actor_user_id=actor.id,
                        )
                    )
                    created_rows.append(row)

            db.flush()
            aff_reloaded = self.repo.get_leave_by_id(db, leave.id)
            aff_obj = (
                next((x for x in aff_reloaded.affected_sessions if x.id == aff.id), aff)
                if aff_reloaded
                else aff
            )
            out_bundles.append(
                SubstituteRecommendationBundleOut(
                    affected_session=self._to_affected_session_out(aff_obj, sec_map),
                    candidates=[self._to_assignment_out(r, sec_map) for r in created_rows],
                    rejected_candidates=[
                        RejectedCandidateOut(
                            staff_id=rc.staff_id,
                            staff_code=rc.staff_code,
                            full_name=rc.full_name,
                            reason_code=rc.reason_code,
                            reason=rc.reason,
                        )
                        for rc in bundle.rejected_candidates
                    ],
                    is_unresolved=bundle.is_unresolved,
                )
            )
        return out_bundles

    def recommend_substitutes_for_leave(
        self,
        db: Session,
        leave_id: uuid.UUID,
        *,
        actor: User,
    ) -> list[SubstituteRecommendationBundleOut]:
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        if leave.status != LeaveApplicationStatus.APPROVED:
            raise BadRequestError("Recommendations can only be generated for APPROVED leaves.")
        self._sync_affected_sessions(db, leave)
        bundles = self._generate_and_persist_recommendations(db, leave, actor=actor)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SUBSTITUTE_RECOMMENDATIONS_GENERATED",
            entity_type="leave_applications",
            entity_id=str(leave.id),
            summary=f"Generated substitute recommendations for {leave.application_code}",
        )
        db.commit()
        return bundles

    def get_recommendations_for_leave(
        self, db: Session, leave_id: uuid.UUID
    ) -> list[SubstituteRecommendationBundleOut]:
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        all_sec_ids = list(
            {sid for aff in leave.affected_sessions for sid in aff.participating_section_ids}
        )
        sec_map = self._section_names_map(db, all_sec_ids)
        return [
            SubstituteRecommendationBundleOut(
                affected_session=self._to_affected_session_out(aff, sec_map),
                candidates=[
                    self._to_assignment_out(a, sec_map)
                    for a in aff.assignments
                    if a.substitute_staff_id is not None
                ],
                rejected_candidates=[],
                is_unresolved=(aff.status == SubstituteAssignmentStatus.UNRESOLVED),
            )
            for aff in leave.affected_sessions
        ]

    def get_unresolved_sessions_for_leave(
        self, db: Session, leave_id: uuid.UUID
    ) -> list[LeaveAffectedSessionOut]:
        leave = self.repo.get_leave_by_id(db, leave_id)
        if leave is None:
            raise NotFoundError("Leave application not found.")
        all_sec_ids = list(
            {sid for aff in leave.affected_sessions for sid in aff.participating_section_ids}
        )
        sec_map = self._section_names_map(db, all_sec_ids)
        return [
            self._to_affected_session_out(aff, sec_map)
            for aff in leave.affected_sessions
            if aff.status
            in (
                SubstituteAssignmentStatus.UNRESOLVED,
                SubstituteAssignmentStatus.PENDING_RECOMMENDATION,
                SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION,
            )
        ]

    def _validate_candidate_for_confirmation(
        self,
        db: Session,
        *,
        aff: LeaveAffectedSession,
        sub_staff_id: uuid.UUID,
        leave: LeaveApplication,
    ) -> None:
        if sub_staff_id == aff.original_staff_id:
            raise ConflictError("Cannot assign the absent faculty member as substitute.")

        snapshots, staff_map = self._build_staff_snapshots(db)
        snap = next((s for s in snapshots if s.staff_id == str(sub_staff_id)), None)
        st_orm = staff_map.get(str(sub_staff_id))
        if snap is None or st_orm is None or not st_orm.is_active:
            raise ConflictError("Selected substitute faculty is not active.")
        if st_orm.department_id != leave.department_id:
            raise ConflictError("Substitute faculty belongs to a different department.")
        if str(aff.subject_id) not in snap.verified_subject_ids:
            raise ConflictError(
                f"Faculty '{st_orm.full_name}' lacks HOD-verified eligibility for {aff.subject.code if aff.subject else 'this subject'}."
            )

        needed = range(aff.start_period_number, aff.start_period_number + aff.duration_periods)
        for p in needed:
            if (aff.day_of_week, p) in snap.busy_day_periods:
                raise ConflictError(
                    f"Faculty '{st_orm.full_name}' is already teaching on {aff.day_name} Period {p}."
                )
            if (aff.session_date, p) in snap.leave_date_periods:
                raise ConflictError(
                    f"Faculty '{st_orm.full_name}' is on leave on {aff.session_date.isoformat()} Period {p}."
                )
            if (aff.session_date, p) in snap.confirmed_sub_date_periods:
                raise ConflictError(
                    f"Faculty '{st_orm.full_name}' already has a confirmed substitution on {aff.session_date.isoformat()} Period {p}."
                )

        iso = aff.session_date.isocalendar()
        cur_week_hrs = snap.weekly_base_hours + snap.weekly_confirmed_sub_hours_by_week.get(
            (iso.year, iso.week), 0
        )
        if cur_week_hrs + aff.duration_periods > snap.max_weekly_hours:
            raise ConflictError(
                f"Confirming this session ({cur_week_hrs + aff.duration_periods} hrs) exceeds '{st_orm.full_name}' weekly limit ({snap.max_weekly_hours} hrs)."
            )

        if snap.max_consecutive_periods is not None:
            day_p = (
                {p for (d, p) in snap.busy_day_periods if d == aff.day_of_week}
                | {p for (d, p) in snap.confirmed_sub_date_periods if d == aff.session_date}
                | set(needed)
            )
            if _max_consecutive_run_for_day(day_p) > snap.max_consecutive_periods:
                raise ConflictError(
                    f"Confirming exceeds '{st_orm.full_name}' max consecutive periods ({snap.max_consecutive_periods})."
                )

    def confirm_substitution(
        self,
        db: Session,
        assignment_id: uuid.UUID,
        payload: ConfirmSubstituteRequest,
        *,
        actor: User,
    ) -> SubstituteCandidateOut:
        assn = self.repo.get_assignment_by_id(db, assignment_id)
        if assn is None:
            raise NotFoundError("Substitute assignment record not found.")
        aff = assn.affected_session
        leave = assn.leave_application
        if leave.status != LeaveApplicationStatus.APPROVED:
            raise BadRequestError("Leave application must be APPROVED before confirming a substitute.")

        if assn.status == SubstituteAssignmentStatus.CONFIRMED:
            sec_map = self._section_names_map(db, assn.participating_section_ids)
            return self._to_assignment_out(assn, sec_map)

        if assn.substitute_staff_id is None:
            raise BadRequestError("Cannot confirm an UNRESOLVED placeholder record.")

        conf_key = f"{aff.timetable_session_id}:{aff.session_date.isoformat()}"
        existing_conf = db.scalar(
            select(SubstituteAssignment).where(
                SubstituteAssignment.active_confirmation_key == conf_key
            )
        )
        if existing_conf is not None and existing_conf.id != assn.id:
            raise ConflictError(
                "Another substitute is already confirmed for this session and date. Cancel it first."
            )

        self._validate_candidate_for_confirmation(
            db, aff=aff, sub_staff_id=assn.substitute_staff_id, leave=leave
        )

        prev_st = assn.status.value
        assn.status = SubstituteAssignmentStatus.CONFIRMED
        assn.active_confirmation_key = conf_key
        assn.approved_by_user_id = actor.id
        assn.assigned_at = datetime.now(timezone.utc)
        if payload.notes:
            assn.notes = payload.notes.strip()

        # Mark competing unconfirmed candidates as REJECTED cleanly
        for sibling in aff.assignments:
            if (
                sibling.id != assn.id
                and sibling.status == SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION
            ):
                sibling.status = SubstituteAssignmentStatus.REJECTED

        aff.status = SubstituteAssignmentStatus.CONFIRMED
        db.add(
            SubstituteAssignmentHistory(
                substitute_assignment_id=assn.id,
                affected_session_id=aff.id,
                action="CONFIRMED",
                from_status=prev_st,
                to_status=SubstituteAssignmentStatus.CONFIRMED.value,
                notes=assn.notes or "HOD confirmed substitute allocation.",
                actor_user_id=actor.id,
            )
        )
        db.flush()
        reloaded = self.repo.get_assignment_by_id(db, assn.id) or assn
        self.notify.notify_substitute_confirmed(db, reloaded)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SUBSTITUTE_CONFIRMED",
            entity_type="substitute_assignments",
            entity_id=str(assn.id),
            summary=(
                f"Confirmed {reloaded.substitute_staff.full_name if reloaded.substitute_staff else ''} "
                f"for {reloaded.subject.code if reloaded.subject else ''} on {assn.session_date.isoformat()}"
            ),
        )
        db.commit()
        from app.services.reminder_scheduler import ReminderSchedulerService

        ReminderSchedulerService().reconcile_for_date(db, assn.session_date)
        final = self.repo.get_assignment_by_id(db, assn.id) or assn
        sec_map = self._section_names_map(db, final.participating_section_ids)
        return self._to_assignment_out(final, sec_map)

    def assign_manual_substitute(
        self,
        db: Session,
        payload: ManualSubstituteSelectRequest,
        *,
        actor: User,
    ) -> SubstituteCandidateOut:
        aff = db.scalar(
            select(LeaveAffectedSession)
            .where(LeaveAffectedSession.id == payload.affected_session_id)
            .options(
                selectinload(LeaveAffectedSession.leave_application),
                selectinload(LeaveAffectedSession.subject),
                selectinload(LeaveAffectedSession.room),
                selectinload(LeaveAffectedSession.original_staff),
                selectinload(LeaveAffectedSession.assignments),
            )
        )
        if aff is None:
            raise NotFoundError("Affected session not found.")
        leave = aff.leave_application
        if leave.status != LeaveApplicationStatus.APPROVED:
            raise BadRequestError("Leave must be APPROVED before assigning a substitute.")

        self._validate_candidate_for_confirmation(
            db, aff=aff, sub_staff_id=payload.substitute_staff_id, leave=leave
        )

        # Check if already present as candidate
        existing = next(
            (
                a
                for a in aff.assignments
                if a.substitute_staff_id == payload.substitute_staff_id
                and a.status == SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION
            ),
            None,
        )
        if existing is None:
            existing = SubstituteAssignment(
                affected_session_id=aff.id,
                leave_application_id=leave.id,
                timetable_id=aff.timetable_id,
                timetable_session_id=aff.timetable_session_id,
                original_staff_id=aff.original_staff_id,
                substitute_staff_id=payload.substitute_staff_id,
                subject_id=aff.subject_id,
                room_id=aff.room_id,
                session_date=aff.session_date,
                start_period_number=aff.start_period_number,
                duration_periods=aff.duration_periods,
                participating_section_ids=aff.participating_section_ids,
                status=SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION,
                recommendation_score=0.0,
                reasoning=["Manually selected & constraint-verified by HOD."],
            )
            db.add(existing)
            db.flush()

        return self.confirm_substitution(
            db,
            existing.id,
            ConfirmSubstituteRequest(notes=payload.notes),
            actor=actor,
        )

    def reject_substitution(
        self,
        db: Session,
        assignment_id: uuid.UUID,
        payload: SubstituteDecisionRequest,
        *,
        actor: User,
    ) -> SubstituteCandidateOut:
        assn = self.repo.get_assignment_by_id(db, assignment_id)
        if assn is None:
            raise NotFoundError("Substitute assignment not found.")
        if assn.status == SubstituteAssignmentStatus.CONFIRMED:
            raise BadRequestError("Use cancel endpoint to revoke a CONFIRMED substitution.")

        prev = assn.status.value
        assn.status = SubstituteAssignmentStatus.REJECTED
        if payload.notes:
            assn.notes = payload.notes.strip()
        db.add(
            SubstituteAssignmentHistory(
                substitute_assignment_id=assn.id,
                affected_session_id=assn.affected_session_id,
                action="REJECTED",
                from_status=prev,
                to_status=SubstituteAssignmentStatus.REJECTED.value,
                notes=payload.notes or "Candidate recommendation rejected by HOD.",
                actor_user_id=actor.id,
            )
        )
        # Update affected session to UNRESOLVED if no awaiting candidates remain
        aff = assn.affected_session
        remaining = [
            a
            for a in aff.assignments
            if a.id != assn.id and a.status == SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION
        ]
        if not remaining and aff.status != SubstituteAssignmentStatus.CONFIRMED:
            aff.status = SubstituteAssignmentStatus.UNRESOLVED

        db.commit()
        from app.services.reminder_scheduler import ReminderSchedulerService

        ReminderSchedulerService().reconcile_for_date(db, assn.session_date)
        refreshed = self.repo.get_assignment_by_id(db, assn.id) or assn
        sec_map = self._section_names_map(db, refreshed.participating_section_ids)
        return self._to_assignment_out(refreshed, sec_map)

    def cancel_substitution(
        self,
        db: Session,
        assignment_id: uuid.UUID,
        payload: SubstituteDecisionRequest,
        *,
        actor: User,
    ) -> SubstituteCandidateOut:
        assn = self.repo.get_assignment_by_id(db, assignment_id)
        if assn is None:
            raise NotFoundError("Substitute assignment not found.")
        if assn.status == SubstituteAssignmentStatus.CANCELLED:
            sec_map = self._section_names_map(db, assn.participating_section_ids)
            return self._to_assignment_out(assn, sec_map)

        prev = assn.status.value
        assn.status = SubstituteAssignmentStatus.CANCELLED
        assn.active_confirmation_key = None
        assn.cancelled_at = datetime.now(timezone.utc)
        if payload.notes:
            assn.notes = payload.notes.strip()

        aff = assn.affected_session
        aff.status = SubstituteAssignmentStatus.UNRESOLVED
        db.add(
            SubstituteAssignmentHistory(
                substitute_assignment_id=assn.id,
                affected_session_id=aff.id,
                action="CANCELLED",
                from_status=prev,
                to_status=SubstituteAssignmentStatus.CANCELLED.value,
                notes=payload.notes or "Substitution revoked by HOD.",
                actor_user_id=actor.id,
            )
        )
        self.notify.notify_substitute_cancelled(db, assn)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SUBSTITUTE_CANCELLED",
            entity_type="substitute_assignments",
            entity_id=str(assn.id),
            summary=f"Cancelled substitute assignment for {assn.session_date.isoformat()} P{assn.start_period_number}",
        )
        db.commit()
        from app.services.reminder_scheduler import ReminderSchedulerService

        ReminderSchedulerService().reconcile_for_date(db, assn.session_date)
        refreshed = self.repo.get_assignment_by_id(db, assn.id) or assn
        sec_map = self._section_names_map(db, refreshed.participating_section_ids)
        return self._to_assignment_out(refreshed, sec_map)

    def list_substitutions(
        self,
        db: Session,
        *,
        status: SubstituteAssignmentStatus | None = None,
        substitute_staff_id: uuid.UUID | None = None,
        leave_application_id: uuid.UUID | None = None,
        session_date: date | None = None,
    ) -> list[SubstituteCandidateOut]:
        items = self.repo.list_substitutions(
            db,
            status=status,
            substitute_staff_id=substitute_staff_id,
            leave_application_id=leave_application_id,
            session_date=session_date,
        )
        all_sec_ids = list({sid for item in items for sid in item.participating_section_ids})
        sec_map = self._section_names_map(db, all_sec_ids)
        return [self._to_assignment_out(item, sec_map) for item in items]

    def get_substitution_detail(
        self, db: Session, assignment_id: uuid.UUID
    ) -> SubstituteCandidateOut:
        assn = self.repo.get_assignment_by_id(db, assignment_id)
        if assn is None:
            raise NotFoundError("Substitute assignment not found.")
        sec_map = self._section_names_map(db, assn.participating_section_ids)
        return self._to_assignment_out(assn, sec_map)

    def list_my_substitute_assignments(
        self, db: Session, *, actor: User
    ) -> list[SubstituteCandidateOut]:
        staff = self._get_staff_for_user(db, actor)
        items = self.repo.list_substitutions(
            db,
            substitute_staff_id=staff.id,
            status=SubstituteAssignmentStatus.CONFIRMED,
        )
        all_sec_ids = list({sid for item in items for sid in item.participating_section_ids})
        sec_map = self._section_names_map(db, all_sec_ids)
        return [self._to_assignment_out(item, sec_map) for item in items]

    # ------------------------------------------------------------------
    # Module 4 — Effective Timetable Overlay (Preserves Published Phase 3)
    # ------------------------------------------------------------------

    def _build_effective_response(
        self,
        db: Session,
        *,
        target_date: date,
        entity_type: str,
        entity_label: str,
        section_id: uuid.UUID | None = None,
        staff_id: uuid.UUID | None = None,
    ) -> EffectiveTimetableResponse:
        dow = target_date.isoweekday()
        day_name = DAY_NAMES.get(dow, "Sunday")
        pub_tts = self.repo.get_published_timetables(db)
        if not pub_tts:
            return EffectiveTimetableResponse(
                target_date=target_date,
                day_of_week=dow,
                day_name=day_name,
                is_working_day=(dow <= 6),
                entity_type=entity_type,
                entity_label=entity_label,
                sessions=[],
            )

        tt = pub_tts[0]
        wds = self.tt_repo.load_working_days(
            db, academic_year_id=tt.academic_year_id, semester_id=tt.semester_id
        )
        wd_match = next((w for w in wds if w.day_of_week == dow), None)
        is_working = bool(wd_match.is_working) if wd_match else (dow <= 6)
        if not is_working:
            return EffectiveTimetableResponse(
                target_date=target_date,
                day_of_week=dow,
                day_name=day_name,
                is_working_day=False,
                timetable_id=tt.id,
                timetable_name=tt.name,
                entity_type=entity_type,
                entity_label=entity_label,
                sessions=[],
            )

        # Confirmed substitutions on target_date
        confirmed_subs = list(
            db.scalars(
                select(SubstituteAssignment)
                .where(
                    SubstituteAssignment.session_date == target_date,
                    SubstituteAssignment.status == SubstituteAssignmentStatus.CONFIRMED,
                )
                .options(selectinload(SubstituteAssignment.substitute_staff))
            ).all()
        )
        conf_by_sess_id = {c.timetable_session_id: c for c in confirmed_subs}

        # Approved leaves overlapping target_date -> identify unresolved leave sessions
        approved_leaves = list(
            db.scalars(
                select(LeaveApplication).where(
                    LeaveApplication.status == LeaveApplicationStatus.APPROVED,
                    LeaveApplication.start_date <= target_date,
                    LeaveApplication.end_date >= target_date,
                )
            ).all()
        )
        approved_leave_by_staff: dict[uuid.UUID, list[LeaveApplication]] = defaultdict(list)
        for lv in approved_leaves:
            approved_leave_by_staff[lv.staff_id].append(lv)

        def _is_sess_on_approved_leave(sess: TimetableSession) -> bool:
            lvs = approved_leave_by_staff.get(sess.staff_id, [])
            if not lvs:
                return False
            s_end = sess.start_period_number + sess.duration_periods - 1
            for lv in lvs:
                if not lv.is_partial_day:
                    return True
                lp_s = lv.start_period_number or 1
                lp_e = lv.end_period_number or 12
                if not (s_end < lp_s or sess.start_period_number > lp_e):
                    return True
            return False

        sec_ids = list(
            {
                str(link.section_id)
                for pub in pub_tts
                for s in pub.sessions
                for link in s.section_links
            }
        )
        sec_map = self._section_names_map(db, sec_ids)

        out_sessions: list[EffectiveSessionOut] = []
        seen_sess_ids: set[uuid.UUID] = set()

        for pub in pub_tts:
            for sess in pub.sessions:
                if sess.day_of_week != dow or sess.id in seen_sess_ids:
                    continue
                if section_id is not None and not any(
                    link.section_id == section_id for link in sess.section_links
                ):
                    continue
                conf_sub = conf_by_sess_id.get(sess.id)
                if staff_id is not None:
                    # Include regular sessions taught by this staff OR sessions where they are confirmed substitute
                    is_regular_owner = sess.staff_id == staff_id
                    is_sub_cover = conf_sub is not None and conf_sub.substitute_staff_id == staff_id
                    if not (is_regular_owner or is_sub_cover):
                        continue

                seen_sess_ids.add(sess.id)
                sec_names = [sec_map.get(str(link.section_id), str(link.section_id)) for link in sess.section_links]
                on_leave = _is_sess_on_approved_leave(sess)

                if conf_sub is not None:
                    eff_staff_id = conf_sub.substitute_staff_id
                    eff_staff_name = (
                        conf_sub.substitute_staff.full_name
                        if conf_sub.substitute_staff
                        else "Substitute Faculty"
                    )
                    sub_status = "CONFIRMED_SUBSTITUTE"
                    is_sub = True
                    is_unres = False
                elif on_leave:
                    eff_staff_id = None
                    eff_staff_name = None
                    sub_status = "ON_LEAVE_UNRESOLVED"
                    is_sub = False
                    is_unres = True
                else:
                    eff_staff_id = sess.staff_id
                    eff_staff_name = sess.staff.full_name if sess.staff else ""
                    sub_status = "REGULAR"
                    is_sub = False
                    is_unres = False

                out_sessions.append(
                    EffectiveSessionOut(
                        session_date=target_date,
                        day_of_week=dow,
                        day_name=day_name,
                        start_period_number=sess.start_period_number,
                        duration_periods=sess.duration_periods,
                        timetable_id=pub.id,
                        timetable_session_id=sess.id,
                        subject_id=sess.subject_id,
                        subject_code=sess.subject.code if sess.subject else "",
                        subject_name=sess.subject.name if sess.subject else "",
                        session_type=sess.session_type,
                        is_combined_lab=sess.is_combined_lab,
                        room_id=sess.room_id,
                        room_code=sess.room.code if sess.room else "",
                        room_name=sess.room.name if sess.room else "",
                        section_names=sec_names,
                        original_staff_id=sess.staff_id,
                        original_staff_name=sess.staff.full_name if sess.staff else "",
                        effective_staff_id=eff_staff_id,
                        effective_staff_name=eff_staff_name,
                        is_substituted=is_sub,
                        is_faculty_on_leave_unresolved=is_unres,
                        substitution_status=sub_status,
                        substitute_assignment_id=conf_sub.id if conf_sub else None,
                    )
                )

        out_sessions.sort(key=lambda s: (s.start_period_number, s.subject_code))
        return EffectiveTimetableResponse(
            target_date=target_date,
            day_of_week=dow,
            day_name=day_name,
            is_working_day=True,
            timetable_id=tt.id,
            timetable_name=tt.name,
            entity_type=entity_type,
            entity_label=entity_label,
            sessions=out_sessions,
        )

    def get_effective_overview(
        self, db: Session, target_date: date
    ) -> EffectiveTimetableResponse:
        return self._build_effective_response(
            db,
            target_date=target_date,
            entity_type="OVERVIEW",
            entity_label=f"All Published Classes — {target_date.isoformat()}",
        )

    def get_effective_section(
        self, db: Session, section_id: uuid.UUID, target_date: date
    ) -> EffectiveTimetableResponse:
        sec = db.get(Section, section_id)
        if sec is None:
            raise NotFoundError("Section not found.")
        return self._build_effective_response(
            db,
            target_date=target_date,
            entity_type="SECTION",
            entity_label=f"Section Y{sec.year_of_study}-{sec.name}",
            section_id=sec.id,
        )

    def get_effective_staff(
        self, db: Session, staff_id: uuid.UUID, target_date: date, *, actor: User
    ) -> EffectiveTimetableResponse:
        if actor.role == UserRole.FACULTY:
            own = self._get_staff_for_user(db, actor)
            if own.id != staff_id:
                raise ForbiddenError("You can only view your own effective schedule.")
        st = db.get(Staff, staff_id)
        if st is None:
            raise NotFoundError("Faculty not found.")
        return self._build_effective_response(
            db,
            target_date=target_date,
            entity_type="STAFF",
            entity_label=f"{st.full_name} ({st.staff_id})",
            staff_id=st.id,
        )

    def get_effective_for_student(
        self, db: Session, target_date: date, *, actor: User
    ) -> EffectiveTimetableResponse:
        stu = db.scalar(select(Student).where(Student.user_id == actor.id))
        if stu is None:
            raise NotFoundError("Student profile not found.")
        sec = db.scalar(
            select(Section).where(
                Section.department_id == stu.department_id,
                Section.academic_year_id == stu.academic_year_id,
                Section.semester_id == stu.semester_id,
                Section.year_of_study == stu.current_year,
                Section.name == stu.section,
            )
        )
        if sec is None:
            raise NotFoundError("Matching student section not found.")
        return self.get_effective_section(db, sec.id, target_date)
