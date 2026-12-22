import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  CheckCircle2,
  Download,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  UserCheck,
  XCircle,
} from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useToast } from '@/components/ui/use-toast'
import { apiClient, extractApiErrorMessage } from '@/services/api'
import { leaveSubService } from '@/services/leaveSubService'

export function HodLeaveDetailPage() {
  const { leaveId = '' } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [approveComment, setApproveComment] = useState('')
  const [rejectOpen, setRejectOpen] = useState(false)
  const [rejectReason, setRejectReason] = useState('')

  const { data: detail, isLoading } = useQuery({
    queryKey: ['hod-leave-detail', leaveId],
    queryFn: () => leaveSubService.getHodLeaveDetail(leaveId),
    enabled: Boolean(leaveId),
  })

  const { data: bundles = [] } = useQuery({
    queryKey: ['leave-recommendations', leaveId],
    queryFn: () => leaveSubService.getRecommendations(leaveId),
    enabled: Boolean(leaveId && detail?.status === 'APPROVED'),
  })

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['hod-leave-detail', leaveId] })
    queryClient.invalidateQueries({ queryKey: ['leave-recommendations', leaveId] })
    queryClient.invalidateQueries({ queryKey: ['hod-leave-dashboard'] })
    queryClient.invalidateQueries({ queryKey: ['hod-leaves-list'] })
    queryClient.invalidateQueries({ queryKey: ['hod-leaves-pending-preview'] })
    queryClient.invalidateQueries({ queryKey: ['substitutions-list'] })
    queryClient.invalidateQueries({ queryKey: ['notifications-list'] })
    queryClient.invalidateQueries({ queryKey: ['notifications-unread-count'] })
  }

  const approveMutation = useMutation({
    mutationFn: () => leaveSubService.approveLeave(leaveId, approveComment),
    onSuccess: (res) => {
      invalidateAll()
      showToast({
        title: 'Leave Approved',
        description: `Detected ${res.affected_sessions.length} affected session(s) and prepared substitute recommendations.`,
        variant: 'success',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Approval Failed',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const rejectMutation = useMutation({
    mutationFn: () => leaveSubService.rejectLeave(leaveId, rejectReason),
    onSuccess: () => {
      setRejectOpen(false)
      invalidateAll()
      showToast({
        title: 'Leave Rejected',
        description: 'Faculty notified with rejection comment.',
        variant: 'info',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Reject Failed',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const cancelDecisionMutation = useMutation({
    mutationFn: (approve: boolean) =>
      leaveSubService.decideCancellation(leaveId, approve, approveComment),
    onSuccess: (res) => {
      invalidateAll()
      showToast({
        title:
          res.status === 'CANCELLED'
            ? 'Cancellation Approved & Timetable Restored'
            : 'Cancellation Request Declined',
        description: `Leave ${res.application_code} updated.`,
        variant: 'info',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Cancellation Review Blocked',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const recommendMutation = useMutation({
    mutationFn: () => leaveSubService.recommendSubstitutes(leaveId),
    onSuccess: () => {
      invalidateAll()
      showToast({
        title: 'Recommendations Refreshed',
        description: 'Re-evaluated active faculty workload, eligibility & availability.',
        variant: 'success',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Recommendation Error',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const confirmSubMutation = useMutation({
    mutationFn: (assignmentId: string) => leaveSubService.confirmSubstitution(assignmentId),
    onSuccess: (res) => {
      invalidateAll()
      showToast({
        title: 'Substitute Confirmed',
        description: `${res.substitute_staff_name} confirmed for ${res.subject_code} (${res.session_date} P${res.start_period_number}).`,
        variant: 'success',
      })
    },
    onError: (err) => {
      showToast({
        title: 'Confirmation Rejected',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  const rejectSubMutation = useMutation({
    mutationFn: (assignmentId: string) => leaveSubService.rejectSubstitution(assignmentId),
    onSuccess: () => {
      invalidateAll()
      showToast({
        title: 'Recommendation Rejected',
        description: 'Candidate option marked rejected.',
        variant: 'info',
      })
    },
  })

  const cancelSubMutation = useMutation({
    mutationFn: (assignmentId: string) => leaveSubService.cancelSubstitution(assignmentId),
    onSuccess: () => {
      invalidateAll()
      showToast({
        title: 'Substitution Cancelled',
        description: 'Temporary substitution revoked and history preserved.',
        variant: 'info',
      })
    },
  })

  const handleDownloadAttachment = async () => {
    if (!detail?.attachment_name) return
    const res = await apiClient.get(leaveSubService.downloadAttachmentUrl(detail.id), {
      responseType: 'blob',
    })
    const url = URL.createObjectURL(res.data)
    const link = document.createElement('a')
    link.href = url
    link.download = detail.attachment_name
    link.click()
    URL.revokeObjectURL(url)
  }

  if (isLoading || !detail) {
    return (
      <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
        Loading leave review details...
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <PageHeader
          title={`Leave Review — ${detail.application_code}`}
          description={`${detail.staff_name} (${detail.staff_code}) • ${detail.department_name}`}
        />
        <Button type="button" variant="outline" onClick={() => navigate('/admin/leaves')}>
          Back to Leave Dashboard
        </Button>
      </div>

      {/* Summary & Approval Controls */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <CardTitle className="text-base">Application Details</CardTitle>
          <div className="flex items-center gap-2">
            <Badge
              variant={
                detail.status === 'APPROVED'
                  ? 'success'
                  : detail.status === 'PENDING'
                    ? 'warning'
                    : detail.status === 'REJECTED'
                      ? 'error'
                      : 'neutral'
              }
            >
              {detail.status}
            </Badge>
            {detail.cancellation_request_status === 'PENDING' && (
              <Badge variant="warning">Cancellation Requested</Badge>
            )}
          </div>
        </CardHeader>
        <CardContent className="space-y-4 text-xs">
          <div className="grid grid-cols-1 gap-4 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <span className="text-[#64748B]">Leave Type</span>
              <div className="mt-0.5 font-semibold text-[#142B4A]">{detail.leave_type}</div>
            </div>
            <div>
              <span className="text-[#64748B]">Dates</span>
              <div className="mt-0.5 font-semibold text-[#142B4A]">
                {detail.start_date} to {detail.end_date}
              </div>
            </div>
            <div>
              <span className="text-[#64748B]">Scope</span>
              <div className="mt-0.5 font-semibold text-[#142B4A]">
                {detail.is_partial_day
                  ? `Partial (P${detail.start_period_number}–P${detail.end_period_number})`
                  : 'Full Day'}
              </div>
            </div>
            <div>
              <span className="text-[#64748B]">Supporting Document</span>
              <div className="mt-0.5">
                {detail.attachment_name ? (
                  <button
                    type="button"
                    onClick={() => void handleDownloadAttachment()}
                    className="inline-flex items-center gap-1 font-medium text-[#2563EB] hover:underline cursor-pointer"
                  >
                    <Download className="h-3.5 w-3.5" />
                    {detail.attachment_name}
                  </button>
                ) : (
                  <span className="text-[#64748B]">None</span>
                )}
              </div>
            </div>
            <div className="sm:col-span-2 lg:col-span-4">
              <span className="text-[#64748B]">Reason</span>
              <div className="mt-0.5 text-[#172033]">{detail.reason}</div>
            </div>
          </div>

          {detail.status === 'PENDING' && (
            <div className="flex flex-wrap items-end justify-between gap-3 border-t border-[#E2E8F0] pt-4">
              <div className="min-w-[280px] flex-1">
                <Label htmlFor="hod-app-comment">HOD Approval Comment (Optional)</Label>
                <Input
                  id="hod-app-comment"
                  value={approveComment}
                  onChange={(e) => setApproveComment(e.target.value)}
                  placeholder="Optional instructions before confirming leave"
                />
              </div>
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="destructive"
                  onClick={() => setRejectOpen(true)}
                >
                  <XCircle className="mr-1.5 h-4 w-4" />
                  Reject Leave
                </Button>
                <Button
                  type="button"
                  disabled={approveMutation.isPending}
                  onClick={() => approveMutation.mutate()}
                >
                  <CheckCircle2 className="mr-1.5 h-4 w-4" />
                  Approve Leave & Run LeaveSub
                </Button>
              </div>
            </div>
          )}

          {detail.status === 'APPROVED' &&
            detail.cancellation_request_status === 'PENDING' && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-3">
                <div>
                  <div className="font-semibold text-[#92400E]">
                    Faculty Requested Leave Cancellation
                  </div>
                  <div className="text-[#92400E]">
                    Reason: {detail.cancellation_reason || 'No reason provided'}
                  </div>
                </div>
                <div className="flex gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => cancelDecisionMutation.mutate(false)}
                  >
                    Decline Request
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => cancelDecisionMutation.mutate(true)}
                  >
                    Approve Cancel & Restore Classes
                  </Button>
                </div>
              </div>
            )}
        </CardContent>
      </Card>

      {/* Affected Timetable Sessions & Intelligent Substitute Recommendations */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Sparkles className="h-4 w-4 text-[#2563EB]" />
            Affected Sessions & Substitute Recommendations ({detail.affected_sessions.length})
          </CardTitle>
          {detail.status === 'APPROVED' && detail.affected_sessions.length > 0 && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={recommendMutation.isPending}
              onClick={() => recommendMutation.mutate()}
            >
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
              Re-Run Recommendation Engine
            </Button>
          )}
        </CardHeader>
        <CardContent className="space-y-4">
          {detail.affected_sessions.length === 0 ? (
            <div className="rounded-md border border-dashed border-[#CBD5E1] p-6 text-center text-xs text-[#64748B]">
              No scheduled published classes are impacted during this leave window.
            </div>
          ) : (
            detail.affected_sessions.map((aff) => {
              const bundle = bundles.find((b) => b.affected_session.id === aff.id)
              const confirmedCand = aff.candidates.find((c) => c.status === 'CONFIRMED')
              const awaitingCands = aff.candidates.filter(
                (c) => c.status === 'AWAITING_HOD_CONFIRMATION',
              )
              return (
                <div
                  key={aff.id}
                  className="rounded-lg border border-[#E2E8F0] bg-white p-4 space-y-3"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-[#142B4A]">
                          {aff.subject_code} — {aff.subject_name}
                        </span>
                        <Badge variant="info">{aff.session_type}</Badge>
                        {aff.is_combined_lab && <Badge variant="navy">Combined Lab</Badge>}
                      </div>
                      <div className="mt-1 text-xs text-[#64748B]">
                        {aff.session_date} ({aff.day_name}) • Period {aff.start_period_number} (
                        {aff.duration_periods}p) • Room: {aff.room_code} • Sections:{' '}
                        {aff.section_names.join(', ')}
                      </div>
                    </div>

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
                  </div>

                  {confirmedCand && (
                    <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#BBF7D0] bg-[#F0FDF4] p-3 text-xs">
                      <div>
                        <div className="flex items-center gap-1.5 font-semibold text-[#15803D]">
                          <UserCheck className="h-4 w-4" />
                          Confirmed Substitute: {confirmedCand.substitute_staff_name} (
                          {confirmedCand.substitute_staff_code})
                        </div>
                        <div className="mt-0.5 text-[#166534]">
                          Assigned Score: {confirmedCand.recommendation_score.toFixed(1)} • Temporary cover active without altering Phase 3 published timetable.
                        </div>
                      </div>
                      <Button
                        type="button"
                        size="sm"
                        variant="destructive"
                        onClick={() => cancelSubMutation.mutate(confirmedCand.id)}
                      >
                        Revoke Substitution
                      </Button>
                    </div>
                  )}

                  {!confirmedCand && detail.status === 'APPROVED' && (
                    <div className="space-y-2">
                      {awaitingCands.length === 0 ? (
                        <div className="flex items-center gap-2 rounded-md border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
                          <ShieldAlert className="h-4 w-4 shrink-0" />
                          <span>
                            No eligible conflict-free faculty candidate available automatically. Session is flagged UNRESOLVED for HOD review.
                          </span>
                        </div>
                      ) : (
                        <div className="space-y-2">
                          {awaitingCands.map((cand) => (
                            <div
                              key={cand.id}
                              className="flex flex-wrap items-start justify-between gap-3 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs"
                            >
                              <div className="space-y-1">
                                <div className="flex flex-wrap items-center gap-2">
                                  <Badge variant="navy">#{cand.recommendation_rank ?? 1}</Badge>
                                  <span className="font-semibold text-[#142B4A]">
                                    {cand.substitute_staff_name} ({cand.substitute_staff_code})
                                  </span>
                                  <Badge variant="success">
                                    Score {cand.recommendation_score.toFixed(1)}
                                  </Badge>
                                  {cand.current_weekly_hours !== null &&
                                    cand.max_weekly_hours !== null && (
                                      <span className="text-[#475569]">
                                        Workload: {cand.current_weekly_hours} /{' '}
                                        {cand.max_weekly_hours} hrs
                                      </span>
                                    )}
                                </div>
                                <ul className="list-disc pl-4 text-[11px] text-[#475569]">
                                  {cand.reasoning.map((r, idx) => (
                                    <li key={idx}>{r}</li>
                                  ))}
                                </ul>
                              </div>

                              <div className="flex shrink-0 gap-2">
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  onClick={() => rejectSubMutation.mutate(cand.id)}
                                >
                                  Reject
                                </Button>
                                <Button
                                  type="button"
                                  size="sm"
                                  disabled={confirmSubMutation.isPending}
                                  onClick={() => confirmSubMutation.mutate(cand.id)}
                                >
                                  <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                                  Confirm Substitute
                                </Button>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      {bundle && bundle.rejected_candidates.length > 0 && (
                        <div className="rounded border border-[#E2E8F0] bg-[#FFFFFF] p-2.5 text-[11px] text-[#64748B]">
                          <strong className="text-[#475569]">Filtered Out Candidates: </strong>
                          {bundle.rejected_candidates
                            .map((rc) => `${rc.full_name} (${rc.reason})`)
                            .join(' • ')}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )
            })
          )}
        </CardContent>
      </Card>

      {/* Reject Leave Modal */}
      <Dialog
        open={rejectOpen}
        onClose={() => setRejectOpen(false)}
        title="Reject Leave Application"
        description="A rejection reason is required and will be sent to the faculty applicant."
      >
        <div className="space-y-4">
          <div>
            <Label htmlFor="hod-rej-rsn">Rejection Reason</Label>
            <Input
              id="hod-rej-rsn"
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="Explain why this leave cannot be approved"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setRejectOpen(false)}>
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={rejectMutation.isPending || rejectReason.trim().length < 3}
              onClick={() => rejectMutation.mutate()}
            >
              Confirm Rejection
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  )
}
