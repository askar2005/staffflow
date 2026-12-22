import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  Clock,
  FileUp,
  Info,
  MapPin,
  Send,
  UserCheck,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { ReportStatusBadge } from '@/components/reporting/ReportStatusBadge'
import { readFileAsAttachmentPayload } from '@/components/reporting/reportingUtils'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { classReportingService } from '@/services/classReportingService'
import type { ReportAttachmentPayload, StudentReportDetail } from '@/types/api'

function todayIso(): string {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export function ReportClassIssuePage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [targetDate, setTargetDate] = useState<string>(todayIso())
  const [selectedSessionId, setSelectedSessionId] = useState<string>('')
  const [categoryCode, setCategoryCode] = useState<string>('CLASS_NOT_CONDUCTED')
  const [description, setDescription] = useState<string>('')
  const [attachment, setAttachment] = useState<ReportAttachmentPayload | null>(null)
  const [attachmentError, setAttachmentError] = useState<string | null>(null)
  const [submittedReport, setSubmittedReport] = useState<StudentReportDetail | null>(null)

  const { data: ctx, isLoading, error } = useQuery({
    queryKey: ['student-reporting-context', targetDate],
    queryFn: () => classReportingService.getStudentContext(targetDate),
  })

  const categories = ctx?.categories ?? []
  const selectedCategory = categories.find((c) => c.code === categoryCode)
  const requiresSession = selectedCategory?.requires_session ?? true
  const sessions = ctx?.sessions ?? []
  const activeSessionId =
    selectedSessionId && sessions.some((s) => s.timetable_session_id === selectedSessionId)
      ? selectedSessionId
      : sessions[0]?.timetable_session_id ?? ''
  const activeSession = sessions.find((s) => s.timetable_session_id === activeSessionId) ?? null

  const submitMutation = useMutation({
    mutationFn: () =>
      classReportingService.submitStudentReport({
        report_date: targetDate,
        timetable_session_id: requiresSession ? activeSessionId || null : null,
        category_code: categoryCode,
        description: description.trim(),
        attachment,
      }),
    onSuccess: (created) => {
      setSubmittedReport(created)
      setDescription('')
      setAttachment(null)
      queryClient.invalidateQueries({ queryKey: ['student-reporting-context'] })
      queryClient.invalidateQueries({ queryKey: ['student-my-reports'] })
      showToast({ title: `Report ${created.report_code} submitted for HOD review.`, variant: 'success' })
    },
    onError: (err) => {
      showToast({ title: extractApiErrorMessage(err, 'Failed to submit report.'), variant: 'error' })
    },
  })

  const handleFileChange = async (file: File | undefined) => {
    setAttachmentError(null)
    if (!file) {
      setAttachment(null)
      return
    }
    try {
      const payload = await readFileAsAttachmentPayload(file)
      setAttachment(payload)
    } catch (err) {
      setAttachment(null)
      setAttachmentError(err instanceof Error ? err.message : 'Invalid file.')
    }
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (description.trim().length < 10) {
      showToast({ title: 'Please enter at least 10 characters describing the issue.', variant: 'error' })
      return
    }
    if (requiresSession && !activeSessionId) {
      showToast({
        title: 'Select a scheduled session, or switch category to "Other Academic Issue".',
        variant: 'error',
      })
      return
    }
    submitMutation.mutate()
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#172033]">
            Report a Class Issue
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Report classes not conducted, timetable mismatches, or missing faculty for HOD
            verification.
          </p>
        </div>
        <Link to="/student/reports">
          <Button variant="outline">View My Reports</Button>
        </Link>
      </div>

      {submittedReport && (
        <Card className="border-emerald-200 bg-emerald-50/60 p-5">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
            <div className="flex-1 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-emerald-950">
                  Report Submitted — Tracking ID: {submittedReport.report_code}
                </h2>
                <ReportStatusBadge status={submittedReport.status} />
              </div>
              <div className="grid gap-2 text-xs text-emerald-900 sm:grid-cols-3">
                <div>
                  <span className="font-medium">Subject:</span>{' '}
                  {submittedReport.subject_code
                    ? `${submittedReport.subject_code} — ${submittedReport.subject_name}`
                    : 'General Academic Issue'}
                </div>
                <div>
                  <span className="font-medium">Period:</span>{' '}
                  {submittedReport.start_period_number
                    ? `Period ${submittedReport.start_period_number} (${submittedReport.scheduled_start_time ?? ''}–${submittedReport.scheduled_end_time ?? ''})`
                    : 'N/A'}
                </div>
                <div>
                  <span className="font-medium">Submitted:</span>{' '}
                  {new Date(submittedReport.submitted_at).toLocaleString()}
                </div>
              </div>
              <p className="text-xs text-emerald-800">
                Expected review process: Your report is queued for HOD verification against
                timetable, leave, and substitute records. Submission does not automatically mark
                the incident as verified.
              </p>
              <div className="pt-1">
                <Link
                  to="/student/reports"
                  className="text-xs font-semibold text-[#2563EB] hover:underline"
                >
                  Track status in My Reports &rarr;
                </Link>
              </div>
            </div>
          </div>
        </Card>
      )}

      {ctx && (
        <Card className="p-4">
          <div className="grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <span className="text-[#64748B]">Student</span>
              <p className="font-semibold text-[#172033]">
                {ctx.student_name} ({ctx.register_number})
              </p>
            </div>
            <div>
              <span className="text-[#64748B]">Department</span>
              <p className="font-semibold text-[#172033]">
                {ctx.department_code} — {ctx.department_name}
              </p>
            </div>
            <div>
              <span className="text-[#64748B]">Section</span>
              <p className="font-semibold text-[#172033]">
                Year {ctx.year_of_study} — Section {ctx.section_name}
              </p>
            </div>
            <div>
              <span className="text-[#64748B]">Academic Context</span>
              <p className="font-semibold text-[#172033]">
                {ctx.academic_year_name} · {ctx.semester_name}
              </p>
            </div>
          </div>
        </Card>
      )}

      <form onSubmit={handleSubmit} className="grid gap-6 lg:grid-cols-5">
        <Card className="space-y-4 p-5 lg:col-span-2">
          <div className="space-y-1.5">
            <Label htmlFor="report-date" className="flex items-center gap-1.5">
              <Calendar className="h-3.5 w-3.5 text-[#2563EB]" />
              Report Date
            </Label>
            <Input
              id="report-date"
              type="date"
              max={todayIso()}
              value={targetDate}
              onChange={(e) => {
                setTargetDate(e.target.value)
                setSelectedSessionId('')
              }}
            />
          </div>

          {isLoading ? (
            <p className="text-xs text-[#64748B]">Loading effective timetable sessions...</p>
          ) : error ? (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              {extractApiErrorMessage(error, 'Unable to load timetable context.')}
            </div>
          ) : ctx && !ctx.can_report_session ? (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              <div className="flex items-start gap-2">
                <Info className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="font-semibold">No Scheduled Session Available</p>
                  <p className="mt-1">{ctx.reason_if_unavailable}</p>
                  <button
                    type="button"
                    onClick={() => setCategoryCode('OTHER_ACADEMIC_ISSUE')}
                    className="mt-2 font-semibold text-[#2563EB] hover:underline"
                  >
                    Switch to General Academic Issue &rarr;
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-2">
              <Label>Scheduled Sessions ({ctx?.day_name})</Label>
              <div className="space-y-2">
                {sessions.map((s) => {
                  const selected = s.timetable_session_id === activeSessionId
                  return (
                    <button
                      key={s.timetable_session_id}
                      type="button"
                      onClick={() => setSelectedSessionId(s.timetable_session_id)}
                      className={`w-full rounded-xl border p-3 text-left transition-colors ${
                        selected
                          ? 'border-[#2563EB] bg-[#EFF6FF]/60'
                          : 'border-[#E2E8F0] bg-white hover:bg-[#F8FAFC]'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-[#172033]">
                          {s.subject_code} — {s.subject_name}
                        </span>
                        <span className="rounded bg-[#142B4A] px-1.5 py-0.5 text-[10px] font-semibold text-white">
                          P{s.start_period_number}
                          {s.duration_periods > 1 ? `-${s.start_period_number + s.duration_periods - 1}` : ''}
                        </span>
                      </div>
                      <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-[#475569]">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          {s.scheduled_start_time ?? '—'}–{s.scheduled_end_time ?? '—'}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <MapPin className="h-3 w-3" />
                          {s.room_code}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <UserCheck className="h-3 w-3" />
                          {s.effective_staff_name ?? 'Unassigned (On Leave)'}
                        </span>
                      </div>
                      {(s.is_combined_lab || s.substitution_status === 'CONFIRMED_SUBSTITUTE' || s.already_reported) && (
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {s.is_combined_lab && (
                            <span className="rounded bg-purple-50 px-1.5 py-0.5 text-[10px] font-medium text-purple-700">
                              Combined Lab ({s.section_names.join(', ')})
                            </span>
                          )}
                          {s.substitution_status === 'CONFIRMED_SUBSTITUTE' && (
                            <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                              Substitute: {s.effective_staff_name}
                            </span>
                          )}
                          {s.already_reported && (
                            <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                              Reported ({s.existing_report_code})
                            </span>
                          )}
                        </div>
                      )}
                    </button>
                  )
                })}
              </div>
            </div>
          )}
        </Card>

        <Card className="space-y-4 p-5 lg:col-span-3">
          <div className="space-y-1.5">
            <Label htmlFor="report-category">Report Category</Label>
            <Select
              id="report-category"
              value={categoryCode}
              onChange={(e) => setCategoryCode(e.target.value)}
            >
              {categories.map((cat) => (
                <option key={cat.code} value={cat.code}>
                  {cat.name}
                </option>
              ))}
            </Select>
            {selectedCategory?.description && (
              <p className="text-xs text-[#64748B]">{selectedCategory.description}</p>
            )}
          </div>

          {requiresSession && activeSession && (
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs">
              <p className="font-semibold text-[#172033]">Selected Timetable Snapshot</p>
              <div className="mt-1.5 grid gap-1.5 text-[#475569] sm:grid-cols-2">
                <div>Subject: {activeSession.subject_code} — {activeSession.subject_name}</div>
                <div>Room / Lab: {activeSession.room_code} ({activeSession.room_name})</div>
                <div>Original Faculty: {activeSession.original_staff_name}</div>
                <div>
                  Effective Faculty: {activeSession.effective_staff_name ?? 'Unassigned (On Leave)'}
                </div>
              </div>
            </div>
          )}

          <div className="space-y-1.5">
            <Label htmlFor="report-description">Issue Description</Label>
            <textarea
              id="report-description"
              rows={5}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Provide factual details (e.g., whether the class was held, room condition, or timing discrepancy)..."
              className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-sm text-[#172033] outline-none focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/20"
            />
            <p className="text-[11px] text-[#64748B]">
              Minimum 10 characters. Reports are reviewed neutrally by your HOD.
            </p>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="report-evidence" className="flex items-center gap-1.5">
              <FileUp className="h-3.5 w-3.5 text-[#2563EB]" />
              Supporting Evidence (Optional — PDF, PNG, JPG up to 2 MB)
            </Label>
            <Input
              id="report-evidence"
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={(e) => void handleFileChange(e.target.files?.[0])}
            />
            {attachment && (
              <p className="text-xs text-emerald-700">Attached: {attachment.file_name}</p>
            )}
            {attachmentError && (
              <p className="flex items-center gap-1 text-xs text-rose-600">
                <AlertCircle className="h-3.5 w-3.5" />
                {attachmentError}
              </p>
            )}
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <Button
              type="submit"
              variant="primary"
              disabled={submitMutation.isPending}
              className="min-w-44"
            >
              <Send className="h-4 w-4" />
              {submitMutation.isPending ? 'Submitting...' : 'Submit Class Report'}
            </Button>
          </div>
        </Card>
      </form>
    </div>
  )
}
