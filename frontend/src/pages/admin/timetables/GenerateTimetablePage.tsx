import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Play,
  ShieldCheck,
  Square,
  XCircle,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { useToast } from '@/components/ui/use-toast'
import { academicYearService } from '@/services/academicYearService'
import { extractApiErrorMessage } from '@/services/api'
import { sectionService } from '@/services/sectionService'
import { semesterService } from '@/services/semesterService'
import { timetableService } from '@/services/timetableService'
import type { ReadinessCheckResponse } from '@/types/api'

export function GenerateTimetablePage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [manualAyId, setManualAyId] = useState('')
  const [manualSemId, setManualSemId] = useState('')
  const [selectedSectionIds, setSelectedSectionIds] = useState<string[]>([])
  const [timetableName, setTimetableName] = useState('CSE Semester Master Timetable')
  const [sourceTimetableId, setSourceTimetableId] = useState('')
  const [preserveLocks, setPreserveLocks] = useState(true)
  const [maxNodes, setMaxNodes] = useState(50000)
  const [timeLimitSeconds, setTimeLimitSeconds] = useState(15)
  const [readinessResult, setReadinessResult] = useState<ReadinessCheckResponse | null>(null)
  const [activeJobId, setActiveJobId] = useState<string | null>(null)

  const { data: academicYears = [] } = useQuery({
    queryKey: ['academic-years'],
    queryFn: () => academicYearService.list(),
  })

  const activeAyId = useMemo(() => {
    if (manualAyId) return manualAyId
    const cur = academicYears.find((y) => y.is_current) ?? academicYears[0]
    return cur?.id ?? ''
  }, [academicYears, manualAyId])

  const { data: semestersResp } = useQuery({
    queryKey: ['semesters', activeAyId],
    queryFn: () =>
      semesterService.list({ academic_year_id: activeAyId, page: 1, page_size: 50 }),
    enabled: Boolean(activeAyId),
  })
  const semesters = useMemo(() => semestersResp?.items ?? [], [semestersResp?.items])

  const activeSemId = useMemo(() => {
    if (manualSemId && semesters.some((s) => s.id === manualSemId)) return manualSemId
    const cur = semesters.find((s) => s.is_current) ?? semesters[0]
    return cur?.id ?? ''
  }, [semesters, manualSemId])

  const { data: sectionsResp } = useQuery({
    queryKey: ['sections-for-gen', activeAyId, activeSemId],
    queryFn: () =>
      sectionService.list({
        academic_year_id: activeAyId,
        semester_id: activeSemId,
        is_active: true,
        page: 1,
        page_size: 100,
      }),
    enabled: Boolean(activeAyId && activeSemId),
  })
  const sections = useMemo(() => sectionsResp?.items ?? [], [sectionsResp?.items])

  const { data: existingTimetables = [] } = useQuery({
    queryKey: ['timetables-list', activeAyId, activeSemId],
    queryFn: () =>
      timetableService.list({
        academic_year_id: activeAyId || undefined,
        semester_id: activeSemId || undefined,
      }),
    enabled: Boolean(activeAyId && activeSemId),
  })

  const effectiveSelectedSections = useMemo(() => {
    if (selectedSectionIds.length > 0) {
      return selectedSectionIds.filter((id) => sections.some((s) => s.id === id))
    }
    return sections.map((s) => s.id)
  }, [sections, selectedSectionIds])

  const readinessMutation = useMutation({
    mutationFn: () =>
      timetableService.checkReadiness({
        academic_year_id: activeAyId,
        semester_id: activeSemId,
        section_ids: effectiveSelectedSections,
      }),
    onSuccess: (data) => {
      setReadinessResult(data)
      if (data.is_ready) {
        showToast({
          title: 'Configuration Ready',
          description: 'All academic, faculty, and room prerequisites are satisfied.',
          variant: 'success',
        })
      } else {
        showToast({
          title: 'Prerequisites Incomplete',
          description: `Found ${data.issues.length} readiness issue(s) to resolve.`,
          variant: 'error',
        })
      }
    },
    onError: (err) => {
      showToast({
        title: 'Readiness check failed',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const generateMutation = useMutation({
    mutationFn: () =>
      timetableService.generate({
        name: timetableName.trim() || 'Generated Timetable',
        academic_year_id: activeAyId,
        semester_id: activeSemId,
        section_ids: effectiveSelectedSections,
        source_timetable_id: sourceTimetableId || null,
        preserve_locked_sessions: preserveLocks,
        max_nodes: maxNodes,
        time_limit_seconds: timeLimitSeconds,
      }),
    onSuccess: (job) => {
      setActiveJobId(job.id)
      queryClient.invalidateQueries({ queryKey: ['timetables-list'] })
      showToast({
        title: 'Generation Started',
        description: 'CSP Timetable Solver job is running in the background.',
        variant: 'success',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Unable to start generation',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const { data: jobStatus } = useQuery({
    queryKey: ['timetable-job', activeJobId],
    queryFn: () => timetableService.getGenerationJob(activeJobId!),
    enabled: Boolean(activeJobId),
    refetchInterval: (query) => {
      const st = query.state.data?.status
      if (!st || st === 'PENDING' || st === 'RUNNING') return 700
      return false
    },
  })

  const cancelMutation = useMutation({
    mutationFn: () => timetableService.cancelGenerationJob(activeJobId!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['timetable-job', activeJobId] })
      showToast({
        title: 'Cancellation Requested',
        description: 'Solver will halt cleanly at the next node check.',
        variant: 'info',
      })
    },
  })

  const toggleSection = (id: string) => {
    setSelectedSectionIds((prev) => {
      const base = prev.length > 0 ? prev : sections.map((s) => s.id)
      return base.includes(id) ? base.filter((x) => x !== id) : [...base, id]
    })
    setReadinessResult(null)
  }

  const isRunning = jobStatus?.status === 'PENDING' || jobStatus?.status === 'RUNNING'

  return (
    <div className="space-y-6">
      <PageHeader
        title="Generate Timetable"
        description="Configure constraints, audit readiness, and run the Python CSP Backtracking + Bipartite Matching timetable engine."
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Cpu className="h-4 w-4 text-[#2563EB]" />
              Generation Scope & Solver Parameters
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="gen-ay">Academic Year</Label>
                <Select
                  id="gen-ay"
                  value={activeAyId}
                  onChange={(e) => {
                    setManualAyId(e.target.value)
                    setManualSemId('')
                    setSelectedSectionIds([])
                    setReadinessResult(null)
                  }}
                >
                  {academicYears.map((ay) => (
                    <option key={ay.id} value={ay.id}>
                      {ay.name} {ay.is_current ? '(Current)' : ''}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <Label htmlFor="gen-sem">Semester</Label>
                <Select
                  id="gen-sem"
                  value={activeSemId}
                  onChange={(e) => {
                    setManualSemId(e.target.value)
                    setSelectedSectionIds([])
                    setReadinessResult(null)
                  }}
                >
                  {semesters.map((sem) => (
                    <option key={sem.id} value={sem.id}>
                      {sem.name} (Sem {sem.number})
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="gen-name">Timetable Name</Label>
                <Input
                  id="gen-name"
                  value={timetableName}
                  onChange={(e) => setTimetableName(e.target.value)}
                  placeholder="e.g., CSE Odd Semester Draft v1"
                />
              </div>
              <div>
                <Label htmlFor="gen-src">Preserve Locked Sessions From (Optional)</Label>
                <Select
                  id="gen-src"
                  value={sourceTimetableId}
                  onChange={(e) => setSourceTimetableId(e.target.value)}
                >
                  <option value="">None (Fresh generation)</option>
                  {existingTimetables.map((tt) => (
                    <option key={tt.id} value={tt.id}>
                      {tt.name} ({tt.status} v{tt.current_version_number})
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div>
              <div className="mb-2 flex items-center justify-between">
                <Label>Target Sections ({effectiveSelectedSections.length} selected)</Label>
                <div className="flex gap-2">
                  <button
                    type="button"
                    className="text-xs font-medium text-[#2563EB] hover:underline"
                    onClick={() => setSelectedSectionIds(sections.map((s) => s.id))}
                  >
                    Select All
                  </button>
                  <button
                    type="button"
                    className="text-xs font-medium text-[#64748B] hover:underline"
                    onClick={() => setSelectedSectionIds(['__NONE__'])}
                  >
                    Clear
                  </button>
                </div>
              </div>
              {sections.length === 0 ? (
                <div className="rounded-md border border-dashed border-[#CBD5E1] p-4 text-center text-xs text-[#64748B]">
                  No active sections configured for this academic year & semester.
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 md:grid-cols-3">
                  {sections.map((sec) => {
                    const checked = effectiveSelectedSections.includes(sec.id)
                    return (
                      <label
                        key={sec.id}
                        className={`flex cursor-pointer items-center justify-between rounded-md border px-3 py-2 text-xs transition-colors ${
                          checked
                            ? 'border-[#2563EB] bg-[#EFF6FF] text-[#142B4A]'
                            : 'border-[#E2E8F0] bg-white text-[#475569]'
                        }`}
                      >
                        <span className="flex items-center gap-2 font-medium">
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() => toggleSection(sec.id)}
                            className="h-3.5 w-3.5 accent-[#2563EB]"
                          />
                          {sec.department_code} Y{sec.year_of_study} – {sec.name}
                        </span>
                        <span className="text-[11px] text-[#64748B]">
                          {sec.student_strength} students
                        </span>
                      </label>
                    )
                  })}
                </div>
              )}
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <Label htmlFor="gen-nodes">Max CSP Search Nodes</Label>
                <Input
                  id="gen-nodes"
                  type="number"
                  min={100}
                  max={500000}
                  value={maxNodes}
                  onChange={(e) => setMaxNodes(Number(e.target.value) || 50000)}
                />
              </div>
              <div>
                <Label htmlFor="gen-time">Time Limit (seconds)</Label>
                <Input
                  id="gen-time"
                  type="number"
                  min={1}
                  max={120}
                  value={timeLimitSeconds}
                  onChange={(e) => setTimeLimitSeconds(Number(e.target.value) || 15)}
                />
              </div>
              <div className="flex items-end pb-1">
                <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-[#172033]">
                  <input
                    type="checkbox"
                    checked={preserveLocks}
                    onChange={(e) => setPreserveLocks(e.target.checked)}
                    className="h-4 w-4 accent-[#2563EB]"
                  />
                  Keep locked sessions fixed
                </label>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 border-t border-[#E2E8F0] pt-4">
              <Button
                type="button"
                variant="outline"
                disabled={
                  !activeAyId ||
                  !activeSemId ||
                  effectiveSelectedSections.length === 0 ||
                  readinessMutation.isPending
                }
                onClick={() => readinessMutation.mutate()}
              >
                <ShieldCheck className="mr-1.5 h-4 w-4" />
                {readinessMutation.isPending ? 'Checking...' : 'Check Readiness'}
              </Button>

              <Button
                type="button"
                disabled={
                  !activeAyId ||
                  !activeSemId ||
                  effectiveSelectedSections.length === 0 ||
                  generateMutation.isPending ||
                  isRunning
                }
                onClick={() => generateMutation.mutate()}
              >
                <Play className="mr-1.5 h-4 w-4" />
                {generateMutation.isPending || isRunning
                  ? 'Generating...'
                  : 'Generate Timetable'}
              </Button>

              {isRunning && activeJobId && (
                <Button
                  type="button"
                  variant="destructive"
                  onClick={() => cancelMutation.mutate()}
                  disabled={cancelMutation.isPending}
                >
                  <Square className="mr-1.5 h-3.5 w-3.5" />
                  Cancel Generation
                </Button>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Right summary / recent timetables */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Recent Timetables</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {existingTimetables.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No timetables generated for this semester yet.
              </p>
            ) : (
              existingTimetables.slice(0, 6).map((tt) => (
                <div
                  key={tt.id}
                  className="flex items-center justify-between rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs"
                >
                  <div className="min-w-0">
                    <div className="truncate font-semibold text-[#142B4A]">{tt.name}</div>
                    <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-[#64748B]">
                      <Badge
                        variant={
                          tt.status === 'PUBLISHED'
                            ? 'success'
                            : tt.status === 'APPROVED'
                              ? 'info'
                              : 'neutral'
                        }
                      >
                        {tt.status}
                      </Badge>
                      <span>Score {tt.optimization_score.toFixed(1)}</span>
                      <span>• {tt.conflict_count} conflicts</span>
                    </div>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={() => navigate(`/admin/timetables/sections?timetableId=${tt.id}`)}
                  >
                    Open
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Readiness Audit Card */}
      {readinessResult && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center justify-between text-base">
              <span className="flex items-center gap-2">
                {readinessResult.is_ready ? (
                  <CheckCircle2 className="h-5 w-5 text-[#16A34A]" />
                ) : (
                  <AlertTriangle className="h-5 w-5 text-[#DC2626]" />
                )}
                Pre-Generation Readiness Audit
              </span>
              <Badge variant={readinessResult.is_ready ? 'success' : 'error'}>
                {readinessResult.is_ready ? 'READY' : 'ACTION REQUIRED'}
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
              {[
                ['Working Days', readinessResult.working_days_count],
                ['Slots / Week', readinessResult.total_teaching_periods_per_week],
                ['Sections', readinessResult.sections_count],
                ['Subjects', readinessResult.subjects_count],
                ['Verified Staff', readinessResult.eligible_staff_count],
                ['Rooms / Labs', `${readinessResult.classrooms_count} / ${readinessResult.labs_count}`],
                ['Required Hrs', readinessResult.total_required_periods],
              ].map(([label, val]) => (
                <div
                  key={String(label)}
                  className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-2.5 text-center"
                >
                  <div className="text-[11px] text-[#64748B]">{label}</div>
                  <div className="mt-0.5 text-base font-bold text-[#142B4A]">{val}</div>
                </div>
              ))}
            </div>

            {readinessResult.issues.length > 0 && (
              <div className="space-y-2">
                {readinessResult.issues.map((iss, idx) => (
                  <div
                    key={`${iss.code}-${idx}`}
                    className={`rounded-md border p-3 text-xs ${
                      iss.severity === 'ERROR'
                        ? 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]'
                        : 'border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]'
                    }`}
                  >
                    <div className="font-semibold">
                      [{iss.code}] {iss.message}
                    </div>
                    <div className="mt-1 opacity-90">Suggestion: {iss.suggestion}</div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Live Generation Progress & Results */}
      {jobStatus && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center justify-between text-base">
              <span>Solver Execution & Metrics</span>
              <Badge
                variant={
                  jobStatus.status === 'COMPLETED'
                    ? 'success'
                    : jobStatus.status === 'FAILED' || jobStatus.status === 'CANCELLED'
                      ? 'error'
                      : 'info'
                }
              >
                {jobStatus.status}
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="font-medium text-[#172033]">{jobStatus.current_stage}</span>
                <span className="font-semibold text-[#142B4A]">
                  {jobStatus.progress_percent}%
                </span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#E2E8F0]">
                <div
                  className="h-full bg-[#2563EB] transition-all duration-300"
                  style={{ width: `${jobStatus.progress_percent}%` }}
                />
              </div>
            </div>

            {jobStatus.error_message && (
              <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
                {jobStatus.error_message}
              </div>
            )}

            {jobStatus.result_summary && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-medium text-[#64748B]">Feasibility:</span>
                    <Badge
                      variant={
                        jobStatus.result_summary.is_valid
                          ? 'success'
                          : jobStatus.result_summary.feasibility_status === 'INCOMPLETE'
                            ? 'warning'
                            : 'error'
                      }
                    >
                      {jobStatus.result_summary.feasibility_status}
                    </Badge>
                    <span className="text-xs text-[#64748B]">
                      • Validation Conflicts:{' '}
                      <strong className="text-[#142B4A]">
                        {jobStatus.result_summary.conflict_count}
                      </strong>
                    </span>
                  </div>
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      size="sm"
                      onClick={() =>
                        navigate(
                          `/admin/timetables/sections?timetableId=${jobStatus.result_summary!.timetable_id}`,
                        )
                      }
                    >
                      View & Edit Section Grid
                      <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        navigate(
                          `/admin/timetables/conflicts?timetableId=${jobStatus.result_summary!.timetable_id}`,
                        )
                      }
                    >
                      Inspect Conflicts
                    </Button>
                  </div>
                </div>

                {/* Algorithm & Score Metrics */}
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div className="rounded-lg border border-[#E2E8F0] p-4">
                    <h4 className="mb-3 text-xs font-semibold uppercase tracking-wide text-[#64748B]">
                      Algorithm Metrics
                    </h4>
                    <div className="grid grid-cols-2 gap-2.5 text-xs">
                      <div>
                        Assigned Sessions:{' '}
                        <strong>
                          {jobStatus.result_summary.metrics.assigned_sessions} /{' '}
                          {jobStatus.result_summary.metrics.total_sessions}
                        </strong>
                      </div>
                      <div>
                        Execution Time:{' '}
                        <strong>{jobStatus.result_summary.metrics.execution_ms} ms</strong>
                      </div>
                      <div>
                        Nodes Explored:{' '}
                        <strong>{jobStatus.result_summary.metrics.nodes_explored}</strong>
                      </div>
                      <div>
                        Backtracks: <strong>{jobStatus.result_summary.metrics.backtracks}</strong>
                      </div>
                      <div>
                        Constraint Prunes:{' '}
                        <strong>{jobStatus.result_summary.metrics.constraint_rejections}</strong>
                      </div>
                      <div>
                        Locked Preserved:{' '}
                        <strong>
                          {jobStatus.result_summary.metrics.locked_sessions_preserved}
                        </strong>
                      </div>
                    </div>
                  </div>

                  <div className="rounded-lg border border-[#E2E8F0] p-4">
                    <h4 className="mb-3 text-xs font-semibold uppercase tracking-wide text-[#64748B]">
                      Optimization Score Breakdown (
                      {jobStatus.result_summary.score_breakdown.total_score}/100)
                    </h4>
                    <div className="grid grid-cols-2 gap-2.5 text-xs">
                      <div>
                        Workload Balance:{' '}
                        <strong>
                          {jobStatus.result_summary.score_breakdown.workload_balance_score}
                        </strong>
                      </div>
                      <div>
                        Faculty Gap Score:{' '}
                        <strong>{jobStatus.result_summary.score_breakdown.faculty_gap_score}</strong>
                      </div>
                      <div>
                        Section Distribution:{' '}
                        <strong>
                          {jobStatus.result_summary.score_breakdown.section_distribution_score}
                        </strong>
                      </div>
                      <div>
                        Resource Utilization:{' '}
                        <strong>
                          {jobStatus.result_summary.score_breakdown.resource_utilization_score}
                        </strong>
                      </div>
                    </div>
                  </div>
                </div>

                {jobStatus.result_summary.infeasibility_reasons.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="flex items-center gap-1.5 text-xs font-semibold text-[#DC2626]">
                      <XCircle className="h-4 w-4" />
                      Infeasibility Diagnostics
                    </h4>
                    {jobStatus.result_summary.infeasibility_reasons.map((item, i) => (
                      <div
                        key={`${item.code}-${i}`}
                        className="rounded-md border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]"
                      >
                        <div className="font-semibold">
                          [{item.code}] {item.subject_code ? `${item.subject_code}: ` : ''}
                          {item.reason}
                        </div>
                        <div className="mt-1">Suggestion: {item.suggestion}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}
