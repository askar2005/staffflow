import threading
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import SessionLocal
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.engine import (
    AssignedSession,
    BreakSpec,
    DayScheduleSpec,
    LockedSessionSpec,
    PeriodSpec,
    RoomSpec,
    SchedulingProblem,
    SectionSpec,
    SolverConfig,
    StaffSpec,
    SubjectSpec,
    TimetableCSPSolver,
    evaluate_timetable_score,
    validate_timetable_allocations,
)
from app.models.academic_year import AcademicYear, Semester
from app.models.department import Department
from app.models.room import RoomType
from app.models.section import Section
from app.models.staff import Staff
from app.models.student import Student
from app.models.subject import SubjectType
from app.models.timetable import (
    GenerationJobStatus,
    Timetable,
    TimetableGenerationJob,
    TimetableSession,
    TimetableSessionSection,
    TimetableStatus,
    TimetableVersion,
)
from app.models.user import User
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.timetable_repo import TimetableRepository
from app.schemas.timetable import (
    AlgorithmMetricsOut,
    AlternativeSlotOut,
    ConflictDetailOut,
    ConflictReportOut,
    ConflictSummaryCount,
    GenerationJobOut,
    GridBreakRowOut,
    GridDayColumnOut,
    GridPeriodRowOut,
    ReadinessCheckOut,
    ReadinessCheckRequest,
    ReadinessIssueOut,
    RoomTimetableViewOut,
    ScoreBreakdownOut,
    SessionSectionRef,
    SessionSwapRequest,
    SessionUpdateRequest,
    StaffTimetableViewOut,
    StaffWorkloadSummaryOut,
    TimetableDetailOut,
    TimetableGenerateRequest,
    TimetableGridResponse,
    TimetableSessionOut,
    TimetableSummaryOut,
    TimetableVersionOut,
)


def _fmt_time(val: Any) -> str:
    return val.strftime("%H:%M") if hasattr(val, "strftime") else str(val)


