import { useQuery } from '@tanstack/react-query'
import { PageHeader } from '@/components/common/PageHeader'
import { TimetableGrid } from '@/components/timetable/TimetableGrid'
import { Card, CardContent } from '@/components/ui/card'
import { extractApiErrorMessage } from '@/services/api'
import { timetableService } from '@/services/timetableService'

export function FacultyTimetablePage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['my-faculty-published-timetable'],
    queryFn: () => timetableService.getMyFacultyPublished(),
    retry: false,
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="My Teaching Timetable"
        description="Published weekly class and laboratory schedule assigned to you."
      />

      {isLoading && (
        <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
          Loading published teaching timetable...
        </div>
      )}

      {error && (
        <Card>
          <CardContent className="p-6 text-sm text-[#64748B]">
            {extractApiErrorMessage(error)}
          </CardContent>
        </Card>
      )}

      {data && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-[#64748B]">Assigned Weekly Hours</div>
                <div className="mt-1 text-2xl font-bold text-[#142B4A]">
                  {data.workload.assigned_hours} / {data.workload.max_weekly_hours} hrs
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-[#64748B]">Free Periods</div>
                <div className="mt-1 text-2xl font-bold text-[#142B4A]">
                  {data.workload.free_periods_count}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-[#64748B]">Utilization</div>
                <div className="mt-1 text-2xl font-bold text-[#142B4A]">
                  {data.workload.utilization_percent}%
                </div>
              </CardContent>
            </Card>
          </div>

          <TimetableGrid grid={data.grid} />
        </>
      )}
    </div>
  )
}
