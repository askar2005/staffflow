import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, MessageSquarePlus, Paperclip, Send } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import {
  ReportPriorityBadge,
  ReportStatusBadge,
} from '@/components/reporting/ReportStatusBadge'
import { RESOLUTION_CATEGORY_LABELS } from '@/components/reporting/reportingUtils'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { classReportingService } from '@/services/classReportingService'
import type { ReportStatus } from '@/types/api'

export function MyReportsPage({ historyMode = false }: { historyMode?: boolean }) {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [statusFilter, setStatusFilter] = useState<string>('')
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null)
  const [additionalInfo, setAdditionalInfo] = useState<string>('')

  const { data: listData, isLoading } = useQuery({
    queryKey: ['student-my-reports', statusFilter, historyMode],
    queryFn: () =>
      classReportingService.listMyReports({
        status_filter: statusFilter ? (statusFilter as ReportStatus) : undefined,
        page: 1,
        page_size: 50,
      }),
  })

  const { data: detail } = useQuery({
    queryKey: ['student-report-detail', selectedReportId],
    queryFn: () => classReportingService.getMyReportDetail(selectedReportId!),
    enabled: Boolean(selectedReportId),
  })

  const addInfoMutation = useMutation({
    mutationFn: () =>
      classReportingService.submitAdditionalInfo(selectedReportId!, {
        additional_info: additionalInfo.trim(),
      }),
    onSuccess: () => {
      setAdditionalInfo('')
      queryClient.invalidateQueries({ queryKey: ['student-report-detail', selectedReportId] })
      queryClient.invalidateQueries({ queryKey: ['student-my-reports'] })
      showToast({ title: 'Additional information sent to HOD.', variant: 'success' })
    },
    onError: (err) => showToast({ title: extractApiErrorMessage(err, 'Failed to submit update.'), variant: 'error' }),
  })

  const reports = listData?.items ?? []

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#172033]">
            {historyMode ? 'Report History' : 'My Reports'}
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Track verification progress, HOD updates, and resolution outcomes for your submitted
            reports.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-48"
          >
            <option value="">All Statuses</option>
            <option value="PENDING_VERIFICATION">Pending Verification</option>
            <option value="UNDER_INVESTIGATION">Under Investigation</option>
            <option value="VERIFIED">Verified</option>
            <option value="RESOLVED">Resolved</option>
            <option value="REJECTED">Rejected</option>
            <option value="CLOSED">Closed</option>
            <option value="REOPENED">Reopened</option>
          </Select>
          <Link to="/student/reports/new">
            <Button variant="primary">Report Class Issue</Button>
          </Link>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="overflow-hidden lg:col-span-3">
          {isLoading ? (
            <div className="p-6 text-sm text-[#64748B]">Loading your reports...</div>
          ) : reports.length === 0 ? (
            <div className="p-8 text-center text-sm text-[#64748B]">
              No reports found. Use "Report Class Issue" to submit a new class report.
            </div>
          ) : (
            <div className="divide-y divide-[#E2E8F0]">
              {reports.map((rep) => {
                const isSelected = rep.id === selectedReportId
                return (
                  <button
                    key={rep.id}
                    type="button"
                    onClick={() => setSelectedReportId(rep.id)}
                    className={`w-full p-4 text-left transition-colors ${
                      isSelected ? 'bg-[#EFF6FF]/60' : 'hover:bg-[#F8FAFC]'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-[#142B4A]">
                          {rep.report_code}
                        </span>
                        <span className="text-xs font-semibold text-[#172033]">
                          {rep.subject_code
                            ? `${rep.subject_code} — ${rep.subject_name}`
                            : 'General Academic Issue'}
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <ReportPriorityBadge priority={rep.priority} />
                        <ReportStatusBadge status={rep.status} />
                      </div>
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-x-4 text-xs text-[#64748B]">
                      <span>Date: {rep.report_date}</span>
                      {rep.start_period_number && <span>Period {rep.start_period_number}</span>}
                      <span>Category: {rep.category_name}</span>
                    </div>
                    {rep.info_requested_prompt && (
                      <div className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs text-amber-900">
                        HOD requested info: {rep.info_requested_prompt}
                      </div>
                    )}
                    {rep.public_hod_response && (
                      <p className="mt-2 line-clamp-2 text-xs text-[#334155]">
                        HOD Update: {rep.public_hod_response}
                      </p>
                    )}
                  </button>
                )
              })}
            </div>
          )}
        </Card>

        <Card className="p-5 lg:col-span-2">
          {!detail ? (
            <div className="py-12 text-center text-sm text-[#64748B]">
              Select a report on the left to view full details and timeline.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-xs font-bold text-[#2563EB]">{detail.report_code}</p>
                  <h2 className="text-base font-semibold text-[#172033]">
                    {detail.subject_code
                      ? `${detail.subject_code} — ${detail.subject_name}`
                      : 'General Academic Issue'}
                  </h2>
                </div>
                <ReportStatusBadge status={detail.status} />
              </div>

              <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs text-[#475569]">
                <div>Date: {detail.report_date} ({detail.day_name})</div>
                {detail.start_period_number && (
                  <div>
                    Period {detail.start_period_number} ({detail.scheduled_start_time ?? '—'}–
                    {detail.scheduled_end_time ?? '—'}) · Room {detail.room_code}
                  </div>
                )}
                {detail.effective_staff_name && (
                  <div>Faculty: {detail.effective_staff_name}</div>
                )}
              </div>

              <div>
                <p className="text-xs font-semibold text-[#172033]">Description</p>
                <p className="mt-1 whitespace-pre-wrap text-xs text-[#334155]">
                  {detail.description}
                </p>
              </div>

              {detail.additional_student_info && (
                <div>
                  <p className="text-xs font-semibold text-[#172033]">Your Additional Info</p>
                  <p className="mt-1 whitespace-pre-wrap text-xs text-[#334155]">
                    {detail.additional_student_info}
                  </p>
                </div>
              )}

              {detail.resolution_description && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                  <p className="font-semibold">
                    Resolution:{' '}
                    {detail.resolution_category
                      ? RESOLUTION_CATEGORY_LABELS[detail.resolution_category]
                      : ''}
                  </p>
                  <p className="mt-1">{detail.resolution_description}</p>
                </div>
              )}

              {detail.attachments.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-xs font-semibold text-[#172033]">Attachments</p>
                  {detail.attachments.map((att) => (
                    <button
                      key={att.id}
                      type="button"
                      onClick={() =>
                        void classReportingService.downloadAttachment(att.id, att.file_name)
                      }
                      className="flex w-full items-center justify-between rounded-lg border border-[#E2E8F0] px-3 py-2 text-xs text-[#172033] hover:bg-[#F8FAFC]"
                    >
                      <span className="flex items-center gap-1.5 truncate">
                        <Paperclip className="h-3.5 w-3.5 text-[#64748B]" />
                        {att.file_name}
                      </span>
                      <Download className="h-3.5 w-3.5 text-[#2563EB]" />
                    </button>
                  ))}
                </div>
              )}

              {(detail.info_requested_prompt ||
                detail.status === 'SUBMITTED' ||
                detail.status === 'PENDING_VERIFICATION') &&
                detail.status !== 'RESOLVED' &&
                detail.status !== 'REJECTED' &&
                detail.status !== 'CLOSED' && (
                  <div className="space-y-2 border-t border-[#E2E8F0] pt-3">
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-[#172033]">
                      <MessageSquarePlus className="h-3.5 w-3.5 text-[#2563EB]" />
                      Provide Additional Information
                    </p>
                    {detail.info_requested_prompt && (
                      <p className="text-xs text-amber-800">
                        HOD Prompt: {detail.info_requested_prompt}
                      </p>
                    )}
                    <textarea
                      rows={3}
                      value={additionalInfo}
                      onChange={(e) => setAdditionalInfo(e.target.value)}
                      placeholder="Add clarifying details..."
                      className="w-full rounded-lg border border-[#E2E8F0] p-2 text-xs"
                    />
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={addInfoMutation.isPending || additionalInfo.trim().length < 5}
                      onClick={() => addInfoMutation.mutate()}
                    >
                      <Send className="h-3.5 w-3.5" />
                      Send Update
                    </Button>
                  </div>
                )}

              <div className="space-y-2 border-t border-[#E2E8F0] pt-3">
                <p className="text-xs font-semibold text-[#172033]">Status History</p>
                <div className="space-y-2">
                  {detail.history_events.map((ev) => (
                    <div key={ev.id} className="border-l-2 border-[#CBD5E1] pl-2.5 text-[11px]">
                      <p className="font-semibold text-[#172033]">
                        {ev.action.replace(/_/g, ' ')}
                      </p>
                      {ev.reason_or_description && (
                        <p className="text-[#475569]">{ev.reason_or_description}</p>
                      )}
                      <p className="text-[#94A3B8]">
                        {new Date(ev.created_at).toLocaleString()}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
