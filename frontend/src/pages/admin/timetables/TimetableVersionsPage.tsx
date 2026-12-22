import { useMemo } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { History, RotateCcw } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { timetableService } from '@/services/timetableService'

export function TimetableVersionsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()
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

  const selectedTimetable = timetables.find((t) => t.id === activeTimetableId) ?? null

  const { data: versions = [], isLoading } = useQuery({
    queryKey: ['timetable-versions', activeTimetableId],
    queryFn: () => timetableService.listVersions(activeTimetableId),
    enabled: Boolean(activeTimetableId),
  })

  const restoreMutation = useMutation({
    mutationFn: (versionId: string) =>
      timetableService.restoreVersion(activeTimetableId, versionId),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ['timetables-list'] })
      queryClient.invalidateQueries({ queryKey: ['timetable-versions', activeTimetableId] })
      queryClient.invalidateQueries({ queryKey: ['section-grid', activeTimetableId] })
      showToast({
        title: 'Version Restored',
        description: `Created snapshot v${updated.current_version_number} from selected historical version.`,
        variant: 'success',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Restore Blocked',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const canRestore =
    selectedTimetable &&
    selectedTimetable.status !== 'PUBLISHED' &&
    selectedTimetable.status !== 'ARCHIVED'

  return (
    <div className="space-y-6">
      <PageHeader
        title="Timetable Versions"
        description="Track draft, reviewed, approved, published, and archived timetable runs and restore prior snapshots cleanly."
      />

      <Card>
        <CardHeader>
          <CardTitle className="text-base">All Timetable Runs ({timetables.length})</CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto p-0">
          <table className="w-full text-left text-xs">
            <thead className="border-y border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
              <tr>
                <th className="px-4 py-2.5 font-semibold">Timetable Name</th>
                <th className="px-4 py-2.5 font-semibold">Term</th>
                <th className="px-4 py-2.5 font-semibold">Status</th>
                <th className="px-4 py-2.5 font-semibold">Version</th>
                <th className="px-4 py-2.5 font-semibold">Score / Conflicts</th>
                <th className="px-4 py-2.5 text-right font-semibold">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {timetables.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-[#64748B]">
                    No timetables generated yet.
                  </td>
                </tr>
              ) : (
                timetables.map((tt) => (
                  <tr key={tt.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-2.5 font-semibold text-[#142B4A]">{tt.name}</td>
                    <td className="px-4 py-2.5">
                      {tt.academic_year_name ?? ''} {tt.semester_name ? `• ${tt.semester_name}` : ''}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge
                        variant={
                          tt.status === 'PUBLISHED'
                            ? 'success'
                            : tt.status === 'APPROVED'
                              ? 'info'
                              : tt.status === 'ARCHIVED'
                                ? 'neutral'
                                : 'warning'
                        }
                      >
                        {tt.status}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5">v{tt.current_version_number}</td>
                    <td className="px-4 py-2.5">
                      {tt.optimization_score.toFixed(1)} /{' '}
                      <span
                        className={
                          tt.conflict_count > 0 ? 'font-semibold text-[#DC2626]' : 'text-[#16A34A]'
                        }
                      >
                        {tt.conflict_count} conflicts
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <div className="flex justify-end gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => setSearchParams({ timetableId: tt.id })}
                        >
                          History
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          onClick={() => navigate(`/admin/timetables/sections?timetableId=${tt.id}`)}
                        >
                          Inspect Grid
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-4">
          <CardTitle className="flex items-center gap-2 text-base">
            <History className="h-4 w-4 text-[#2563EB]" />
            Snapshot Version History
          </CardTitle>
          <div className="min-w-[240px]">
            <Label htmlFor="ver-tt-select" className="sr-only">
              Timetable
            </Label>
            <Select
              id="ver-tt-select"
              value={activeTimetableId}
              onChange={(e) => setSearchParams({ timetableId: e.target.value })}
            >
              {timetables.map((tt) => (
                <option key={tt.id} value={tt.id}>
                  {tt.name} ({tt.status})
                </option>
              ))}
            </Select>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="p-6 text-center text-xs text-[#64748B]">Loading versions...</div>
          ) : versions.length === 0 ? (
            <div className="p-6 text-center text-xs text-[#64748B]">
              Select a timetable to inspect its snapshots.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-y border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
                  <tr>
                    <th className="px-4 py-2.5 font-semibold">Version</th>
                    <th className="px-4 py-2.5 font-semibold">Status</th>
                    <th className="px-4 py-2.5 font-semibold">Change Summary</th>
                    <th className="px-4 py-2.5 font-semibold">Recorded At</th>
                    <th className="px-4 py-2.5 text-right font-semibold">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2E8F0]">
                  {versions.map((v) => (
                    <tr key={v.id}>
                      <td className="px-4 py-2.5 font-semibold text-[#142B4A]">
                        v{v.version_number}
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant={v.status === 'PUBLISHED' ? 'success' : 'neutral'}>
                          {v.status}
                        </Badge>
                      </td>
                      <td className="px-4 py-2.5">{v.change_summary}</td>
                      <td className="px-4 py-2.5 text-[#64748B]">
                        {new Date(v.created_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        {canRestore && (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={restoreMutation.isPending}
                            onClick={() => restoreMutation.mutate(v.id)}
                          >
                            <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
                            Restore
                          </Button>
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
    </div>
  )
}
