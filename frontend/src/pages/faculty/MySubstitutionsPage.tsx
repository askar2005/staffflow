import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { CalendarCheck2 } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAuth } from '@/context/auth-context'
import { leaveSubService } from '@/services/leaveSubService'
import { apiClient } from '@/services/api'

export function MySubstitutionsPage() {
  const { authData } = useAuth()
  const [targetDate, setTargetDate] = useState(new Date().toISOString().slice(0, 10))

  const { data: mySubs = [], isLoading } = useQuery({
    queryKey: ['my-substitutions'],
    queryFn: () => leaveSubService.listMySubstitutions(),
  })

  // Resolve current faculty staff profile id cleanly from published timetable or faculty profile endpoint
  const { data: myStaffGrid } = useQuery({
    queryKey: ['my-faculty-published-for-id'],
    queryFn: async () => {
      const res = await apiClient.get<{ grid: { entity_id: string } }>(
        '/timetables/published/my-faculty',
      )
      return res.data
    },
    enabled: Boolean(authData?.user.id),
    retry: false,
  })
  const staffId = myStaffGrid?.grid?.entity_id

  const { data: effectiveView } = useQuery({
    queryKey: ['effective-staff', staffId, targetDate],
    queryFn: () => leaveSubService.getEffectiveStaff(staffId!, targetDate),
    enabled: Boolean(staffId && targetDate),
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="My Substitute Classes"
        description="View HOD-confirmed substitute classes assigned to you and inspect your effective daily teaching schedule."
      />

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <CalendarCheck2 className="h-4 w-4 text-[#2563EB]" />
            Confirmed Substitute Cover Assignments ({mySubs.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto p-0">
          {isLoading ? (
            <div className="p-6 text-center text-xs text-[#64748B]">Loading assignments...</div>
          ) : mySubs.length === 0 ? (
            <div className="p-6 text-center text-xs text-[#64748B]">
              No substitute classes are currently assigned to you.
            </div>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-y border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Date / Day</th>
                  <th className="px-4 py-2.5 font-semibold">Period</th>
                  <th className="px-4 py-2.5 font-semibold">Subject</th>
                  <th className="px-4 py-2.5 font-semibold">Section(s)</th>
                  <th className="px-4 py-2.5 font-semibold">Room / Lab</th>
                  <th className="px-4 py-2.5 font-semibold">Covering For</th>
                  <th className="px-4 py-2.5 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {mySubs.map((sub) => (
                  <tr key={sub.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-2.5 font-medium text-[#142B4A]">
                      {sub.session_date} ({sub.day_name})
                    </td>
                    <td className="px-4 py-2.5">
                      P{sub.start_period_number} ({sub.duration_periods}p)
                    </td>
                    <td className="px-4 py-2.5 font-semibold text-[#142B4A]">
                      {sub.subject_code} — {sub.subject_name}
                    </td>
                    <td className="px-4 py-2.5">{sub.section_names.join(', ')}</td>
                    <td className="px-4 py-2.5">{sub.room_code}</td>
                    <td className="px-4 py-2.5">{sub.original_staff_name}</td>
                    <td className="px-4 py-2.5">
                      <Badge variant="success">{sub.status}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      {staffId && (
        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-4">
            <CardTitle className="text-base">Effective Daily Teaching Schedule</CardTitle>
            <div className="flex items-center gap-2">
              <Label htmlFor="fac-eff-date" className="text-xs">
                Date
              </Label>
              <Input
                id="fac-eff-date"
                type="date"
                value={targetDate}
                onChange={(e) => setTargetDate(e.target.value)}
                className="w-40"
              />
            </div>
          </CardHeader>
          <CardContent className="space-y-2">
            {!effectiveView ? (
              <p className="text-xs text-[#64748B]">Loading effective schedule...</p>
            ) : !effectiveView.is_working_day ? (
              <p className="text-xs text-[#64748B]">
                {effectiveView.day_name} is a non-working day.
              </p>
            ) : effectiveView.sessions.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No classes scheduled for {effectiveView.target_date}.
              </p>
            ) : (
              effectiveView.sessions.map((s) => (
                <div
                  key={`${s.timetable_session_id}-${s.start_period_number}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E2E8F0] p-3 text-xs"
                >
                  <div>
                    <div className="font-semibold text-[#142B4A]">
                      Period {s.start_period_number} ({s.duration_periods}p) • {s.subject_code} —{' '}
                      {s.subject_name}
                    </div>
                    <div className="text-[#64748B]">
                      {s.room_code} • Sections: {s.section_names.join(', ')}
                    </div>
                  </div>
                  <Badge
                    variant={
                      s.substitution_status === 'CONFIRMED_SUBSTITUTE'
                        ? 'info'
                        : s.substitution_status === 'ON_LEAVE_UNRESOLVED'
                          ? 'warning'
                          : 'success'
                    }
                  >
                    {s.substitution_status === 'CONFIRMED_SUBSTITUTE'
                      ? `Substitute Cover for ${s.original_staff_name}`
                      : s.substitution_status === 'ON_LEAVE_UNRESOLVED'
                        ? 'On Leave'
                        : 'Regular Class'}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}
