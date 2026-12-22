import uuid
from datetime import time

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.schedule_config import (
    BreakConfiguration,
    BreakType,
    PeriodConfiguration,
    PeriodType,
    WorkingDay,
)
from app.models.user import User
from app.repositories.academic_year_repo import AcademicYearRepository
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.schedule_config_repo import ScheduleConfigRepository
from app.schemas.schedule_config import (
    AcademicConfigPreviewResponse,
    AcademicConfigResponse,
    AcademicConfigSaveRequest,
    BreakConfigOut,
    PeriodConfigOut,
    PreviewSlotOut,
    WorkingDayConfigOut,
    WorkingDayPreviewOut,
)

DEFAULT_DAY_NAMES = [
    (1, "Monday"),
    (2, "Tuesday"),
    (3, "Wednesday"),
    (4, "Thursday"),
    (5, "Friday"),
    (6, "Saturday"),
]


def _default_periods() -> list[PeriodConfigOut]:
    slots = [
        (1, time(9, 0), time(9, 50), 50),
        (2, time(9, 50), time(10, 40), 50),
        (3, time(10, 50), time(11, 40), 50),
        (4, time(11, 40), time(12, 30), 50),
        (5, time(13, 15), time(14, 5), 50),
        (6, time(14, 5), time(14, 55), 50),
        (7, time(15, 5), time(15, 55), 50),
        (8, time(15, 55), time(16, 45), 50),
    ]
    return [
        PeriodConfigOut(
            period_number=num,
            start_time=st,
            end_time=et,
            duration_minutes=dur,
            period_type=PeriodType.TEACHING,
            is_active=True,
        )
        for num, st, et, dur in slots
    ]


def _default_breaks() -> list[BreakConfigOut]:
    return [
        BreakConfigOut(
            name="Morning Tea Break",
            break_type=BreakType.TEA_BREAK,
            after_period_number=2,
            start_time=time(10, 40),
            end_time=time(10, 50),
            duration_minutes=10,
            is_active=True,
        ),
        BreakConfigOut(
            name="Lunch Break",
            break_type=BreakType.LUNCH_BREAK,
            after_period_number=4,
            start_time=time(12, 30),
            end_time=time(13, 15),
            duration_minutes=45,
            is_active=True,
        ),
        BreakConfigOut(
            name="Afternoon Tea Break",
            break_type=BreakType.TEA_BREAK,
            after_period_number=6,
            start_time=time(14, 55),
            end_time=time(15, 5),
            duration_minutes=10,
            is_active=True,
        ),
    ]


