import uuid
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.staff import (
    StaffQualification,
    StaffSubjectEligibility,
    StaffWorkloadConfiguration,
)
from app.models.user import User
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.staff_config_repo import StaffConfigRepository
from app.repositories.staff_repo import StaffRepository
from app.repositories.subject_repo import SubjectRepository
from app.schemas.common import PaginatedResponse
from app.schemas.staff_config import (
    StaffEligibilityCreate,
    StaffEligibilityOut,
    StaffEligibilityUpdate,
    StaffQualificationCreate,
    StaffQualificationOut,
    StaffQualificationUpdate,
    StaffWorkloadConfigOut,
    StaffWorkloadConfigUpsert,
)


class StaffConfigService:
    def __init__(self) -> None:
        self.repo = StaffConfigRepository()
        self.staff_repo = StaffRepository()
        self.subject_repo = SubjectRepository()
        self.audit_repo = AuditLogRepository()

    def _to_eligibility_out(self, item: StaffSubjectEligibility) -> StaffEligibilityOut:
        is_approved = bool(
            item.hod_verified
            and item.eligibility_status == "ELIGIBLE"
            and item.staff.is_active
            and (item.subject is None or item.subject.is_active)
        )
        return StaffEligibilityOut(
            id=item.id,
            staff_id=item.staff_id,
            staff_code=item.staff.staff_id,
            staff_name=item.staff.full_name,
            staff_department_code=item.staff.department.code,
            staff_is_active=item.staff.is_active,
            subject_id=item.subject_id,
            subject_code=item.subject.code if item.subject else item.subject_code,
            subject_name=item.subject.name if item.subject else item.subject_name,
            subject_department_code=(
                item.subject.department.code if item.subject else None
            ),
            subject_is_active=item.subject.is_active if item.subject else True,
            semester_number=(
                item.subject.semester.number
                if item.subject and item.subject.semester
                else item.semester_number
            ),
            eligibility_status=item.eligibility_status,
            qualification_basis=item.qualification_basis,
            hod_verified=item.hod_verified,
            is_approved_for_timetable=is_approved,
            verified_by_user_id=item.verified_by_user_id,
            verified_by_name=(
                item.verified_by_user.full_name if item.verified_by_user else None
            ),
            verified_at=item.verified_at,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    # Qualifications
    def list_qualifications(
        self, db: Session, staff_pk: uuid.UUID
    ) -> list[StaffQualificationOut]:
        if self.staff_repo.get_by_id(db, staff_pk) is None:
            raise NotFoundError("Faculty profile not found.")
        items = self.repo.list_qualifications(db, staff_pk)
        return [StaffQualificationOut.model_validate(item) for item in items]

    def add_qualification(
        self,
        db: Session,
        staff_pk: uuid.UUID,
        payload: StaffQualificationCreate,
        actor: User,
    ) -> StaffQualificationOut:
        staff = self.staff_repo.get_by_id(db, staff_pk)
        if staff is None:
            raise NotFoundError("Faculty profile not found.")

        if payload.is_primary:
            db.execute(
                update(StaffQualification)
                .where(StaffQualification.staff_id == staff.id)
                .values(is_primary=False)
            )

        qual = StaffQualification(
            staff_id=staff.id,
            qualification=payload.qualification.strip(),
            degree=payload.degree.strip() if payload.degree else None,
            specialization=payload.specialization.strip(),
            institution=payload.institution.strip() if payload.institution else None,
            year_of_passing=payload.year_of_passing,
            certification=payload.certification.strip() if payload.certification else None,
            is_primary=payload.is_primary or len(staff.qualifications) == 0,
        )
        db.add(qual)
        db.flush()

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STAFF_QUALIFICATION_ADDED",
            entity_type="staff_qualification",
            entity_id=str(qual.id),
            summary=f"Added qualification '{qual.qualification}' for {staff.staff_id} ({staff.full_name})",
            details={"staff_id": staff.staff_id, "qualification": qual.qualification},
        )
        db.commit()
        db.refresh(qual)
        return StaffQualificationOut.model_validate(qual)

    def update_qualification(
        self,
        db: Session,
        staff_pk: uuid.UUID,
        qualification_id: uuid.UUID,
        payload: StaffQualificationUpdate,
        actor: User,
    ) -> StaffQualificationOut:
        staff = self.staff_repo.get_by_id(db, staff_pk)
        if staff is None:
            raise NotFoundError("Faculty profile not found.")
        qual = self.repo.get_qualification(db, staff_pk, qualification_id)
        if qual is None:
            raise NotFoundError("Qualification record not found.")

        updates = payload.model_dump(exclude_unset=True)
        if updates.get("is_primary") is True:
            db.execute(
                update(StaffQualification)
                .where(StaffQualification.staff_id == staff.id)
                .values(is_primary=False)
            )
            qual.is_primary = True
        elif "is_primary" in updates and updates["is_primary"] is False:
            qual.is_primary = False

        for field in ("qualification", "degree", "specialization", "institution", "certification"):
            if field in updates:
                val = updates[field]
                setattr(qual, field, val.strip() if isinstance(val, str) else val)

        if "year_of_passing" in updates:
            qual.year_of_passing = updates["year_of_passing"]

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STAFF_QUALIFICATION_UPDATED",
            entity_type="staff_qualification",
            entity_id=str(qual.id),
            summary=f"Updated qualification '{qual.qualification}' for {staff.staff_id}",
        )
        db.commit()
        db.refresh(qual)
        return StaffQualificationOut.model_validate(qual)

    def delete_qualification(
        self,
        db: Session,
        staff_pk: uuid.UUID,
        qualification_id: uuid.UUID,
        actor: User,
    ) -> None:
        staff = self.staff_repo.get_by_id(db, staff_pk)
        if staff is None:
            raise NotFoundError("Faculty profile not found.")
        qual = self.repo.get_qualification(db, staff_pk, qualification_id)
        if qual is None:
            raise NotFoundError("Qualification record not found.")

        label = qual.qualification
        db.delete(qual)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STAFF_QUALIFICATION_REMOVED",
            entity_type="staff_qualification",
            entity_id=str(qualification_id),
            summary=f"Removed qualification '{label}' from {staff.staff_id} ({staff.full_name})",
        )
        db.commit()

    # Subject Eligibility
    def list_eligibilities(
        self,
        db: Session,
        *,
        search: str | None = None,
        staff_id: uuid.UUID | None = None,
        subject_id: uuid.UUID | None = None,
        department_id: uuid.UUID | None = None,
        hod_verified: bool | None = None,
        eligibility_status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[StaffEligibilityOut]:
        items, total = self.repo.list_eligibilities(
            db,
            search=search,
            staff_id=staff_id,
            subject_id=subject_id,
            department_id=department_id,
            hod_verified=hod_verified,
            eligibility_status=eligibility_status,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse.create(
            items=[self._to_eligibility_out(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def list_eligible_staff_for_subject(
        self,
        db: Session,
        subject_id: uuid.UUID,
    ) -> list[StaffEligibilityOut]:
        if self.subject_repo.get_by_id(db, subject_id) is None:
            raise NotFoundError("Subject not found.")
        items, _ = self.repo.list_eligibilities(
            db, subject_id=subject_id, page=1, page_size=100
        )
        return [self._to_eligibility_out(item) for item in items]

    def assign_eligibility(
        self,
        db: Session,
        payload: StaffEligibilityCreate,
        actor: User,
    ) -> StaffEligibilityOut:
        staff = self.staff_repo.get_by_id(db, payload.staff_id)
        if staff is None:
            raise NotFoundError("Faculty member not found.")
        if not staff.is_active:
            raise BadRequestError("Cannot assign subject eligibility to an inactive staff member.")

        subject = self.subject_repo.get_by_id(db, payload.subject_id)
        if subject is None:
            raise NotFoundError("Subject not found.")
        if not subject.is_active:
            raise BadRequestError("Cannot assign an inactive subject for eligibility.")

        if staff.department_id != subject.department_id:
            raise BadRequestError(
                f"Department mismatch: staff belongs to '{staff.department.code}' while subject belongs to '{subject.department.code}'."
            )

        if self.repo.get_eligibility_by_pair(db, staff.id, subject.id) is not None:
            raise ConflictError(
                f"'{staff.full_name}' is already mapped to subject '{subject.code}'."
            )

        mapping = StaffSubjectEligibility(
            staff_id=staff.id,
            subject_id=subject.id,
            subject_code=subject.code,
            subject_name=subject.name,
            semester_number=subject.semester.number if subject.semester else None,
            eligibility_status=payload.eligibility_status,
            qualification_basis=(
                payload.qualification_basis.strip()
                if payload.qualification_basis
                else None
            ),
            hod_verified=payload.hod_verified,
            verified_by_user_id=actor.id if payload.hod_verified else None,
            verified_at=datetime.now(UTC) if payload.hod_verified else None,
        )
        db.add(mapping)
        db.flush()

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STAFF_ELIGIBILITY_ASSIGNED",
            entity_type="staff_subject_eligibility",
            entity_id=str(mapping.id),
            summary=(
                f"Assigned subject {subject.code} to {staff.staff_id} ({staff.full_name})"
                + (" [HOD Verified]" if payload.hod_verified else " [Pending Verification]")
            ),
            details={
                "staff_id": staff.staff_id,
                "subject_code": subject.code,
                "hod_verified": payload.hod_verified,
            },
        )
        db.commit()
        created = self.repo.get_eligibility_by_id(db, mapping.id)
        return self._to_eligibility_out(created)  # type: ignore[arg-type]

    def update_eligibility(
        self,
        db: Session,
        eligibility_id: uuid.UUID,
        payload: StaffEligibilityUpdate,
        actor: User,
    ) -> StaffEligibilityOut:
        mapping = self.repo.get_eligibility_by_id(db, eligibility_id)
        if mapping is None:
            raise NotFoundError("Eligibility mapping not found.")

        updates = payload.model_dump(exclude_unset=True)
        if "eligibility_status" in updates and updates["eligibility_status"] is not None:
            mapping.eligibility_status = updates["eligibility_status"]

        if "qualification_basis" in updates:
            val = updates["qualification_basis"]
            mapping.qualification_basis = val.strip() if isinstance(val, str) else val

        action = "STAFF_ELIGIBILITY_UPDATED"
        if "hod_verified" in updates and updates["hod_verified"] is not None:
            if updates["hod_verified"] and not mapping.hod_verified:
                mapping.hod_verified = True
                mapping.verified_by_user_id = actor.id
                mapping.verified_at = datetime.now(UTC)
                action = "STAFF_ELIGIBILITY_VERIFIED"
            elif not updates["hod_verified"] and mapping.hod_verified:
                mapping.hod_verified = False
                mapping.verified_by_user_id = None
                mapping.verified_at = None
                action = "STAFF_ELIGIBILITY_UNVERIFIED"

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action=action,
            entity_type="staff_subject_eligibility",
            entity_id=str(mapping.id),
            summary=(
                f"Updated eligibility for {mapping.staff.staff_id} on {mapping.subject_code} "
                f"(verified={mapping.hod_verified}, status={mapping.eligibility_status})"
            ),
            details={"updated_fields": list(updates.keys()), "hod_verified": mapping.hod_verified},
        )
        db.commit()
        updated = self.repo.get_eligibility_by_id(db, mapping.id)
        return self._to_eligibility_out(updated)  # type: ignore[arg-type]

    def delete_eligibility(
        self,
        db: Session,
        eligibility_id: uuid.UUID,
        actor: User,
    ) -> None:
        mapping = self.repo.get_eligibility_by_id(db, eligibility_id)
        if mapping is None:
            raise NotFoundError("Eligibility mapping not found.")

        summary = f"Removed eligibility {mapping.subject_code} from {mapping.staff.staff_id} ({mapping.staff.full_name})"
        db.delete(mapping)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STAFF_ELIGIBILITY_REMOVED",
            entity_type="staff_subject_eligibility",
            entity_id=str(eligibility_id),
            summary=summary,
        )
        db.commit()

    # Workload Configuration
    def get_workload_config(
        self, db: Session, staff_pk: uuid.UUID
    ) -> StaffWorkloadConfigOut:
        staff = self.staff_repo.get_by_id(db, staff_pk)
        if staff is None:
            raise NotFoundError("Faculty profile not found.")
        cfg = self.repo.get_workload_config(db, staff.id)
        if cfg is None:
            return StaffWorkloadConfigOut(
                id=None,
                staff_id=staff.id,
                staff_code=staff.staff_id,
                staff_name=staff.full_name,
                max_weekly_hours=staff.max_weekly_workload,
                min_weekly_hours=None,
                max_consecutive_periods=None,
                preferred_working_days=[1, 2, 3, 4, 5, 6],
                is_active=True,
            )
        return StaffWorkloadConfigOut(
            id=cfg.id,
            staff_id=staff.id,
            staff_code=staff.staff_id,
            staff_name=staff.full_name,
            max_weekly_hours=cfg.max_weekly_hours,
            min_weekly_hours=cfg.min_weekly_hours,
            max_consecutive_periods=cfg.max_consecutive_periods,
            preferred_working_days=cfg.preferred_working_days,
            is_active=cfg.is_active,
            created_at=cfg.created_at,
            updated_at=cfg.updated_at,
        )

    def upsert_workload_config(
        self,
        db: Session,
        staff_pk: uuid.UUID,
        payload: StaffWorkloadConfigUpsert,
        actor: User,
    ) -> StaffWorkloadConfigOut:
        staff = self.staff_repo.get_by_id(db, staff_pk)
        if staff is None:
            raise NotFoundError("Faculty profile not found.")

        cfg = self.repo.get_workload_config(db, staff.id)
        if cfg is None:
            cfg = StaffWorkloadConfiguration(
                staff_id=staff.id,
                max_weekly_hours=payload.max_weekly_hours,
                min_weekly_hours=payload.min_weekly_hours,
                max_consecutive_periods=payload.max_consecutive_periods,
                preferred_working_days=payload.preferred_working_days,
                is_active=payload.is_active,
            )
            db.add(cfg)
        else:
            cfg.max_weekly_hours = payload.max_weekly_hours
            cfg.min_weekly_hours = payload.min_weekly_hours
            cfg.max_consecutive_periods = payload.max_consecutive_periods
            cfg.preferred_working_days = payload.preferred_working_days
            cfg.is_active = payload.is_active

        # Keep Phase 1 Staff.max_weekly_workload synced
        staff.max_weekly_workload = payload.max_weekly_hours

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STAFF_WORKLOAD_UPDATED",
            entity_type="staff_workload_configuration",
            entity_id=str(staff.id),
            summary=f"Updated workload config for {staff.staff_id} (max {payload.max_weekly_hours} hrs/week)",
            details={
                "staff_id": staff.staff_id,
                "max_weekly_hours": payload.max_weekly_hours,
                "min_weekly_hours": payload.min_weekly_hours,
            },
        )
        db.commit()
        return self.get_workload_config(db, staff.id)
