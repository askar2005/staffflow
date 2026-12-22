import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowLeftRight,
  CheckCircle2,
  RefreshCw,
  RotateCcw,
  Send,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { TimetableGrid } from '@/components/timetable/TimetableGrid'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { facultyService } from '@/services/facultyService'
import { roomService } from '@/services/roomService'
import { sectionService } from '@/services/sectionService'
import { timetableService } from '@/services/timetableService'
import type { AlternativeSlotItem, TimetableSessionItem } from '@/types/api'

export function SectionTimetablesPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const urlTimetableId = searchParams.get('timetableId') ?? ''
  const [manualSectionId, setManualSectionId] = useState('')
  const [swapMode, setSwapMode] = useState(false)
  const [swapFirstSession, setSwapFirstSession] = useState<TimetableSessionItem | null>(null)

  const [editingSession, setEditingSession] = useState<TimetableSessionItem | null>(null)
  const [editDay, setEditDay] = useState<number>(1)
  const [editPeriod, setEditPeriod] = useState<number>(1)
  const [editStaffId, setEditStaffId] = useState('')
  const [editRoomId, setEditRoomId] = useState('')
  const [editNotes, setEditNotes] = useState('')
  const [editError, setEditError] = useState<string | null>(null)

  const { data: timetables = [] } = useQuery({
    queryKey: ['timetables-list'],
    queryFn: () => timetableService.list(),
  })

  const activeTimetableId = useMemo(() => {
    if (urlTimetableId && timetables.some((t) => t.id === urlTimetableId)) return urlTimetableId
    return timetables[0]?.id ?? ''
  }, [timetables, urlTimetableId])

  const { data: timetableDetail } = useQuery({
    queryKey: ['timetable-detail', activeTimetableId],
    queryFn: () => timetableService.getDetail(activeTimetableId),
    enabled: Boolean(activeTimetableId),
  })

  const { data: sectionsResp } = useQuery({
    queryKey: ['sections-all-active'],
    queryFn: () => sectionService.list({ is_active: true, page: 1, page_size: 100 }),
  })

  const { data: staffResp } = useQuery({
    queryKey: ['faculty-all-active'],
    queryFn: () => facultyService.list({ is_active: true, page: 1, page_size: 100 }),
  })

  const { data: roomsResp } = useQuery({
    queryKey: ['rooms-all-active'],
    queryFn: () => roomService.listRooms({ is_active: true, page: 1, page_size: 100 }),
  })

  const { data: versions = [] } = useQuery({
    queryKey: ['timetable-versions', activeTimetableId],
    queryFn: () => timetableService.listVersions(activeTimetableId),
    enabled: Boolean(activeTimetableId),
  })

  const timetableSections = useMemo(() => {
    const allSecs = sectionsResp?.items ?? []
    const allowedIds = timetableDetail?.section_ids ?? []
    if (allowedIds.length === 0) return allSecs
    const filtered = allSecs.filter((s) => allowedIds.includes(s.id))
    return filtered.length > 0 ? filtered : allSecs
  }, [sectionsResp?.items, timetableDetail?.section_ids])

  const activeSectionId = useMemo(() => {
    if (manualSectionId && timetableSections.some((s) => s.id === manualSectionId)) {
      return manualSectionId
    }
    return timetableSections[0]?.id ?? ''
  }, [manualSectionId, timetableSections])

  const { data: sectionGrid, isLoading: gridLoading } = useQuery({
    queryKey: ['section-grid', activeTimetableId, activeSectionId],
    queryFn: () => timetableService.getSectionGrid(activeTimetableId, activeSectionId),
    enabled: Boolean(activeTimetableId && activeSectionId),
  })

  const { data: alternatives = [] } = useQuery({
    queryKey: ['session-alternatives', activeTimetableId, editingSession?.id],
    queryFn: () => timetableService.getAlternatives(activeTimetableId, editingSession!.id),
    enabled: Boolean(activeTimetableId && editingSession?.id),
  })

  const refreshAllTimetableQueries = () => {
    queryClient.invalidateQueries({ queryKey: ['timetables-list'] })
    queryClient.invalidateQueries({ queryKey: ['timetable-detail', activeTimetableId] })
    queryClient.invalidateQueries({ queryKey: ['section-grid', activeTimetableId] })
    queryClient.invalidateQueries({ queryKey: ['timetable-versions', activeTimetableId] })
    queryClient.invalidateQueries({ queryKey: ['timetable-conflicts', activeTimetableId] })
    queryClient.invalidateQueries({ queryKey: ['staff-grid', activeTimetableId] })
    queryClient.invalidateQueries({ queryKey: ['room-grid', activeTimetableId] })
  }

  const updateSessionMutation = useMutation({
    mutationFn: () =>
      timetableService.updateSession(activeTimetableId, editingSession!.id, {
        day_of_week: editDay,
        start_period_number: editPeriod,
        staff_id: editStaffId,
        room_id: editRoomId,
        notes: editNotes.trim() || null,
      }),
    onSuccess: () => {
      setEditingSession(null)
      setEditError(null)
      refreshAllTimetableQueries()
      showToast({
        title: 'Session Updated',
        description: 'Manual change validated with zero collisions and saved.',
        variant: 'success',
      })
    },
    onError: (err) => {
      const msg = extractApiErrorMessage(err)
      setEditError(msg)
      showToast({
        title: 'Constraint Violation',
        description: msg,
        variant: 'error',
      })
    },
  })

  const swapMutation = useMutation({
    mutationFn: ({ a, b }: { a: string; b: string }) =>
      timetableService.swapSessions(activeTimetableId, a, b),
    onSuccess: () => {
      setSwapFirstSession(null)
      setSwapMode(false)
      refreshAllTimetableQueries()
      showToast({
        title: 'Sessions Swapped',
        description: 'Both sessions swapped cleanly without hard constraint violations.',
        variant: 'success',
      })
    },
    onError: (err) => {
      setSwapFirstSession(null)
      showToast({
        title: 'Swap Rejected',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const lockMutation = useMutation({
    mutationFn: (sess: TimetableSessionItem) =>
      sess.is_locked
        ? timetableService.unlockSession(activeTimetableId, sess.id)
        : timetableService.lockSession(activeTimetableId, sess.id),
    onSuccess: (updated) => {
      refreshAllTimetableQueries()
      showToast({
        title: updated.is_locked ? 'Session Locked' : 'Session Unlocked',
        description: `${updated.subject_code} (${updated.day_name} P${updated.start_period_number}) updated.`,
        variant: 'info',
      })
    },
  })

  const validateMutation = useMutation({
    mutationFn: () => timetableService.validate(activeTimetableId),
    onSuccess: (res) => {
      refreshAllTimetableQueries()
      showToast({
        title: res.total_conflicts === 0 ? 'Validation Passed' : 'Conflicts Detected',
        description:
          res.total_conflicts === 0
            ? 'All 17 hard scheduling constraints verified cleanly.'
            : `Found ${res.total_conflicts} conflict(s). View Conflict Report for details.`,
        variant: res.total_conflicts === 0 ? 'success' : 'error',
      })
    },
  })

  const approveMutation = useMutation({
    mutationFn: () => timetableService.approve(activeTimetableId),
    onSuccess: () => {
      refreshAllTimetableQueries()
      showToast({
        title: 'Timetable Approved',
        description: 'Timetable passed independent validation and is ready to publish.',
        variant: 'success',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Approval Blocked',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const publishMutation = useMutation({
    mutationFn: () => timetableService.publish(activeTimetableId),
    onSuccess: () => {
      refreshAllTimetableQueries()
      showToast({
        title: 'Timetable Published',
        description: 'Timetable is now live for Faculty and Student portals.',
        variant: 'success',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Publish Failed',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const undoMutation = useMutation({
    mutationFn: (versionId: string) =>
      timetableService.restoreVersion(activeTimetableId, versionId),
    onSuccess: () => {
      refreshAllTimetableQueries()
      showToast({
        title: 'Previous Version Restored',
        description: 'Reverted to the prior saved snapshot.',
        variant: 'info',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Undo Failed',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const regenerateKeepLocksMutation = useMutation({
    mutationFn: () =>
      timetableService.generate({
        name: `${timetableDetail?.name ?? 'Timetable'} (Regen)`,
        academic_year_id: timetableDetail!.academic_year_id,
        semester_id: timetableDetail!.semester_id,
        section_ids: timetableDetail!.section_ids ?? timetableSections.map((s) => s.id),
        source_timetable_id: timetableDetail!.id,
        preserve_locked_sessions: true,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['timetables-list'] })
      showToast({
        title: 'Regeneration Started',
        description: 'Locked sessions preserved. Open Generate Timetable to monitor progress.',
        variant: 'success',
      })
      navigate('/admin/timetables/generate')
    },
    onError: (err) => {
      showToast({
        title: 'Regeneration Failed',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const openEditor = (sess: TimetableSessionItem) => {
    if (swapMode) {
      if (!swapFirstSession) {
        setSwapFirstSession(sess)
        showToast({
          title: 'First Session Selected',
          description: `Now click the target session to swap with ${sess.subject_code}.`,
          variant: 'info',
        })
      } else if (swapFirstSession.id === sess.id) {
        setSwapFirstSession(null)
      } else {
        swapMutation.mutate({ a: swapFirstSession.id, b: sess.id })
      }
      return
    }
    setEditingSession(sess)
    setEditDay(sess.day_of_week)
    setEditPeriod(sess.start_period_number)
    setEditStaffId(sess.staff_id)
    setEditRoomId(sess.room_id)
    setEditNotes(sess.notes ?? '')
    setEditError(null)
  }

  const applyAlternative = (alt: AlternativeSlotItem) => {
    setEditDay(alt.day_of_week)
    setEditPeriod(alt.start_period_number)
    setEditStaffId(alt.staff_id)
    setEditRoomId(alt.room_id)
  }

  const isEditable =
    timetableDetail &&
    timetableDetail.status !== 'PUBLISHED' &&
    timetableDetail.status !== 'ARCHIVED'

  const previousVersion = versions.length > 1 ? versions[1] : null

  return (
    <div className="space-y-6">
      <PageHeader
        title="Section Timetables"
        description="Inspect multi-section weekly grids, manually move or swap classes, lock fixed slots, validate, approve, and publish."
      />

      <Card>
        <CardContent className="flex flex-wrap items-end justify-between gap-4 p-4">
          <div className="flex flex-wrap items-end gap-4">
            <div className="min-w-[240px]">
              <Label htmlFor="sec-tt-select">Timetable Run</Label>
              <Select
                id="sec-tt-select"
                value={activeTimetableId}
                onChange={(e) => {
                  setSearchParams({ timetableId: e.target.value })
                  setSwapFirstSession(null)
                }}
              >
                {timetables.length === 0 && <option value="">No timetables available</option>}
                {timetables.map((tt) => (
                  <option key={tt.id} value={tt.id}>
                    {tt.name} — {tt.status} (v{tt.current_version_number})
                  </option>
                ))}
              </Select>
            </div>

            <div className="min-w-[220px]">
              <Label htmlFor="sec-pick">Section</Label>
              <Select
                id="sec-pick"
                value={activeSectionId}
                onChange={(e) => setManualSectionId(e.target.value)}
              >
                {timetableSections.map((sec) => (
                  <option key={sec.id} value={sec.id}>
                    {sec.department_code} Year {sec.year_of_study} – Section {sec.name} (
                    {sec.student_strength})
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {timetableDetail && (
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={timetableDetail.is_valid ? 'success' : 'error'}>
                {timetableDetail.is_valid
                  ? `Valid • Score ${timetableDetail.optimization_score.toFixed(1)}`
                  : `${timetableDetail.conflict_count} Conflict(s)`}
              </Badge>

              {isEditable && (
                <>
                  <Button
                    type="button"
                    size="sm"
                    variant={swapMode ? 'primary' : 'outline'}
                    onClick={() => {
                      setSwapMode((m) => !m)
                      setSwapFirstSession(null)
                    }}
                  >
                    <ArrowLeftRight className="mr-1.5 h-3.5 w-3.5" />
                    {swapMode ? 'Cancel Swap' : 'Swap Sessions'}
                  </Button>

                  {previousVersion && (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={undoMutation.isPending}
                      onClick={() => undoMutation.mutate(previousVersion.id)}
                    >
                      <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
                      Undo to v{previousVersion.version_number}
                    </Button>
                  )}

                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={regenerateKeepLocksMutation.isPending}
                    onClick={() => regenerateKeepLocksMutation.mutate()}
                  >
                    <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
                    Regenerate (Keep Locks)
                  </Button>
                </>
              )}

              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={validateMutation.isPending}
                onClick={() => validateMutation.mutate()}
              >
                <ShieldAlert className="mr-1.5 h-3.5 w-3.5" />
                Validate
              </Button>

              {timetableDetail.status !== 'APPROVED' &&
                timetableDetail.status !== 'PUBLISHED' &&
                timetableDetail.status !== 'ARCHIVED' && (
                  <Button
                    type="button"
                    size="sm"
                    disabled={approveMutation.isPending}
                    onClick={() => approveMutation.mutate()}
                  >
                    <CheckCircle2 className="mr-1.5 h-3.5 w-3.5" />
                    Approve
                  </Button>
                )}

              {timetableDetail.status === 'APPROVED' && (
                <Button
                  type="button"
                  size="sm"
                  disabled={publishMutation.isPending}
                  onClick={() => publishMutation.mutate()}
                >
                  <Send className="mr-1.5 h-3.5 w-3.5" />
                  Publish
                </Button>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {swapMode && (
        <div className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-4 py-2.5 text-xs font-medium text-[#92400E]">
          {swapFirstSession
            ? `Selected ${swapFirstSession.subject_code} (${swapFirstSession.day_name} P${swapFirstSession.start_period_number}). Click another ${swapFirstSession.duration_periods}-period session to swap slots.`
            : 'Swap mode active: click the first session card on the grid to begin swapping.'}
        </div>
      )}

      {gridLoading && (
        <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
          Loading section timetable grid...
        </div>
      )}

      {!gridLoading && sectionGrid && (
        <TimetableGrid
          grid={sectionGrid}
          interactive={Boolean(isEditable)}
          selectedSessionId={editingSession?.id}
          swapSourceId={swapFirstSession?.id}
          onSelectSession={openEditor}
          onToggleLock={(sess) => lockMutation.mutate(sess)}
        />
      )}

      {!activeTimetableId && (
        <Card>
          <CardContent className="p-8 text-center text-sm text-[#64748B]">
            No generated timetables yet. Go to <strong>Generate Timetable</strong> to create your first schedule.
          </CardContent>
        </Card>
      )}

      {/* Manual Edit & Alternatives Modal */}
      <Dialog
        open={Boolean(editingSession)}
        onClose={() => setEditingSession(null)}
        title={`Edit Session: ${editingSession?.subject_code ?? ''} — ${editingSession?.subject_name ?? ''}`}
        description="Modify slot, faculty, or room. Hard constraints and combined-lab rules are verified before saving."
      >
        {editingSession && (
          <div className="space-y-4">
            {editError && (
              <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
                {editError}
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label htmlFor="edit-day">Working Day</Label>
                <Select
                  id="edit-day"
                  value={String(editDay)}
                  onChange={(e) => setEditDay(Number(e.target.value))}
                >
                  {(sectionGrid?.days ?? [])
                    .filter((d) => d.is_working)
                    .map((d) => (
                      <option key={d.day_of_week} value={d.day_of_week}>
                        {d.day_name}
                      </option>
                    ))}
                </Select>
              </div>
              <div>
                <Label htmlFor="edit-period">Start Period</Label>
                <Select
                  id="edit-period"
                  value={String(editPeriod)}
                  onChange={(e) => setEditPeriod(Number(e.target.value))}
                >
                  {(sectionGrid?.periods ?? []).map((p) => (
                    <option key={p.period_number} value={p.period_number}>
                      Period {p.period_number} ({p.start_time}–{p.end_time})
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label htmlFor="edit-staff">Faculty Member</Label>
                <Select
                  id="edit-staff"
                  value={editStaffId}
                  onChange={(e) => setEditStaffId(e.target.value)}
                >
                  {(staffResp?.items ?? []).map((st) => (
                    <option key={st.id} value={st.id}>
                      {st.full_name} ({st.staff_id})
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <Label htmlFor="edit-room">Room / Laboratory</Label>
                <Select
                  id="edit-room"
                  value={editRoomId}
                  onChange={(e) => setEditRoomId(e.target.value)}
                >
                  {(roomsResp?.items ?? []).map((rm) => (
                    <option key={rm.id} value={rm.id}>
                      {rm.code} ({rm.room_type}, cap {rm.capacity})
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div>
              <Label htmlFor="edit-notes">Notes (Optional)</Label>
              <Input
                id="edit-notes"
                value={editNotes}
                onChange={(e) => setEditNotes(e.target.value)}
                placeholder="Reason for manual adjustment"
              />
            </div>

            <div>
              <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-[#142B4A]">
                <Sparkles className="h-3.5 w-3.5 text-[#2563EB]" />
                Conflict-Free Suggested Alternatives ({alternatives.length})
              </div>
              {alternatives.length === 0 ? (
                <p className="text-xs text-[#64748B]">No alternate conflict-free slots found.</p>
              ) : (
                <div className="max-h-36 space-y-1.5 overflow-y-auto rounded-md border border-[#E2E8F0] p-2">
                  {alternatives.slice(0, 8).map((alt, i) => (
                    <button
                      key={`${alt.day_of_week}-${alt.start_period_number}-${alt.staff_id}-${alt.room_id}-${i}`}
                      type="button"
                      onClick={() => applyAlternative(alt)}
                      className="flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left text-xs hover:bg-[#EFF6FF]"
                    >
                      <span className="font-medium text-[#142B4A]">
                        {alt.day_name} P{alt.start_period_number} ({alt.duration_periods}p) —{' '}
                        {alt.staff_name} in {alt.room_code}
                      </span>
                      <span className="text-[11px] font-semibold text-[#2563EB]">Apply</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="flex justify-end gap-2 border-t border-[#E2E8F0] pt-3">
              <Button type="button" variant="outline" onClick={() => setEditingSession(null)}>
                Cancel
              </Button>
              <Button
                type="button"
                disabled={updateSessionMutation.isPending}
                onClick={() => updateSessionMutation.mutate()}
              >
                {updateSessionMutation.isPending ? 'Saving...' : 'Save Changes'}
              </Button>
            </div>
          </div>
        )}
      </Dialog>
    </div>
  )
}
