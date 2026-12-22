import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { CalendarDays } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { TimetableGrid } from '@/components/timetable/TimetableGrid'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { extractApiErrorMessage } from '@/services/api'
import { leaveSubService } from '@/services/leaveSubService'
import { timetableService } from '@/services/timetableService'

export function StudentTimetablePage() {
  const [targetDate, setTargetDate] = useState(new Date().toISOString().slice(0, 10))

  const { data, isLoading, error } = useQuery({
    queryKey: ['my-student-published-timetable'],
    queryFn: () => timetableService.getMyStudentPublished(),
    retry: false,
  })

  const { data: effectiveView } = useQuery({
    queryKey: ['effective-student-section', targetDate],
    queryFn: () => leaveSubService.getEffectiveMySection(targetDate),
    enabled: Boolean(targetDate),
    retry: false,
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="My Class Timetable"
        description="Published weekly schedule and daily substitute faculty updates for your section."
      />

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-4">
          <CardTitle className="flex items-center gap-2 text-base">
            <CalendarDays className="h-4 w-4 text-[#2563EB]" />
            Effective Daily Schedule & Substitute Updates
          </CardTitle>
          <div className="flex items-center gap-2">
            <Label htmlFor="stu-eff-date" className="text-xs">
              Date
            </Label>
            <Input
              id="stu-eff-date"
              type="date"
              value={targetDate}
              onChange={(e) => setTargetDate(e.target.value)}
              className="w-40"
            />
          </div>
        </CardHeader>
        <CardContent className="space-y-2">
          {!effectiveView ? (
            <p className="text-xs text-[#64748B]">
              Effective schedule overlay will appear once your section timetable is published.
            </p>
          ) : !effectiveView.is_working_day ? (
            <p className="text-xs text-[#64748B]">
              {effectiveView.day_name} is a non-working day.
            </p>
          ) : effectiveView.sessions.length === 0 ? (
            <p className="text-xs text-[#64748B]">
              No sessions scheduled for {effectiveView.target_date}.
            </p>
          ) : (
            effectiveView.sessions.map((s) => (
              <div
                key={`${s.timetable_session_id}-${s.start_period_number}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs"
              >
                <div>
                  <div className="font-semibold text-[#142B4A]">
                    Period {s.start_period_number} ({s.duration_periods}p) • {s.subject_code} —{' '}
                    {s.subject_name}
                  </div>
                  <div className="mt-0.5 text-[#64748B]">
                    Room: {s.room_code} • Faculty:{' '}
                    <strong className="text-[#142B4A]">
                      {s.is_substituted
                        ? `${s.effective_staff_name} (Substitute Faculty)`
                        : s.is_faculty_on_leave_unresolved
                          ? 'Pending Substitute Allocation'
                          : s.effective_staff_name}
                    </strong>
                  </div>
                </div>
                <Badge
                  variant={
                    s.is_substituted
                      ? 'info'
                      : s.is_faculty_on_leave_unresolved
                        ? 'warning'
                        : 'success'
                  }
                >
                  {s.is_substituted
                    ? 'Substitute Assigned'
                    : s.is_faculty_on_leave_unresolved
                      ? 'Schedule Update Pending'
                      : 'Regular'}
                </Badge>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {isLoading && (
        <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
          Loading class timetable...
        </div>
      )}

      {error && (
        <Card>
          <CardContent className="p-6 text-sm text-[#64748B]">
            {extractApiErrorMessage(error)}
          </CardContent>
        </Card>
      )}

      {data && <TimetableGrid grid={data} />}
    </div>
  )
}
