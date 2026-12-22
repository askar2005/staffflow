import { useQuery } from '@tanstack/react-query'
import {
  BookOpen,
  CalendarClock,
  CalendarOff,
  Clock,
  GraduationCap,
  Mail,
  Phone,
  Repeat,
} from 'lucide-react'
import { ErrorState } from '@/components/common/ErrorState'
import { PageHeader } from '@/components/common/PageHeader'
import { StatusBadge } from '@/components/common/StatusBadge'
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
import { dashboardService } from '@/services/dashboardService'

const UPCOMING_MODULES = [
  {
    title: 'Weekly Teaching Timetable',
    description: 'Automated class schedules and room assignments.',
    icon: CalendarClock,
  },
  {
    title: 'Workload Allocation Tracker',
    description: 'Live weekly teaching hour distribution against your cap.',
    icon: Clock,
  },
  {
    title: 'Faculty Leave Management',
    description: 'Submit leave requests and track HOD approvals.',
    icon: CalendarOff,
  },
  {
    title: 'Substitute Faculty Allocation',
    description: 'Automated substitute assignments and coverage notifications.',
    icon: Repeat,
  },
]

export function FacultyDashboardPage() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['faculty-dashboard'],
    queryFn: () => dashboardService.getFacultyDashboard(),
  })

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-44 w-full rounded-xl" />
      </div>
    )
  }

  if (error || !data) {
    return (
      <ErrorState
        message={extractApiErrorMessage(error, 'Unable to load faculty workspace.')}
        onRetry={() => void refetch()}
      />
    )
  }

  const { user, profile } = data

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome, ${profile.full_name}`}
        description={`${profile.staff_id} · ${profile.designation} · ${profile.department_name}`}
        breadcrumbs={[{ label: 'Faculty' }, { label: 'Overview' }]}
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Account & Department</CardTitle>
            <CardDescription>Provisioned institutional profile</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Account Status</span>
              <StatusBadge active={user.is_active && profile.is_active} />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Staff ID</span>
              <span className="font-semibold text-[#142B4A]">{profile.staff_id}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Department</span>
              <span className="font-medium text-[#172033]">
                {profile.department_code} — {profile.department_name}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Employment</span>
              <Badge variant="info">{profile.employment_status}</Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Max Weekly Workload</span>
              <span className="font-semibold text-[#172033]">
                {profile.max_weekly_workload} hrs / week
              </span>
            </div>
            <div className="border-t border-[#F1F5F9] pt-3 space-y-1.5">
              <p className="flex items-center gap-2 text-xs text-[#475569]">
                <Mail className="h-3.5 w-3.5 text-[#64748B]" />
                {profile.email}
              </p>
              <p className="flex items-center gap-2 text-xs text-[#475569]">
                <Phone className="h-3.5 w-3.5 text-[#64748B]" />
                {profile.phone}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <GraduationCap className="h-4 w-4 text-[#2563EB]" />
              Qualifications
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {profile.qualifications.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No qualifications recorded yet. Administration can add academic credentials to your profile.
              </p>
            ) : (
              profile.qualifications.map((q) => (
                <div
                  key={q.id}
                  className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3"
                >
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-semibold text-[#172033]">{q.qualification}</p>
                    {q.is_primary && <Badge variant="navy">Primary</Badge>}
                  </div>
                  <p className="mt-0.5 text-xs text-[#475569]">{q.specialization}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-[#2563EB]" />
              Subject Eligibility
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {profile.subject_eligibilities.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No eligible subjects have been assigned by your HOD yet.
              </p>
            ) : (
              profile.subject_eligibilities.map((s) => (
                <div
                  key={s.id}
                  className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3"
                >
                  <div>
                    <p className="text-xs font-semibold text-[#142B4A]">
                      {s.subject_code}
                    </p>
                    <p className="text-sm text-[#172033]">{s.subject_name}</p>
                  </div>
                  {s.semester_number && (
                    <Badge variant="neutral">Sem {s.semester_number}</Badge>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Upcoming Modules (Phase 2 & Beyond)</CardTitle>
          <CardDescription>
            These modules are scheduled for upcoming StaffFlow phases and are disabled in Phase 1.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {UPCOMING_MODULES.map((mod) => {
            const Icon = mod.icon
            return (
              <div
                key={mod.title}
                className="rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] p-4"
              >
                <div className="mb-2 flex items-center justify-between">
                  <Icon className="h-4 w-4 text-[#64748B]" />
                  <Badge variant="neutral">Phase 2</Badge>
                </div>
                <p className="text-sm font-semibold text-[#172033]">{mod.title}</p>
                <p className="mt-1 text-xs text-[#64748B]">{mod.description}</p>
              </div>
            )
          })}
        </CardContent>
      </Card>
    </div>
  )
}
