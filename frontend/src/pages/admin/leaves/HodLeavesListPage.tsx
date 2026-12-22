import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Eye, Search } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { leaveSubService } from '@/services/leaveSubService'
import type { LeaveApplicationStatus } from '@/types/api'

function statusVariant(status: LeaveApplicationStatus) {
  if (status === 'APPROVED') return 'success'
  if (status === 'PENDING') return 'warning'
  if (status === 'REJECTED') return 'error'
  return 'neutral'
}

export function HodLeavesListPage({ pendingOnly = false }: { pendingOnly?: boolean }) {
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>(pendingOnly ? 'PENDING' : '')
  const [leaveType, setLeaveType] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')

  const effectiveStatus = (pendingOnly ? 'PENDING' : statusFilter) || undefined

  const { data: leaves = [], isLoading } = useQuery({
    queryKey: [
      'hod-leaves-list',
      search,
      effectiveStatus,
      leaveType,
      dateFrom,
      dateTo,
    ],
    queryFn: () =>
      leaveSubService.listHodLeaves({
        search: search.trim() || undefined,
        status: effectiveStatus as LeaveApplicationStatus | undefined,
        leave_type: leaveType || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      }),
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title={pendingOnly ? 'Pending Leave Approvals' : 'Leave Applications'}
        description="Search, filter, inspect affected classes, and approve or reject faculty leave requests."
      />

      <Card>
        <CardContent className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <Label htmlFor="hod-lv-search">Search Faculty / ID</Label>
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-[#94A3B8]" />
              <Input
                id="hod-lv-search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Name or LV-..."
                className="pl-8"
              />
            </div>
          </div>

          {!pendingOnly && (
            <div>
              <Label htmlFor="hod-lv-status">Status</Label>
              <Select
                id="hod-lv-status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="">All Statuses</option>
                <option value="PENDING">Pending</option>
                <option value="APPROVED">Approved</option>
                <option value="REJECTED">Rejected</option>
                <option value="CANCELLED">Cancelled</option>
                <option value="DRAFT">Draft</option>
              </Select>
            </div>
          )}

          <div>
            <Label htmlFor="hod-lv-type">Leave Type</Label>
            <Select
              id="hod-lv-type"
              value={leaveType}
              onChange={(e) => setLeaveType(e.target.value)}
            >
              <option value="">All Types</option>
              <option value="CASUAL">Casual Leave</option>
              <option value="MEDICAL">Medical Leave</option>
              <option value="PERSONAL">Personal Leave</option>
              <option value="ON_DUTY">On-Duty Leave</option>
              <option value="EMERGENCY">Emergency Leave</option>
              <option value="OTHER">Other / Special</option>
            </Select>
          </div>

          <div>
            <Label htmlFor="hod-lv-from">From Date</Label>
            <Input
              id="hod-lv-from"
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
            />
          </div>

          <div>
            <Label htmlFor="hod-lv-to">To Date</Label>
            <Input
              id="hod-lv-to"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="overflow-x-auto p-0">
          {isLoading ? (
            <div className="p-8 text-center text-sm text-[#64748B]">
              Loading leave applications...
            </div>
          ) : leaves.length === 0 ? (
            <div className="p-8 text-center text-sm text-[#64748B]">
              No matching leave applications found.
            </div>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Application ID</th>
                  <th className="px-4 py-2.5 font-semibold">Faculty</th>
                  <th className="px-4 py-2.5 font-semibold">Dept / Type</th>
                  <th className="px-4 py-2.5 font-semibold">Dates</th>
                  <th className="px-4 py-2.5 font-semibold">Status</th>
                  <th className="px-4 py-2.5 font-semibold">Affected Classes</th>
                  <th className="px-4 py-2.5 text-right font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {leaves.map((lv) => (
                  <tr key={lv.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3 font-semibold text-[#142B4A]">
                      {lv.application_code}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-[#172033]">{lv.staff_name}</div>
                      <div className="text-[11px] text-[#64748B]">{lv.staff_code}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div>{lv.department_code}</div>
                      <div className="text-[11px] text-[#64748B]">{lv.leave_type}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div>
                        {lv.start_date} {lv.end_date !== lv.start_date ? `→ ${lv.end_date}` : ''}
                      </div>
                      <div className="text-[11px] text-[#64748B]">
                        {lv.is_partial_day
                          ? `P${lv.start_period_number}–P${lv.end_period_number}`
                          : 'Full Day'}
                      </div>
                    </td>
                    <td className="px-4 py-3 space-y-1">
                      <Badge variant={statusVariant(lv.status)}>{lv.status}</Badge>
                      {lv.cancellation_request_status === 'PENDING' && (
                        <div>
                          <Badge variant="warning">Cancel Req</Badge>
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {lv.affected_sessions_count} session(s)
                      {lv.status === 'APPROVED' && lv.affected_sessions_count > 0 && (
                        <div className="text-[11px] text-[#64748B]">
                          {lv.confirmed_substitutes_count} confirmed
                          {lv.unresolved_sessions_count > 0
                            ? ` • ${lv.unresolved_sessions_count} unresolved`
                            : ''}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button
                        type="button"
                        size="sm"
                        onClick={() => navigate(`/admin/leaves/${lv.id}`)}
                      >
                        <Eye className="mr-1 h-3.5 w-3.5" />
                        Review
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
