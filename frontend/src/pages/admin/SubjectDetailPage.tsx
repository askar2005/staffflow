import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, BookOpen, CheckCircle2, Clock, FlaskConical, Users } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { ErrorState } from '@/components/common/ErrorState'
import { PageHeader } from '@/components/common/PageHeader'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { extractApiErrorMessage } from '@/services/api'
import { subjectService } from '@/services/subjectService'

export function SubjectDetailPage() {
  const { id } = useParams<{ id: string }>()

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['subject-detail', id],
    queryFn: () => subjectService.getById(id!),
    enabled: Boolean(id),
  })

  const { data: eligibleStaff = [] } = useQuery({
    queryKey: ['subject-eligible-staff', id],
    queryFn: () => subjectService.getEligibleStaff(id!),
    enabled: Boolean(id),
  })

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-48 w-full rounded-xl" />
      </div>
    )
  }

  if (error || !data) {
    return (
      <ErrorState
        message={extractApiErrorMessage(error, 'Failed to load subject details.')}
        onRetry={() => void refetch()}
      />
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${data.code} — ${data.name}`}
        description={`${data.department_name} · ${data.academic_year_name} · ${data.semester_name} · Year ${data.year_of_study}`}
        breadcrumbs={[
          { label: 'Admin', to: '/admin' },
          { label: 'Subjects', to: '/admin/subjects' },
          { label: data.code },
        ]}
        actions={
          <Link to="/admin/subjects">
            <Button variant="outline" size="sm">
              <ArrowLeft className="h-4 w-4" />
              Back to Subjects
            </Button>
          </Link>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-[#2563EB]" />
              Course Specification
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Status</span>
              <StatusBadge active={data.is_active} />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Type</span>
              <Badge variant="info">{data.subject_type}</Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Required Room</span>
              <Badge variant="navy">{data.required_room_type}</Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Credits</span>
              <span className="font-semibold">{data.credits}</span>
            </div>
            {data.description && (
              <p className="border-t border-[#F1F5F9] pt-3 text-xs text-[#475569]">
                {data.description}
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-[#2563EB]" />
              Weekly & Lab Configuration
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Theory Hours / Week</span>
              <span className="font-medium">{data.weekly_theory_hours}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Practical Hours / Week</span>
              <span className="font-medium">{data.weekly_practical_hours}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Total Weekly / Semester</span>
              <span className="font-semibold">
                {data.total_weekly_hours} / {data.total_semester_hours} hrs
              </span>
            </div>
            {data.lab_configuration && (
              <div className="space-y-2 border-t border-[#F1F5F9] pt-3 text-xs">
                <p className="flex items-center gap-1.5 font-semibold text-[#142B4A]">
                  <FlaskConical className="h-3.5 w-3.5" />
                  Lab Settings
                </p>
                <p>
                  Duration: {data.lab_configuration.lab_duration_minutes} mins (
                  {data.lab_configuration.consecutive_periods} consecutive periods)
                </p>
                <p>
                  Required Lab Capacity: {data.lab_configuration.required_lab_capacity} &middot;
                  Batches: {data.lab_configuration.batch_count}
                </p>
                <p>
                  Combined Sections:{' '}
                  {data.lab_configuration.allow_combined_sections
                    ? `Enabled (${data.lab_configuration.min_combined_sections}–${data.lab_configuration.max_combined_sections} sections)`
                    : 'Disabled'}
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Users className="h-4 w-4 text-[#2563EB]" />
              Eligible Faculty ({eligibleStaff.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {eligibleStaff.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No faculty mapped to this subject yet. Configure mappings in Staff Eligibility.
              </p>
            ) : (
              eligibleStaff.map((m) => (
                <div
                  key={m.id}
                  className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3"
                >
                  <div>
                    <p className="text-sm font-medium text-[#172033]">{m.staff_name}</p>
                    <p className="text-xs text-[#64748B]">
                      {m.staff_code} &middot; {m.qualification_basis || 'Mapped'}
                    </p>
                  </div>
                  <Badge variant={m.is_approved_for_timetable ? 'success' : 'warning'}>
                    <CheckCircle2 className="h-3 w-3" />
                    {m.is_approved_for_timetable ? 'Verified' : 'Pending'}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
