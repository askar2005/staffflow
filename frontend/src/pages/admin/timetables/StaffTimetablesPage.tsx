import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Users } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { TimetableGrid } from '@/components/timetable/TimetableGrid'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { timetableService } from '@/services/timetableService'

export function StaffTimetablesPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const urlTimetableId = searchParams.get('timetableId') ?? ''
  const [manualStaffId, setManualStaffId] = useState('')

  const { data: timetables = [] } = useQuery({
    queryKey: ['timetables-list'],
    queryFn: () => timetableService.list(),
  })

  const activeTimetableId = useMemo(() => {
    if (urlTimetableId && timetables.some((t) => t.id === urlTimetableId)) return urlTimetableId
    return timetables[0]?.id ?? ''
  }, [timetables, urlTimetableId])

  const { data: workloads = [] } = useQuery({
    queryKey: ['staff-workloads', activeTimetableId],
    queryFn: () => timetableService.listStaffWorkloads(activeTimetableId),
    enabled: Boolean(activeTimetableId),
  })

  const activeStaffId = useMemo(() => {
    if (manualStaffId && workloads.some((w) => w.staff_id === manualStaffId)) {
      return manualStaffId
    }
    return workloads[0]?.staff_id ?? ''
  }, [manualStaffId, workloads])

  const { data: staffView, isLoading } = useQuery({
    queryKey: ['staff-grid', activeTimetableId, activeStaffId],
    queryFn: () => timetableService.getStaffGrid(activeTimetableId, activeStaffId),
    enabled: Boolean(activeTimetableId && activeStaffId),
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Staff Timetables"
        description="Faculty schedules automatically derived from the unified timetable allocations, including workload utilization and free periods."
      />

      <Card>
        <CardContent className="flex flex-wrap items-end gap-4 p-4">
          <div className="min-w-[240px]">
            <Label htmlFor="st-tt-select">Timetable Run</Label>
            <Select
              id="st-tt-select"
              value={activeTimetableId}
              onChange={(e) => setSearchParams({ timetableId: e.target.value })}
            >
              {timetables.length === 0 && <option value="">No timetables available</option>}
              {timetables.map((tt) => (
                <option key={tt.id} value={tt.id}>
                  {tt.name} — {tt.status}
                </option>
              ))}
            </Select>
          </div>

          <div className="min-w-[260px]">
            <Label htmlFor="st-member-select">Faculty Member</Label>
            <Select
              id="st-member-select"
              value={activeStaffId}
              onChange={(e) => setManualStaffId(e.target.value)}
            >
              {workloads.map((w) => (
                <option key={w.staff_id} value={w.staff_id}>
                  {w.staff_name} ({w.staff_code}) — {w.assigned_hours}/{w.max_weekly_hours} hrs
                </option>
              ))}
            </Select>
          </div>
        </CardContent>
      </Card>

      {staffView && (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-[#64748B]">Assigned Weekly Hours</div>
                <div className="mt-1 text-2xl font-bold text-[#142B4A]">
                  {staffView.workload.assigned_hours} hrs
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-[#64748B]">Allowed Workload Range</div>
                <div className="mt-1 text-2xl font-bold text-[#142B4A]">
                  {staffView.workload.min_weekly_hours ?? 0} –{' '}
                  {staffView.workload.max_weekly_hours} hrs
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-[#64748B]">Free Periods / Week</div>
                <div className="mt-1 text-2xl font-bold text-[#142B4A]">
                  {staffView.workload.free_periods_count}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-[#64748B]">Workload Utilization</div>
                <div className="mt-1 flex items-center gap-2 text-2xl font-bold text-[#142B4A]">
                  {staffView.workload.utilization_percent}%
                  <Badge
                    variant={
                      staffView.workload.utilization_percent > 100
                        ? 'error'
                        : staffView.workload.utilization_percent >= 50
                          ? 'success'
                          : 'neutral'
                    }
                  >
                    {staffView.workload.sessions_count} classes
                  </Badge>
                </div>
              </CardContent>
            </Card>
          </div>

          <TimetableGrid grid={staffView.grid} />
        </>
      )}

      {isLoading && (
        <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
          Loading faculty timetable...
        </div>
      )}

      {workloads.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Users className="h-4 w-4 text-[#2563EB]" />
              Faculty Workload Summary ({workloads.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto p-0">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Faculty</th>
                  <th className="px-4 py-2.5 font-semibold">Dept</th>
                  <th className="px-4 py-2.5 font-semibold">Assigned Hrs</th>
                  <th className="px-4 py-2.5 font-semibold">Max Limit</th>
                  <th className="px-4 py-2.5 font-semibold">Free Periods</th>
                  <th className="px-4 py-2.5 font-semibold">Utilization</th>
                  <th className="px-4 py-2.5 text-right font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {workloads.map((w) => (
                  <tr key={w.staff_id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-2.5 font-medium text-[#142B4A]">
                      {w.staff_name}{' '}
                      <span className="text-[#64748B]">({w.staff_code})</span>
                    </td>
                    <td className="px-4 py-2.5">{w.department_code}</td>
                    <td className="px-4 py-2.5 font-semibold">{w.assigned_hours}</td>
                    <td className="px-4 py-2.5">{w.max_weekly_hours}</td>
                    <td className="px-4 py-2.5">{w.free_periods_count}</td>
                    <td className="px-4 py-2.5">
                      <Badge
                        variant={
                          w.utilization_percent > 100
                            ? 'error'
                            : w.utilization_percent >= 50
                              ? 'success'
                              : 'neutral'
                        }
                      >
                        {w.utilization_percent}%
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Button
                        type="button"
                        size="sm"
                        variant={w.staff_id === activeStaffId ? 'primary' : 'outline'}
                        onClick={() => setManualStaffId(w.staff_id)}
                      >
                        View Grid
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
