import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.room import Room, RoomType
from app.models.section import Section
from app.models.class_reporting import ClassIssueReport
from app.models.leave_sub import LeaveAffectedSession, SubstituteAssignment
from app.models.staff import StaffSubjectEligibility
from app.models.subject import Subject, SubjectLabConfiguration, SubjectType
from app.models.timetable import TimetableSession
from app.models.user import User
from app.repositories.academic_year_repo import AcademicYearRepository
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.department_repo import DepartmentRepository
from app.repositories.subject_repo import SubjectRepository
from app.schemas.common import PaginatedResponse
from app.schemas.subject import (
    SubjectCreate,
    SubjectLabConfigInput,
    SubjectLabConfigOut,
    SubjectOut,
    SubjectUpdate,
)


class SubjectService:
    def __init__(self) -> None:
        self.repo = SubjectRepository()
        self.dept_repo = DepartmentRepository()
        self.ay_repo = AcademicYearRepository()
        self.audit_repo = AuditLogRepository()

    def _to_out(self, subject: Subject) -> SubjectOut:
        return SubjectOut(
            id=subject.id,
            department_id=subject.department_id,
            department_code=subject.department.code,
            department_name=subject.department.name,
            academic_year_id=subject.academic_year_id,
            academic_year_name=subject.academic_year.name,
            semester_id=subject.semester_id,
            semester_number=subject.semester.number,
            semester_name=subject.semester.name,
            year_of_study=subject.year_of_study,
            code=subject.code,
            name=subject.name,
            subject_type=subject.subject_type,
            weekly_theory_hours=subject.weekly_theory_hours,
            weekly_practical_hours=subject.weekly_practical_hours,
            total_weekly_hours=subject.total_weekly_hours,
            total_semester_hours=subject.total_semester_hours,
            credits=subject.credits,
            required_room_type=subject.required_room_type,
            description=subject.description,
            is_active=subject.is_active,
            lab_configuration=(
                SubjectLabConfigOut.model_validate(subject.lab_configuration)
                if subject.lab_configuration
                else None
            ),
            created_at=subject.created_at,
            updated_at=subject.updated_at,
        )

    def _validate_context_and_lab(
        self,
        db: Session,
        *,
        department_id: uuid.UUID,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
        year_of_study: int,
        subject_type: SubjectType,
        weekly_theory_hours: int,
        weekly_practical_hours: int,
        required_room_type: RoomType,
        lab_cfg: SubjectLabConfigInput | None,
    ) -> None:
        if self.dept_repo.get_by_id(db, department_id) is None:
            raise NotFoundError("Department not found.")
        ay = self.ay_repo.get_by_id(db, academic_year_id)
        if ay is None:
            raise NotFoundError("Academic year not found.")
        sem = self.ay_repo.get_semester_by_id(db, semester_id)
        if sem is None or sem.academic_year_id != ay.id:
            raise BadRequestError("Semester does not belong to the selected academic year.")

        if subject_type == SubjectType.THEORY:
            if weekly_theory_hours <= 0 or weekly_practical_hours != 0:
                raise BadRequestError(
                    "Theory subjects require weekly_theory_hours > 0 and weekly_practical_hours == 0."
                )
        elif subject_type == SubjectType.PRACTICAL:
            if weekly_practical_hours <= 0:
                raise BadRequestError("Practical subjects require weekly_practical_hours > 0.")
            if required_room_type == RoomType.CLASSROOM:
                raise BadRequestError("Practical subjects require a laboratory room type.")
            if lab_cfg is None:
                raise BadRequestError("Practical subjects require lab_configuration.")
        elif subject_type == SubjectType.INTEGRATED:
            if weekly_theory_hours <= 0 or weekly_practical_hours <= 0:
                raise BadRequestError(
                    "Integrated subjects require both theory and practical weekly hours > 0."
                )
            if lab_cfg is None:
                raise BadRequestError("Integrated subjects require lab_configuration.")

        if lab_cfg is not None:
            # If matching active laboratory rooms exist, ensure required capacity does not exceed largest lab
            max_lab_cap = db.scalar(
                select(func.max(Room.capacity)).where(
                    Room.room_type == lab_cfg.required_lab_type,
                    Room.is_active.is_(True),
                )
            )
            if max_lab_cap is not None and lab_cfg.required_lab_capacity > int(max_lab_cap):
                raise BadRequestError(
                    f"Required lab capacity ({lab_cfg.required_lab_capacity}) exceeds the largest "
                    f"available {lab_cfg.required_lab_type.value} capacity ({int(max_lab_cap)})."
                )

            # Validate combined section strength against lab capacity when sections exist
            if lab_cfg.allow_combined_sections:
                sections = list(
                    db.scalars(
                        select(Section)
                        .where(
                            Section.department_id == department_id,
                            Section.academic_year_id == academic_year_id,
                            Section.semester_id == semester_id,
                            Section.year_of_study == year_of_study,
                            Section.is_active.is_(True),
                        )
                        .order_by(Section.student_strength.asc())
                    ).all()
                )
                min_sec = lab_cfg.min_combined_sections or 2
                if len(sections) >= min_sec:
                    smallest_combined = sum(s.student_strength for s in sections[:min_sec])
                    if smallest_combined > lab_cfg.required_lab_capacity:
                        raise BadRequestError(
                            f"Combined student strength of {min_sec} sections ({smallest_combined}) "
                            f"exceeds required laboratory capacity ({lab_cfg.required_lab_capacity})."
                        )

    def list_subjects(
        self,
        db: Session,
        *,
        search: str | None = None,
        department_id: uuid.UUID | None = None,
        academic_year_id: uuid.UUID | None = None,
        semester_id: uuid.UUID | None = None,
        year_of_study: int | None = None,
        subject_type: SubjectType | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedResponse[SubjectOut]:
        items, total = self.repo.list_paginated(
            db,
            search=search,
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            year_of_study=year_of_study,
            subject_type=subject_type,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse.create(
            items=[self._to_out(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_subject(self, db: Session, subject_id: uuid.UUID) -> SubjectOut:
        subject = self.repo.get_by_id(db, subject_id)
        if subject is None:
            raise NotFoundError("Subject not found.")
        return self._to_out(subject)

    def create_subject(
        self,
        db: Session,
        payload: SubjectCreate,
        actor: User,
    ) -> SubjectOut:
        if (
            self.repo.get_by_context_code(
                db,
                department_id=payload.department_id,
                academic_year_id=payload.academic_year_id,
                semester_id=payload.semester_id,
                code=payload.code,
            )
            is not None
        ):
            raise ConflictError(
                f"Subject code '{payload.code}' already exists in this department and semester."
            )

        self._validate_context_and_lab(
            db,
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            semester_id=payload.semester_id,
            year_of_study=payload.year_of_study,
            subject_type=payload.subject_type,
            weekly_theory_hours=payload.weekly_theory_hours,
            weekly_practical_hours=payload.weekly_practical_hours,
            required_room_type=payload.required_room_type,
            lab_cfg=payload.lab_configuration,
        )

        subject = Subject(
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            semester_id=payload.semester_id,
            year_of_study=payload.year_of_study,
            code=payload.code,
            name=payload.name.strip(),
            subject_type=payload.subject_type,
            weekly_theory_hours=payload.weekly_theory_hours,
            weekly_practical_hours=payload.weekly_practical_hours,
            total_weekly_hours=payload.weekly_theory_hours + payload.weekly_practical_hours,
            total_semester_hours=payload.total_semester_hours,
            credits=payload.credits,
            required_room_type=payload.required_room_type,
            description=payload.description.strip() if payload.description else None,
            is_active=payload.is_active,
        )
        db.add(subject)
        db.flush()

        if payload.subject_type in (SubjectType.PRACTICAL, SubjectType.INTEGRATED) and payload.lab_configuration:
            cfg = payload.lab_configuration
            db.add(
                SubjectLabConfiguration(
                    subject_id=subject.id,
                    lab_duration_minutes=cfg.lab_duration_minutes,
                    consecutive_periods=cfg.consecutive_periods,
                    required_lab_type=cfg.required_lab_type,
                    required_lab_capacity=cfg.required_lab_capacity,
                    batch_count=cfg.batch_count,
                    allow_combined_sections=cfg.allow_combined_sections,
                    min_combined_sections=cfg.min_combined_sections,
                    max_combined_sections=cfg.max_combined_sections,
                )
            )
            db.flush()

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SUBJECT_CREATED",
            entity_type="subject",
            entity_id=str(subject.id),
            summary=f"Created {subject.subject_type.value} subject {subject.code} — {subject.name}",
            details={"code": subject.code, "subject_type": subject.subject_type.value},
        )
        db.commit()
        return self.get_subject(db, subject.id)

    def update_subject(
        self,
        db: Session,
        subject_id: uuid.UUID,
        payload: SubjectUpdate,
        actor: User,
    ) -> SubjectOut:
        subject = self.repo.get_by_id(db, subject_id)
        if subject is None:
            raise NotFoundError("Subject not found.")

        updates = payload.model_dump(exclude_unset=True)
        next_dept = updates.get("department_id", subject.department_id)
        next_ay = updates.get("academic_year_id", subject.academic_year_id)
        next_sem = updates.get("semester_id", subject.semester_id)
        next_year = updates.get("year_of_study", subject.year_of_study)
        next_code = updates.get("code", subject.code)
        next_type = updates.get("subject_type", subject.subject_type)
        next_theory = updates.get("weekly_theory_hours", subject.weekly_theory_hours)
        next_practical = updates.get("weekly_practical_hours", subject.weekly_practical_hours)
        next_room_type = updates.get("required_room_type", subject.required_room_type)

        if "lab_configuration" in updates:
            next_lab_cfg = payload.lab_configuration
        elif subject.lab_configuration is not None and next_type != SubjectType.THEORY:
            next_lab_cfg = SubjectLabConfigInput(
                lab_duration_minutes=subject.lab_configuration.lab_duration_minutes,
                consecutive_periods=subject.lab_configuration.consecutive_periods,
                required_lab_type=subject.lab_configuration.required_lab_type,
                required_lab_capacity=subject.lab_configuration.required_lab_capacity,
                batch_count=subject.lab_configuration.batch_count,
                allow_combined_sections=subject.lab_configuration.allow_combined_sections,
                min_combined_sections=subject.lab_configuration.min_combined_sections,
                max_combined_sections=subject.lab_configuration.max_combined_sections,
            )
        else:
            next_lab_cfg = None

        dup = self.repo.get_by_context_code(
            db,
            department_id=next_dept,
            academic_year_id=next_ay,
            semester_id=next_sem,
            code=next_code,
        )
        if dup is not None and dup.id != subject.id:
            raise ConflictError(
                f"Subject code '{next_code}' already exists in this department and semester."
            )

        self._validate_context_and_lab(
            db,
            department_id=next_dept,
            academic_year_id=next_ay,
            semester_id=next_sem,
            year_of_study=next_year,
            subject_type=next_type,
            weekly_theory_hours=next_theory,
            weekly_practical_hours=next_practical,
            required_room_type=next_room_type,
            lab_cfg=next_lab_cfg,
        )

        subject.department_id = next_dept
        subject.academic_year_id = next_ay
        subject.semester_id = next_sem
        subject.year_of_study = next_year
        subject.code = next_code
        if "name" in updates and updates["name"] is not None:
            subject.name = updates["name"].strip()
        subject.subject_type = next_type
        subject.weekly_theory_hours = next_theory
        subject.weekly_practical_hours = next_practical
        subject.total_weekly_hours = next_theory + next_practical
        if "total_semester_hours" in updates and updates["total_semester_hours"] is not None:
            subject.total_semester_hours = updates["total_semester_hours"]
        if "credits" in updates and updates["credits"] is not None:
            subject.credits = updates["credits"]
        subject.required_room_type = next_room_type
        if "description" in updates:
            subject.description = (
                updates["description"].strip() if updates["description"] else None
            )
        if "is_active" in updates and updates["is_active"] is not None:
            subject.is_active = updates["is_active"]

        if next_type == SubjectType.THEORY:
            subject.lab_configuration = None
        elif next_lab_cfg is not None:
            if subject.lab_configuration is None:
                subject.lab_configuration = SubjectLabConfiguration(subject_id=subject.id)
            subject.lab_configuration.lab_duration_minutes = next_lab_cfg.lab_duration_minutes
            subject.lab_configuration.consecutive_periods = next_lab_cfg.consecutive_periods
            subject.lab_configuration.required_lab_type = next_lab_cfg.required_lab_type
            subject.lab_configuration.required_lab_capacity = next_lab_cfg.required_lab_capacity
            subject.lab_configuration.batch_count = next_lab_cfg.batch_count
            subject.lab_configuration.allow_combined_sections = (
                next_lab_cfg.allow_combined_sections
            )
            subject.lab_configuration.min_combined_sections = (
                next_lab_cfg.min_combined_sections
            )
            subject.lab_configuration.max_combined_sections = (
                next_lab_cfg.max_combined_sections
            )

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SUBJECT_UPDATED",
            entity_type="subject",
            entity_id=str(subject.id),
            summary=f"Updated subject {subject.code} — {subject.name}",
            details={"updated_fields": list(updates.keys())},
        )
        db.commit()
        return self.get_subject(db, subject.id)

    def delete_subject(
        self,
        db: Session,
        subject_id: uuid.UUID,
        actor: User,
    ) -> None:
        subject = self.repo.get_by_id(db, subject_id)
        if subject is None:
            raise NotFoundError("Subject not found.")

        mapped_count = int(
            db.scalar(
                select(func.count(StaffSubjectEligibility.id)).where(
                    StaffSubjectEligibility.subject_id == subject_id
                )
            )
            or 0
        )
        tt_count = int(
            db.scalar(
                select(func.count(TimetableSession.id)).where(
                    TimetableSession.subject_id == subject_id
                )
            )
            or 0
        )
        leave_sub_count = int(
            db.scalar(
                select(func.count(LeaveAffectedSession.id)).where(
                    LeaveAffectedSession.subject_id == subject_id
                )
            )
            or 0
        ) + int(
            db.scalar(
                select(func.count(SubstituteAssignment.id)).where(
                    SubstituteAssignment.subject_id == subject_id
                )
            )
            or 0
        )
        report_count = int(
            db.scalar(
                select(func.count(ClassIssueReport.id)).where(
                    ClassIssueReport.subject_id == subject_id
                )
            )
            or 0
        )
        reasons: list[str] = []
        if mapped_count > 0:
            reasons.append(f"{mapped_count} staff eligibility mapping(s)")
        if tt_count > 0:
            reasons.append(f"{tt_count} timetable session(s)")
        if leave_sub_count > 0:
            reasons.append(f"{leave_sub_count} substitution record(s)")
        if report_count > 0:
            reasons.append(f"{report_count} class report(s)")
        if reasons:
            raise ConflictError(
                f"Cannot delete subject '{subject.code}' because {', '.join(reasons)} reference it. "
                "Deactivate/archive the subject instead."
            )

        code = subject.code
        name = subject.name
        db.delete(subject)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SUBJECT_DELETED",
            entity_type="subject",
            entity_id=str(subject_id),
            summary=f"Deleted subject {code} — {name}",
        )
        db.commit()
