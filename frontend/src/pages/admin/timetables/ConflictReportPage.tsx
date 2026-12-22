import { useMemo } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, RefreshCw, ShieldAlert } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { useToast } from '@/components/ui/use-toast'
import { timetableService } from '@/services/timetableService'

export function ConflictReportPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const urlTimetableId = searchParams.get('timetableId') ?? ''

  const { data: timetables = [] } = useQuery({
    queryKey: ['timetables-list'],
    queryFn: () => timetableService.list(),
  })

  const activeTimetableId = useMemo(() => {
    if (urlTimetableId && timetables.some((t) => t.id === urlTimetableId)) return urlTimetableId
    return timetables[0]?.id ?? ''
  }, [timetables, urlTimetableId])

  const { data: report, isLoading } = useQuery({
    queryKey: ['timetable-conflicts', activeTimetableId],
    queryFn: () => timetableService.getConflicts(activeTimetableId),
    enabled: Boolean(activeTimetableId),
  })

  const revalidateMutation = useMutation({
    mutationFn: () => timetableService.validate(activeTimetableId),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['timetable-conflicts', activeTimetableId] })
      queryClient.invalidateQueries({ queryKey: ['timetables-list'] })
      showToast({
        title: res.total_conflicts === 0 ? 'Zero Conflicts Verified' : 'Conflicts Updated',
        description: `Independent validator found ${res.total_conflicts} conflict(s).`,
        variant: res.total_conflicts === 0 ? 'success' : 'error',
      })
    },
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Conflict Report"
        description="Independent collision detection and hard-constraint audit across faculty, sections, classrooms, labs, breaks, and workload bounds."
      />

      <Card>
        <CardContent className="flex flex-wrap items-end justify-between gap-4 p-4">
          <div className="min-w-[260px]">
            <Label htmlFor="cf-tt-select">Timetable Run</Label>
            <Select
              id="cf-tt-select"
              value={activeTimetableId}
              onChange={(e) => setSearchParams({ timetableId: e.target.value })}
            >
              {timetables.length === 0 && <option value="">No timetables available</option>}
              {timetables.map((tt) => (
                <option key={tt.id} value={tt.id}>
                  {tt.name} — {tt.status} ({tt.conflict_count} conflicts)
                </option>
              ))}
            </Select>
          </div>

          {activeTimetableId && (
            <Button
              type="button"
              variant="outline"
              disabled={revalidateMutation.isPending}
              onClick={() => revalidateMutation.mutate()}
            >
              <RefreshCw className="mr-1.5 h-4 w-4" />
              {revalidateMutation.isPending ? 'Validating...' : 'Re-Run Independent Validator'}
            </Button>
          )}
        </CardContent>
      </Card>

      {isLoading && (
        <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
          Running independent validation report...
        </div>
      )}

      {report && (
        <Card>
          <CardHeader>
            <CardTitle className="flex flex-wrap items-center justify-between gap-2 text-base">
              <span className="flex items-center gap-2">
                {report.total_conflicts === 0 ? (
                  <CheckCircle2 className="h-5 w-5 text-[#16A34A]" />
                ) : (
                  <ShieldAlert className="h-5 w-5 text-[#DC2626]" />
                )}
                Validation Summary
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={report.total_conflicts === 0 ? 'success' : 'error'}>
                  Total Conflicts: {report.total_conflicts}
                </Badge>
                {report.by_type.map((cat) => (
                  <Badge key={cat.conflict_type} variant="warning">
                    {cat.conflict_type}: {cat.count}
                  </Badge>
                ))}
              </div>
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            {report.conflicts.length === 0 ? (
              <div className="p-8 text-center text-sm text-[#15803D]">
                All 17 hard constraints passed cleanly. No collisions or rule violations found.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-y border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
                    <tr>
                      <th className="px-4 py-2.5 font-semibold">Conflict Type</th>
                      <th className="px-4 py-2.5 font-semibold">Day / Period</th>
                      <th className="px-4 py-2.5 font-semibold">Subject / Sections</th>
                      <th className="px-4 py-2.5 font-semibold">Faculty / Room</th>
                      <th className="px-4 py-2.5 font-semibold">Explanation & Correction</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E2E8F0]">
                    {report.conflicts.map((c, idx) => (
                      <tr key={`${c.conflict_type}-${idx}`} className="align-top">
                        <td className="px-4 py-3">
                          <Badge variant="error">{c.conflict_type}</Badge>
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          {c.day_name ?? '—'}{' '}
                          {c.period_number ? `P${c.period_number}` : ''}
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-semibold text-[#142B4A]">
                            {c.subject_code ?? '—'}
                          </div>
                          <div className="text-[#64748B]">
                            {c.section_names.length > 0 ? c.section_names.join(', ') : '—'}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <div>{c.faculty_name ?? '—'}</div>
                          <div className="text-[#64748B]">{c.room_code ?? '—'}</div>
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-[#172033]">{c.explanation}</div>
                          {c.suggested_correction && (
                            <div className="mt-1 text-[#2563EB]">
                              Suggested: {c.suggested_correction}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}
