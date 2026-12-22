import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, CalendarDays, ClipboardCheck, ShieldAlert } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { leaveSubService } from '@/services/leaveSubService'

export function LeaveDashboardPage() {
  const navigate = useNavigate()
  const [effectiveDate, setEffectiveDate] = useState(new Date().toISOString().slice(0, 10))

  const { data: dash } = useQuery({
    queryKey: ['hod-leave-dashboard'],
    queryFn: () => leaveSubService.getHodDashboard(),
  })

  const { data: pendingLeaves = [] } = useQuery({
    queryKey: ['hod-leaves-pending-preview'],
    queryFn: () => leaveSubService.listHodLeaves({ status: 'PENDING' }),
  })

  const { data: effectiveOverview } = useQuery({
    queryKey: ['effective-overview', effectiveDate],
    queryFn: () => leaveSubService.getEffectiveOverview(effectiveDate),
    enabled: Boolean(effectiveDate),
  })

  const kpis = dash
    ? [
        ['Total Leave Requests', dash.total_applications, 'neutral'],
        ['Pending Approvals', dash.pending_applications, dash.pending_applications > 0 ? 'warning' : 'neutral'],
        ['Approved Leaves', dash.approved_applications, 'success'],
        ['Rejected Requests', dash.rejected_applications, 'neutral'],
        ["Today's Absences", dash.today_absences, dash.today_absences > 0 ? 'info' : 'neutral'],
        ['Upcoming Approved', dash.upcoming_approved_leaves, 'info'],
        ['Classes Needing Cover', dash.classes_requiring_substitute, dash.classes_requiring_substitute > 0 ? 'warning' : 'neutral'],
        ['Awaiting Confirmation', dash.substitutes_awaiting_confirmation, dash.substitutes_awaiting_confirmation > 0 ? 'info' : 'neutral'],
        ['Unresolved Sessions', dash.unresolved_sessions, dash.unresolved_sessions > 0 ? 'error' : 'success'],
      ]
    : []

  return (
    <div className="space-y-6">
      <PageHeader
        title="LeaveSub Dashboard"
        description="Monitor faculty leave approvals, today's absences, pending substitute confirmations, and unresolved sessions."
      />

      {dash && (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          {kpis.map(([label, val, variant]) => (
            <Card key={String(label)}>
              <CardContent className="p-4">
                <div className="text-xs text-[#64748B]">{label}</div>
                <div className="mt-1.5 flex items-center justify-between">
                  <span className="text-2xl font-bold text-[#142B4A]">{val}</span>
                  <Badge variant={variant as 'neutral' | 'info' | 'success' | 'warning' | 'error'}>
                    {Number(val) > 0 && variant === 'error'
                      ? 'Action'
                      : Number(val) > 0 && variant === 'warning'
                        ? 'Review'
                        : 'Live'}
                  </Badge>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2 text-base">
              <ClipboardCheck className="h-4 w-4 text-[#2563EB]" />
              Pending Leave Approvals ({pendingLeaves.length})
            </CardTitle>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => navigate('/admin/leaves/pending')}
            >
              View All
            </Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {pendingLeaves.length === 0 ? (
              <p className="text-xs text-[#64748B]">No pending leave applications.</p>
            ) : (
              pendingLeaves.slice(0, 6).map((lv) => (
                <div
                  key={lv.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs"
                >
                  <div>
                    <div className="font-semibold text-[#142B4A]">
                      {lv.staff_name} ({lv.staff_code}) • {lv.leave_type}
                    </div>
                    <div className="text-[#64748B]">
                      {lv.application_code} • {lv.start_date} to {lv.end_date} •{' '}
                      {lv.affected_sessions_count} affected session(s)
                    </div>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => navigate(`/admin/leaves/${lv.id}`)}
                  >
                    Review
                    <ArrowRight className="ml-1 h-3.5 w-3.5" />
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <CalendarDays className="h-4 w-4 text-[#2563EB]" />
              Effective Daily Timetable
            </CardTitle>
            <div className="flex items-center gap-2">
              <Label htmlFor="dash-eff-date" className="text-xs">
                Date
              </Label>
              <Input
                id="dash-eff-date"
                type="date"
                value={effectiveDate}
                onChange={(e) => setEffectiveDate(e.target.value)}
                className="w-38"
              />
            </div>
          </CardHeader>
          <CardContent className="space-y-2">
            {!effectiveOverview ? (
              <p className="text-xs text-[#64748B]">Loading effective schedule...</p>
            ) : !effectiveOverview.is_working_day ? (
              <p className="text-xs text-[#64748B]">
                {effectiveOverview.day_name} is configured as a non-working day.
              </p>
            ) : effectiveOverview.sessions.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No published sessions found for {effectiveOverview.day_name}.
              </p>
            ) : (
              effectiveOverview.sessions.slice(0, 8).map((s) => (
                <div
                  key={`${s.timetable_session_id}-${s.start_period_number}`}
                  className="flex items-center justify-between rounded-md border border-[#E2E8F0] p-2.5 text-xs"
                >
                  <div>
                    <div className="font-semibold text-[#142B4A]">
                      P{s.start_period_number} ({s.duration_periods}p) • {s.subject_code} (
                      {s.section_names.join(', ')})
                    </div>
                    <div className="text-[#64748B]">
                      {s.room_code} •{' '}
                      {s.is_substituted
                        ? `Sub: ${s.effective_staff_name} (for ${s.original_staff_name})`
                        : s.is_faculty_on_leave_unresolved
                          ? `Leave Unresolved (${s.original_staff_name})`
                          : s.effective_staff_name}
                    </div>
                  </div>
                  <Badge
                    variant={
                      s.is_substituted
                        ? 'info'
                        : s.is_faculty_on_leave_unresolved
                          ? 'error'
                          : 'success'
                    }
                  >
                    {s.is_substituted
                      ? 'Substituted'
                      : s.is_faculty_on_leave_unresolved
                        ? 'Unresolved'
                        : 'Regular'}
                  </Badge>
                </div>
              ))
            )}
            <div className="pt-2 text-right">
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => navigate('/admin/leaves/unresolved')}
              >
                <ShieldAlert className="mr-1.5 h-3.5 w-3.5" />
                Manage Substitutions & Unresolved
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
