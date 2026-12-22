export type UserRole = 'HOD' | 'FACULTY' | 'STUDENT'

export type EmploymentStatus = 'PERMANENT' | 'CONTRACT' | 'VISITING' | 'ON_PROBATION'

export type PeriodType = 'TEACHING' | 'LAB' | 'ACTIVITY'
export type BreakType = 'TEA_BREAK' | 'LUNCH_BREAK' | 'OTHER'
export type SubjectType = 'THEORY' | 'PRACTICAL' | 'INTEGRATED'
export type RoomType = 'CLASSROOM' | 'COMPUTER_LAB' | 'ELECTRONICS_LAB' | 'OTHER_LAB'
export type EligibilityStatus = 'ELIGIBLE' | 'PROVISIONAL' | 'REVOKED'

export interface UserSummary {
  id: string
  email: string
  full_name: string
  role: UserRole
  is_active: boolean
  last_login_at: string | null
}

export interface QualificationInfo {
  id: string
  qualification: string
  degree?: string | null
  specialization: string
  institution: string | null
  year_of_passing: number | null
  certification?: string | null
  is_primary: boolean
}

export interface SubjectEligibilityInfo {
  id: string
  subject_id?: string | null
  subject_code: string
  subject_name: string
  semester_number: number | null
  eligibility_status?: string
  hod_verified?: boolean
}

export interface StaffProfileSummary {
  id: string
  staff_id: string
  department_id: string
  department_code: string
  department_name: string
  full_name: string
  email: string
  phone: string
  designation: string
  employment_status: EmploymentStatus
  max_weekly_workload: number
  is_active: boolean
  qualifications: QualificationInfo[]
  subject_eligibilities: SubjectEligibilityInfo[]
}

export interface StudentProfileSummary {
  id: string
  register_number: string
  department_id: string
  department_code: string
  department_name: string
  academic_year_id: string
  academic_year_name: string
  semester_id: string
  semester_number: number
  semester_name: string
  full_name: string
  email: string
  phone: string
  current_year: number
  section: string
  admission_year: number
  graduation_year: number
  batch_academic_year: string
  is_active: boolean
}

export interface AuthenticatedUserResponse {
  user: UserSummary
  staff_profile: StaffProfileSummary | null
  student_profile: StudentProfileSummary | null
}

export interface LoginPayload {
  email: string
  password: string
  expected_role: UserRole
}

export interface PublicDepartmentOption {
  id: string
  code: string
  name: string
}

export interface StudentAcademicPreview {
  course_duration_years: number
  current_year: number
  admission_year: number
  graduation_year: number
  batch_academic_year: string
  academic_year_id: string
  academic_year_name: string
  semester_id: string
  semester_number: number
  semester_name: string
}

export interface RegisterPayload {
  role: UserRole
  full_name: string
  email: string
  password: string
  department_id?: string
  department_name?: string
  section?: string
  register_number?: string
  current_year?: number
}

export interface RegisterResponse {
  message: string
  user: UserSummary
}

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: UserSummary
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface ApiErrorDetail {
  field?: string
  message: string
}

export interface ApiErrorPayload {
  error?: {
    code: string
    message: string
    details?: ApiErrorDetail[] | Record<string, unknown> | null
  }
}

export interface SemesterItem {
  id: string
  academic_year_id: string
  academic_year_name?: string | null
  number: number
  name: string
  start_date?: string | null
  end_date?: string | null
  is_active: boolean
  is_current: boolean
  created_at?: string
  updated_at?: string
}

export interface AcademicYearItem {
  id: string
  name: string
  start_date: string
  end_date: string
  is_active: boolean
  is_current: boolean
  semesters: SemesterItem[]
  created_at: string
  updated_at: string
}