class TimetableService:
    def __init__(self, session_factory: sessionmaker[Session] | None = None) -> None:
        self.repo = TimetableRepository()
        self.audit_repo = AuditLogRepository()
        self.session_factory = session_factory or SessionLocal

    # ------------------------------------------------------------------
    # Problem loading & mapping helpers
    # ------------------------------------------------------------------

    def _validate_ay_sem(
        self,
        db: Session,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
    ) -> tuple[AcademicYear, Semester]:
        ay = db.get(AcademicYear, academic_year_id)
        if ay is None:
            raise NotFoundError("Academic year not found.")
        sem = db.get(Semester, semester_id)
        if sem is None or sem.academic_year_id != ay.id:
            raise BadRequestError("Semester does not belong to the selected academic year.")
        return ay, sem

    def _build_problem_context(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
        section_ids: list[uuid.UUID],
        locked_orm_sessions: list[TimetableSession] | None = None,
    ) -> tuple[
        SchedulingProblem,
        dict[str, Any],
    ]:
        ay, sem = self._validate_ay_sem(db, academic_year_id, semester_id)
        sections_orm = self.repo.load_sections_by_ids(db, section_ids)
        if not sections_orm:
            raise BadRequestError("No active sections found for the provided section IDs.")

        working_days_orm = self.repo.load_working_days(
            db, academic_year_id=ay.id, semester_id=sem.id
        )
        dept_ids = list({s.department_id for s in sections_orm})
        years = list({s.year_of_study for s in sections_orm})
        subjects_orm = self.repo.load_subjects_for_context(
            db,
            academic_year_id=ay.id,
            semester_id=sem.id,
            department_ids=dept_ids,
            years_of_study=years,
        )
        staff_orm = self.repo.load_active_staff(db)
        rooms_orm = self.repo.load_active_rooms(db)

        days_spec: list[DayScheduleSpec] = []
        for wd in working_days_orm:
            periods = [
                PeriodSpec(
                    period_number=p.period_number,
                    start_time=_fmt_time(p.start_time),
                    end_time=_fmt_time(p.end_time),
                    duration_minutes=p.duration_minutes,
                    period_type=p.period_type.value,
                )
                for p in wd.periods
                if p.is_active
            ]
            breaks = [
                BreakSpec(
                    name=b.name,
                    break_type=b.break_type.value,
                    after_period_number=b.after_period_number,
                    start_time=_fmt_time(b.start_time),
                    end_time=_fmt_time(b.end_time),
                    duration_minutes=b.duration_minutes,
                )
                for b in wd.breaks
                if b.is_active
            ]
            days_spec.append(
                DayScheduleSpec(
                    day_of_week=wd.day_of_week,
                    day_name=wd.day_name,
                    is_working=wd.is_working,
                    periods=periods,
                    breaks=breaks,
                )
            )

        sections_spec = [
            SectionSpec(
                id=str(s.id),
                department_id=str(s.department_id),
                department_code=s.department.code if s.department else "",
                year_of_study=s.year_of_study,
                name=s.name,
                student_strength=s.student_strength,
                max_capacity=s.max_capacity,
            )
            for s in sections_orm
        ]

        subjects_by_code = {sub.code.upper(): sub for sub in subjects_orm}
        subjects_spec: list[SubjectSpec] = []
        for sub in subjects_orm:
            lab_cfg = sub.lab_configuration
            subjects_spec.append(
                SubjectSpec(
                    id=str(sub.id),
                    department_id=str(sub.department_id),
                    year_of_study=sub.year_of_study,
                    code=sub.code,
                    name=sub.name,
                    subject_type=sub.subject_type.value,
                    weekly_theory_hours=sub.weekly_theory_hours,
                    weekly_practical_hours=sub.weekly_practical_hours,
                    required_room_type=sub.required_room_type.value,
                    is_active=sub.is_active,
                    consecutive_periods=lab_cfg.consecutive_periods if lab_cfg else 1,
                    required_lab_type=lab_cfg.required_lab_type.value if lab_cfg else None,
                    required_lab_capacity=lab_cfg.required_lab_capacity if lab_cfg else 0,
                    allow_combined_sections=lab_cfg.allow_combined_sections if lab_cfg else False,
                    min_combined_sections=lab_cfg.min_combined_sections if lab_cfg else None,
                    max_combined_sections=lab_cfg.max_combined_sections if lab_cfg else None,
                )
            )

        staff_spec: list[StaffSpec] = []
        for st in staff_orm:
            verified_ids: set[str] = set()
            for elig in st.subject_eligibilities:
                if not elig.hod_verified or elig.eligibility_status != "ELIGIBLE":
                    continue
                if elig.subject_id is not None:
                    verified_ids.add(str(elig.subject_id))
                elif elig.subject_code:
                    matched = subjects_by_code.get(elig.subject_code.upper())
                    if matched is not None:
                        verified_ids.add(str(matched.id))

            wl = st.workload_config
            max_hrs = wl.max_weekly_hours if wl and wl.is_active else st.max_weekly_workload
            min_hrs = wl.min_weekly_hours if wl and wl.is_active else None
            max_consec = wl.max_consecutive_periods if wl and wl.is_active else None
            pref_days = (
                tuple(int(d) for d in wl.preferred_working_days)
                if wl and wl.is_active and wl.preferred_working_days
                else (1, 2, 3, 4, 5, 6)
            )
            staff_spec.append(
                StaffSpec(
                    id=str(st.id),
                    staff_code=st.staff_id,
                    full_name=st.full_name,
                    department_id=str(st.department_id),
                    is_active=st.is_active,
                    max_weekly_hours=max_hrs,
                    min_weekly_hours=min_hrs,
                    max_consecutive_periods=max_consec,
                    preferred_working_days=pref_days,
                    verified_subject_ids=frozenset(verified_ids),
                )
            )

        rooms_spec: list[RoomSpec] = []
        for rm in rooms_orm:
            eff_cap = rm.capacity
            if rm.room_type != RoomType.CLASSROOM and rm.laboratory_details:
                eff_cap = max(rm.capacity, rm.laboratory_details.max_student_capacity)
            rooms_spec.append(
                RoomSpec(
                    id=str(rm.id),
                    code=rm.code,
                    name=rm.name,
                    room_type=rm.room_type.value,
                    capacity=eff_cap,
                    is_active=rm.is_active,
                )
            )

        locked_specs: list[LockedSessionSpec] = []
        valid_sec_ids = {s.id for s in sections_spec}
        if locked_orm_sessions:
            for ls in locked_orm_sessions:
                if not ls.is_locked:
                    continue
                linked_secs = tuple(
                    str(link.section_id)
                    for link in ls.section_links
                    if str(link.section_id) in valid_sec_ids
                )
                if not linked_secs:
                    continue
                locked_specs.append(
                    LockedSessionSpec(
                        session_id=str(ls.id),
                        subject_id=str(ls.subject_id),
                        staff_id=str(ls.staff_id),
                        room_id=str(ls.room_id),
                        section_ids=linked_secs,
                        day_of_week=ls.day_of_week,
                        day_name=ls.day_name,
                        start_period_number=ls.start_period_number,
                        duration_periods=ls.duration_periods,
                        session_type=ls.session_type,
                        is_combined_lab=ls.is_combined_lab,
                    )
                )

        problem = SchedulingProblem(
            days=days_spec,
            sections=sections_spec,
            subjects=subjects_spec,
            staff=staff_spec,
            rooms=rooms_spec,
            locked_sessions=locked_specs,
        )
        orm_maps = {
            "ay": ay,
            "sem": sem,
            "sections": {str(s.id): s for s in sections_orm},
            "subjects": {str(s.id): s for s in subjects_orm},
            "staff": {str(s.id): s for s in staff_orm},
            "rooms": {str(r.id): r for r in rooms_orm},
        }
        return problem, orm_maps

    # ------------------------------------------------------------------
    # Readiness Checker
    # ------------------------------------------------------------------

    def check_readiness(
        self,
        db: Session,
        payload: ReadinessCheckRequest,
    ) -> ReadinessCheckOut:
        problem, _ = self._build_problem_context(
            db,
            academic_year_id=payload.academic_year_id,
            semester_id=payload.semester_id,
            section_ids=payload.section_ids,
        )
        issues: list[ReadinessIssueOut] = []

        working_days = [d for d in problem.days if d.is_working]
        total_teaching_periods = sum(len(d.active_period_numbers) for d in working_days)
        if not working_days or total_teaching_periods == 0:
            issues.append(
                ReadinessIssueOut(
                    severity="ERROR",
                    code="NO_WORKING_SCHEDULE",
                    message="No active working days or teaching periods are configured for this academic year/semester.",
                    suggestion="Configure working days and periods in Working Days & Periods.",
                )
            )

        if not problem.subjects:
            issues.append(
                ReadinessIssueOut(
                    severity="ERROR",
                    code="NO_SUBJECTS",
                    message="No active subjects found matching the selected sections' departments and years.",
                    suggestion="Add theory/practical subjects for this semester and year of study.",
                )
            )

        classrooms = [r for r in problem.rooms if r.room_type == "CLASSROOM" and r.is_active]
        labs = [r for r in problem.rooms if r.room_type != "CLASSROOM" and r.is_active]

        eligible_staff_ids_seen: set[str] = set()
        total_required_periods = 0

        for sec in problem.sections:
            sec_required = 0
            for subj in problem.subjects:
                if subj.department_id != sec.department_id or subj.year_of_study != sec.year_of_study:
                    continue
                sec_required += subj.weekly_theory_hours + subj.weekly_practical_hours
            total_required_periods += sec_required
            if total_teaching_periods > 0 and sec_required > total_teaching_periods:
                issues.append(
                    ReadinessIssueOut(
                        severity="ERROR",
                        code="SECTION_OVERLOADED",
                        message=f"Section {sec.department_code} Y{sec.year_of_study}-{sec.name} requires {sec_required} periods/week, exceeding {total_teaching_periods} available periods.",
                        suggestion="Add working periods or reduce subject weekly hours.",
                    )
                )

        # Subject-level checks
        for subj in problem.subjects:
            matching_secs = [
                s
                for s in problem.sections
                if s.department_id == subj.department_id and s.year_of_study == subj.year_of_study
            ]
            if not matching_secs:
                continue

            eligible = [st for st in problem.staff if subj.id in st.verified_subject_ids]
            if not eligible:
                issues.append(
                    ReadinessIssueOut(
                        severity="ERROR",
                        code="MISSING_VERIFIED_STAFF",
                        message=f"Subject {subj.code} ({subj.name}) has no HOD-verified eligible active faculty.",
                        suggestion="Verify at least one faculty member in Staff Qualifications & Eligibility.",
                    )
                )
            else:
                for st in eligible:
                    eligible_staff_ids_seen.add(st.id)

            if subj.weekly_theory_hours > 0:
                max_strength = max(s.student_strength for s in matching_secs)
                ok_rooms = [r for r in classrooms if r.capacity >= max_strength]
                if not ok_rooms:
                    issues.append(
                        ReadinessIssueOut(
                            severity="ERROR",
                            code="NO_COMPATIBLE_CLASSROOM",
                            message=f"Subject {subj.code} needs a classroom with capacity >= {max_strength}, none found.",
                            suggestion="Add or resize a classroom in Classrooms management.",
                        )
                    )

            if subj.weekly_practical_hours > 0:
                lab_type = subj.required_lab_type or "COMPUTER_LAB"
                cap_needed = max(
                    subj.required_lab_capacity,
                    max(s.student_strength for s in matching_secs),
                )
                ok_labs = [
                    r for r in labs if r.room_type == lab_type and r.capacity >= cap_needed
                ]
                if not ok_labs:
                    issues.append(
                        ReadinessIssueOut(
                            severity="ERROR",
                            code="NO_COMPATIBLE_LAB",
                            message=f"Practical {subj.code} needs {lab_type} with capacity >= {cap_needed}, none found.",
                            suggestion="Configure a matching laboratory in Laboratories management.",
                        )
                    )
                has_contig = any(
                    d.is_working
                    and any(
                        d.is_contiguous_block_valid(p, subj.consecutive_periods)
                        for p in d.active_period_numbers
                    )
                    for d in problem.days
                )
                if not has_contig:
                    issues.append(
                        ReadinessIssueOut(
                            severity="ERROR",
                            code="NO_CONTIGUOUS_LAB_BLOCK",
                            message=f"Practical {subj.code} needs {subj.consecutive_periods} consecutive periods without crossing a break, none exist in working-day config.",
                            suggestion="Adjust breaks or consecutive periods in Academic Config / Subjects.",
                        )
                    )

        total_staff_capacity = sum(
            st.max_weekly_hours for st in problem.staff if st.id in eligible_staff_ids_seen
        )
        if total_required_periods > 0 and total_staff_capacity < total_required_periods:
            issues.append(
                ReadinessIssueOut(
                    severity="WARNING",
                    code="TIGHT_FACULTY_CAPACITY",
                    message=f"Total required hours ({total_required_periods}) may exceed verified faculty weekly max capacity ({total_staff_capacity}); combined labs reduce physical hours.",
                    suggestion="Verify additional faculty or review workload caps if solver reports infeasibility.",
                )
            )

        has_error = any(i.severity == "ERROR" for i in issues)
        return ReadinessCheckOut(
            is_ready=not has_error,
            working_days_count=len(working_days),
            total_teaching_periods_per_week=total_teaching_periods,
            sections_count=len(problem.sections),
            subjects_count=len(problem.subjects),
            eligible_staff_count=len(eligible_staff_ids_seen),
            classrooms_count=len(classrooms),
            labs_count=len(labs),
            total_required_periods=total_required_periods,
            issues=issues,
        )

    # ------------------------------------------------------------------
    # Timetable Generation (Background / Sync Job)
    # ------------------------------------------------------------------

    def start_generation_job(
        self,
        db: Session,
        payload: TimetableGenerateRequest,
        *,
        actor: User,
        run_sync: bool = False,
    ) -> GenerationJobOut:
        self._validate_ay_sem(db, payload.academic_year_id, payload.semester_id)
        sections_orm = self.repo.load_sections_by_ids(db, payload.section_ids)
        if not sections_orm:
            raise BadRequestError("No active sections found for the selected section IDs.")

        if payload.source_timetable_id is not None:
            src = self.repo.get_by_id(db, payload.source_timetable_id)
            if src is None:
                raise NotFoundError("Source timetable not found.")

        job = TimetableGenerationJob(
            academic_year_id=payload.academic_year_id,
            semester_id=payload.semester_id,
            section_ids=[str(s.id) for s in sections_orm],
            status=GenerationJobStatus.PENDING,
            progress_percent=5,
            current_stage="Queued for CSP timetable generation",
            parameters=payload.model_dump(mode="json"),
            created_by_user_id=actor.id,
        )
        db.add(job)
        db.flush()

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="TIMETABLE_GENERATION_QUEUED",
            entity_type="timetable_generation_jobs",
            entity_id=str(job.id),
            summary=f"Queued timetable generation '{payload.name}' for {len(sections_orm)} section(s)",
        )
        db.commit()
        db.refresh(job)

        if run_sync:
            self._execute_job_on_session(db, job.id, actor_user_id=actor.id)
            db.refresh(job)
        else:
            thread = threading.Thread(
                target=self._run_job_thread,
                args=(job.id, actor.id),
                daemon=True,
            )
            thread.start()

        return GenerationJobOut.model_validate(job)

    def _run_job_thread(self, job_id: uuid.UUID, actor_user_id: uuid.UUID) -> None:
        db = self.session_factory()
        try:
            self._execute_job_on_session(db, job_id, actor_user_id=actor_user_id)
        finally:
            db.close()

    def _execute_job_on_session(
        self,
        db: Session,
        job_id: uuid.UUID,
        *,
        actor_user_id: uuid.UUID,
    ) -> None:
        job = db.get(TimetableGenerationJob, job_id)
        if job is None:
            return
        try:
            job.status = GenerationJobStatus.RUNNING
            job.started_at = datetime.now(timezone.utc)
            job.progress_percent = 15
            job.current_stage = "Loading academic structure, faculty & rooms"
            db.commit()

            params = job.parameters
            req = TimetableGenerateRequest(**params)

            locked_orm: list[TimetableSession] = []
            if req.preserve_locked_sessions and req.source_timetable_id is not None:
                src_tt = self.repo.get_by_id(db, req.source_timetable_id)
                if src_tt is not None:
                    locked_orm = [s for s in src_tt.sessions if s.is_locked]

            problem, orm_maps = self._build_problem_context(
                db,
                academic_year_id=req.academic_year_id,
                semester_id=req.semester_id,
                section_ids=req.section_ids,
                locked_orm_sessions=locked_orm,
            )

            job.progress_percent = 40
            job.current_stage = "Running CSP Backtracking, Forward Checking & Bipartite Pre-Checks"
            db.commit()

            def _is_cancelled() -> bool:
                db.expire(job)
                refreshed = db.get(TimetableGenerationJob, job_id)
                return bool(refreshed and refreshed.cancel_requested)

            config = SolverConfig(
                max_nodes=req.max_nodes,
                time_limit_seconds=req.time_limit_seconds,
                weight_workload_balance=req.weight_workload_balance,
                weight_faculty_gaps=req.weight_faculty_gaps,
                weight_section_distribution=req.weight_section_distribution,
                weight_resource_utilization=req.weight_resource_utilization,
            )
            solver = TimetableCSPSolver(config=config)
            result = solver.solve(problem, cancel_check=_is_cancelled)

            db.expire(job)
            if job.cancel_requested:
                job.status = GenerationJobStatus.CANCELLED
                job.progress_percent = 100
                job.current_stage = "Cancelled by user"
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
                return

            job.progress_percent = 75
            job.current_stage = "Running independent hard-constraint collision validator"
            db.commit()

            conflicts = validate_timetable_allocations(
                sessions=result.assignments,
                days=problem.days,
                sections=problem.sections,
                subjects=problem.subjects,
                staff_list=problem.staff,
                rooms=problem.rooms,
                check_completeness=True,
            )
            is_truly_valid = result.is_valid and len(conflicts) == 0
            final_feasibility = result.feasibility_status
            if not is_truly_valid and final_feasibility in ("FULLY_VALID", "VALID_SUBOPTIMAL"):
                final_feasibility = "INCOMPLETE" if result.unscheduled_variables else "INFEASIBLE"

            dept_id = req.department_id
            if dept_id is None:
                dept_ids = {s.department_id for s in orm_maps["sections"].values()}
                if len(dept_ids) == 1:
                    dept_id = next(iter(dept_ids))

            tt_status = TimetableStatus.GENERATED if result.assignments else TimetableStatus.DRAFT
            metrics_dict = {
                "nodes_explored": result.metrics.nodes_explored,
                "backtracks": result.metrics.backtracks,
                "constraint_rejections": result.metrics.constraint_rejections,
                "execution_ms": result.metrics.execution_ms,
                "assigned_sessions": result.metrics.assigned_sessions,
                "total_sessions": result.metrics.total_sessions,
                "locked_sessions_preserved": result.metrics.locked_sessions_preserved,
            }
            score_dict = {
                "total_score": result.score_breakdown.total_score,
                "workload_balance_score": result.score_breakdown.workload_balance_score,
                "faculty_gap_score": result.score_breakdown.faculty_gap_score,
                "section_distribution_score": result.score_breakdown.section_distribution_score,
                "resource_utilization_score": result.score_breakdown.resource_utilization_score,
            }

            timetable = Timetable(
                name=req.name,
                academic_year_id=req.academic_year_id,
                semester_id=req.semester_id,
                department_id=dept_id,
                status=tt_status,
                current_version_number=1,
                is_valid=is_truly_valid,
                feasibility_status=final_feasibility,
                optimization_score=result.score_breakdown.total_score,
                score_breakdown=score_dict,
                generation_metrics=metrics_dict,
                conflict_count=len(conflicts),
                section_ids=[str(s.id) for s in orm_maps["sections"].values()],
                created_by_user_id=actor_user_id,
            )
            db.add(timetable)
            db.flush()

            for assn in result.assignments:
                sess_row = TimetableSession(
                    timetable_id=timetable.id,
                    subject_id=uuid.UUID(assn.subject_id),
                    staff_id=uuid.UUID(assn.staff_id),
                    room_id=uuid.UUID(assn.room_id),
                    day_of_week=assn.day_of_week,
                    day_name=assn.day_name,
                    start_period_number=assn.start_period_number,
                    duration_periods=assn.duration_periods,
                    session_type=assn.session_type,
                    is_combined_lab=assn.is_combined_lab,
                    is_locked=assn.is_locked,
                    locked_by_user_id=actor_user_id if assn.is_locked else None,
                    locked_at=datetime.now(timezone.utc) if assn.is_locked else None,
                )
                db.add(sess_row)
                db.flush()
                for sec_str in assn.section_ids:
                    db.add(
                        TimetableSessionSection(
                            session_id=sess_row.id,
                            section_id=uuid.UUID(sec_str),
                        )
                    )

            db.flush()
            loaded_tt = self.repo.get_by_id(db, timetable.id)
            if loaded_tt is not None:
                snapshot = self._snapshot_timetable(loaded_tt)
                db.add(
                    TimetableVersion(
                        timetable_id=timetable.id,
                        version_number=1,
                        status=tt_status,
                        snapshot=snapshot,
                        change_summary=(
                            f"Initial CSP generation ({final_feasibility}, "
                            f"{len(result.assignments)} sessions, score {result.score_breakdown.total_score})"
                        ),
                        created_by_user_id=actor_user_id,
                    )
                )

            infeasibility_dicts = [
                {
                    "code": issue.code,
                    "subject_code": issue.subject_code,
                    "section_names": issue.section_names,
                    "reason": issue.reason,
                    "suggestion": issue.suggestion,
                }
                for issue in result.infeasibility_reasons
            ]

            job.timetable_id = timetable.id
            job.status = GenerationJobStatus.COMPLETED
            job.progress_percent = 100
            job.current_stage = f"Completed ({final_feasibility})"
            job.completed_at = datetime.now(timezone.utc)
            job.result_summary = {
                "timetable_id": str(timetable.id),
                "feasibility_status": final_feasibility,
                "is_valid": is_truly_valid,
                "conflict_count": len(conflicts),
                "metrics": metrics_dict,
                "score_breakdown": score_dict,
                "infeasibility_reasons": infeasibility_dicts,
            }

            self.audit_repo.create(
                db,
                actor_user_id=actor_user_id,
                action="TIMETABLE_GENERATED",
                entity_type="timetables",
                entity_id=str(timetable.id),
                summary=f"Generated timetable '{timetable.name}' ({final_feasibility}, score {timetable.optimization_score})",
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            err_job = db.get(TimetableGenerationJob, job_id)
            if err_job is not None:
                err_job.status = GenerationJobStatus.FAILED
                err_job.progress_percent = 100
                err_job.current_stage = "Failed during generation"
                err_job.error_message = str(exc)
                err_job.completed_at = datetime.now(timezone.utc)
                db.commit()

    def get_generation_job(self, db: Session, job_id: uuid.UUID) -> GenerationJobOut:
        job = self.repo.get_generation_job(db, job_id)
        if job is None:
            raise NotFoundError("Generation job not found.")
        return GenerationJobOut.model_validate(job)

    def cancel_generation_job(self, db: Session, job_id: uuid.UUID) -> GenerationJobOut:
        job = self.repo.get_generation_job(db, job_id)
        if job is None:
            raise NotFoundError("Generation job not found.")
        if job.status in (GenerationJobStatus.PENDING, GenerationJobStatus.RUNNING):
            job.cancel_requested = True
            job.current_stage = "Cancellation requested..."
            db.commit()
            db.refresh(job)
        return GenerationJobOut.model_validate(job)

    # ------------------------------------------------------------------
    # Retrieval & Serialization
    # ------------------------------------------------------------------

    def _to_session_out(self, s: TimetableSession) -> TimetableSessionOut:
        sec_refs = [
            SessionSectionRef(
                section_id=link.section_id,
                section_name=link.section.name if link.section else "",
                year_of_study=link.section.year_of_study if link.section else 0,
                department_code=(
                    link.section.department.code
                    if link.section and link.section.department
                    else ""
                ),
                student_strength=link.section.student_strength if link.section else 0,
            )
            for link in s.section_links
        ]
        sec_refs.sort(key=lambda x: (x.year_of_study, x.section_name))
        return TimetableSessionOut(
            id=s.id,
            timetable_id=s.timetable_id,
            subject_id=s.subject_id,
            subject_code=s.subject.code if s.subject else "",
            subject_name=s.subject.name if s.subject else "",
            subject_type=s.subject.subject_type.value if s.subject else s.session_type,
            staff_id=s.staff_id,
            staff_code=s.staff.staff_id if s.staff else "",
            staff_name=s.staff.full_name if s.staff else "",
            room_id=s.room_id,
            room_code=s.room.code if s.room else "",
            room_name=s.room.name if s.room else "",
            room_type=s.room.room_type.value if s.room else "CLASSROOM",
            room_capacity=s.room.capacity if s.room else 0,
            day_of_week=s.day_of_week,
            day_name=s.day_name,
            start_period_number=s.start_period_number,
            duration_periods=s.duration_periods,
            session_type=s.session_type,
            is_combined_lab=s.is_combined_lab,
            is_locked=s.is_locked,
            locked_at=s.locked_at,
            notes=s.notes,
            sections=sec_refs,
        )

    def _to_summary_out(self, tt: Timetable) -> TimetableSummaryOut:
        return TimetableSummaryOut(
            id=tt.id,
            name=tt.name,
            academic_year_id=tt.academic_year_id,
            academic_year_name=tt.academic_year.name if tt.academic_year else None,
            semester_id=tt.semester_id,
            semester_name=tt.semester.name if tt.semester else None,
            department_id=tt.department_id,
            status=tt.status,
            current_version_number=tt.current_version_number,
            is_valid=tt.is_valid,
            feasibility_status=tt.feasibility_status,
            optimization_score=tt.optimization_score,
            score_breakdown=(
                ScoreBreakdownOut(**tt.score_breakdown) if tt.score_breakdown else None
            ),
            generation_metrics=(
                AlgorithmMetricsOut(**tt.generation_metrics) if tt.generation_metrics else None
            ),
            conflict_count=tt.conflict_count,
            section_ids=tt.section_ids,
            approved_at=tt.approved_at,
            published_at=tt.published_at,
            created_at=tt.created_at,
            updated_at=tt.updated_at,
        )

    def list_timetables(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID | None = None,
        semester_id: uuid.UUID | None = None,
        status: TimetableStatus | None = None,
    ) -> list[TimetableSummaryOut]:
        items = self.repo.list_timetables(
            db,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            status=status,
        )
        return [self._to_summary_out(t) for t in items]

    def get_timetable_detail(self, db: Session, timetable_id: uuid.UUID) -> TimetableDetailOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        summary = self._to_summary_out(tt)
        sessions_out = [self._to_session_out(s) for s in tt.sessions]
        return TimetableDetailOut(**summary.model_dump(), sessions=sessions_out)

    # ------------------------------------------------------------------
    # Grid Views (Section, Staff, Room / Lab)
    # ------------------------------------------------------------------

    def _build_grid_headers(
        self,
        db: Session,
        tt: Timetable,
    ) -> tuple[list[GridDayColumnOut], list[GridPeriodRowOut]]:
        working_days = self.repo.load_working_days(
            db, academic_year_id=tt.academic_year_id, semester_id=tt.semester_id
        )
        day_cols = [
            GridDayColumnOut(
                day_of_week=wd.day_of_week,
                day_name=wd.day_name,
                is_working=wd.is_working,
            )
            for wd in working_days
        ]
        # Canonical period & break rows from first working day that has periods
        period_rows: list[GridPeriodRowOut] = []
        template_day = next((wd for wd in working_days if wd.is_working and wd.periods), None)
        if template_day is not None:
            breaks_by_after = {
                b.after_period_number: GridBreakRowOut(
                    name=b.name,
                    break_type=b.break_type.value,
                    after_period_number=b.after_period_number,
                    start_time=_fmt_time(b.start_time),
                    end_time=_fmt_time(b.end_time),
                    duration_minutes=b.duration_minutes,
                )
                for b in template_day.breaks
                if b.is_active
            }
            for p in sorted(template_day.periods, key=lambda x: x.period_number):
                if not p.is_active:
                    continue
                period_rows.append(
                    GridPeriodRowOut(
                        period_number=p.period_number,
                        start_time=_fmt_time(p.start_time),
                        end_time=_fmt_time(p.end_time),
                        duration_minutes=p.duration_minutes,
                        period_type=p.period_type.value,
                        break_after=breaks_by_after.get(p.period_number),
                    )
                )
        return day_cols, period_rows

    def get_section_grid(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        section_id: uuid.UUID,
    ) -> TimetableGridResponse:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        sec = db.get(Section, section_id)
        if sec is None:
            raise NotFoundError("Section not found.")
        dept = db.get(Department, sec.department_id)
        label = f"{dept.code if dept else ''} Year {sec.year_of_study} - Section {sec.name}".strip()

        day_cols, period_rows = self._build_grid_headers(db, tt)
        matching = [
            self._to_session_out(s)
            for s in tt.sessions
            if any(link.section_id == section_id for link in s.section_links)
        ]
        total_hours = sum(s.duration_periods for s in matching)
        return TimetableGridResponse(
            timetable_id=tt.id,
            timetable_name=tt.name,
            timetable_status=tt.status,
            entity_type="SECTION",
            entity_id=sec.id,
            entity_label=label,
            days=day_cols,
            periods=period_rows,
            sessions=matching,
            total_scheduled_hours=total_hours,
        )

    def _compute_staff_workload_summary(
        self,
        staff_orm: Staff,
        tt: Timetable,
        total_teaching_slots: int,
    ) -> StaffWorkloadSummaryOut:
        matching = [s for s in tt.sessions if s.staff_id == staff_orm.id]
        assigned_hours = sum(s.duration_periods for s in matching)
        wl = staff_orm.workload_config
        max_hrs = wl.max_weekly_hours if wl and wl.is_active else staff_orm.max_weekly_workload
        min_hrs = wl.min_weekly_hours if wl and wl.is_active else None
        util = round((assigned_hours / max_hrs) * 100.0, 1) if max_hrs > 0 else 0.0
        free_periods = max(0, total_teaching_slots - assigned_hours)
        return StaffWorkloadSummaryOut(
            staff_id=staff_orm.id,
            staff_code=staff_orm.staff_id,
            staff_name=staff_orm.full_name,
            department_code=staff_orm.department.code if staff_orm.department else "",
            assigned_hours=assigned_hours,
            min_weekly_hours=min_hrs,
            max_weekly_hours=max_hrs,
            free_periods_count=free_periods,
            utilization_percent=util,
            sessions_count=len(matching),
        )

    def get_staff_grid(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        staff_id: uuid.UUID,
    ) -> StaffTimetableViewOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        staff_orm = db.get(Staff, staff_id)
        if staff_orm is None:
            raise NotFoundError("Staff member not found.")

        day_cols, period_rows = self._build_grid_headers(db, tt)
        working_days = self.repo.load_working_days(
            db, academic_year_id=tt.academic_year_id, semester_id=tt.semester_id
        )
        total_teaching_slots = sum(
            len([p for p in wd.periods if p.is_active and p.period_type.value in ("TEACHING", "LAB")])
            for wd in working_days
            if wd.is_working
        )
        matching = [self._to_session_out(s) for s in tt.sessions if s.staff_id == staff_id]
        total_hours = sum(s.duration_periods for s in matching)
        grid = TimetableGridResponse(
            timetable_id=tt.id,
            timetable_name=tt.name,
            timetable_status=tt.status,
            entity_type="STAFF",
            entity_id=staff_orm.id,
            entity_label=f"{staff_orm.full_name} ({staff_orm.staff_id})",
            days=day_cols,
            periods=period_rows,
            sessions=matching,
            total_scheduled_hours=total_hours,
        )
        workload = self._compute_staff_workload_summary(staff_orm, tt, total_teaching_slots)
        return StaffTimetableViewOut(grid=grid, workload=workload)

    def list_staff_workloads(
        self,
        db: Session,
        timetable_id: uuid.UUID,
    ) -> list[StaffWorkloadSummaryOut]:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        working_days = self.repo.load_working_days(
            db, academic_year_id=tt.academic_year_id, semester_id=tt.semester_id
        )
        total_teaching_slots = sum(
            len([p for p in wd.periods if p.is_active and p.period_type.value in ("TEACHING", "LAB")])
            for wd in working_days
            if wd.is_working
        )
        staff_list = self.repo.load_active_staff(db)
        return [
            self._compute_staff_workload_summary(st, tt, total_teaching_slots)
            for st in staff_list
        ]

    def get_room_grid(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        room_id: uuid.UUID,
    ) -> RoomTimetableViewOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        rooms = self.repo.load_active_rooms(db)
        rm = next((r for r in rooms if r.id == room_id), None)
        if rm is None:
            raise NotFoundError("Room/Laboratory not found.")

        day_cols, period_rows = self._build_grid_headers(db, tt)
        working_days = self.repo.load_working_days(
            db, academic_year_id=tt.academic_year_id, semester_id=tt.semester_id
        )
        total_teaching_slots = sum(
            len([p for p in wd.periods if p.is_active and p.period_type.value in ("TEACHING", "LAB")])
            for wd in working_days
            if wd.is_working
        )
        matching = [self._to_session_out(s) for s in tt.sessions if s.room_id == room_id]
        total_hours = sum(s.duration_periods for s in matching)
        util = round((total_hours / total_teaching_slots) * 100.0, 1) if total_teaching_slots > 0 else 0.0
        eff_cap = (
            max(rm.capacity, rm.laboratory_details.max_student_capacity)
            if rm.room_type != RoomType.CLASSROOM and rm.laboratory_details
            else rm.capacity
        )
        grid = TimetableGridResponse(
            timetable_id=tt.id,
            timetable_name=tt.name,
            timetable_status=tt.status,
            entity_type="ROOM",
            entity_id=rm.id,
            entity_label=f"{rm.code} — {rm.name}",
            days=day_cols,
            periods=period_rows,
            sessions=matching,
            total_scheduled_hours=total_hours,
        )
        return RoomTimetableViewOut(
            grid=grid,
            room_code=rm.code,
            room_name=rm.name,
            room_type=rm.room_type.value,
            capacity=eff_cap,
            utilization_percent=util,
        )

    # ------------------------------------------------------------------
    # Independent Validation & Conflict Reporting
    # ------------------------------------------------------------------

    def _run_independent_validation(
        self,
        db: Session,
        tt: Timetable,
        *,
        override_sessions: list[AssignedSession] | None = None,
        check_completeness: bool = True,
    ) -> tuple[list[ConflictDetailOut], SchedulingProblem]:
        sec_uuids = [uuid.UUID(s) for s in (tt.section_ids or [])]
        if not sec_uuids:
            sec_uuids = list(
                {link.section_id for sess in tt.sessions for link in sess.section_links}
            )
        problem, _ = self._build_problem_context(
            db,
            academic_year_id=tt.academic_year_id,
            semester_id=tt.semester_id,
            section_ids=sec_uuids,
        )
        assigned = (
            override_sessions
            if override_sessions is not None
            else [
                AssignedSession(
                    var_id=str(s.id),
                    subject_id=str(s.subject_id),
                    staff_id=str(s.staff_id),
                    room_id=str(s.room_id),
                    section_ids=tuple(str(link.section_id) for link in s.section_links),
                    day_of_week=s.day_of_week,
                    day_name=s.day_name,
                    start_period_number=s.start_period_number,
                    duration_periods=s.duration_periods,
                    session_type=s.session_type,
                    is_combined_lab=s.is_combined_lab,
                    is_locked=s.is_locked,
                )
                for s in tt.sessions
            ]
        )
        raw_conflicts = validate_timetable_allocations(
            sessions=assigned,
            days=problem.days,
            sections=problem.sections,
            subjects=problem.subjects,
            staff_list=problem.staff,
            rooms=problem.rooms,
            check_completeness=check_completeness,
        )
        out = [
            ConflictDetailOut(
                conflict_type=c.conflict_type,
                day_of_week=c.day_of_week,
                day_name=c.day_name,
                period_number=c.period_number,
                subject_code=c.subject_code,
                section_names=c.section_names,
                faculty_name=c.faculty_name,
                room_code=c.room_code,
                explanation=c.explanation,
                suggested_correction=c.suggested_correction,
            )
            for c in raw_conflicts
        ]
        return out, problem

    def validate_and_get_conflicts(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        *,
        persist_status: bool = True,
    ) -> ConflictReportOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        conflicts, _ = self._run_independent_validation(db, tt, check_completeness=True)
        if persist_status:
            tt.conflict_count = len(conflicts)
            tt.is_valid = len(conflicts) == 0 and tt.feasibility_status in (
                "FULLY_VALID",
                "VALID_SUBOPTIMAL",
                "GENERATED",
            )
            # Re-evaluate validity cleanly: zero conflicts means hard constraints satisfied
            if len(conflicts) == 0 and tt.sessions:
                tt.is_valid = True
                if tt.feasibility_status in ("INCOMPLETE", "INFEASIBLE"):
                    tt.feasibility_status = "VALID_SUBOPTIMAL"
            elif len(conflicts) > 0:
                tt.is_valid = False
            db.commit()

        counts = Counter(c.conflict_type for c in conflicts)
        by_type = [
            ConflictSummaryCount(conflict_type=k, count=v)
            for k, v in sorted(counts.items())
        ]
        return ConflictReportOut(
            timetable_id=tt.id,
            is_valid=len(conflicts) == 0 and bool(tt.sessions),
            total_conflicts=len(conflicts),
            by_type=by_type,
            conflicts=conflicts,
        )

    # ------------------------------------------------------------------
    # Manual Editing, Swapping, Locking, Alternatives & Versions
    # ------------------------------------------------------------------

    def _ensure_editable(self, tt: Timetable) -> None:
        if tt.status in (TimetableStatus.PUBLISHED, TimetableStatus.ARCHIVED):
            raise BadRequestError(
                f"Cannot modify a {tt.status.value} timetable directly. Generate a new draft or restore to a new version."
            )

    def _snapshot_timetable(self, tt: Timetable) -> dict[str, Any]:
        return {
            "feasibility_status": tt.feasibility_status,
            "optimization_score": tt.optimization_score,
            "is_valid": tt.is_valid,
            "sessions": [
                {
                    "subject_id": str(s.subject_id),
                    "staff_id": str(s.staff_id),
                    "room_id": str(s.room_id),
                    "day_of_week": s.day_of_week,
                    "day_name": s.day_name,
                    "start_period_number": s.start_period_number,
                    "duration_periods": s.duration_periods,
                    "session_type": s.session_type,
                    "is_combined_lab": s.is_combined_lab,
                    "is_locked": s.is_locked,
                    "notes": s.notes,
                    "section_ids": [str(link.section_id) for link in s.section_links],
                }
                for s in tt.sessions
            ],
        }

    def _record_version(
        self,
        db: Session,
        tt: Timetable,
        *,
        summary: str,
        actor: User,
    ) -> None:
        tt.current_version_number += 1
        db.add(
            TimetableVersion(
                timetable_id=tt.id,
                version_number=tt.current_version_number,
                status=tt.status,
                snapshot=self._snapshot_timetable(tt),
                change_summary=summary[:255],
                created_by_user_id=actor.id,
                approved_by_user_id=tt.approved_by_user_id,
                approved_at=tt.approved_at,
                published_at=tt.published_at,
            )
        )

    def update_session(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        session_id: uuid.UUID,
        payload: SessionUpdateRequest,
        *,
        actor: User,
    ) -> TimetableSessionOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        self._ensure_editable(tt)

        target = next((s for s in tt.sessions if s.id == session_id), None)
        if target is None:
            raise NotFoundError("Session not found in this timetable.")

        day_map = {
            wd.day_of_week: wd.day_name
            for wd in self.repo.load_working_days(
                db, academic_year_id=tt.academic_year_id, semester_id=tt.semester_id
            )
        }
        new_day_name = day_map.get(payload.day_of_week, target.day_name)

        # Build simulated AssignedSession list with proposed edit
        simulated: list[AssignedSession] = []
        for s in tt.sessions:
            if s.id == target.id:
                simulated.append(
                    AssignedSession(
                        var_id=str(s.id),
                        subject_id=str(s.subject_id),
                        staff_id=str(payload.staff_id),
                        room_id=str(payload.room_id),
                        section_ids=tuple(str(link.section_id) for link in s.section_links),
                        day_of_week=payload.day_of_week,
                        day_name=new_day_name,
                        start_period_number=payload.start_period_number,
                        duration_periods=s.duration_periods,
                        session_type=s.session_type,
                        is_combined_lab=s.is_combined_lab,
                        is_locked=s.is_locked,
                    )
                )
            else:
                simulated.append(
                    AssignedSession(
                        var_id=str(s.id),
                        subject_id=str(s.subject_id),
                        staff_id=str(s.staff_id),
                        room_id=str(s.room_id),
                        section_ids=tuple(str(link.section_id) for link in s.section_links),
                        day_of_week=s.day_of_week,
                        day_name=s.day_name,
                        start_period_number=s.start_period_number,
                        duration_periods=s.duration_periods,
                        session_type=s.session_type,
                        is_combined_lab=s.is_combined_lab,
                        is_locked=s.is_locked,
                    )
                )

        # Check placement hard constraints independently
        placement_conflicts, problem = self._run_independent_validation(
            db,
            tt,
            override_sessions=simulated,
            check_completeness=False,
        )
        if placement_conflicts:
            raise ConflictError(
                "Edit rejected because it violates hard scheduling constraints.",
                details=[c.model_dump() for c in placement_conflicts],
            )

        # Apply edit
        target.day_of_week = payload.day_of_week
        target.day_name = new_day_name
        target.start_period_number = payload.start_period_number
        target.staff_id = payload.staff_id
        target.room_id = payload.room_id
        if payload.notes is not None:
            target.notes = payload.notes

        # Recompute score & completeness validation
        full_conflicts, _ = self._run_independent_validation(
            db, tt, override_sessions=simulated, check_completeness=True
        )
        score = evaluate_timetable_score(
            assignments=simulated,
            days=problem.days,
            sections=problem.sections,
            staff_map={st.id: st for st in problem.staff},
            rooms_map={rm.id: rm for rm in problem.rooms},
            config=SolverConfig(),
        )
        tt.conflict_count = len(full_conflicts)
        tt.is_valid = len(full_conflicts) == 0
        tt.optimization_score = score.total_score
        tt.score_breakdown = {
            "total_score": score.total_score,
            "workload_balance_score": score.workload_balance_score,
            "faculty_gap_score": score.faculty_gap_score,
            "section_distribution_score": score.section_distribution_score,
            "resource_utilization_score": score.resource_utilization_score,
        }
        if tt.status == TimetableStatus.APPROVED:
            tt.status = TimetableStatus.UNDER_REVIEW

        db.flush()
        loaded = self.repo.get_by_id(db, tt.id)
        if loaded is not None:
            self._record_version(
                db,
                loaded,
                summary=f"Manual edit on session ({target.day_name} P{target.start_period_number})",
                actor=actor,
            )
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="TIMETABLE_SESSION_UPDATED",
            entity_type="timetable_sessions",
            entity_id=str(target.id),
            summary=f"Updated session to {target.day_name} P{target.start_period_number}",
        )
        db.commit()

        refreshed = self.repo.get_session_by_id(db, target.id)
        return self._to_session_out(refreshed or target)

    def swap_sessions(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        payload: SessionSwapRequest,
        *,
        actor: User,
    ) -> TimetableDetailOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        self._ensure_editable(tt)

        if payload.session_id_a == payload.session_id_b:
            raise BadRequestError("Select two different sessions to swap.")

        sa = next((s for s in tt.sessions if s.id == payload.session_id_a), None)
        sb = next((s for s in tt.sessions if s.id == payload.session_id_b), None)
        if sa is None or sb is None:
            raise NotFoundError("One or both sessions were not found in this timetable.")

        if sa.duration_periods != sb.duration_periods:
            raise BadRequestError(
                "Cannot directly swap sessions with different period durations."
            )

        simulated: list[AssignedSession] = []
        for s in tt.sessions:
            day_w, day_n, start_p = s.day_of_week, s.day_name, s.start_period_number
            if s.id == sa.id:
                day_w, day_n, start_p = sb.day_of_week, sb.day_name, sb.start_period_number
            elif s.id == sb.id:
                day_w, day_n, start_p = sa.day_of_week, sa.day_name, sa.start_period_number
            simulated.append(
                AssignedSession(
                    var_id=str(s.id),
                    subject_id=str(s.subject_id),
                    staff_id=str(s.staff_id),
                    room_id=str(s.room_id),
                    section_ids=tuple(str(link.section_id) for link in s.section_links),
                    day_of_week=day_w,
                    day_name=day_n,
                    start_period_number=start_p,
                    duration_periods=s.duration_periods,
                    session_type=s.session_type,
                    is_combined_lab=s.is_combined_lab,
                    is_locked=s.is_locked,
                )
            )

        placement_conflicts, problem = self._run_independent_validation(
            db, tt, override_sessions=simulated, check_completeness=False
        )
        if placement_conflicts:
            raise ConflictError(
                "Session swap rejected due to hard constraint violations.",
                details=[c.model_dump() for c in placement_conflicts],
            )

        sa.day_of_week, sb.day_of_week = sb.day_of_week, sa.day_of_week
        sa.day_name, sb.day_name = sb.day_name, sa.day_name
        sa.start_period_number, sb.start_period_number = sb.start_period_number, sa.start_period_number

        full_conflicts, _ = self._run_independent_validation(
            db, tt, override_sessions=simulated, check_completeness=True
        )
        score = evaluate_timetable_score(
            assignments=simulated,
            days=problem.days,
            sections=problem.sections,
            staff_map={st.id: st for st in problem.staff},
            rooms_map={rm.id: rm for rm in problem.rooms},
            config=SolverConfig(),
        )
        tt.conflict_count = len(full_conflicts)
        tt.is_valid = len(full_conflicts) == 0
        tt.optimization_score = score.total_score
        if tt.status == TimetableStatus.APPROVED:
            tt.status = TimetableStatus.UNDER_REVIEW

        db.flush()
        loaded = self.repo.get_by_id(db, tt.id)
        if loaded is not None:
            self._record_version(
                db,
                loaded,
                summary=f"Swapped two sessions ({sa.day_name} P{sa.start_period_number} <-> {sb.day_name} P{sb.start_period_number})",
                actor=actor,
            )
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="TIMETABLE_SESSIONS_SWAPPED",
            entity_type="timetables",
            entity_id=str(tt.id),
            summary="Swapped two timetable sessions",
        )
        db.commit()
        return self.get_timetable_detail(db, tt.id)

    def set_session_lock(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        session_id: uuid.UUID,
        *,
        locked: bool,
        actor: User,
    ) -> TimetableSessionOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        target = next((s for s in tt.sessions if s.id == session_id), None)
        if target is None:
            raise NotFoundError("Session not found in this timetable.")
        target.is_locked = locked
        target.locked_by_user_id = actor.id if locked else None
        target.locked_at = datetime.now(timezone.utc) if locked else None
        db.commit()
        refreshed = self.repo.get_session_by_id(db, target.id)
        return self._to_session_out(refreshed or target)

    def suggest_alternatives(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        session_id: uuid.UUID,
    ) -> list[AlternativeSlotOut]:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        target = next((s for s in tt.sessions if s.id == session_id), None)
        if target is None:
            raise NotFoundError("Session not found.")

        sec_uuids = [uuid.UUID(s) for s in (tt.section_ids or [])] or [
            link.section_id for sess in tt.sessions for link in sess.section_links
        ]
        problem, _ = self._build_problem_context(
            db,
            academic_year_id=tt.academic_year_id,
            semester_id=tt.semester_id,
            section_ids=sec_uuids,
        )
        subj_map = {s.id: s for s in problem.subjects}
        sec_map = {s.id: s for s in problem.sections}
        subj = subj_map.get(str(target.subject_id))
        if subj is None:
            return []

        target_secs = tuple(str(link.section_id) for link in target.section_links)
        total_strength = sum(sec_map[sid].student_strength for sid in target_secs if sid in sec_map)

        # Build occupancy excluding target
        staff_busy: set[tuple[str, int, int]] = set()
        room_busy: set[tuple[str, int, int]] = set()
        sec_busy: set[tuple[str, int, int]] = set()
        staff_hours: dict[str, int] = defaultdict(int)

        for s in tt.sessions:
            if s.id == target.id:
                continue
            staff_hours[str(s.staff_id)] += s.duration_periods
            for off in range(s.duration_periods):
                p = s.start_period_number + off
                staff_busy.add((str(s.staff_id), s.day_of_week, p))
                room_busy.add((str(s.room_id), s.day_of_week, p))
                for link in s.section_links:
                    sec_busy.add((str(link.section_id), s.day_of_week, p))

        eligible_staff = [
            st for st in problem.staff if subj.id in st.verified_subject_ids
        ]
        if target.session_type == "PRACTICAL":
            lab_type = subj.required_lab_type or "COMPUTER_LAB"
            req_cap = max(subj.required_lab_capacity, total_strength)
            compat_rooms = [
                r for r in problem.rooms if r.room_type == lab_type and r.capacity >= req_cap
            ]
        else:
            compat_rooms = [
                r for r in problem.rooms if r.room_type == "CLASSROOM" and r.capacity >= total_strength
            ]

        suggestions: list[AlternativeSlotOut] = []
        for day in problem.days:
            if not day.is_working:
                continue
            for p_num in day.active_period_numbers:
                if not day.is_contiguous_block_valid(p_num, target.duration_periods):
                    continue
                periods_needed = range(p_num, p_num + target.duration_periods)
                if any((sid, day.day_of_week, p) in sec_busy for sid in target_secs for p in periods_needed):
                    continue
                for st in eligible_staff:
                    if staff_hours[st.id] + target.duration_periods > st.max_weekly_hours:
                        continue
                    if day.day_of_week not in st.preferred_working_days:
                        continue
                    if any((st.id, day.day_of_week, p) in staff_busy for p in periods_needed):
                        continue
                    for rm in compat_rooms:
                        if any((rm.id, day.day_of_week, p) in room_busy for p in periods_needed):
                            continue
                        if (
                            day.day_of_week == target.day_of_week
                            and p_num == target.start_period_number
                            and st.id == str(target.staff_id)
                            and rm.id == str(target.room_id)
                        ):
                            continue
                        suggestions.append(
                            AlternativeSlotOut(
                                day_of_week=day.day_of_week,
                                day_name=day.day_name,
                                start_period_number=p_num,
                                duration_periods=target.duration_periods,
                                staff_id=uuid.UUID(st.id),
                                staff_name=st.full_name,
                                room_id=uuid.UUID(rm.id),
                                room_code=rm.code,
                                reason="Conflict-free slot satisfying faculty, room capacity & section availability.",
                            )
                        )
                        if len(suggestions) >= 15:
                            return suggestions
        return suggestions

    # ------------------------------------------------------------------
    # Approval, Publishing & Version Management
    # ------------------------------------------------------------------

    def approve_timetable(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        *,
        actor: User,
    ) -> TimetableDetailOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        if tt.status == TimetableStatus.PUBLISHED:
            raise BadRequestError("Timetable is already published.")
        if not tt.sessions:
            raise BadRequestError("Cannot approve an empty timetable.")

        conflicts, _ = self._run_independent_validation(db, tt, check_completeness=True)
        if conflicts or tt.feasibility_status in ("INCOMPLETE", "INFEASIBLE"):
            tt.conflict_count = len(conflicts)
            tt.is_valid = False
            db.commit()
            raise ConflictError(
                "Cannot approve timetable while conflicts or unscheduled requirements exist.",
                details=[c.model_dump() for c in conflicts],
            )

        tt.status = TimetableStatus.APPROVED
        tt.is_valid = True
        tt.conflict_count = 0
        tt.approved_by_user_id = actor.id
        tt.approved_at = datetime.now(timezone.utc)
        db.flush()

        loaded = self.repo.get_by_id(db, tt.id)
        if loaded is not None:
            self._record_version(
                db, loaded, summary="Timetable validated and approved by HOD", actor=actor
            )
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="TIMETABLE_APPROVED",
            entity_type="timetables",
            entity_id=str(tt.id),
            summary=f"Approved timetable '{tt.name}'",
        )
        db.commit()
        return self.get_timetable_detail(db, tt.id)

    def publish_timetable(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        *,
        actor: User,
    ) -> TimetableDetailOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        if tt.status != TimetableStatus.APPROVED:
            raise BadRequestError("Timetable must be approved before publishing.")

        conflicts, _ = self._run_independent_validation(db, tt, check_completeness=True)
        if conflicts:
            tt.conflict_count = len(conflicts)
            tt.is_valid = False
            db.commit()
            raise ConflictError(
                "Cannot publish timetable because independent collision check found conflicts.",
                details=[c.model_dump() for c in conflicts],
            )

        # Archive any previously published timetable for overlapping sections in the same semester
        previous_published = self.repo.list_timetables(
            db,
            academic_year_id=tt.academic_year_id,
            semester_id=tt.semester_id,
            status=TimetableStatus.PUBLISHED,
        )
        cur_secs = set(tt.section_ids or [])
        archived_ids: list[str] = []
        for prev in previous_published:
            if prev.id == tt.id:
                continue
            prev_secs = set(prev.section_ids or [])
            if not cur_secs or not prev_secs or cur_secs.intersection(prev_secs):
                prev.status = TimetableStatus.ARCHIVED
                archived_ids.append(str(prev.id))

        tt.status = TimetableStatus.PUBLISHED
        tt.published_by_user_id = actor.id
        tt.published_at = datetime.now(timezone.utc)
        db.flush()

        loaded = self.repo.get_by_id(db, tt.id)
        if loaded is not None:
            self._record_version(
                db, loaded, summary="Published timetable for academic use", actor=actor
            )
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="TIMETABLE_PUBLISHED",
            entity_type="timetables",
            entity_id=str(tt.id),
            summary=f"Published timetable '{tt.name}'",
        )

        # Phase 5: Transactional Outbox event in same commit as timetable publication
        from app.services.notification_events import NotificationOutboxService
        from app.services.reminder_scheduler import ReminderSchedulerService

        NotificationOutboxService().enqueue_event(
            db,
            event_type="TIMETABLE_PUBLISHED",
            related_entity_type="timetable",
            related_entity_id=tt.id,
            payload={
                "timetable_id": str(tt.id),
                "archived_previous_ids": archived_ids,
                "actor_user_id": str(actor.id),
            },
            idempotency_key=f"outbox:tt_publish:{tt.id}:v{tt.current_version_number}",
        )
        db.commit()

        # Process outbox & reconcile today's reminders immediately post-commit
        NotificationOutboxService().process_pending_events(db, limit=20)
        ReminderSchedulerService().reconcile_for_date(db)
        return self.get_timetable_detail(db, tt.id)

    def list_versions(
        self,
        db: Session,
        timetable_id: uuid.UUID,
    ) -> list[TimetableVersionOut]:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        versions = self.repo.list_versions(db, timetable_id)
        return [TimetableVersionOut.model_validate(v) for v in versions]

    def restore_version(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        version_id: uuid.UUID,
        *,
        actor: User,
    ) -> TimetableDetailOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        self._ensure_editable(tt)

        version = self.repo.get_version_by_id(db, version_id)
        if version is None or version.timetable_id != tt.id:
            raise NotFoundError("Version snapshot not found for this timetable.")

        # Replace sessions from snapshot cleanly
        for existing_sess in list(tt.sessions):
            db.delete(existing_sess)
        db.flush()

        snap_sessions = version.snapshot.get("sessions", [])
        for item in snap_sessions:
            new_sess = TimetableSession(
                timetable_id=tt.id,
                subject_id=uuid.UUID(item["subject_id"]),
                staff_id=uuid.UUID(item["staff_id"]),
                room_id=uuid.UUID(item["room_id"]),
                day_of_week=item["day_of_week"],
                day_name=item["day_name"],
                start_period_number=item["start_period_number"],
                duration_periods=item["duration_periods"],
                session_type=item["session_type"],
                is_combined_lab=item.get("is_combined_lab", False),
                is_locked=item.get("is_locked", False),
                notes=item.get("notes"),
            )
            db.add(new_sess)
            db.flush()
            for sec_id_str in item.get("section_ids", []):
                db.add(
                    TimetableSessionSection(
                        session_id=new_sess.id,
                        section_id=uuid.UUID(sec_id_str),
                    )
                )

        db.flush()
        tt.status = TimetableStatus.UNDER_REVIEW
        loaded = self.repo.get_by_id(db, tt.id)
        if loaded is not None:
            conflicts, _ = self._run_independent_validation(db, loaded, check_completeness=True)
            loaded.conflict_count = len(conflicts)
            loaded.is_valid = len(conflicts) == 0
            self._record_version(
                db,
                loaded,
                summary=f"Restored snapshot from version v{version.version_number}",
                actor=actor,
            )

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="TIMETABLE_VERSION_RESTORED",
            entity_type="timetables",
            entity_id=str(tt.id),
            summary=f"Restored timetable '{tt.name}' to v{version.version_number}",
        )
        db.commit()
        return self.get_timetable_detail(db, tt.id)

    def archive_timetable(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        *,
        actor: User,
    ) -> TimetableDetailOut:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        prev = tt.status
        tt.status = TimetableStatus.ARCHIVED
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="TIMETABLE_ARCHIVED",
            entity_type="timetables",
            entity_id=str(tt.id),
            summary=f"Archived timetable '{tt.name}' (from {prev.value})",
        )
        db.commit()
        return self.get_timetable_detail(db, tt.id)

    def delete_timetable(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        *,
        actor: User,
    ) -> None:
        from app.models.leave_sub import LeaveAffectedSession, SubstituteAssignment

        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        if tt.status in (TimetableStatus.PUBLISHED, TimetableStatus.APPROVED):
            raise ConflictError(
                f"Cannot delete {tt.status.value.lower()} timetable '{tt.name}'. Archive it instead to preserve academic history."
            )
        leave_refs = int(
            db.scalar(
                select(func.count(LeaveAffectedSession.id)).where(
                    LeaveAffectedSession.timetable_id == tt.id
                )
            )
            or 0
        ) + int(
            db.scalar(
                select(func.count(SubstituteAssignment.id)).where(
                    SubstituteAssignment.timetable_id == tt.id
                )
            )
            or 0
        )
        if leave_refs > 0:
            raise ConflictError(
                f"Cannot delete timetable '{tt.name}' because {leave_refs} LeaveSub record(s) reference it. Archive it instead."
            )
        name = tt.name
        db.delete(tt)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="TIMETABLE_DELETED",
            entity_type="timetables",
            entity_id=str(timetable_id),
            summary=f"Deleted unpublished timetable '{name}'",
        )
        db.commit()

    def delete_session(
        self,
        db: Session,
        timetable_id: uuid.UUID,
        session_id: uuid.UUID,
        *,
        actor: User,
    ) -> None:
        tt = self.repo.get_by_id(db, timetable_id)
        if tt is None:
            raise NotFoundError("Timetable not found.")
        self._ensure_editable(tt)
        sess = self.repo.get_session_by_id(db, session_id)
        if sess is None or sess.timetable_id != tt.id:
            raise NotFoundError("Timetable session not found.")
        if sess.is_locked:
            raise ConflictError("Unlock the session before deleting it.")
        db.delete(sess)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="TIMETABLE_SESSION_DELETED",
            entity_type="timetable_sessions",
            entity_id=str(session_id),
            summary=f"Deleted session from timetable '{tt.name}'",
        )
        db.commit()

    # ------------------------------------------------------------------
    # Read-Only Views for Faculty & Student Portals
    # ------------------------------------------------------------------

    def get_published_for_faculty(
        self,
        db: Session,
        actor: User,
    ) -> StaffTimetableViewOut:
        staff_orm = db.scalar(select(Staff).where(Staff.user_id == actor.id))
        if staff_orm is None:
            raise NotFoundError("Faculty profile not found for this account.")
        tt = self.repo.get_latest_published(db)
        if tt is None:
            raise NotFoundError("No published timetable is available yet.")
        return self.get_staff_grid(db, tt.id, staff_orm.id)

    def get_published_for_student(
        self,
        db: Session,
        actor: User,
    ) -> TimetableGridResponse:
        student_orm = db.scalar(select(Student).where(Student.user_id == actor.id))
        if student_orm is None:
            raise NotFoundError("Student profile not found for this account.")
        section_orm = db.scalar(
            select(Section).where(
                Section.department_id == student_orm.department_id,
                Section.academic_year_id == student_orm.academic_year_id,
                Section.semester_id == student_orm.semester_id,
                Section.year_of_study == student_orm.current_year,
                Section.name == student_orm.section,
            )
        )
        if section_orm is None:
            raise NotFoundError("Matching academic section not found for student.")
        tt = self.repo.get_latest_published(
            db,
            academic_year_id=student_orm.academic_year_id,
            semester_id=student_orm.semester_id,
        )
        if tt is None:
            raise NotFoundError("No published timetable is available yet for your semester.")
        return self.get_section_grid(db, tt.id, section_orm.id)
