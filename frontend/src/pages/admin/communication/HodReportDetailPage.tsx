import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowLeft,
  CheckCircle2,
  Download,
  Lock,
  MessageSquare,
  Paperclip,
  RotateCcw,
  Send,
  ShieldCheck,
  UserCheck,
  XCircle,
} from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import {
  ReportPriorityBadge,
  ReportStatusBadge,
} from '@/components/reporting/ReportStatusBadge'
import { RESOLUTION_CATEGORY_LABELS } from '@/components/reporting/reportingUtils'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { classReportingService } from '@/services/classReportingService'
import type { ResolutionCategory } from '@/types/api'

export function HodReportDetailPage() {
  const { reportId } = useParams<{ reportId: string }>()
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [internalNote, setInternalNote] = useState('')
  const [infoPrompt, setInfoPrompt] = useState('')
  const [shareFacultyOnInfo, setShareFacultyOnInfo] = useState(true)
  const [rejectReason, setRejectReason] = useState('')
  const [resCategory, setResCategory] = useState<ResolutionCategory>('FACULTY_EXPLANATION_ACCEPTED')
  const [resDesc, setResDesc] = useState('')
  const [reopenReason, setReopenReason] = useState('')

  const { data: detail, isLoading } = useQuery({
    queryKey: ['hod-report-detail', reportId],
    queryFn: () => classReportingService.getHodReportDetail(reportId!),
    enabled: Boolean(reportId),
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['hod-report-detail', reportId] })
    queryClient.invalidateQueries({ queryKey: ['hod-reports-list'] })
    queryClient.invalidateQueries({ queryKey: ['hod-reports-summary'] })
  }

  const verifyMutation = useMutation({
    mutationFn: (investigate: boolean) =>
      classReportingService.verifyReport(reportId!, {
        mark_under_investigation: investigate,
        public_note: investigate ? 'Investigation started by HOD.' : 'Report verified by HOD.',
      }),
    onSuccess: () => {
      invalidate()
      showToast({ title: 'Report status updated.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Action failed.'), variant: 'error' }),
  })

  const noteMutation = useMutation({
    mutationFn: () => classReportingService.addInternalNote(reportId!, internalNote.trim()),
    onSuccess: () => {
      setInternalNote('')
      invalidate()
      showToast({ title: 'Confidential internal note saved.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Failed to add note.'), variant: 'error' }),
  })

  const requestInfoMutation = useMutation({
    mutationFn: () =>
      classReportingService.requestInformation(reportId!, {
        prompt: infoPrompt.trim(),
        share_with_faculty: shareFacultyOnInfo,
      }),
    onSuccess: () => {
      setInfoPrompt('')
      invalidate()
      showToast({ title: 'Information request sent.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Failed to request info.'), variant: 'error' }),
  })

  const shareMutation = useMutation({
    mutationFn: () => classReportingService.shareWithFaculty(reportId!, {}),
    onSuccess: () => {
      invalidate()
      showToast({ title: 'Report shared with assigned faculty for clarification.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Failed to share with faculty.'), variant: 'error' }),
  })

  const rejectMutation = useMutation({
    mutationFn: () =>
      classReportingService.rejectReport(reportId!, { reason: rejectReason.trim() }),
    onSuccess: () => {
      setRejectReason('')
      invalidate()
      showToast({ title: 'Report rejected with reason.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Failed to reject.'), variant: 'error' }),
  })

  const resolveMutation = useMutation({
    mutationFn: () =>
      classReportingService.resolveReport(reportId!, {
        resolution_category: resCategory,
        resolution_description: resDesc.trim(),
      }),
    onSuccess: () => {
      setResDesc('')
      invalidate()
      showToast({ title: 'Report resolved and stakeholders notified.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Failed to resolve.'), variant: 'error' }),
  })

  const closeMutation = useMutation({
    mutationFn: () => classReportingService.closeReport(reportId!, 'Case closed by HOD.'),
    onSuccess: () => {
      invalidate()
      showToast({ title: 'Case closed.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Failed to close.'), variant: 'error' }),
  })

  const reopenMutation = useMutation({
    mutationFn: () => classReportingService.reopenReport(reportId!, reopenReason.trim()),
    onSuccess: () => {
      setReopenReason('')
      invalidate()
      showToast({ title: 'Report reopened.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Failed to reopen.'), variant: 'error' }),
  })

  if (isLoading || !detail) {
    return <div className="p-6 text-sm text-[#64748B]">Loading complaint details...</div>
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link to="/admin/communication">
            <Button variant="outline" size="sm">
              <ArrowLeft className="h-4 w-4" />
              Back
            </Button>
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-semibold text-[#172033]">{detail.report_code}</h1>
              <ReportPriorityBadge priority={detail.priority} />
              <ReportStatusBadge status={detail.status} />
            </div>
            <p className="text-xs text-[#64748B]">
              {detail.category_name} · Submitted {new Date(detail.submitted_at).toLocaleString()}
            </p>
          </div>
        </div>
        {detail.incident_id && (
          <Link to={`/admin/communication/incidents/${detail.incident_id}`}>
            <Button variant="outline" size="sm">
              View Grouped Incident ({detail.related_report_count} reports)
            </Button>
          </Link>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card className="space-y-4 p-5">
            <h2 className="text-sm font-semibold text-[#172033]">
              Student & Timetable Context Snapshot
            </h2>
            <div className="grid gap-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs sm:grid-cols-2">
              <div>
                <span className="text-[#64748B]">Student:</span>{' '}
                <span className="font-semibold text-[#172033]">
                  {detail.student_name} ({detail.register_number})
                </span>
              </div>
              <div>
                <span className="text-[#64748B]">Section:</span>{' '}
                <span className="font-semibold text-[#172033]">
                  {detail.department_code} Year {detail.year_of_study}-{detail.section_name}
                </span>
              </div>
              <div>
                <span className="text-[#64748B]">Subject:</span>{' '}
                <span className="font-semibold text-[#172033]">
                  {detail.subject_code
                    ? `${detail.subject_code} — ${detail.subject_name}`
                    : 'General Academic Issue'}
                </span>
              </div>
              <div>
                <span className="text-[#64748B]">Date & Period:</span>{' '}
                <span className="font-semibold text-[#172033]">
                  {detail.report_date}{' '}
                  {detail.start_period_number
                    ? `· Period ${detail.start_period_number} (${detail.scheduled_start_time ?? ''}–${detail.scheduled_end_time ?? ''})`
                    : ''}
                </span>
              </div>
              <div>
                <span className="text-[#64748B]">Original Faculty:</span>{' '}
                <span className="font-semibold text-[#172033]">
                  {detail.original_staff_name ?? 'N/A'}
                </span>
              </div>
              <div>
                <span className="text-[#64748B]">Effective Faculty:</span>{' '}
                <span className="font-semibold text-[#172033]">
                  {detail.effective_staff_name ?? 'Unassigned / N/A'}
                </span>
              </div>
            </div>

            <div>
              <p className="text-xs font-semibold text-[#172033]">Student Description</p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-[#334155]">{detail.description}</p>
            </div>

            {detail.additional_student_info && (
              <div className="rounded-lg border border-blue-200 bg-blue-50/60 p-3 text-xs text-blue-950">
                <p className="font-semibold">Additional Student Information</p>
                <p className="mt-1 whitespace-pre-wrap">{detail.additional_student_info}</p>
              </div>
            )}

            {detail.attachments.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold text-[#172033]">Evidence Attachments</p>
                <div className="grid gap-2 sm:grid-cols-2">
                  {detail.attachments.map((att) => (
                    <button
                      key={att.id}
                      type="button"
                      onClick={() =>
                        void classReportingService.downloadAttachment(att.id, att.file_name)
                      }
                      className="flex items-center justify-between rounded-lg border border-[#E2E8F0] px-3 py-2 text-xs hover:bg-[#F8FAFC]"
                    >
                      <span className="flex items-center gap-1.5 truncate">
                        <Paperclip className="h-3.5 w-3.5 text-[#64748B]" />
                        {att.file_name} ({att.uploader_role})
                      </span>
                      <Download className="h-3.5 w-3.5 text-[#2563EB]" />
                    </button>
                  ))}
                </div>
              </div>
            )}
          </Card>

          <Card className="space-y-3 p-5">
            <h2 className="text-sm font-semibold text-[#172033]">
              Verification Evidence & LeaveSub Cross-Check
            </h2>
            <div className="grid gap-2 text-xs text-[#334155] sm:grid-cols-2">
              <div>
                Timetable Snapshot:{' '}
                <span className="font-semibold">
                  {detail.verification_evidence.timetable_snapshot_present ? 'Preserved' : 'None'}
                </span>
              </div>
              <div>
                Substitute Status:{' '}
                <span className="font-semibold">
                  {detail.verification_evidence.substitute_assignment_status ?? 'N/A'}
                </span>
              </div>
              <div>
                Leave Ref:{' '}
                <span className="font-semibold">
                  {detail.verification_evidence.leave_application_code ?? 'None'}
                </span>
              </div>
              <div>
                Room Booking:{' '}
                <span className="font-semibold">
                  {detail.verification_evidence.room_booking_summary ?? 'N/A'}
                </span>
              </div>
              <div className="sm:col-span-2 text-[#64748B]">
                Faculty Attendance: {detail.verification_evidence.faculty_attendance_status}
              </div>
            </div>
          </Card>

          <Card className="space-y-3 p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[#172033]">
                Faculty Clarification Responses
              </h2>
              {!detail.is_shared_with_faculty && (detail.effective_staff_name || detail.original_staff_name) && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => shareMutation.mutate()}
                  disabled={shareMutation.isPending}
                >
                  <UserCheck className="h-3.5 w-3.5" />
                  Share with Faculty
                </Button>
              )}
            </div>
            {detail.faculty_responses.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                {detail.is_shared_with_faculty
                  ? 'Shared with faculty; awaiting clarification response.'
                  : 'Not yet shared with faculty.'}
              </p>
            ) : (
              <div className="space-y-3">
                {detail.faculty_responses.map((fr) => (
                  <div
                    key={fr.id}
                    className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs"
                  >
                    <div className="flex justify-between font-semibold text-[#172033]">
                      <span>{fr.staff_name ?? 'Faculty'}</span>
                      <span className="text-[#64748B]">
                        {new Date(fr.submitted_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="mt-1 whitespace-pre-wrap text-[#334155]">{fr.explanation}</p>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card className="space-y-3 p-5">
            <h2 className="flex items-center gap-1.5 text-sm font-semibold text-[#172033]">
              <Lock className="h-4 w-4 text-amber-600" />
              Confidential Internal Investigation Notes (HOD Only)
            </h2>
            <div className="flex gap-2">
              <input
                type="text"
                value={internalNote}
                onChange={(e) => setInternalNote(e.target.value)}
                placeholder="Add private investigation note..."
                className="flex-1 rounded-lg border border-[#E2E8F0] px-3 py-1.5 text-xs"
              />
              <Button
                size="sm"
                variant="outline"
                disabled={noteMutation.isPending || internalNote.trim().length < 2}
                onClick={() => noteMutation.mutate()}
              >
                Save Note
              </Button>
            </div>
            {detail.review_notes.map((n) => (
              <div
                key={n.id}
                className="rounded-lg border border-amber-200 bg-amber-50/50 p-2.5 text-xs text-amber-950"
              >
                <div className="flex justify-between text-[11px] font-semibold">
                  <span>{n.author_name ?? 'HOD'}</span>
                  <span>{new Date(n.created_at).toLocaleString()}</span>
                </div>
                <p className="mt-1">{n.note}</p>
              </div>
            ))}
          </Card>
        </div>

        <div className="space-y-6">
          <Card className="space-y-4 p-5">
            <h2 className="text-sm font-semibold text-[#172033]">Verification & Resolution</h2>

            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={verifyMutation.isPending}
                onClick={() => verifyMutation.mutate(true)}
              >
                Start Investigation
              </Button>
              <Button
                size="sm"
                variant="primary"
                disabled={verifyMutation.isPending}
                onClick={() => verifyMutation.mutate(false)}
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                Mark Verified
              </Button>
            </div>

            <div className="space-y-2 border-t border-[#E2E8F0] pt-3">
              <Label className="flex items-center gap-1.5 text-xs">
                <MessageSquare className="h-3.5 w-3.5 text-[#2563EB]" />
                Request Information
              </Label>
              <textarea
                rows={2}
                value={infoPrompt}
                onChange={(e) => setInfoPrompt(e.target.value)}
                placeholder="Ask student for details..."
                className="w-full rounded-lg border border-[#E2E8F0] p-2 text-xs"
              />
              <label className="flex items-center gap-2 text-xs text-[#475569]">
                <input
                  type="checkbox"
                  checked={shareFacultyOnInfo}
                  onChange={(e) => setShareFacultyOnInfo(e.target.checked)}
                />
                Also request clarification from faculty
              </label>
              <Button
                size="sm"
                variant="outline"
                disabled={requestInfoMutation.isPending || infoPrompt.trim().length < 5}
                onClick={() => requestInfoMutation.mutate()}
              >
                <Send className="h-3.5 w-3.5" />
                Send Request
              </Button>
            </div>

            <div className="space-y-2 border-t border-[#E2E8F0] pt-3">
              <Label className="text-xs">Resolve Report</Label>
              <Select
                value={resCategory}
                onChange={(e) => setResCategory(e.target.value as ResolutionCategory)}
              >
                {Object.entries(RESOLUTION_CATEGORY_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </Select>
              <textarea
                rows={3}
                value={resDesc}
                onChange={(e) => setResDesc(e.target.value)}
                placeholder="Resolution description..."
                className="w-full rounded-lg border border-[#E2E8F0] p-2 text-xs"
              />
              <Button
                size="sm"
                variant="primary"
                className="w-full"
                disabled={resolveMutation.isPending || resDesc.trim().length < 5}
                onClick={() => resolveMutation.mutate()}
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Resolve Report
              </Button>
            </div>

            <div className="space-y-2 border-t border-[#E2E8F0] pt-3">
              <Label className="text-xs">Reject Report (Reason Required)</Label>
              <input
                type="text"
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="Reason for rejection..."
                className="w-full rounded-lg border border-[#E2E8F0] px-3 py-1.5 text-xs"
              />
              <Button
                size="sm"
                variant="outline"
                className="w-full text-rose-700 hover:bg-rose-50"
                disabled={rejectMutation.isPending || rejectReason.trim().length < 5}
                onClick={() => rejectMutation.mutate()}
              >
                <XCircle className="h-3.5 w-3.5" />
                Reject Report
              </Button>
            </div>

            {(detail.status === 'RESOLVED' || detail.status === 'REJECTED') && (
              <Button
                size="sm"
                variant="outline"
                className="w-full"
                onClick={() => closeMutation.mutate()}
              >
                Close Case
              </Button>
            )}

            {(detail.status === 'RESOLVED' ||
              detail.status === 'REJECTED' ||
              detail.status === 'CLOSED') && (
              <div className="space-y-2 border-t border-[#E2E8F0] pt-3">
                <input
                  type="text"
                  value={reopenReason}
                  onChange={(e) => setReopenReason(e.target.value)}
                  placeholder="Reason to reopen..."
                  className="w-full rounded-lg border border-[#E2E8F0] px-3 py-1.5 text-xs"
                />
                <Button
                  size="sm"
                  variant="outline"
                  className="w-full"
                  disabled={reopenMutation.isPending || reopenReason.trim().length < 5}
                  onClick={() => reopenMutation.mutate()}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reopen Case
                </Button>
              </div>
            )}
          </Card>

          <Card className="space-y-3 p-5">
            <h2 className="text-sm font-semibold text-[#172033]">Audit Timeline</h2>
            <div className="space-y-2.5">
              {detail.history_events.map((ev) => (
                <div key={ev.id} className="border-l-2 border-[#CBD5E1] pl-3 text-xs">
                  <p className="font-semibold text-[#172033]">{ev.action.replace(/_/g, ' ')}</p>
                  {ev.reason_or_description && (
                    <p className="text-[#475569]">{ev.reason_or_description}</p>
                  )}
                  <p className="text-[11px] text-[#94A3B8]">
                    {ev.actor_name ?? ev.actor_role} · {new Date(ev.created_at).toLocaleString()}
                  </p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  )
}
