import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, BookOpen, GraduationCap, Mail, Phone } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { ErrorState } from '@/components/common/ErrorState'
import { PageHeader } from '@/components/common/PageHeader'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { extractApiErrorMessage } from '@/services/api'
import { facultyService } from '@/services/facultyService'

export function FacultyProfilePage() {
  const { id } = useParams<{ id: string }>()

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['faculty-detail', id],
    queryFn: () => facultyService.getById(id!),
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
        message={extractApiErrorMessage(error, 'Failed to load faculty profile.')}
        onRetry={() => void refetch()}
      />
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={data.full_name}
        description={`${data.staff_id} · ${data.designation} · ${data.department_name}`}
        breadcrumbs={[
          { label: 'Admin', to: '/admin' },
          { label: 'Faculty', to: '/admin/faculty' },
          { label: data.staff_id },
        ]}
        actions={
          <Link to="/admin/faculty">
            <Button variant="outline" size="sm">
              <ArrowLeft className="h-4 w-4" />
              Back to Faculty
            </Button>
          </Link>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Profile & Employment</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Account Status</span>
              <StatusBadge active={data.is_active} />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Employment</span>
              <Badge variant="info">{data.employment_status}</Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Department</span>
              <span className="font-medium text-[#172033]">
                {data.department_code} — {data.department_name}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Max Weekly Workload</span>
              <span className="font-semibold text-[#172033]">
                {data.max_weekly_workload} hrs / week
              </span>
            </div>
            <div className="border-t border-[#F1F5F9] pt-3 space-y-2">
              <p className="flex items-center gap-2 text-xs text-[#475569]">
                <Mail className="h-3.5 w-3.5 text-[#64748B]" />
                {data.email}
              </p>
              <p className="flex items-center gap-2 text-xs text-[#475569]">
                <Phone className="h-3.5 w-3.5 text-[#64748B]" />
                {data.phone}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <GraduationCap className="h-4 w-4 text-[#2563EB]" />
              Qualifications ({data.qualifications.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.qualifications.map((q) => (
              <div
                key={q.id}
                className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3"
              >
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold text-[#172033]">{q.qualification}</p>
                  {q.is_primary && <Badge variant="navy">Primary</Badge>}
                </div>
                <p className="mt-0.5 text-xs text-[#475569]">{q.specialization}</p>
                {(q.institution || q.year_of_passing) && (
                  <p className="mt-1 text-[11px] text-[#64748B]">
                    {[q.institution, q.year_of_passing].filter(Boolean).join(' · ')}
                  </p>
                )}
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-[#2563EB]" />
              Subject Eligibility ({data.subject_eligibilities.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {data.subject_eligibilities.length === 0 ? (
              <p className="text-xs text-[#64748B]">No subjects assigned yet.</p>
            ) : (
              data.subject_eligibilities.map((subj) => (
                <div
                  key={subj.id}
                  className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3"
                >
                  <div>
                    <p className="text-xs font-semibold text-[#142B4A]">
                      {subj.subject_code}
                    </p>
                    <p className="text-sm text-[#172033]">{subj.subject_name}</p>
                  </div>
                  {subj.semester_number && (
                    <Badge variant="neutral">Sem {subj.semester_number}</Badge>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
