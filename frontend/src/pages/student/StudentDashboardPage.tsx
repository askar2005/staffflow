import { useQuery } from '@tanstack/react-query'
import {
  ArrowRight,
  Bell,
  BookOpen,
  Calendar,
  CalendarDays,
  CheckCircle2,
  Clock,
  FilePlus2,
  FileText,
  GraduationCap,
  Layers,
  MapPin,
  MessageSquare,
  UserCheck,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { ErrorState } from '@/components/common/ErrorState'
import { ReportStatusBadge } from '@/components/reporting/ReportStatusBadge'
import { Badge } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { extractApiErrorMessage } from '@/services/api'
import { classReportingService } from '@/services/classReportingService'
import { dashboardService } from '@/services/dashboardService'
import { notificationService } from '@/services/notificationService'
import type { StudentReportableSession } from '@/types/api'

function getTodayIso(): string {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

function getGreeting(hour: number): string {
  if (hour < 12) return 'Good Morning'
  if (hour < 17) return 'Good Afternoon'
  return 'Good Evening'
}

function formatOrdinalYear(year: number): string {
  if (year === 1) return '1st Year'
  if (year === 2) return '2nd Year'
  if (year === 3) return '3rd Year'
  return `${year}th Year`
}

function parseMinutes(hhmm: string | null): number | null {
  if (!hhmm || !hhmm.includes(':')) return null
  const [h, m] = hhmm.split(':').map(Number)
  if (Number.isNaN(h) || Number.isNaN(m)) return null
  return h * 60 + m
}

function getSessionTimingStatus(
  session: StudentReportableSession,
  nowMinutes: number
): 'COMPLETED' | 'CURRENT' | 'UPCOMING' | 'UNRESOLVED' {
  if (session.substitution_status === 'ON_LEAVE_UNRESOLVED') {
    return 'UNRESOLVED'
  }
  const start = parseMinutes(session.scheduled_start_time)
  const end = parseMinutes(session.scheduled_end_time)
  if (start !== null && end !== null) {
    if (nowMinutes >= end) return 'COMPLETED'
    if (nowMinutes >= start && nowMinutes < end) return 'CURRENT'
    return 'UPCOMING'
  }
  return 'UPCOMING'
}

const QUICK_ACTIONS = [
  {
    title: 'View Class Timetable',
    description: 'Weekly schedule and daily substitute updates',
    to: '/student/timetable',
    icon: CalendarDays,
  },
  {
    title: 'Report Class Issue',
    description: 'Flag missed classes or schedule discrepancies',
    to: '/student/reports/new',
    icon: FilePlus2,
  },
  {
    title: 'My Reports',
    description: 'Track HOD verification and resolution status',
    to: '/student/reports',
    icon: MessageSquare,
  },
  {
    title: 'Notifications',
    description: 'Class reminders and academic alerts',
    to: '/student/notifications',
    icon: Bell,
  },
] as const

export function StudentDashboardPage() {
  const todayIso = getTodayIso()
  const now = new Date()
  const nowMinutes = now.getHours() * 60 + now.getMinutes()
  const greeting = getGreeting(now.getHours())

  const {
    data: dashboardData,
    isLoading: dashboardLoading,
    error: dashboardError,
    refetch: refetchDashboard,
  } = useQuery({
    queryKey: ['student-dashboard'],
    queryFn: () => dashboardService.getStudentDashboard(),
  })

  const {
    data: scheduleCtx,
    isLoading: scheduleLoading,
    error: scheduleError,
    refetch: refetchSchedule,
  } = useQuery({
    queryKey: ['student-reporting-context', todayIso],
    queryFn: () => classReportingService.getStudentContext(todayIso),
    enabled: Boolean(dashboardData),
  })

  const { data: notificationsData, isLoading: notificationsLoading } = useQuery({
    queryKey: ['student-dashboard-notifications'],
    queryFn: () => notificationService.getFeed({ limit: 5, offset: 0 }),
    enabled: Boolean(dashboardData),
  })

  const { data: reportsData, isLoading: reportsLoading } = useQuery({
    queryKey: ['student-dashboard-recent-reports'],
    queryFn: () => classReportingService.listMyReports({ page: 1, page_size: 4 }),
    enabled: Boolean(dashboardData),
  })

  if (dashboardLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-24 w-full rounded-xl" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Skeleton className="h-24 rounded-xl" />
          <Skeleton className="h-24 rounded-xl" />
          <Skeleton className="h-24 rounded-xl" />
          <Skeleton className="h-24 rounded-xl" />
        </div>
        <div className="grid gap-6 lg:grid-cols-12">
          <Skeleton className="h-72 rounded-xl lg:col-span-8" />
          <Skeleton className="h-72 rounded-xl lg:col-span-4" />
        </div>
      </div>
    )
  }

  if (dashboardError || !dashboardData) {
    return (
      <ErrorState
        message={extractApiErrorMessage(dashboardError, 'Unable to load student portal.')}
        onRetry={() => void refetchDashboard()}
      />
    )
  }

  const { profile } = dashboardData
  const todaySessions = scheduleCtx?.sessions ?? []
  const recentNotifications = notificationsData?.items ?? []
  const unreadCount = notificationsData?.unread_count ?? 0
  const recentReports = reportsData?.items ?? []

  return (
    <div className="space-y-6">
      {/* Row 1: Welcome Section */}
      <div className="flex flex-col justify-between gap-4 rounded-xl border border-[#E2E8F0] bg-white p-5 shadow-xs sm:flex-row sm:items-center sm:p-6">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight text-[#172033] sm:text-2xl">
              {greeting}, {profile.full_name}!
            </h1>
            <Badge variant="info">{profile.academic_year_name}</Badge>
          </div>
          <p className="text-sm text-[#64748B]">
            Welcome to your academic dashboard. Here&apos;s your academic overview.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1.5 font-semibold text-[#142B4A]">
            {profile.register_number}
          </span>
          <span className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1.5 font-medium text-[#475569]">
            {profile.department_code} &middot; Batch {profile.batch_academic_year}
          </span>
        </div>
      </div>

      {/* Row 2: Four Compact Academic Overview Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-[#64748B]">Current Academic Year</p>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#EFF6FF] text-[#2563EB]">
              <Calendar className="h-4 w-4" />
            </div>
          </div>
          <p className="mt-2 text-lg font-semibold text-[#172033]">
            {profile.academic_year_name}
          </p>
          <p className="mt-0.5 text-xs text-[#64748B]">
            Batch {profile.batch_academic_year}
          </p>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-[#64748B]">Current Semester</p>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#EFF6FF] text-[#2563EB]">
              <BookOpen className="h-4 w-4" />
            </div>
          </div>
          <p className="mt-2 text-lg font-semibold text-[#172033]">
            {profile.semester_name}
          </p>
          <p className="mt-0.5 text-xs text-[#64748B]">{profile.department_name}</p>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-[#64748B]">Current Year of Study</p>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F0FDF4] text-[#16A34A]">
              <GraduationCap className="h-4 w-4" />
            </div>
          </div>
          <p className="mt-2 text-lg font-semibold text-[#172033]">
            {formatOrdinalYear(profile.current_year)}
          </p>
          <p className="mt-0.5 text-xs text-[#64748B]">
            Graduation {profile.graduation_year}
          </p>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-[#64748B]">Section</p>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F1F5F9] text-[#142B4A]">
              <Layers className="h-4 w-4" />
            </div>
          </div>
          <p className="mt-2 text-lg font-semibold text-[#172033]">
            Section {profile.section}
          </p>
          <p className="mt-0.5 text-xs text-[#64748B]">{profile.department_code}</p>
        </Card>
      </div>

      {/* Row 3: Today's Schedule (wider) + Recent Notifications (side) */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Clock className="h-4 w-4 text-[#2563EB]" />
                Today&apos;s Schedule
              </CardTitle>
              <CardDescription>
                {now.toLocaleDateString(undefined, {
                  weekday: 'long',
                  month: 'short',
                  day: 'numeric',
                  year: 'numeric',
                })}
              </CardDescription>
            </div>
            <Link
              to="/student/timetable"
              className="inline-flex items-center gap-1 text-xs font-semibold text-[#2563EB] hover:underline"
            >
              Full Timetable
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {scheduleLoading ? (
              <div className="space-y-2.5">
                <Skeleton className="h-16 w-full rounded-lg" />
                <Skeleton className="h-16 w-full rounded-lg" />
                <Skeleton className="h-16 w-full rounded-lg" />
              </div>
            ) : scheduleError ? (
              <ErrorState
                message={extractApiErrorMessage(scheduleError, "Unable to load today's schedule.")}
                onRetry={() => void refetchSchedule()}
              />
            ) : !scheduleCtx?.is_working_day || todaySessions.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] px-4 py-10 text-center">
                <CalendarDays className="mx-auto h-7 w-7 text-[#94A3B8]" />
                <p className="mt-2 text-sm font-medium text-[#172033]">
                  No classes scheduled for today.
                </p>
                {scheduleCtx?.reason_if_unavailable && (
                  <p className="mt-1 text-xs text-[#64748B]">
                    {scheduleCtx.reason_if_unavailable}
                  </p>
                )}
              </div>
            ) : (
              <div className="space-y-2.5">
                {todaySessions.map((s) => {
                  const status = getSessionTimingStatus(s, nowMinutes)
                  const isSub = s.substitution_status === 'CONFIRMED_SUBSTITUTE'
                  const isCurrent = status === 'CURRENT'
                  const isCompleted = status === 'COMPLETED'

                  return (
                    <div
                      key={`${s.timetable_session_id}-${s.start_period_number}`}
                      className={`flex flex-col justify-between gap-3 rounded-xl border p-3.5 transition-colors sm:flex-row sm:items-center ${
                        isCurrent
                          ? 'border-[#2563EB] bg-[#EFF6FF]/60'
                          : isCompleted
                            ? 'border-[#E2E8F0] bg-[#F8FAFC] opacity-80'
                            : 'border-[#E2E8F0] bg-white'
                      }`}
                    >
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded bg-[#142B4A] px-2 py-0.5 text-[11px] font-semibold text-white">
                            Period {s.start_period_number}
                            {s.duration_periods > 1
                              ? `–${s.start_period_number + s.duration_periods - 1}`
                              : ''}
                          </span>
                          <span className="text-sm font-semibold text-[#172033]">
                            {s.subject_code} — {s.subject_name}
                          </span>
                          <Badge variant={s.session_type === 'LAB' ? 'info' : 'neutral'}>
                            {s.is_combined_lab ? 'Combined Lab' : s.session_type}
                          </Badge>
                        </div>

                        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#64748B]">
                          <span className="inline-flex items-center gap-1">
                            <Clock className="h-3.5 w-3.5" />
                            {s.scheduled_start_time ?? '—'} – {s.scheduled_end_time ?? '—'}
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5" />
                            {s.room_code}
                            {s.room_name ? ` (${s.room_name})` : ''}
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <UserCheck className="h-3.5 w-3.5" />
                            {isSub ? (
                              <span className="font-medium text-[#2563EB]">
                                Substitute: {s.effective_staff_name}
                              </span>
                            ) : status === 'UNRESOLVED' ? (
                              <span className="font-medium text-[#D97706]">
                                Substitute Pending
                              </span>
                            ) : (
                              <span>{s.effective_staff_name ?? s.original_staff_name}</span>
                            )}
                          </span>
                        </div>
                      </div>

                      <div className="flex shrink-0 items-center gap-2">
                        {isSub && <Badge variant="info">Substitute</Badge>}
                        {status === 'CURRENT' && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[#2563EB] px-2.5 py-0.5 text-[11px] font-semibold text-white">
                            In Progress
                          </span>
                        )}
                        {status === 'COMPLETED' && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[#F0FDF4] px-2.5 py-0.5 text-[11px] font-semibold text-[#16A34A]">
                            <CheckCircle2 className="h-3 w-3" />
                            Completed
                          </span>
                        )}
                        {status === 'UPCOMING' && (
                          <span className="inline-flex items-center rounded-full bg-[#F1F5F9] px-2.5 py-0.5 text-[11px] font-semibold text-[#475569]">
                            Upcoming
                          </span>
                        )}
                        {status === 'UNRESOLVED' && (
                          <Badge variant="warning">Pending Update</Badge>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Bell className="h-4 w-4 text-[#2563EB]" />
                Recent Notifications
                {unreadCount > 0 && (
                  <span className="rounded-full bg-[#2563EB] px-2 py-0.5 text-[10px] font-semibold text-white">
                    {unreadCount}
                  </span>
                )}
              </CardTitle>
              <CardDescription>Latest academic updates</CardDescription>
            </div>
            <Link
              to="/student/notifications"
              className="text-xs font-semibold text-[#2563EB] hover:underline"
            >
              View All
            </Link>
          </CardHeader>
          <CardContent>
            {notificationsLoading ? (
              <div className="space-y-2.5">
                <Skeleton className="h-14 w-full rounded-lg" />
                <Skeleton className="h-14 w-full rounded-lg" />
                <Skeleton className="h-14 w-full rounded-lg" />
              </div>
            ) : recentNotifications.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] px-4 py-8 text-center">
                <Bell className="mx-auto h-6 w-6 text-[#94A3B8]" />
                <p className="mt-2 text-xs font-medium text-[#172033]">No notifications yet.</p>
                <p className="mt-0.5 text-[11px] text-[#64748B]">
                  Class reminders and report updates will appear here.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-[#F1F5F9]">
                {recentNotifications.map((n) => (
                  <div key={n.id} className="flex items-start gap-2.5 py-2.5 first:pt-0 last:pb-0">
                    <span
                      className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                        n.is_read ? 'bg-slate-300' : 'bg-[#2563EB]'
                      }`}
                      aria-label={n.is_read ? 'Read' : 'Unread'}
                    />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-semibold text-[#172033]">{n.title}</p>
                      <p className="line-clamp-2 text-[11px] text-[#64748B]">{n.message}</p>
                      <p className="mt-1 text-[10px] text-[#94A3B8]">
                        {new Date(n.created_at).toLocaleString()}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Row 4: Quick Actions + My Recent Reports */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Quick Actions</CardTitle>
            <CardDescription>Navigate directly to key student tools</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2">
            {QUICK_ACTIONS.map((action) => {
              const Icon = action.icon
              return (
                <Link
                  key={action.to}
                  to={action.to}
                  className="group flex flex-col justify-between rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 transition-colors hover:border-[#2563EB]/40 hover:bg-[#EFF6FF]/40"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-white text-[#2563EB] shadow-2xs">
                      <Icon className="h-4 w-4" />
                    </div>
                    <ArrowRight className="h-3.5 w-3.5 text-[#94A3B8] transition-transform group-hover:translate-x-0.5 group-hover:text-[#2563EB]" />
                  </div>
                  <div className="mt-3">
                    <p className="text-xs font-semibold text-[#172033]">{action.title}</p>
                    <p className="mt-0.5 text-[11px] text-[#64748B]">{action.description}</p>
                  </div>
                </Link>
              )
            })}
          </CardContent>
        </Card>

        <Card className="lg:col-span-7">
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <FileText className="h-4 w-4 text-[#2563EB]" />
                My Recent Reports
              </CardTitle>
              <CardDescription>Your latest submitted class issue reports</CardDescription>
            </div>
            <Link
              to="/student/reports"
              className="text-xs font-semibold text-[#2563EB] hover:underline"
            >
              View All
            </Link>
          </CardHeader>
          <CardContent>
            {reportsLoading ? (
              <div className="space-y-2.5">
                <Skeleton className="h-14 w-full rounded-lg" />
                <Skeleton className="h-14 w-full rounded-lg" />
              </div>
            ) : recentReports.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] px-4 py-8 text-center">
                <MessageSquare className="mx-auto h-6 w-6 text-[#94A3B8]" />
                <p className="mt-2 text-xs font-medium text-[#172033]">
                  No reports submitted yet.
                </p>
                <Link
                  to="/student/reports/new"
                  className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-[#2563EB] hover:underline"
                >
                  Report a Class Issue
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            ) : (
              <div className="divide-y divide-[#F1F5F9]">
                {recentReports.map((rep) => (
                  <Link
                    key={rep.id}
                    to="/student/reports"
                    className="flex flex-wrap items-center justify-between gap-2 py-3 first:pt-0 last:pb-0 hover:bg-[#F8FAFC]/60"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-[#142B4A]">
                          {rep.report_code}
                        </span>
                        <span className="truncate text-xs font-semibold text-[#172033]">
                          {rep.category_name}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-[#64748B]">
                        {rep.subject_code
                          ? `${rep.subject_code} — ${rep.subject_name}`
                          : 'General Academic Issue'}{' '}
                        &middot; {rep.report_date}
                      </p>
                    </div>
                    <ReportStatusBadge status={rep.status} />
                  </Link>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
