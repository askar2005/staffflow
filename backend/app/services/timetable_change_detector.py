import uuid
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.leave_sub import NotificationType
from app.models.section import Section
from app.models.staff import Staff
from app.models.student import Student
from app.models.timetable import Timetable, TimetableSession, TimetableSessionSection
from app.services.notification_service import NotificationService


@dataclass
class SessionSignature:
    session_id: uuid.UUID
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    staff_id: uuid.UUID
    staff_user_id: uuid.UUID | None
    staff_name: str
    room_id: uuid.UUID
    room_code: str
    day_of_week: int
    day_name: str
    start_period_number: int
    duration_periods: int
    session_type: str
    is_combined_lab: bool
    section_ids: tuple[str, ...]
    section_labels: str


class TimetableChangeDetector:
    """Detects session-level diffs between timetable versions and notifies only affected users."""

    def __init__(self) -> None:
        self.notify = NotificationService()

    def _load_signatures(
        self, db: Session, timetable_id: uuid.UUID
    ) -> list[SessionSignature]:
        sessions = list(
            db.scalars(
                select(TimetableSession)
                .where(TimetableSession.timetable_id == timetable_id)
                .options(
                    selectinload(TimetableSession.subject),
                    selectinload(TimetableSession.staff),
                    selectinload(TimetableSession.room),
                    selectinload(TimetableSession.section_links).selectinload(
                        TimetableSessionSection.section
                    ),
                )
            ).all()
        )
        sigs: list[SessionSignature] = []
        for s in sessions:
            sec_ids = tuple(sorted(str(link.section_id) for link in s.section_links))
            sec_labels = ", ".join(
                sorted(
                    f"Y{link.section.year_of_study}-{link.section.name}"
                    for link in s.section_links
                    if link.section
                )
            )
            sigs.append(
                SessionSignature(
                    session_id=s.id,
                    subject_id=s.subject_id,
                    subject_code=s.subject.code if s.subject else "SUBJ",
                    subject_name=s.subject.name if s.subject else "Subject",
                    staff_id=s.staff_id,
                    staff_user_id=s.staff.user_id if s.staff else None,
                    staff_name=s.staff.full_name if s.staff else "Faculty",
                    room_id=s.room_id,
                    room_code=s.room.code if s.room else "Room",
                    day_of_week=s.day_of_week,
                    day_name=s.day_name,
                    start_period_number=s.start_period_number,
                    duration_periods=s.duration_periods,
                    session_type=s.session_type,
                    is_combined_lab=s.is_combined_lab,
                    section_ids=sec_ids,
                    section_labels=sec_labels,
                )
            )
        return sigs

    def _students_by_section(
        self, db: Session, section_ids: set[str]
    ) -> dict[str, list[uuid.UUID]]:
        if not section_ids:
            return {}
        uuids = [uuid.UUID(s) for s in section_ids]
        sections = list(db.scalars(select(Section).where(Section.id.in_(uuids))).all())
        mapping: dict[str, list[uuid.UUID]] = defaultdict(list)
        for sec in sections:
            students = list(
                db.scalars(
                    select(Student).where(
                        Student.department_id == sec.department_id,
                        Student.academic_year_id == sec.academic_year_id,
                        Student.semester_id == sec.semester_id,
                        Student.current_year == sec.year_of_study,
                        Student.section == sec.name,
                        Student.is_active.is_(True),
                    )
                ).all()
            )
            mapping[str(sec.id)] = [st.user_id for st in students]
        return mapping

    def _slot_key(self, s: SessionSignature) -> tuple[Any, ...]:
        return (
            s.subject_id,
            s.section_ids,
            s.day_of_week,
            s.start_period_number,
            s.duration_periods,
            s.staff_id,
            s.room_id,
            s.is_combined_lab,
        )

    def handle_timetable_published(
        self,
        db: Session,
        new_tt: Timetable,
        archived_previous_ids: list[uuid.UUID],
        actor_user_id: uuid.UUID | None = None,
    ) -> dict[str, int]:
        new_sigs = self._load_signatures(db, new_tt.id)
        if not new_sigs:
            return {"notified_users": 0, "changed_sessions": 0}

        # Case 1: Fresh publication (no prior published timetable replaced)
        if not archived_previous_ids:
            faculty_user_ids = {s.staff_user_id for s in new_sigs if s.staff_user_id}
            all_sec_ids = {sid for s in new_sigs for sid in s.section_ids}
            sec_students = self._students_by_section(db, all_sec_ids)
            student_user_ids = {uid for uids in sec_students.values() for uid in uids}

            notified = 0
            for fuid in faculty_user_ids:
                self.notify.create_idempotent(
                    db,
                    recipient_user_id=fuid,
                    title="Timetable Published",
                    message=(
                        f"Your semester timetable ({new_tt.name}) has been published. "
                        "View your updated schedule."
                    ),
                    notification_type=NotificationType.TIMETABLE_PUBLISHED,
                    idempotency_key=f"tt:{new_tt.id}:published:fac:{fuid}",
                    related_entity_type="timetable",
                    related_entity_id=new_tt.id,
                    action_url="/faculty/timetable",
                )
                notified += 1

            for suid in student_user_ids:
                self.notify.create_idempotent(
                    db,
                    recipient_user_id=suid,
                    title="Timetable Published",
                    message=(
                        f"Your semester timetable ({new_tt.name}) has been published. "
                        "View your updated timetable."
                    ),
                    notification_type=NotificationType.TIMETABLE_PUBLISHED,
                    idempotency_key=f"tt:{new_tt.id}:published:stu:{suid}",
                    related_entity_type="timetable",
                    related_entity_id=new_tt.id,
                    action_url="/student/timetable",
                )
                notified += 1

            return {"notified_users": notified, "changed_sessions": len(new_sigs)}

        # Case 2: Replacement of previously published timetable(s) — diff sessions!
        old_sigs: list[SessionSignature] = []
        for prev_id in archived_previous_ids:
            old_sigs.extend(self._load_signatures(db, prev_id))

        old_exact = {self._slot_key(s): s for s in old_sigs}
        new_exact = {self._slot_key(s): s for s in new_sigs}

        removed = [s for k, s in old_exact.items() if k not in new_exact]
        added = [s for k, s in new_exact.items() if k not in old_exact]

        if not removed and not added:
            return {"notified_users": 0, "changed_sessions": 0}

        # Group by (subject_id, section_ids) to pair moved/updated sessions vs cancelled/restored
        rem_by_subj_sec: dict[tuple[uuid.UUID, tuple[str, ...]], list[SessionSignature]] = defaultdict(list)
        add_by_subj_sec: dict[tuple[uuid.UUID, tuple[str, ...]], list[SessionSignature]] = defaultdict(list)
        for r in removed:
            rem_by_subj_sec[(r.subject_id, r.section_ids)].append(r)
        for a in added:
            add_by_subj_sec[(a.subject_id, a.section_ids)].append(a)

        user_messages: dict[uuid.UUID, list[tuple[str, NotificationType, uuid.UUID]]] = defaultdict(list)
        all_affected_sec_ids: set[str] = set()
        for s in removed + added:
            all_affected_sec_ids.update(s.section_ids)
        sec_students = self._students_by_section(db, all_affected_sec_ids)

        changed_count = 0
        all_keys = set(rem_by_subj_sec.keys()) | set(add_by_subj_sec.keys())
        for key in all_keys:
            rems = rem_by_subj_sec.get(key, [])
            adds = add_by_subj_sec.get(key, [])
            paired = min(len(rems), len(adds))

            for idx in range(paired):
                old_s = rems[idx]
                new_s = adds[idx]
                changed_count += 1
                diffs: list[str] = []
                if old_s.day_of_week != new_s.day_of_week:
                    diffs.append(f"day {old_s.day_name} -> {new_s.day_name}")
                if old_s.start_period_number != new_s.start_period_number:
                    diffs.append(
                        f"Period {old_s.start_period_number} -> Period {new_s.start_period_number}"
                    )
                if old_s.room_id != new_s.room_id:
                    diffs.append(f"room {old_s.room_code} -> {new_s.room_code}")
                if old_s.staff_id != new_s.staff_id:
                    diffs.append(f"faculty {old_s.staff_name} -> {new_s.staff_name}")
                if old_s.is_combined_lab != new_s.is_combined_lab:
                    diffs.append("combined lab allocation updated")

                msg = (
                    f"{new_s.subject_name} ({new_s.subject_code}) for {new_s.section_labels} "
                    f"updated ({', '.join(diffs) or 'schedule adjusted'}; "
                    f"now {new_s.day_name} Period {new_s.start_period_number} in {new_s.room_code})."
                )
                for uid in {old_s.staff_user_id, new_s.staff_user_id}:
                    if uid:
                        user_messages[uid].append(
                            (msg, NotificationType.TIMETABLE_UPDATED, new_s.session_id)
                        )
                for sid in set(new_s.section_ids) | set(old_s.section_ids):
                    for suid in sec_students.get(sid, []):
                        user_messages[suid].append(
                            (msg, NotificationType.TIMETABLE_UPDATED, new_s.session_id)
                        )

            for old_s in rems[paired:]:
                changed_count += 1
                msg = (
                    f"Scheduled {old_s.subject_name} ({old_s.subject_code}) on {old_s.day_name} "
                    f"Period {old_s.start_period_number} ({old_s.section_labels}) has been cancelled."
                )
                if old_s.staff_user_id:
                    user_messages[old_s.staff_user_id].append(
                        (msg, NotificationType.TIMETABLE_SESSION_CANCELLED, old_s.session_id)
                    )
                for sid in old_s.section_ids:
                    for suid in sec_students.get(sid, []):
                        user_messages[suid].append(
                            (msg, NotificationType.TIMETABLE_SESSION_CANCELLED, old_s.session_id)
                        )

            for new_s in adds[paired:]:
                changed_count += 1
                msg = (
                    f"Class scheduled: {new_s.subject_name} ({new_s.subject_code}) on {new_s.day_name} "
                    f"Period {new_s.start_period_number} in {new_s.room_code} ({new_s.section_labels})."
                )
                if new_s.staff_user_id:
                    user_messages[new_s.staff_user_id].append(
                        (msg, NotificationType.TIMETABLE_SESSION_RESTORED, new_s.session_id)
                    )
                for sid in new_s.section_ids:
                    for suid in sec_students.get(sid, []):
                        user_messages[suid].append(
                            (msg, NotificationType.TIMETABLE_SESSION_RESTORED, new_s.session_id)
                        )

        notified = 0
        # Determine role action_url per user
        staff_user_ids = {
            uid
            for uid in db.scalars(
                select(Staff.user_id).where(Staff.user_id.in_(list(user_messages.keys())))
            ).all()
            if uid is not None
        }
        for uid, entries in user_messages.items():
            action_url = "/faculty/timetable" if uid in staff_user_ids else "/student/timetable"
            if len(entries) == 1:
                msg, ntype, sess_id = entries[0]
                title = (
                    "Class Cancelled"
                    if ntype == NotificationType.TIMETABLE_SESSION_CANCELLED
                    else "Timetable Updated"
                )
            else:
                # Grouped summary to prevent notification spam
                ntype = NotificationType.TIMETABLE_UPDATED
                sess_id = entries[0][2]
                title = f"Timetable Updated ({len(entries)} changes)"
                preview = " | ".join(e[0] for e in entries[:3])
                more = f" (+{len(entries) - 3} more)" if len(entries) > 3 else ""
                msg = f"{preview}{more}"

            self.notify.create_idempotent(
                db,
                recipient_user_id=uid,
                title=title,
                message=msg,
                notification_type=ntype,
                idempotency_key=f"tt:{new_tt.id}:v{new_tt.current_version_number}:diff:{uid}",
                related_entity_type="timetable",
                related_entity_id=new_tt.id,
                related_session_id=sess_id,
                action_url=action_url,
            )
            notified += 1

        return {"notified_users": notified, "changed_sessions": changed_count}
