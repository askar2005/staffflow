import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Calendar, GraduationCap, Mail, Phone } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { ErrorState } from '@/components/common/ErrorState'
import { PageHeader } from '@/components/common/PageHeader'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { extractApiErrorMessage } from '@/services/api'
import { studentService } from '@/services/studentService'

export function StudentProfilePage() {
  const { id } = useParams<{ id: string }>()

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['student-detail', id],
    queryFn: () => studentService.getById(id!),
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
        message={extractApiErrorMessage(error, 'Failed to load student profile.')}
        onRetry={() => void refetch()}
      />
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={data.full_name}
        description={`${data.register_number} · ${data.department_name}`}
        breadcrumbs={[
          { label: 'Admin', to: '/admin' },
          { label: 'Students', to: '/admin/students' },
          { label: data.register_number },
        ]}
        actions={
          <Link to="/admin/students">
            <Button variant="outline" size="sm">
              <ArrowLeft className="h-4 w-4" />
              Back to Students
            </Button>
          </Link>
        }
      />

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <GraduationCap className="h-4 w-4 text-[#2563EB]" />
              Identity & Contact
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Account Status</span>
              <StatusBadge active={data.is_active} />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Register Number</span>
              <span className="font-semibold text-[#142B4A]">{data.register_number}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Department</span>
              <span className="font-medium text-[#172033]">
                {data.department_code} — {data.department_name}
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
              <Calendar className="h-4 w-4 text-[#2563EB]" />
              Academic Placement
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Academic Year</span>
              <Badge variant="info">{data.academic_year_name}</Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Current Year</span>
              <span className="font-medium text-[#172033]">Year {data.current_year}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Semester</span>
              <span className="font-medium text-[#172033]">{data.semester_name}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Section</span>
              <Badge variant="navy">Section {data.section}</Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Admission Year</span>
              <span className="font-medium text-[#172033]">{data.admission_year}</span>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
