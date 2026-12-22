import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Eye, Plus, Send, XCircle } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { leaveSubService } from '@/services/leaveSubService'
import type { LeaveApplicationStatus } from '@/types/api'

function statusVariant(status: LeaveApplicationStatus) {
  if (status === 'APPROVED') return 'success'
  if (status === 'PENDING') return 'warning'
  if (status === 'REJECTED') return 'error'
  return 'neutral'
}

export function MyLeavesPage({ historyMode = false }: { historyMode?: boolean }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [selectedLeaveId, setSelectedLeaveId] = useState<string | null>(null)
  const [cancelTargetId, setCancelTargetId] = useState<string | null>(null)
  const [cancelReason, setCancelReason] = useState('')

  const { data: leaves = [], isLoading } = useQuery({
    queryKey: ['my-leaves'],
    queryFn: () => leaveSubService.listMyLeaves(),
  })

  const filteredLeaves = useMemo(() => {
    if (!historyMode) return leaves
    return leaves.filter((l) => l.status !== 'DRAFT')
  }, [leaves, historyMode])

  const { data: detail } = useQuery({
    queryKey: ['my-leave-detail', selectedLeaveId],
    queryFn: () => leaveSubService.getMyLeaveDetail(selectedLeaveId!),
    enabled: Boolean(selectedLeaveId),
  })

  const submitMutation = useMutation({
    mutationFn: (id: string) => leaveSubService.submitDraftLeave(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['my-leaves'] })
      queryClient.invalidateQueries({ queryKey: ['my-leave-detail'] })
      showToast({
        title: 'Leave Submitted',
        description: 'Submitted to HOD for approval.',
        variant: 'success',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Submission Failed',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const cancelMutation = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      leaveSubService.cancelLeave(id, reason),
    onSuccess: (res) => {
      setCancelTargetId(null)
      setCancelReason('')
      queryClient.invalidateQueries({ queryKey: ['my-leaves'] })
      queryClient.invalidateQueries({ queryKey: ['my-leave-detail'] })
      showToast({
        title:
          res.status === 'CANCELLED' ? 'Leave Cancelled' : 'Cancellation Request Sent',
        description:
          res.status === 'CANCELLED'
            ? 'Pending leave has been cancelled.'
            : 'Sent cancellation request to HOD for review.',
        variant: 'info',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Unable to Cancel',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <PageHeader
          title={historyMode ? 'Leave History' : 'My Leave Applications'}
          description="Track status, HOD comments, affected timetable sessions, and confirmed substitute faculty."
        />
        <Button type="button" onClick={() => navigate('/faculty/leaves/apply')}>
          <Plus className="mr-1.5 h-4 w-4" />
          Apply Leave
        </Button>
      </div>

      <Card>
        <CardContent className="overflow-x-auto p-0">
          {isLoading ? (
            <div className="p-8 text-center text-sm text-[#64748B]">
              Loading leave applications...
            </div>
          ) : filteredLeaves.length === 0 ? (
            <div className="p-8 text-center text-sm text-[#64748B]">
              No leave applications found.
            </div>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Application ID</th>
                  <th className="px-4 py-2.5 font-semibold">Type</th>
                  <th className="px-4 py-2.5 font-semibold">Dates / Periods</th>
                  <th className="px-4 py-2.5 font-semibold">Status</th>
                  <th className="px-4 py-2.5 font-semibold">Affected / Cover</th>
                  <th className="px-4 py-2.5 font-semibold">HOD Comments</th>
                  <th className="px-4 py-2.5 text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {filteredLeaves.map((lv) => (
                  <tr key={lv.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3 font-semibold text-[#142B4A]">
                      {lv.application_code}
                    </td>
                    <td className="px-4 py-3">{lv.leave_type}</td>
                    <td className="px-4 py-3">
                      <div>
                        {lv.start_date} {lv.end_date !== lv.start_date ? `→ ${lv.end_date}` : ''}
                      </div>
                      <div className="text-[11px] text-[#64748B]">
                        {lv.is_partial_day
                          ? `Partial: P${lv.start_period_number}–P${lv.end_period_number}`
                          : 'Full Day'}
                      </div>
                    </td>
                    <td className="px-4 py-3 space-y-1">
                      <Badge variant={statusVariant(lv.status)}>{lv.status}</Badge>
                      {lv.cancellation_request_status === 'PENDING' && (
                        <div>
                          <Badge variant="warning">Cancel Pending</Badge>
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div>{lv.affected_sessions_count} class(es)</div>
                      {lv.status === 'APPROVED' && lv.affected_sessions_count > 0 && (
                        <div className="text-[11px] text-[#64748B]">
                          {lv.confirmed_substitutes_count} confirmed
                          {lv.unresolved_sessions_count > 0
                            ? `, ${lv.unresolved_sessions_count} unresolved`
                            : ''}
                        </div>
                      )}
                    </td>
                    <td className="max-w-xs px-4 py-3 text-[#475569]">
                      {lv.hod_comment || '—'}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex justify-end gap-1.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => setSelectedLeaveId(lv.id)}
                        >
                          <Eye className="mr-1 h-3.5 w-3.5" />
                          Details
                        </Button>
                        {lv.status === 'DRAFT' && (
                          <>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() => navigate(`/faculty/leaves/apply?editId=${lv.id}`)}
                            >
                              Edit
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              onClick={() => submitMutation.mutate(lv.id)}
                            >
                              <Send className="mr-1 h-3.5 w-3.5" />
                              Submit
                            </Button>
                          </>
                        )}
                        {(lv.status === 'PENDING' ||
                          (lv.status === 'APPROVED' &&
                            lv.cancellation_request_status !== 'PENDING')) && (
                          <Button
                            type="button"
                            size="sm"
                            variant="destructive"
                            onClick={() => setCancelTargetId(lv.id)}
                          >
                            <XCircle className="mr-1 h-3.5 w-3.5" />
                            {lv.status === 'APPROVED' ? 'Request Cancel' : 'Cancel'}
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      {/* Detail Modal */}
      <Dialog
        open={Boolean(selectedLeaveId)}
        onClose={() => setSelectedLeaveId(null)}
        title={detail ? `Leave ${detail.application_code}` : 'Leave Details'}
        maxWidthClass="max-w-2xl"
      >
        {detail && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3">
              <div>
                <span className="text-[#64748B]">Type:</span>{' '}
                <strong className="text-[#142B4A]">{detail.leave_type}</strong>
              </div>
              <div>
                <span className="text-[#64748B]">Status:</span>{' '}
                <Badge variant={statusVariant(detail.status)}>{detail.status}</Badge>
              </div>
              <div>
                <span className="text-[#64748B]">Dates:</span>{' '}
                <strong>
                  {detail.start_date} to {detail.end_date}
                </strong>
              </div>
              <div>
                <span className="text-[#64748B]">Scope:</span>{' '}
                <strong>
                  {detail.is_partial_day
                    ? `Periods ${detail.start_period_number}–${detail.end_period_number}`
                    : 'Full Day'}
                </strong>
              </div>
              <div className="col-span-2">
                <span className="text-[#64748B]">Reason:</span> {detail.reason}
              </div>
              {detail.hod_comment && (
                <div className="col-span-2">
                  <span className="text-[#64748B]">HOD Comment:</span>{' '}
                  <strong className="text-[#142B4A]">{detail.hod_comment}</strong>
                </div>
              )}
            </div>

            <div>
              <h4 className="mb-2 font-semibold text-[#142B4A]">
                Affected Timetable Sessions ({detail.affected_sessions.length})
              </h4>
              {detail.affected_sessions.length === 0 ? (
                <p className="text-[#64748B]">No scheduled published classes fall within this leave.</p>
              ) : (
                <div className="space-y-2">
                  {detail.affected_sessions.map((aff) => (
                    <div
                      key={aff.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E2E8F0] p-2.5"
                    >
                      <div>
                        <div className="font-semibold text-[#142B4A]">
                          {aff.subject_code} — {aff.subject_name}{' '}
                          {aff.is_combined_lab && <Badge variant="navy">Combined Lab</Badge>}
                        </div>
                        <div className="text-[#64748B]">
                          {aff.session_date} ({aff.day_name}) • P{aff.start_period_number} (
                          {aff.duration_periods}p) • {aff.room_code} • Sections:{' '}
                          {aff.section_names.join(', ')}
                        </div>
                      </div>
                      <div className="text-right">
                        <Badge
                          variant={
                            aff.status === 'CONFIRMED'
                              ? 'success'
                              : aff.status === 'UNRESOLVED'
                                ? 'error'
                                : 'warning'
                          }
                        >
                          {aff.status}
                        </Badge>
                        {aff.confirmed_substitute_name && (
                          <div className="mt-1 font-medium text-[#15803D]">
                            Cover: {aff.confirmed_substitute_name}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Dialog>

      {/* Cancel Reason Dialog */}
      <Dialog
        open={Boolean(cancelTargetId)}
        onClose={() => setCancelTargetId(null)}
        title="Cancel Leave Application"
      >
        <div className="space-y-4">
          <div>
            <Label htmlFor="cancel-rsn">Reason for Cancellation</Label>
            <Input
              id="cancel-rsn"
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
              placeholder="Explain why you are cancelling this leave"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCancelTargetId(null)}>
              Close
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={cancelMutation.isPending || cancelReason.trim().length < 3}
              onClick={() =>
                cancelMutation.mutate({ id: cancelTargetId!, reason: cancelReason })
              }
            >
              Confirm Cancellation
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  )
}
