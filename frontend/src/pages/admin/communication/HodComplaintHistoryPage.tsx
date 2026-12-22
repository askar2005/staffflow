import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { History } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { classReportingService } from '@/services/classReportingService'
import type { ReportStatus } from '@/types/api'

export function HodComplaintHistoryPage() {
  const [statusFilter, setStatusFilter] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')

  const { data: events = [], isLoading } = useQuery({
    queryKey: ['hod-complaint-history', statusFilter, dateFrom, dateTo],
    queryFn: () =>
      classReportingService.listHodHistory({
        status_filter: statusFilter ? (statusFilter as ReportStatus) : undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        limit: 150,
      }),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-[#172033]">
          <History className="h-6 w-6 text-[#2563EB]" />
          Immutable Complaint Audit History
        </h1>
        <p className="mt-1 text-sm text-[#64748B]">
          Chronological, append-only audit log of all report submissions, verifications,
          clarifications, and resolutions.
        </p>
      </div>

      <Card className="grid gap-3 p-4 sm:grid-cols-3">
        <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Resulting Statuses</option>
          <option value="PENDING_VERIFICATION">Pending Verification</option>
          <option value="UNDER_INVESTIGATION">Under Investigation</option>
          <option value="VERIFIED">Verified</option>
          <option value="RESOLVED">Resolved</option>
          <option value="REJECTED">Rejected</option>
          <option value="CLOSED">Closed</option>
          <option value="REOPENED">Reopened</option>
        </Select>
        <Input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        <Input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
      </Card>

      <Card className="divide-y divide-[#E2E8F0]">
        {isLoading ? (
          <div className="p-6 text-sm text-[#64748B]">Loading audit trail...</div>
        ) : events.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#64748B]">No audit events found.</div>
        ) : (
          events.map((ev) => (
            <div key={ev.id} className="flex flex-wrap items-center justify-between gap-3 p-4 text-xs">
              <div className="space-y-0.5">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-[#142B4A]">
                    {ev.action.replace(/_/g, ' ')}
                  </span>
                  {ev.previous_status && ev.new_status && (
                    <span className="text-[#64748B]">
                      ({ev.previous_status} &rarr; {ev.new_status})
                    </span>
                  )}
                </div>
                {ev.reason_or_description && (
                  <p className="text-[#334155]">{ev.reason_or_description}</p>
                )}
                <p className="text-[11px] text-[#94A3B8]">
                  Actor: {ev.actor_name ?? ev.actor_role ?? 'SYSTEM'} ({ev.actor_role ?? 'SYSTEM'}) ·{' '}
                  {new Date(ev.created_at).toLocaleString()}
                </p>
              </div>
              {ev.report_id && (
                <Link
                  to={`/admin/communication/reports/${ev.report_id}`}
                  className="font-semibold text-[#2563EB] hover:underline"
                >
                  Open Report &rarr;
                </Link>
              )}
            </div>
          ))
        )}
      </Card>
    </div>
  )
}
