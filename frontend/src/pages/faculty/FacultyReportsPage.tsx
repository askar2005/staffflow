import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileUp, MessageSquare, Send } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ReportStatusBadge } from '@/components/reporting/ReportStatusBadge'
import {
  RESOLUTION_CATEGORY_LABELS,
  readFileAsAttachmentPayload,
} from '@/components/reporting/reportingUtils'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { classReportingService } from '@/services/classReportingService'
import type { ReportAttachmentPayload } from '@/types/api'

export function FacultyReportsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [explanation, setExplanation] = useState('')
  const [attachment, setAttachment] = useState<ReportAttachmentPayload | null>(null)

  const { data: reports = [], isLoading } = useQuery({
    queryKey: ['faculty-shared-reports'],
    queryFn: () => classReportingService.listFacultyReports(),
  })

  const selected = reports.find((r) => r.id === selectedId) ?? reports[0] ?? null

  const respondMutation = useMutation({
    mutationFn: () =>
      classReportingService.submitFacultyResponse(selected!.id, {
        explanation: explanation.trim(),
        attachment,
      }),
    onSuccess: () => {
      setExplanation('')
      setAttachment(null)
      queryClient.invalidateQueries({ queryKey: ['faculty-shared-reports'] })
      showToast({ title: 'Your clarification response has been submitted to the HOD.', variant: 'success' })
    },
    onError: (err) => showToast({ title: extractApiErrorMessage(err, 'Failed to submit response.'), variant: 'error' }),
  })

  const handleFile = async (file: File | undefined) => {
    if (!file) {
      setAttachment(null)
      return
    }
    try {
      setAttachment(await readFileAsAttachmentPayload(file))
    } catch (err) {
      setAttachment(null)
      showToast({ title: err instanceof Error ? err.message : 'Invalid attachment.', variant: 'error' })
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[#172033]">
          Shared Class Reports & Clarifications
        </h1>
        <p className="mt-1 text-sm text-[#64748B]">
          Review class reports formally shared with you by your HOD and submit clarifications or
          supporting evidence.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="divide-y divide-[#E2E8F0] lg:col-span-2">
          {isLoading ? (
            <div className="p-6 text-sm text-[#64748B]">Loading shared reports...</div>
          ) : reports.length === 0 ? (
            <div className="p-8 text-center text-sm text-[#64748B]">
              No class reports have been shared with you for clarification.
            </div>
          ) : (
            reports.map((r) => (
              <button
                key={r.id}
                type="button"
                onClick={() => setSelectedId(r.id)}
                className={`w-full p-4 text-left transition-colors ${
                  selected?.id === r.id ? 'bg-[#EFF6FF]/60' : 'hover:bg-[#F8FAFC]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-[#142B4A]">{r.report_code}</span>
                  <ReportStatusBadge status={r.status} />
                </div>
                <p className="mt-1 text-xs font-semibold text-[#172033]">
                  {r.subject_code ? `${r.subject_code} — ${r.subject_name}` : 'Academic Session'}
                </p>
                <p className="mt-0.5 text-[11px] text-[#64748B]">
                  {r.report_date} · Y{r.year_of_study}-{r.section_name} · {r.category_name}
                </p>
              </button>
            ))
          )}
        </Card>

        <Card className="p-5 lg:col-span-3">
          {!selected ? (
            <div className="py-12 text-center text-sm text-[#64748B]">
              Select a shared report to view details and submit a clarification.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-xs font-bold text-[#2563EB]">{selected.report_code}</p>
                  <h2 className="text-base font-semibold text-[#172033]">
                    {selected.subject_code} — {selected.subject_name}
                  </h2>
                  <p className="text-xs text-[#64748B]">
                    {selected.report_date} ({selected.day_name}) · Period{' '}
                    {selected.start_period_number} ({selected.scheduled_start_time ?? ''}–
                    {selected.scheduled_end_time ?? ''}) · Room {selected.room_code}
                  </p>
                </div>
                <ReportStatusBadge status={selected.status} />
              </div>

              <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs">
                <p className="font-semibold text-[#172033]">
                  Reported Category: {selected.category_name}
                </p>
                <p className="mt-1 whitespace-pre-wrap text-[#334155]">{selected.description}</p>
              </div>

              {selected.resolution_description && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                  <p className="font-semibold">
                    Resolution:{' '}
                    {selected.resolution_category
                      ? RESOLUTION_CATEGORY_LABELS[selected.resolution_category]
                      : ''}
                  </p>
                  <p className="mt-1">{selected.resolution_description}</p>
                </div>
              )}

              {selected.responses.length > 0 && (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-[#172033]">Your Submitted Responses</p>
                  {selected.responses.map((resp) => (
                    <div
                      key={resp.id}
                      className="rounded-lg border border-[#E2E8F0] p-3 text-xs text-[#334155]"
                    >
                      <p className="text-[11px] text-[#64748B]">
                        Submitted {new Date(resp.submitted_at).toLocaleString()}
                      </p>
                      <p className="mt-1 whitespace-pre-wrap">{resp.explanation}</p>
                    </div>
                  ))}
                </div>
              )}

              <div className="space-y-3 border-t border-[#E2E8F0] pt-4">
                <Label className="flex items-center gap-1.5 text-xs font-semibold">
                  <MessageSquare className="h-3.5 w-3.5 text-[#2563EB]" />
                  Submit Clarification / Explanation
                </Label>
                <textarea
                  rows={4}
                  value={explanation}
                  onChange={(e) => setExplanation(e.target.value)}
                  placeholder="Provide your explanation or context for the HOD..."
                  className="w-full rounded-lg border border-[#E2E8F0] p-2.5 text-xs"
                />
                <div className="space-y-1">
                  <Label className="flex items-center gap-1.5 text-xs">
                    <FileUp className="h-3.5 w-3.5 text-[#2563EB]" />
                    Supporting Evidence (Optional — PDF, PNG, JPG up to 2 MB)
                  </Label>
                  <Input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    onChange={(e) => void handleFile(e.target.files?.[0])}
                  />
                </div>
                <Button
                  variant="primary"
                  disabled={respondMutation.isPending || explanation.trim().length < 5}
                  onClick={() => respondMutation.mutate()}
                >
                  <Send className="h-4 w-4" />
                  {respondMutation.isPending ? 'Submitting...' : 'Submit Clarification'}
                </Button>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
