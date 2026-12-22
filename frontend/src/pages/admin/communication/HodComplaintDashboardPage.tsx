import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Clock,
  FileWarning,
  Layers,
  Search,
  ShieldCheck,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import {
  ReportPriorityBadge,
  ReportStatusBadge,
} from '@/components/reporting/ReportStatusBadge'
import { classReportingService } from '@/services/classReportingService'
import type { ReportStatus } from '@/types/api'

interface HodComplaintDashboardPageProps {
  defaultStatus?: ReportStatus | ''
  pageTitle?: string
  showSummaryCards?: boolean
}

export function HodComplaintDashboardPage({
  defaultStatus = '',
  pageTitle = 'Student-HOD Complaint Dashboard',
  showSummaryCards = true,
}: HodComplaintDashboardPageProps) {
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>(defaultStatus)
  const [categoryCode, setCategoryCode] = useState('')
  const [sectionName, setSectionName] = useState('')
  const [sortBy, setSortBy] = useState<'latest' | 'oldest' | 'priority'>('latest')
  const [page, setPage] = useState(1)

  const { data: summary } = useQuery({
    queryKey: ['hod-reports-summary'],
    queryFn: () => classReportingService.getHodSummary(),
    enabled: showSummaryCards,
  })

  const { data: categories = [] } = useQuery({
    queryKey: ['hod-report-categories'],
    queryFn: () => classReportingService.listCategories(false),
  })

  const activeStatus = defaultStatus || statusFilter

  const { data: reportPage, isLoading } = useQuery({
    queryKey: [
      'hod-reports-list',
      search,
      activeStatus,
      categoryCode,
      sectionName,
      sortBy,
      page,
    ],
    queryFn: () =>
      classReportingService.listHodReports({
        search: search.trim() || undefined,
        status_filter: activeStatus ? (activeStatus as ReportStatus) : undefined,
        category_code: categoryCode || undefined,
        section_name: sectionName.trim() || undefined,
        sort_by: sortBy,
        page,
        page_size: 15,
      }),
  })

  const reports = reportPage?.items ?? []
  const totalPages = Math.max(1, Math.ceil((reportPage?.total ?? 0) / 15))

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#172033]">{pageTitle}</h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Neutral verification, session incident grouping, and auditable resolution of student
            class reports.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/admin/communication/incidents">
            <Button variant="outline">
              <Layers className="h-4 w-4" />
              Session Incidents
            </Button>
          </Link>
          <Link to="/admin/communication/analytics">
            <Button variant="outline">
              <BarChart3 className="h-4 w-4" />
              Analytics
            </Button>
          </Link>
        </div>
      </div>

      {showSummaryCards && summary && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Card className="p-4">
            <p className="text-xs font-medium text-[#64748B]">Total Reports</p>
            <p className="mt-1 text-2xl font-bold text-[#172033]">{summary.total_reports}</p>
            <p className="mt-0.5 text-[11px] text-[#64748B]">
              Today: {summary.reports_received_today}
            </p>
          </Card>
          <Card className="p-4">
            <p className="flex items-center gap-1.5 text-xs font-medium text-amber-700">
              <Clock className="h-3.5 w-3.5" />
              Pending Verification
            </p>
            <p className="mt-1 text-2xl font-bold text-amber-800">
              {summary.pending_verification}
            </p>
            <p className="mt-0.5 text-[11px] text-[#64748B]">New: {summary.new_reports}</p>
          </Card>
          <Card className="p-4">
            <p className="flex items-center gap-1.5 text-xs font-medium text-[#2563EB]">
              <FileWarning className="h-3.5 w-3.5" />
              Under Investigation
            </p>
            <p className="mt-1 text-2xl font-bold text-[#142B4A]">
              {summary.under_investigation}
            </p>
            <p className="mt-0.5 text-[11px] text-[#64748B]">
              Verified Incidents: {summary.verified_incidents}
            </p>
          </Card>
          <Card className="p-4">
            <p className="flex items-center gap-1.5 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Resolved / Rejected
            </p>
            <p className="mt-1 text-2xl font-bold text-emerald-800">
              {summary.resolved_reports} / {summary.rejected_reports}
            </p>
            <p className="mt-0.5 text-[11px] text-[#64748B]">Closed: {summary.closed_reports}</p>
          </Card>
          <Card className="p-4">
            <p className="flex items-center gap-1.5 text-xs font-medium text-rose-700">
              <AlertTriangle className="h-3.5 w-3.5" />
              High-Priority Incidents
            </p>
            <p className="mt-1 text-2xl font-bold text-rose-700">
              {summary.high_priority_incidents}
            </p>
            <p className="mt-0.5 text-[11px] text-[#64748B]">3+ grouped reports</p>
          </Card>
        </div>
      )}

      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-5">
          <div className="relative md:col-span-2">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-[#94A3B8]" />
            <Input
              placeholder="Search report ID, student, reg no, subject..."
              className="pl-9"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
            />
          </div>
          {!defaultStatus && (
            <Select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value)
                setPage(1)
              }}
            >
              <option value="">All Statuses</option>
              <option value="PENDING_VERIFICATION">Pending Verification</option>
              <option value="UNDER_INVESTIGATION">Under Investigation</option>
              <option value="VERIFIED">Verified</option>
              <option value="RESOLVED">Resolved</option>
              <option value="REJECTED">Rejected</option>
              <option value="CLOSED">Closed</option>
              <option value="REOPENED">Reopened</option>
            </Select>
          )}
          <Select
            value={categoryCode}
            onChange={(e) => {
              setCategoryCode(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.code} value={c.code}>
                {c.name}
              </option>
            ))}
          </Select>
          <div className="flex gap-2">
            <Input
              placeholder="Sec (e.g. A)"
              value={sectionName}
              onChange={(e) => {
                setSectionName(e.target.value)
                setPage(1)
              }}
            />
            <Select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as 'latest' | 'oldest' | 'priority')}
            >
              <option value="latest">Latest</option>
              <option value="oldest">Oldest</option>
              <option value="priority">Priority</option>
            </Select>
          </div>
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
              <tr>
                <th className="px-4 py-3 font-semibold">Report ID</th>
                <th className="px-4 py-3 font-semibold">Student</th>
                <th className="px-4 py-3 font-semibold">Section</th>
                <th className="px-4 py-3 font-semibold">Subject & Period</th>
                <th className="px-4 py-3 font-semibold">Faculty</th>
                <th className="px-4 py-3 font-semibold">Category</th>
                <th className="px-4 py-3 font-semibold">Related</th>
                <th className="px-4 py-3 font-semibold">Priority</th>
                <th className="px-4 py-3 font-semibold">Status</th>
                <th className="px-4 py-3 font-semibold">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {isLoading ? (
                <tr>
                  <td colSpan={10} className="px-4 py-8 text-center text-[#64748B]">
                    Loading reports...
                  </td>
                </tr>
              ) : reports.length === 0 ? (
                <tr>
                  <td colSpan={10} className="px-4 py-8 text-center text-[#64748B]">
                    No class issue reports match the current filters.
                  </td>
                </tr>
              ) : (
                reports.map((r) => (
                  <tr key={r.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3 font-semibold text-[#142B4A]">
                      <div>{r.report_code}</div>
                      <div className="text-[10px] font-normal text-[#64748B]">{r.report_date}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-[#172033]">{r.student_name}</div>
                      <div className="text-[11px] text-[#64748B]">{r.register_number}</div>
                    </td>
                    <td className="px-4 py-3">
                      {r.department_code} Y{r.year_of_study}-{r.section_name}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-[#172033]">
                        {r.subject_code ? `${r.subject_code}` : 'General Issue'}
                      </div>
                      <div className="text-[11px] text-[#64748B]">
                        {r.start_period_number ? `P${r.start_period_number} (${r.room_code ?? ''})` : '—'}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-[#334155]">
                      {r.effective_staff_name ?? r.original_staff_name ?? '—'}
                    </td>
                    <td className="px-4 py-3 text-[#334155]">{r.category_name}</td>
                    <td className="px-4 py-3">
                      {r.incident_id ? (
                        <Link
                          to={`/admin/communication/incidents/${r.incident_id}`}
                          className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-[#142B4A] hover:bg-slate-200"
                        >
                          {r.related_report_count}
                        </Link>
                      ) : (
                        '1'
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <ReportPriorityBadge priority={r.priority} />
                    </td>
                    <td className="px-4 py-3">
                      <ReportStatusBadge status={r.status} />
                    </td>
                    <td className="px-4 py-3">
                      <Link to={`/admin/communication/reports/${r.id}`}>
                        <Button size="sm" variant="outline">
                          <ShieldCheck className="h-3.5 w-3.5" />
                          Review
                        </Button>
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        {totalPages > 1 && (
          <div className="flex items-center justify-between border-t border-[#E2E8F0] px-4 py-3 text-xs text-[#64748B]">
            <span>
              Page {page} of {totalPages} ({reportPage?.total ?? 0} reports)
            </span>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