class ScheduleConfigService:
    def __init__(self) -> None:
        self.repo = ScheduleConfigRepository()
        self.ay_repo = AcademicYearRepository()
        self.audit_repo = AuditLogRepository()

    def _resolve_scope(
        self,
        db: Session,
        academic_year_id: uuid.UUID | None,
        semester_id: uuid.UUID | None,
    ):
        if academic_year_id is None:
            ay = self.ay_repo.get_active(db)
            if ay is None:
                all_years = self.ay_repo.list_all(db)
                ay = all_years[0] if all_years else None
            if ay is None:
                raise NotFoundError(
                    "No academic year found. Create an academic year before configuring working days."
                )
        else:
            ay = self.ay_repo.get_by_id(db, academic_year_id)
            if ay is None:
                raise NotFoundError("Academic year not found.")

        sem = None
        if semester_id is not None:
            sem = self.ay_repo.get_semester_by_id(db, semester_id)
            if sem is None or sem.academic_year_id != ay.id:
                raise BadRequestError("Semester does not belong to the selected academic year.")
        return ay, sem

    def get_config(
        self,
        db: Session,
        academic_year_id: uuid.UUID | None = None,
        semester_id: uuid.UUID | None = None,
    ) -> AcademicConfigResponse:
        ay, sem = self._resolve_scope(db, academic_year_id, semester_id)
        days = self.repo.list_working_days(
            db, academic_year_id=ay.id, semester_id=sem.id if sem else None
        )

        # Fallback to academic-year-level config if semester-specific doesn't exist yet
        if not days and sem is not None:
            days = self.repo.list_working_days(db, academic_year_id=ay.id, semester_id=None)

        if not days:
            default_days = [
                WorkingDayConfigOut(
                    day_of_week=dow,
                    day_name=name,
                    is_working=True,
                    periods=_default_periods(),
                    breaks=_default_breaks(),
                )
                for dow, name in DEFAULT_DAY_NAMES
            ]
            return AcademicConfigResponse(
                academic_year_id=ay.id,
                academic_year_name=ay.name,
                semester_id=sem.id if sem else None,
                semester_name=sem.name if sem else None,
                is_configured=False,
                working_days=default_days,
            )

        return AcademicConfigResponse(
            academic_year_id=ay.id,
            academic_year_name=ay.name,
            semester_id=sem.id if sem else None,
            semester_name=sem.name if sem else None,
            is_configured=True,
            working_days=[
                WorkingDayConfigOut(
                    id=d.id,
                    day_of_week=d.day_of_week,
                    day_name=d.day_name,
                    is_working=d.is_working,
                    periods=[
                        PeriodConfigOut(
                            id=p.id,
                            period_number=p.period_number,
                            start_time=p.start_time,
                            end_time=p.end_time,
                            duration_minutes=p.duration_minutes,
                            period_type=p.period_type,
                            is_active=p.is_active,
                        )
                        for p in d.periods
                    ],
                    breaks=[
                        BreakConfigOut(
                            id=b.id,
                            name=b.name,
                            break_type=b.break_type,
                            after_period_number=b.after_period_number,
                            start_time=b.start_time,
                            end_time=b.end_time,
                            duration_minutes=b.duration_minutes,
                            is_active=b.is_active,
                        )
                        for b in d.breaks
                    ],
                )
                for d in days
            ],
        )

    def _validate_day_schedule(self, day_input) -> None:
        if not day_input.is_working:
            return

        seen_nums: set[int] = set()
        for p in day_input.periods:
            if p.period_number in seen_nums:
                raise BadRequestError(
                    f"{day_input.day_name}: duplicate period number {p.period_number}."
                )
            seen_nums.add(p.period_number)

        sorted_periods = sorted(day_input.periods, key=lambda x: x.period_number)
        active_periods = [p for p in sorted_periods if p.is_active]

        for idx in range(1, len(active_periods)):
            prev = active_periods[idx - 1]
            curr = active_periods[idx]
            if curr.start_time < prev.end_time:
                raise BadRequestError(
                    f"{day_input.day_name}: Period {curr.period_number} ({curr.start_time}-{curr.end_time}) "
                    f"overlaps or starts before Period {prev.period_number} ends ({prev.end_time})."
                )

        active_breaks = sorted(
            [b for b in day_input.breaks if b.is_active],
            key=lambda x: x.start_time,
        )
        for brk in active_breaks:
            if brk.after_period_number not in seen_nums and len(day_input.periods) > 0:
                raise BadRequestError(
                    f"{day_input.day_name}: Break '{brk.name}' references missing period {brk.after_period_number}."
                )
            for p in active_periods:
                if p.start_time < brk.end_time and brk.start_time < p.end_time:
                    raise BadRequestError(
                        f"{day_input.day_name}: Break '{brk.name}' ({brk.start_time}-{brk.end_time}) "
                        f"overlaps with Period {p.period_number} ({p.start_time}-{p.end_time})."
                    )

        for idx in range(1, len(active_breaks)):
            prev_b = active_breaks[idx - 1]
            curr_b = active_breaks[idx]
            if curr_b.start_time < prev_b.end_time:
                raise BadRequestError(
                    f"{day_input.day_name}: Break '{curr_b.name}' overlaps with '{prev_b.name}'."
                )

    def save_config(
        self,
        db: Session,
        payload: AcademicConfigSaveRequest,
        actor: User,
    ) -> AcademicConfigResponse:
        ay, sem = self._resolve_scope(db, payload.academic_year_id, payload.semester_id)

        seen_days: set[int] = set()
        for day_in in payload.working_days:
            if day_in.day_of_week in seen_days:
                raise BadRequestError(f"Duplicate day_of_week {day_in.day_of_week} in request.")
            seen_days.add(day_in.day_of_week)
            self._validate_day_schedule(day_in)

        self.repo.delete_scope(
            db, academic_year_id=ay.id, semester_id=sem.id if sem else None
        )

        for day_in in sorted(payload.working_days, key=lambda d: d.day_of_week):
            wd = WorkingDay(
                academic_year_id=ay.id,
                semester_id=sem.id if sem else None,
                day_of_week=day_in.day_of_week,
                day_name=day_in.day_name.strip(),
                is_working=day_in.is_working,
            )
            db.add(wd)
            db.flush()

            for p in sorted(day_in.periods, key=lambda x: x.period_number):
                db.add(
                    PeriodConfiguration(
                        academic_year_id=ay.id,
                        semester_id=sem.id if sem else None,
                        working_day_id=wd.id,
                        period_number=p.period_number,
                        start_time=p.start_time,
                        end_time=p.end_time,
                        duration_minutes=p.duration_minutes or 50,
                        period_type=p.period_type,
                        is_active=p.is_active,
                    )
                )

            for b in sorted(day_in.breaks, key=lambda x: x.start_time):
                db.add(
                    BreakConfiguration(
                        academic_year_id=ay.id,
                        semester_id=sem.id if sem else None,
                        working_day_id=wd.id,
                        name=b.name.strip(),
                        break_type=b.break_type,
                        after_period_number=b.after_period_number,
                        start_time=b.start_time,
                        end_time=b.end_time,
                        duration_minutes=b.duration_minutes or 10,
                        is_active=b.is_active,
                    )
                )

        scope_label = f"{ay.name}" + (f" / {sem.name}" if sem else "")
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="ACADEMIC_CONFIG_UPDATED",
            entity_type="working_day_config",
            entity_id=str(sem.id if sem else ay.id),
            summary=f"Updated working days, periods, and breaks for {scope_label}",
            details={
                "academic_year": ay.name,
                "semester": sem.name if sem else None,
                "working_days_count": sum(1 for d in payload.working_days if d.is_working),
            },
        )
        db.commit()
        return self.get_config(db, academic_year_id=ay.id, semester_id=sem.id if sem else None)

    def get_preview(
        self,
        db: Session,
        academic_year_id: uuid.UUID | None = None,
        semester_id: uuid.UUID | None = None,
    ) -> AcademicConfigPreviewResponse:
        config = self.get_config(db, academic_year_id=academic_year_id, semester_id=semester_id)

        preview_days: list[WorkingDayPreviewOut] = []
        total_weekly_minutes = 0
        active_day_count = 0
        teaching_periods_ref = 0
        teaching_minutes_ref = 0

        for day in config.working_days:
            slots: list[PreviewSlotOut] = []
            day_periods = [p for p in day.periods if p.is_active] if day.is_working else []
            day_breaks = [b for b in day.breaks if b.is_active] if day.is_working else []

            for p in day_periods:
                slots.append(
                    PreviewSlotOut(
                        slot_kind="PERIOD",
                        label=f"Period {p.period_number}",
                        period_number=p.period_number,
                        period_type=p.period_type,
                        start_time=p.start_time,
                        end_time=p.end_time,
                        duration_minutes=p.duration_minutes,
                    )
                )
            for b in day_breaks:
                slots.append(
                    PreviewSlotOut(
                        slot_kind="BREAK",
                        label=b.name,
                        break_type=b.break_type,
                        start_time=b.start_time,
                        end_time=b.end_time,
                        duration_minutes=b.duration_minutes,
                    )
                )
            slots.sort(key=lambda s: (s.start_time, 0 if s.slot_kind == "PERIOD" else 1))

            day_teaching_mins = sum(
                p.duration_minutes
                for p in day_periods
                if p.period_type in (PeriodType.TEACHING, PeriodType.LAB)
            )
            day_teaching_periods = sum(
                1
                for p in day_periods
                if p.period_type in (PeriodType.TEACHING, PeriodType.LAB)
            )
            if day.is_working:
                active_day_count += 1
                total_weekly_minutes += day_teaching_mins
                if teaching_periods_ref == 0:
                    teaching_periods_ref = day_teaching_periods
                    teaching_minutes_ref = day_teaching_mins

            preview_days.append(
                WorkingDayPreviewOut(
                    day_of_week=day.day_of_week,
                    day_name=day.day_name,
                    is_working=day.is_working,
                    teaching_periods=day_teaching_periods,
                    teaching_minutes=day_teaching_mins,
                    teaching_hours=round(day_teaching_mins / 60.0, 2),
                    slots=slots,
                )
            )

        return AcademicConfigPreviewResponse(
            academic_year_id=config.academic_year_id,
            academic_year_name=config.academic_year_name,
            semester_id=config.semester_id,
            semester_name=config.semester_name,
            is_configured=config.is_configured,
            total_working_days=active_day_count,
            teaching_periods_per_day=teaching_periods_ref,
            total_teaching_hours_per_day=round(teaching_minutes_ref / 60.0, 2),
            total_weekly_teaching_hours=round(total_weekly_minutes / 60.0, 2),
            days=preview_days,
        )
