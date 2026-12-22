import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  BookOpen,
  Building2,
  CalendarRange,
  CheckSquare,
  DoorOpen,
  FlaskConical,
  GraduationCap,
  Layers,
  ListChecks,
  Plus,
  Upload,
  UserPlus,
  Users,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { PageHeader } from '@/components/common/PageHeader'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { extractApiErrorMessage } from '@/services/api'
import { dashboardService } from '@/services/dashboardService'

export function HodDashboardPage() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['hod-dashboard'],
    queryFn: () => dashboardService.getHodDashboard(),
  })

  if (isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="HOD Administration Dashboard"
          description="Real-time institutional overview across departments, faculty, students, and academic configuration."
        />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Card key={i}>
              <CardContent className="space-y-3">
                <Skeleton className="h-4 w-28" />
                <Skeleton className="h-8 w-16" />
                <Skeleton className="h-3 w-36" />
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="space-y-6">
        <PageHeader title="HOD Administration Dashboard" />
        <ErrorState
          message={extractApiErrorMessage(error, 'Failed to load dashboard metrics.')}
          onRetry={() => void refetch()}
        />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="HOD Administration Dashboard"
        description="Institutional overview built from live PostgreSQL records."
        breadcrumbs={[{ label: 'Admin' }, { label: 'Dashboard' }]}
        actions={
          <>
            <Link to="/admin/departments">
              <Button variant="outline" size="sm">
                <Plus className="h-3.5 w-3.5" />
                New Department
              </Button>
            </Link>
            <Link to="/admin/faculty">
              <Button variant="outline" size="sm">
                <UserPlus className="h-3.5 w-3.5" />
                Add Faculty
              </Button>
            </Link>
            <Link to="/admin/students">
              <Button variant="primary" size="sm">
                <Upload className="h-3.5 w-3.5" />
                Manage Students
              </Button>
            </Link>
          </>
        }
      />

      {/* Core Institutional KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardContent className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-[#64748B]">Total Departments</p>
              <p className="mt-2 text-2xl font-semibold tracking-tight text-[#172033]">
                {data.total_departments}
              </p>
              <p className="mt-1 text-xs text-[#64748B]">
                {data.active_departments} active
              </p>
            </div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#EFF6FF] text-[#2563EB]">
              <Building2 className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-[#64748B]">Total Faculty</p>
              <p className="mt-2 text-2xl font-semibold tracking-tight text-[#172033]">
                {data.total_faculty}
              </p>
              <p className="mt-1 text-xs text-[#64748B]">
                {data.active_faculty} active accounts
              </p>
            </div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#142B4A]/10 text-[#142B4A]">
              <Users className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-[#64748B]">Total Students</p>
              <p className="mt-2 text-2xl font-semibold tracking-tight text-[#172033]">
                {data.total_students}
              </p>
              <p className="mt-1 text-xs text-[#64748B]">
                {data.active_students} active accounts
              </p>
            </div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#F0FDF4] text-[#16A34A]">
              <GraduationCap className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-[#64748B]">Active Academic Year</p>
              {data.active_academic_year ? (
                <>
                  <p className="mt-2 text-xl font-semibold tracking-tight text-[#172033]">
                    {data.active_academic_year.name}
                  </p>
                  <p className="mt-1 text-xs text-[#64748B]">
                    {data.active_academic_year.semesters.length} semesters configured
                  </p>
                </>
              ) : (
                <>
                  <p className="mt-2 text-sm font-semibold text-[#D97706]">
                    Not configured
                  </p>
                  <Link
                    to="/admin/academic-years"
                    className="mt-1 inline-block text-xs font-medium text-[#2563EB] hover:underline"
                  >
                    Set active academic year
                  </Link>
                </>
              )}
            </div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#FFFBEB] text-[#D97706]">
              <CalendarRange className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Phase 2 Academic Configuration Summary Cards */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-[#172033]">
            Academic Configuration Summary
          </h2>
          <Link
            to="/admin/working-days"
            className="text-xs font-medium text-[#2563EB] hover:underline"
          >
            Configure Working Days & Periods &rarr;
          </Link>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Link to="/admin/semesters">
            <Card className="transition-colors hover:border-[#2563EB]">
              <CardContent className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-[#64748B]">Active Semester</p>
                  <p className="mt-1.5 text-lg font-semibold text-[#172033]">
                    {data.active_semester ? data.active_semester.name : 'Not set'}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">
                    {data.active_semester
                      ? data.active_academic_year?.name || ''
                      : 'Configure semester'}
                  </p>
                </div>
                <ListChecks className="h-5 w-5 text-[#2563EB]" />
              </CardContent>
            </Card>
          </Link>

          <Link to="/admin/sections">
            <Card className="transition-colors hover:border-[#2563EB]">
              <CardContent className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-[#64748B]">Total Sections</p>
                  <p className="mt-1.5 text-2xl font-semibold text-[#172033]">
                    {data.total_sections}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">
                    Configured class sections
                  </p>
                </div>
                <Layers className="h-5 w-5 text-[#142B4A]" />
              </CardContent>
            </Card>
          </Link>

          <Link to="/admin/subjects">
            <Card className="transition-colors hover:border-[#2563EB]">
              <CardContent className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-[#64748B]">Total Subjects</p>
                  <p className="mt-1.5 text-2xl font-semibold text-[#172033]">
                    {data.total_subjects}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">
                    {data.theory_subjects} Theory &middot; {data.practical_subjects} Practical
                    {data.integrated_subjects > 0
                      ? ` · ${data.integrated_subjects} Integrated`
                      : ''}
                  </p>
                </div>
                <BookOpen className="h-5 w-5 text-[#2563EB]" />
              </CardContent>
            </Card>
          </Link>

          <Link to="/admin/staff-eligibility">
            <Card className="transition-colors hover:border-[#2563EB]">
              <CardContent className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-[#64748B]">
                    Verified Staff Eligibility
                  </p>
                  <p className="mt-1.5 text-2xl font-semibold text-[#172033]">
                    {data.verified_eligibility_count}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">
                    HOD-approved subject mappings
                  </p>
                </div>
                <CheckSquare className="h-5 w-5 text-[#16A34A]" />
              </CardContent>
            </Card>
          </Link>

          <Link to="/admin/classrooms">
            <Card className="transition-colors hover:border-[#2563EB]">
              <CardContent className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-[#64748B]">Total Classrooms</p>
                  <p className="mt-1.5 text-2xl font-semibold text-[#172033]">
                    {data.total_classrooms}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">Lecture halls</p>
                </div>
                <DoorOpen className="h-5 w-5 text-[#142B4A]" />
              </CardContent>
            </Card>
          </Link>

          <Link to="/admin/laboratories">
            <Card className="transition-colors hover:border-[#2563EB]">
              <CardContent className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-[#64748B]">Total Laboratories</p>
                  <p className="mt-1.5 text-2xl font-semibold text-[#172033]">
                    {data.total_laboratories}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">Computer & specialized labs</p>
                </div>
                <FlaskConical className="h-5 w-5 text-[#2563EB]" />
              </CardContent>
            </Card>
          </Link>

          <Link to="/admin/subjects">
            <Card className="transition-colors hover:border-[#2563EB]">
              <CardContent className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-[#64748B]">Theory Subjects</p>
                  <p className="mt-1.5 text-2xl font-semibold text-[#172033]">
                    {data.theory_subjects}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">Classroom courses</p>
                </div>
                <BookOpen className="h-5 w-5 text-[#64748B]" />
              </CardContent>
            </Card>
          </Link>

          <Link to="/admin/subjects">
            <Card className="transition-colors hover:border-[#2563EB]">
              <CardContent className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-[#64748B]">Practical Subjects</p>
                  <p className="mt-1.5 text-2xl font-semibold text-[#172033]">
                    {data.practical_subjects}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">Laboratory courses</p>
                </div>
                <FlaskConical className="h-5 w-5 text-[#16A34A]" />
              </CardContent>
            </Card>
          </Link>
        </div>
      </div>

      {/* Department Overview + Recent Activities */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Department Overview</CardTitle>
              <CardDescription>
                Live faculty and student distribution across departments.
              </CardDescription>
            </div>
            <Link to="/admin/departments">
              <Button variant="ghost" size="sm">
                View all
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="p-0">
            {data.department_overview.length === 0 ? (
              <div className="p-5">
                <EmptyState
                  title="No departments created yet"
                  description="Create your first academic department before provisioning faculty and students."
                  icon={<Building2 className="h-5 w-5" />}
                  action={
                    <Link to="/admin/departments">
                      <Button variant="primary" size="sm">
                        Create Department
                      </Button>
                    </Link>
                  }
                />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow className="hover:bg-transparent">
                    <TableHead>Code</TableHead>
                    <TableHead>Department</TableHead>
                    <TableHead>Assigned HOD</TableHead>
                    <TableHead className="text-right">Faculty</TableHead>
                    <TableHead className="text-right">Students</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.department_overview.map((dept) => (
                    <TableRow key={dept.id}>
                      <TableCell className="font-semibold text-[#142B4A]">
                        {dept.code}
                      </TableCell>
                      <TableCell>{dept.name}</TableCell>
                      <TableCell className="text-[#64748B]">
                        {dept.hod_name || 'Unassigned'}
                      </TableCell>
                      <TableCell className="text-right font-medium">
                        {dept.faculty_count}
                      </TableCell>
                      <TableCell className="text-right font-medium">
                        {dept.student_count}
                      </TableCell>
                      <TableCell>
                        <StatusBadge active={dept.is_active} />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Activities</CardTitle>
            <CardDescription>Latest audit events recorded by the system.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.recent_activities.length === 0 ? (
              <EmptyState
                title="No activity logged yet"
                description="Administrative actions appear here."
                icon={<Activity className="h-5 w-5" />}
              />
            ) : (
              <ul className="space-y-4">
                {data.recent_activities.map((item) => (
                  <li
                    key={item.id}
                    className="border-b border-[#F1F5F9] pb-3 last:border-b-0 last:pb-0"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant="info">{item.action}</Badge>
                      <span className="text-[11px] text-[#94A3B8]">
                        {new Date(item.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-[#334155]">
                      {item.summary}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