export interface SectionItem {
  id: string
  department_id: string
  department_code: string
  department_name: string
  academic_year_id: string
  academic_year_name: string
  semester_id: string
  semester_number: number
  semester_name: string
  year_of_study: number
  name: string
  student_strength: number
  max_capacity: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface PeriodConfigItem {
  id?: string | null
  period_number: number
  start_time: string
  end_time: string
  duration_minutes: number
  period_type: PeriodType
  is_active: boolean
}

export interface BreakConfigItem {
  id?: string | null
  name: string
  break_type: BreakType
  after_period_number: number
  start_time: string
  end_time: string
  duration_minutes: number
  is_active: boolean
}

export interface WorkingDayConfigItem {
  id?: string | null
  day_of_week: number
  day_name: string
  is_working: boolean
  periods: PeriodConfigItem[]
  breaks: BreakConfigItem[]
}

export interface AcademicConfigResponse {
  academic_year_id: string
  academic_year_name: string
  semester_id: string | null
  semester_name: string | null
  is_configured: boolean
  working_days: WorkingDayConfigItem[]
}

export interface PreviewSlotItem {
  slot_kind: 'PERIOD' | 'BREAK'
  label: string
  period_number?: number | null
  period_type?: PeriodType | null
  break_type?: BreakType | null
  start_time: string
  end_time: string
  duration_minutes: number
}

export interface WorkingDayPreviewItem {
  day_of_week: number
  day_name: string
  is_working: boolean
  teaching_periods: number
  teaching_minutes: number
  teaching_hours: number
  slots: PreviewSlotItem[]
}

export interface AcademicConfigPreviewResponse {
  academic_year_id: string
  academic_year_name: string
  semester_id: string | null
  semester_name: string | null
  is_configured: boolean
  total_working_days: number
  teaching_periods_per_day: number
  total_teaching_hours_per_day: number
  total_weekly_teaching_hours: number
  days: WorkingDayPreviewItem[]
}

export interface SubjectLabConfigItem {
  id?: string
  lab_duration_minutes: number
  consecutive_periods: number
  required_lab_type: RoomType
  required_lab_capacity: number
  batch_count: number
  allow_combined_sections: boolean
  min_combined_sections: number | null
  max_combined_sections: number | null
}

export interface SubjectItem {
  id: string
  department_id: string
  department_code: string
  department_name: string
  academic_year_id: string
  academic_year_name: string
  semester_id: string
  semester_number: number
  semester_name: string
  year_of_study: number
  code: string
  name: string
  subject_type: SubjectType
  weekly_theory_hours: number
  weekly_practical_hours: number
  total_weekly_hours: number
  total_semester_hours: number
  credits: number
  required_room_type: RoomType
  description: string | null
  is_active: boolean
  lab_configuration: SubjectLabConfigItem | null
  created_at: string
  updated_at: string
}

export interface StaffQualificationItem {
  id: string
  staff_id: string
  qualification: string
  degree: string | null
  specialization: string
  institution: string | null
  year_of_passing: number | null
  certification: string | null
  is_primary: boolean
  created_at: string
  updated_at: string
}

export interface StaffEligibilityItem {
  id: string
  staff_id: string
  staff_code: string
  staff_name: string
  staff_department_code: string
  staff_is_active: boolean
  subject_id: string | null
  subject_code: string
  subject_name: string
  subject_department_code: string | null
  subject_is_active: boolean
  semester_number: number | null
  eligibility_status: EligibilityStatus
  qualification_basis: string | null
  hod_verified: boolean
  is_approved_for_timetable: boolean
  verified_by_user_id: string | null
  verified_by_name: string | null
  verified_at: string | null
  created_at: string
  updated_at: string
}

export interface StaffWorkloadConfigItem {
  id: string | null
  staff_id: string
  staff_code: string
  staff_name: string
  max_weekly_hours: number
  min_weekly_hours: number | null
  max_consecutive_periods: number | null
  preferred_working_days: number[] | null
  is_active: boolean
  created_at?: string | null
  updated_at?: string | null
}

export interface RoomItem {
  id: string
  code: string
  name: string
  room_type: RoomType
  building_name: string
  floor: string
  capacity: number
  facilities: string[] | null
  description: string | null
  is_active: boolean
  has_lab_details: boolean
  created_at: string
  updated_at: string
}

export interface LaboratoryEquipmentItem {
  id?: string
  equipment_name: string
  quantity: number
  specification: string | null
  status: string
}

export interface LaboratoryItem {
  id: string
  room_id: string
  code: string
  name: string
  room_type: RoomType
  building_name: string
  floor: string
  lab_type: string
  computer_count: number
  operating_systems: string | null
  software_availability: string[] | null
  internet_available: boolean
  installed_tools: string[] | null
  max_student_capacity: number
  available_facilities: string[] | null
  equipment_details: string | null
  description: string | null
  is_active: boolean
  equipment_items: LaboratoryEquipmentItem[]
  created_at: string
  updated_at: string
}

export interface DepartmentItem {
  id: string
  code: string
  name: string
  hod_user_id: string | null
  hod_name: string | null
  hod_email: string | null
  faculty_count: number
  student_count: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface HodOption {
  id: string
  full_name: string
  email: string
}

export interface FacultyListItem {
  id: string
  user_id: string
  staff_id: string
  full_name: string
  email: string
  phone: string
  department_id: string
  department_code: string
  department_name: string
  designation: string
  employment_status: EmploymentStatus
  max_weekly_workload: number
  primary_qualification: string | null
  primary_specialization: string | null
  subject_count: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface FacultyDetail extends FacultyListItem {
  qualifications: QualificationInfo[]
  subject_eligibilities: SubjectEligibilityInfo[]
}

export interface StudentListItem {
  id: string
  user_id: string
  register_number: string
  full_name: string
  email: string
  phone: string
  department_id: string
  department_code: string
  department_name: string
  academic_year_id: string
  academic_year_name: string
  semester_id: string
  semester_number: number
  semester_name: string
  current_year: number
  section: string
  admission_year: number
  graduation_year: number
  batch_academic_year: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface AuditActivityItem {
  id: string
  action: string
  entity_type: string
  entity_id: string | null
  summary: string
  created_at: string
}

export interface DepartmentOverviewItem {
  id: string
  code: string
  name: string
  hod_name: string | null
  faculty_count: number
  student_count: number
  is_active: boolean
}

export interface HodDashboardResponse {
  total_departments: number
  active_departments: number
  total_faculty: number
  active_faculty: number
  total_students: number
  active_students: number
  active_academic_year: AcademicYearItem | null
  active_semester: SemesterItem | null
  total_sections: number
  total_subjects: number
  theory_subjects: number
  practical_subjects: number
  integrated_subjects: number
  verified_eligibility_count: number
  total_classrooms: number
  total_laboratories: number
  department_overview: DepartmentOverviewItem[]
  recent_activities: AuditActivityItem[]
}

export interface CsvRowError {
  row_number: number
  register_number: string | null
  email: string | null
  reason: string
}

export interface StudentCsvImportResponse {
  total_rows: number
  imported_count: number
  failed_count: number
  errors: CsvRowError[]
}

// ====================================================================
// Phase 3 — Intelligent Timetable Generation & Management Types
// ====================================================================

export type TimetableStatus =
  | 'DRAFT'
  | 'GENERATED'
  | 'UNDER_REVIEW'
  | 'APPROVED'
  | 'PUBLISHED'
  | 'ARCHIVED'

export type GenerationJobStatus =
  | 'PENDING'
  | 'RUNNING'
  | 'COMPLETED'
  | 'FAILED'
  | 'CANCELLED'

export interface ReadinessIssueItem {
  severity: 'ERROR' | 'WARNING'
  code: string
  message: string
  suggestion: string
}

export interface ReadinessCheckResponse {
  is_ready: boolean
  working_days_count: number
  total_teaching_periods_per_week: number
  sections_count: number
  subjects_count: number
  eligible_staff_count: number
  classrooms_count: number
  labs_count: number
  total_required_periods: number
  issues: ReadinessIssueItem[]
}

export interface AlgorithmMetrics {
  nodes_explored: number
  backtracks: number
  constraint_rejections: number
  execution_ms: number
  assigned_sessions: number
  total_sessions: number
  locked_sessions_preserved: number
}

export interface ScoreBreakdown {
  total_score: number
  workload_balance_score: number
  faculty_gap_score: number
  section_distribution_score: number
  resource_utilization_score: number
}

export interface InfeasibilityIssue {
  code: string
  subject_code: string | null
  section_names: string[]
  reason: string
  suggestion: string
}

export interface GenerationJobResultSummary {
  timetable_id: string
  feasibility_status: string
  is_valid: boolean
  conflict_count: number
  metrics: AlgorithmMetrics
  score_breakdown: ScoreBreakdown
  infeasibility_reasons: InfeasibilityIssue[]
}

export interface GenerationJobItem {
  id: string
  timetable_id: string | null
  academic_year_id: string
  semester_id: string
  section_ids: string[]
  status: GenerationJobStatus
  progress_percent: number
  current_stage: string
  parameters: Record<string, unknown>
  result_summary: GenerationJobResultSummary | null
  error_message: string | null
  cancel_requested: boolean
  started_at: string | null
  completed_at: string | null
  created_at: string
}

export interface SessionSectionRef {
  section_id: string
  section_name: string
  year_of_study: number
  department_code: string
  student_strength: number
}

export interface TimetableSessionItem {
  id: string
  timetable_id: string
  subject_id: string
  subject_code: string
  subject_name: string
  subject_type: string
  staff_id: string
  staff_code: string
  staff_name: string
  room_id: string
  room_code: string
  room_name: string
  room_type: string
  room_capacity: number
  day_of_week: number
  day_name: string
  start_period_number: number
  duration_periods: number
  session_type: 'THEORY' | 'PRACTICAL' | string
  is_combined_lab: boolean
  is_locked: boolean
  locked_at: string | null
  notes: string | null
  sections: SessionSectionRef[]
}

export interface TimetableSummaryItem {
  id: string
  name: string
  academic_year_id: string
  academic_year_name: string | null
  semester_id: string
  semester_name: string | null
  department_id: string | null
  status: TimetableStatus
  current_version_number: number
  is_valid: boolean
  feasibility_status: string
  optimization_score: number
  score_breakdown: ScoreBreakdown | null
  generation_metrics: AlgorithmMetrics | null
  conflict_count: number
  section_ids: string[] | null
  approved_at: string | null
  published_at: string | null
  created_at: string
  updated_at: string
}

export interface TimetableDetailItem extends TimetableSummaryItem {
  sessions: TimetableSessionItem[]
}

export interface GridBreakRow {
  name: string
  break_type: string
  after_period_number: number
  start_time: string
  end_time: string
  duration_minutes: number
}

export interface GridPeriodRow {
  period_number: number
  start_time: string
  end_time: string
  duration_minutes: number
  period_type: string
  break_after: GridBreakRow | null
}

export interface GridDayColumn {
  day_of_week: number
  day_name: string
  is_working: boolean
}

export interface TimetableGridResponse {
  timetable_id: string
  timetable_name: string
  timetable_status: TimetableStatus
  entity_type: 'SECTION' | 'STAFF' | 'ROOM'
  entity_id: string
  entity_label: string
  days: GridDayColumn[]
  periods: GridPeriodRow[]
  sessions: TimetableSessionItem[]
  total_scheduled_hours: number
}

export interface StaffWorkloadSummaryItem {
  staff_id: string
  staff_code: string
  staff_name: string
  department_code: string
  assigned_hours: number
  min_weekly_hours: number | null
  max_weekly_hours: number
  free_periods_count: number
  utilization_percent: number
  sessions_count: number
}

export interface StaffTimetableViewResponse {
  grid: TimetableGridResponse
  workload: StaffWorkloadSummaryItem
}

export interface RoomTimetableViewResponse {
  grid: TimetableGridResponse
  room_code: string
  room_name: string
  room_type: string
  capacity: number
  utilization_percent: number
}

export interface ConflictDetailItem {
  conflict_type: string
  day_of_week: number | null
  day_name: string | null
  period_number: number | null
  subject_code: string | null
  section_names: string[]
  faculty_name: string | null
  room_code: string | null
  explanation: string
  suggested_correction: string | null
}

export interface ConflictSummaryCount {
  conflict_type: string
  count: number
}

export interface ConflictReportResponse {
  timetable_id: string
  is_valid: boolean
  total_conflicts: number
  by_type: ConflictSummaryCount[]
  conflicts: ConflictDetailItem[]
}

export interface AlternativeSlotItem {
  day_of_week: number
  day_name: string
  start_period_number: number
  duration_periods: number
  staff_id: string
  staff_name: string
  room_id: string
  room_code: string
  reason: string
}

export interface TimetableVersionItem {
  id: string
  timetable_id: string
  version_number: number
  status: TimetableStatus
  change_summary: string
  approved_at: string | null
  published_at: string | null
  created_at: string
}

// ====================================================================
// Phase 4 — LeaveSub & Notification Types
// ====================================================================

export type LeaveApplicationStatus = 'DRAFT' | 'PENDING' | 'APPROVED' | 'REJECTED' | 'CANCELLED'
export type CancellationRequestStatus = 'NONE' | 'PENDING' | 'APPROVED' | 'REJECTED'
export type SubstituteAssignmentStatus =
  | 'PENDING_RECOMMENDATION'
  | 'AWAITING_HOD_CONFIRMATION'
  | 'CONFIRMED'
  | 'REJECTED'
  | 'CANCELLED'
  | 'COMPLETED'
  | 'UNRESOLVED'

export interface LeaveTypeConfigItem {
  id: string
  code: string
  name: string
  description: string | null
  default_annual_quota: number | null
  allow_past_dates: boolean
  requires_document: boolean
  is_active: boolean
}

export interface LeaveApprovalHistoryItem {
  id: string
  action: string
  from_status: string | null
  to_status: string
  comment: string | null
  actor_name: string | null
  created_at: string
}

export interface SubstituteCandidateItem {
  id: string
  affected_session_id: string
  leave_application_id: string
  timetable_session_id: string
  session_date: string
  day_name: string
  start_period_number: number
  duration_periods: number
  subject_id: string
  subject_code: string
  subject_name: string
  room_code: string
  section_names: string[]
  original_staff_id: string
  original_staff_name: string
  substitute_staff_id: string | null
  substitute_staff_code: string | null
  substitute_staff_name: string | null
  status: SubstituteAssignmentStatus
  recommendation_score: number
  recommendation_rank: number | null
  current_weekly_hours: number | null
  max_weekly_hours: number | null
  remaining_capacity_hours: number | null
  reasoning: string[]
  score_breakdown: Record<string, number> | null
  assigned_at: string | null
  cancelled_at: string | null
  notes: string | null
}

export interface RejectedCandidateItem {
  staff_id: string
  staff_code: string
  full_name: string
  reason_code: string
  reason: string
}

export interface LeaveAffectedSessionItem {
  id: string
  leave_application_id: string
  timetable_id: string
  timetable_session_id: string
  session_date: string
  day_of_week: number
  day_name: string
  start_period_number: number
  duration_periods: number
  session_type: string
  is_combined_lab: boolean
  subject_id: string
  subject_code: string
  subject_name: string
  room_id: string
  room_code: string
  original_staff_id: string
  original_staff_name: string
  participating_section_ids: string[]
  section_names: string[]
  status: SubstituteAssignmentStatus
  confirmed_substitute_staff_id: string | null
  confirmed_substitute_name: string | null
  candidates: SubstituteCandidateItem[]
}

export interface SubstituteRecommendationBundleItem {
  affected_session: LeaveAffectedSessionItem
  candidates: SubstituteCandidateItem[]
  rejected_candidates: RejectedCandidateItem[]
  is_unresolved: boolean
}

export interface LeaveApplicationItem {
  id: string
  application_code: string
  staff_id: string
  staff_code: string
  staff_name: string
  department_id: string
  department_code: string
  department_name: string
  leave_type: string
  start_date: string
  end_date: string
  is_partial_day: boolean
  start_period_number: number | null
  end_period_number: number | null
  reason: string
  attachment_name: string | null
  attachment_mime_type: string | null
  attachment_size_bytes: number | null
  status: LeaveApplicationStatus
  cancellation_request_status: CancellationRequestStatus
  cancellation_reason: string | null
  hod_comment: string | null
  submitted_at: string | null
  reviewed_at: string | null
  cancelled_at: string | null
  affected_sessions_count: number
  confirmed_substitutes_count: number
  unresolved_sessions_count: number
  created_at: string
  updated_at: string
}

export interface LeaveDetailItem extends LeaveApplicationItem {
  approval_history: LeaveApprovalHistoryItem[]
  affected_sessions: LeaveAffectedSessionItem[]
}

export interface HodLeaveDashboardResponse {
  total_applications: number
  pending_applications: number
  approved_applications: number
  rejected_applications: number
  today_absences: number
  upcoming_approved_leaves: number
  classes_requiring_substitute: number
  substitutes_awaiting_confirmation: number
  unresolved_sessions: number
}

export interface EffectiveSessionItem {
  session_date: string
  day_of_week: number
  day_name: string
  start_period_number: number
  duration_periods: number
  timetable_id: string
  timetable_session_id: string
  subject_id: string
  subject_code: string
  subject_name: string
  session_type: string
  is_combined_lab: boolean
  room_id: string
  room_code: string
  room_name: string
  section_names: string[]
  original_staff_id: string
  original_staff_name: string
  effective_staff_id: string | null
  effective_staff_name: string | null
  is_substituted: boolean
  is_faculty_on_leave_unresolved: boolean
  substitution_status: 'REGULAR' | 'CONFIRMED_SUBSTITUTE' | 'ON_LEAVE_UNRESOLVED'
  substitute_assignment_id: string | null
}

export interface EffectiveTimetableResponse {
  target_date: string
  day_of_week: number
  day_name: string
  is_working_day: boolean
  timetable_id: string | null
  timetable_name: string | null
  entity_type: 'SECTION' | 'STAFF' | 'OVERVIEW'
  entity_label: string
  sessions: EffectiveSessionItem[]
}

export interface NotificationItem {
  id: string
  recipient_user_id: string
  title: string
  message: string
  notification_type: string
  related_leave_id: string | null
  related_session_id: string | null
  action_url: string | null
  is_read: boolean
  read_at: string | null
  extra_data: Record<string, unknown> | null
  created_at: string
}

// ====================================================================
// Phase 5 — Intelligent Notification & Reminder Types
// ====================================================================

export type DeliveryChannel = 'IN_APP' | 'WEBSOCKET' | 'WEB_PUSH' | 'FCM' | 'EMAIL'
export type DeliveryStatus =
  | 'PENDING'
  | 'SENT'
  | 'DELIVERED'
  | 'FAILED'
  | 'SKIPPED'
  | 'DEAD_LETTER'
export type ReminderStatus =
  | 'PENDING'
  | 'PROCESSING'
  | 'SENT'
  | 'SKIPPED'
  | 'CANCELLED'
  | 'FAILED'

export interface NotificationDeliveryItem {
  id: string
  notification_id: string
  channel: DeliveryChannel
  status: DeliveryStatus
  attempt_count: number
  max_attempts: number
  last_attempt_at: string | null
  next_retry_at: string | null
  delivered_at: string | null
  failure_reason: string | null
  created_at: string
}

export interface NotificationDetailItem extends NotificationItem {
  category: string
  priority: string
  related_entity_type: string | null
  related_entity_id: string | null
  deliveries: NotificationDeliveryItem[]
}

export interface NotificationPageResponse {
  items: NotificationDetailItem[]
  total: number
  unread_count: number
  limit: number
  offset: number
}

export interface ChannelCapabilities {
  in_app: boolean
  websocket: boolean
  web_push: boolean
  fcm: boolean
  email: boolean
  vapid_public_key: string | null
  college_timezone: string
}

export interface NotificationPreference {
  user_id: string
  in_app_enabled: boolean
  push_enabled: boolean
  email_enabled: boolean
  class_reminders_enabled: boolean
  timetable_changes_enabled: boolean
  substitute_alerts_enabled: boolean
  leave_status_enabled: boolean
  quiet_hours_start: string | null
  quiet_hours_end: string | null
  capabilities: ChannelCapabilities | null
  mandatory_alerts: Record<string, boolean>
}

export interface NotificationPreferenceUpdate {
  in_app_enabled?: boolean
  push_enabled?: boolean
  email_enabled?: boolean
  class_reminders_enabled?: boolean
  timetable_changes_enabled?: boolean
  substitute_alerts_enabled?: boolean
  leave_status_enabled?: boolean
  quiet_hours_start?: string | null
  quiet_hours_end?: string | null
}

export interface InstitutionNotificationPolicy {
  id: string
  department_id: string | null
  default_class_reminders_enabled: boolean
  mandatory_timetable_alerts: boolean
  mandatory_substitute_alerts: boolean
  mandatory_leave_alerts: boolean
  reminder_lead_minutes: number
  late_grace_minutes: number
  retention_days: number
  updated_at: string
}

export interface InstitutionNotificationPolicyUpdate {
  default_class_reminders_enabled?: boolean
  mandatory_timetable_alerts?: boolean
  mandatory_substitute_alerts?: boolean
  mandatory_leave_alerts?: boolean
  reminder_lead_minutes?: number
  late_grace_minutes?: number
  retention_days?: number
}

export interface PushSubscriptionItem {
  id: string
  channel: DeliveryChannel
  device_label: string | null
  is_active: boolean
  last_used_at: string | null
  created_at: string
}

export interface ScheduledReminderItem {
  id: string
  timetable_id: string
  timetable_session_id: string
  occurrence_date: string
  recipient_user_id: string
  recipient_role: string
  effective_staff_id: string | null
  is_substitute: boolean
  class_start_at: string
  scheduled_for: string
  status: ReminderStatus
  skip_or_cancel_reason: string | null
  attempt_count: number
  sent_at: string | null
  notification_id: string | null
}

export interface ReminderStatusSummary {
  college_timezone: string
  lead_minutes: number
  late_grace_minutes: number
  pending_count: number
  sent_count: number
  skipped_count: number
  cancelled_count: number
  failed_count: number
  embedded_scheduler_enabled: boolean
  celery_configured: boolean
  redis_reachable: boolean
}

export interface ReminderReconcileResult {
  target_date: string
  scheduled_created: number
  cancelled_obsolete: number
  dispatched_now: number
  skipped_late: number
}

export interface DeliveryStats {
  total_notifications: number
  unread_notifications: number
  deliveries_by_status: Record<string, number>
  deliveries_by_channel: Record<string, number>
  reminders_by_status: Record<string, number>
  outbox_by_status: Record<string, number>
  capabilities: ChannelCapabilities
}

export interface FailedDeliveryItem {
  delivery_id: string
  notification_id: string
  recipient_user_id: string
  notification_title: string
  notification_type: string
  channel: DeliveryChannel
  status: DeliveryStatus
  attempt_count: number
  max_attempts: number
  last_attempt_at: string | null
  next_retry_at: string | null
  failure_reason: string | null
}

export interface HodNotificationDashboard {
  stats: DeliveryStats
  reminder_summary: ReminderStatusSummary
  recent_alerts: NotificationDetailItem[]
  failed_deliveries: FailedDeliveryItem[]
  upcoming_reminders: ScheduledReminderItem[]
}

// ====================================================================
// Phase 6 — Student-HOD Communication & Class Reporting Types
// ====================================================================

export type ReportStatus =
  | 'SUBMITTED'
  | 'PENDING_VERIFICATION'
  | 'UNDER_INVESTIGATION'
  | 'VERIFIED'
  | 'REJECTED'
  | 'RESOLVED'
  | 'CLOSED'
  | 'REOPENED'

export type IncidentStatus =
  | 'OPEN'
  | 'PENDING_VERIFICATION'
  | 'UNDER_INVESTIGATION'
  | 'VERIFIED'
  | 'REJECTED'
  | 'RESOLVED'
  | 'CLOSED'
  | 'REOPENED'

export type ReportPriority = 'LOW' | 'NORMAL' | 'HIGH' | 'URGENT'

export type ResolutionCategory =
  | 'CLASS_RESCHEDULED'
  | 'SUBSTITUTE_ARRANGED'
  | 'CLASS_CONDUCTED_LATER'
  | 'CLASS_CANCELLED_OFFICIALLY'
  | 'FACULTY_EXPLANATION_ACCEPTED'
  | 'TIMETABLE_CORRECTED'
  | 'ADMINISTRATIVE_FOLLOWUP_REQUIRED'
  | 'NO_ISSUE_FOUND'
  | 'OTHER'

export interface ReportAttachmentPayload {
  file_name: string
  mime_type: string
  content_base64: string
}

export interface ReportCategoryItem {
  id: string
  code: string
  name: string
  description: string | null
  requires_session: boolean
  is_system: boolean
  is_active: boolean
}

export interface StudentReportableSession {
  timetable_id: string
  timetable_version_number: number
  timetable_session_id: string
  subject_id: string
  subject_code: string
  subject_name: string
  session_type: string
  is_combined_lab: boolean
  day_of_week: number
  day_name: string
  start_period_number: number
  duration_periods: number
  scheduled_start_time: string | null
  scheduled_end_time: string | null
  room_id: string
  room_code: string
  room_name: string
  original_staff_id: string
  original_staff_name: string
  effective_staff_id: string | null
  effective_staff_name: string | null
  substitute_assignment_id: string | null
  substitution_status: string
  section_names: string[]
  already_reported: boolean
  existing_report_code: string | null
}

export interface StudentReportingContext {
  student_id: string
  student_name: string
  register_number: string
  department_id: string
  department_code: string
  department_name: string
  academic_year_id: string
  academic_year_name: string
  semester_id: string
  semester_number: number
  semester_name: string
  section_id: string | null
  year_of_study: number
  section_name: string
  target_date: string
  is_working_day: boolean
  day_name: string
  can_report_session: boolean
  reason_if_unavailable: string | null
  sessions: StudentReportableSession[]
  categories: ReportCategoryItem[]
}

export interface ComplaintAttachmentItem {
  id: string
  file_name: string
  mime_type: string
  size_bytes: number
  uploader_role: string
  created_at: string
}

export interface ComplaintFacultyResponseItem {
  id: string
  report_id: string
  staff_id: string
  staff_name: string | null
  explanation: string
  submitted_at: string
  attachments: ComplaintAttachmentItem[]
}

export interface ComplaintReviewNoteItem {
  id: string
  author_user_id: string
  author_name: string | null
  note: string
  is_internal: boolean
  created_at: string
}

export interface ComplaintHistoryEventItem {
  id: string
  report_id: string | null
  incident_id: string | null
  action: string
  previous_status: string | null
  new_status: string | null
  actor_user_id: string | null
  actor_name: string | null
  actor_role: string | null
  reason_or_description: string | null
  metadata_json: Record<string, unknown> | null
  created_at: string
}

export interface StudentReportItem {
  id: string
  report_code: string
  incident_id: string | null
  report_date: string
  is_general_issue: boolean
  subject_code: string | null
  subject_name: string | null
  session_type: string | null
  is_combined_lab: boolean
  day_name: string | null
  start_period_number: number | null
  duration_periods: number | null
  scheduled_start_time: string | null
  scheduled_end_time: string | null
  room_code: string | null
  room_name: string | null
  original_staff_name: string | null
  effective_staff_name: string | null
  substitution_status_snapshot: string | null
  category_code: string
  category_name: string
  description: string
  additional_student_info: string | null
  info_requested_prompt: string | null
  info_requested_at: string | null
  status: ReportStatus
  priority: ReportPriority
  public_hod_response: string | null
  rejection_reason: string | null
  resolution_category: ResolutionCategory | null
  resolution_description: string | null
  resolved_at: string | null
  submitted_at: string
  updated_at: string
  attachments: ComplaintAttachmentItem[]
}

export interface StudentReportDetail extends StudentReportItem {
  student_name: string
  register_number: string
  department_name: string
  year_of_study: number
  section_name: string
  faculty_responses: ComplaintFacultyResponseItem[]
  history_events: ComplaintHistoryEventItem[]
}

export interface StudentReportListResponse {
  items: StudentReportItem[]
  total: number
  page: number
  page_size: number
}

export interface HodReportRow {
  id: string
  report_code: string
  incident_id: string | null
  incident_code: string | null
  related_report_count: number
  student_id: string
  student_name: string
  register_number: string
  department_id: string
  department_code: string
  year_of_study: number
  section_name: string
  report_date: string
  is_general_issue: boolean
  subject_code: string | null
  subject_name: string | null
  start_period_number: number | null
  duration_periods: number | null
  scheduled_start_time: string | null
  scheduled_end_time: string | null
  original_staff_name: string | null
  effective_staff_name: string | null
  room_code: string | null
  category_code: string
  category_name: string
  priority: ReportPriority
  status: ReportStatus
  is_shared_with_faculty: boolean
  submitted_at: string
  updated_at: string
}

export interface HodReportPageResponse {
  items: HodReportRow[]
  total: number
  page: number
  page_size: number
}

export interface VerificationEvidence {
  timetable_snapshot_present: boolean
  effective_timetable_status: string | null
  substitute_assignment_status: string | null
  leave_application_code: string | null
  room_booking_summary: string | null
  faculty_attendance_status: string
  student_attachment_count: number
  faculty_response_count: number
}

export interface HodReportDetail extends HodReportRow {
  department_name: string
  timetable_id: string | null
  timetable_version_number: number | null
  timetable_session_id: string | null
  substitute_assignment_id: string | null
  session_type: string | null
  is_combined_lab: boolean
  day_name: string | null
  room_name: string | null
  substitution_status_snapshot: string | null
  timetable_snapshot: Record<string, unknown> | null
  description: string
  additional_student_info: string | null
  info_requested_prompt: string | null
  info_requested_at: string | null
  assigned_reviewer_user_id: string | null
  assigned_reviewer_name: string | null
  shared_with_staff_id: string | null
  shared_with_staff_name: string | null
  shared_with_faculty_at: string | null
  public_hod_response: string | null
  rejection_reason: string | null
  verified_by_name: string | null
  verified_at: string | null
  resolution_category: ResolutionCategory | null
  resolution_description: string | null
  resolved_by_name: string | null
  resolved_at: string | null
  closed_at: string | null
  verification_evidence: VerificationEvidence
  attachments: ComplaintAttachmentItem[]
  review_notes: ComplaintReviewNoteItem[]
  faculty_responses: ComplaintFacultyResponseItem[]
  related_reports: HodReportRow[]
  history_events: ComplaintHistoryEventItem[]
}

export interface HodIncidentItem {
  id: string
  incident_code: string
  department_id: string
  department_code: string
  section_id: string | null
  report_date: string
  start_period_number: number | null
  duration_periods: number | null
  subject_code: string | null
  subject_name: string | null
  original_staff_name: string | null
  effective_staff_name: string | null
  room_code: string | null
  is_combined_lab: boolean
  participating_section_names: string[]
  primary_category_code: string
  primary_category_name: string
  report_count: number
  first_report_at: string
  latest_report_at: string
  priority: ReportPriority
  status: IncidentStatus
  assigned_reviewer_user_id: string | null
  is_shared_with_faculty: boolean
  resolution_category: ResolutionCategory | null
  resolution_description: string | null
  resolved_at: string | null
}

export interface HodIncidentDetail extends HodIncidentItem {
  timetable_session_id: string | null
  reports: HodReportRow[]
  review_notes: ComplaintReviewNoteItem[]
  history_events: ComplaintHistoryEventItem[]
}

export interface HodIncidentPageResponse {
  items: HodIncidentItem[]
  total: number
  page: number
  page_size: number
}

export interface HodDashboardSummary {
  total_reports: number
  new_reports: number
  pending_verification: number
  under_investigation: number
  verified_incidents: number
  resolved_reports: number
  rejected_reports: number
  closed_reports: number
  high_priority_incidents: number
  reports_received_today: number
}

export interface FacultyReportItem {
  id: string
  report_code: string
  report_date: string
  subject_code: string | null
  subject_name: string | null
  session_type: string | null
  is_combined_lab: boolean
  day_name: string | null
  start_period_number: number | null
  duration_periods: number | null
  scheduled_start_time: string | null
  scheduled_end_time: string | null
  room_code: string | null
  section_name: string
  year_of_study: number
  category_code: string
  category_name: string
  description: string
  status: ReportStatus
  resolution_category: ResolutionCategory | null
  resolution_description: string | null
  shared_with_faculty_at: string | null
  submitted_at: string
  responses: ComplaintFacultyResponseItem[]
}

export interface AnalyticsCountBucket {
  label: string
  count: number
  verified_count: number
}

export interface AnalyticsFacultySummary {
  staff_id: string
  staff_name: string
  total_reports: number
  verified_count: number
  resolved_count: number
  rejected_count: number
}

export interface HodReportAnalytics {
  total_reports: number
  verified_reports: number
  unverified_or_pending_reports: number
  class_not_conducted_reports: number
  pending_report_count: number
  average_verification_hours: number | null
  average_resolution_hours: number | null
  by_month: AnalyticsCountBucket[]
  by_category: AnalyticsCountBucket[]
  by_section: AnalyticsCountBucket[]
  by_subject: AnalyticsCountBucket[]
  by_status: AnalyticsCountBucket[]
  by_faculty: AnalyticsFacultySummary[]
  repeated_incidents: HodIncidentItem[]
}
