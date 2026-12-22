import { useMemo, useState, type ChangeEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileUp, Save, Send } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { type LeaveAttachmentPayload, leaveSubService } from '@/services/leaveSubService'
import type { LeaveDetailItem } from '@/types/api'

function todayIso() {
  return new Date().toISOString().slice(0, 10)
}

function LeaveFormBody({ initialDraft }: { initialDraft?: LeaveDetailItem | null }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const { data: leaveTypes = [] } = useQuery({
    queryKey: ['leave-types-active'],
    queryFn: () => leaveSubService.listLeaveTypes(true),
  })

  const [leaveType, setLeaveType] = useState(initialDraft?.leave_type ?? 'CASUAL')
  const [startDate, setStartDate] = useState(initialDraft?.start_date ?? todayIso())
  const [endDate, setEndDate] = useState(initialDraft?.end_date ?? todayIso())
  const [isPartialDay, setIsPartialDay] = useState(initialDraft?.is_partial_day ?? false)
  const [startPeriod, setStartPeriod] = useState(initialDraft?.start_period_number ?? 1)
  const [endPeriod, setEndPeriod] = useState(initialDraft?.end_period_number ?? 2)
  const [reason, setReason] = useState(initialDraft?.reason ?? '')
  const [attachment, setAttachment] = useState<LeaveAttachmentPayload | null>(null)

  const activeLeaveType = useMemo(() => {
    if (leaveTypes.some((lt) => lt.code === leaveType)) return leaveType
    return leaveTypes[0]?.code ?? leaveType
  }, [leaveType, leaveTypes])

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) {
      setAttachment(null)
      return
    }
    if (file.size > 2 * 1024 * 1024) {
      showToast({
        title: 'File Too Large',
        description: 'Supporting document must be 2 MB or smaller.',
        variant: 'error',
      })
      e.target.value = ''
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      const result = String(reader.result ?? '')
      const base64 = result.includes(',') ? result.split(',', 2)[1] : result
      setAttachment({
        file_name: file.name,
        mime_type: file.type || 'application/pdf',
        content_base64: base64,
      })
    }
    reader.readAsDataURL(file)
  }

  const invalidateLeaveQueries = () => {
    queryClient.invalidateQueries({ queryKey: ['my-leaves'] })
    queryClient.invalidateQueries({ queryKey: ['notifications-list'] })
    queryClient.invalidateQueries({ queryKey: ['notifications-unread-count'] })
  }

  const saveMutation = useMutation({
    mutationFn: async (submitFlag: boolean) => {
      if (initialDraft) {
        await leaveSubService.updateDraftLeave(initialDraft.id, {
          leave_type: activeLeaveType,
          start_date: startDate,
          end_date: endDate,
          is_partial_day: isPartialDay,
          start_period_number: isPartialDay ? startPeriod : null,
          end_period_number: isPartialDay ? endPeriod : null,
          reason,
          attachment,
        })
        if (submitFlag) {
          return leaveSubService.submitDraftLeave(initialDraft.id)
        }
        return leaveSubService.getMyLeaveDetail(initialDraft.id)
      }
      return leaveSubService.createLeave({
        leave_type: activeLeaveType,
        start_date: startDate,
        end_date: endDate,
        is_partial_day: isPartialDay,
        start_period_number: isPartialDay ? startPeriod : null,
        end_period_number: isPartialDay ? endPeriod : null,
        reason,
        submit: submitFlag,
        attachment,
      })
    },
    onSuccess: (res) => {
      invalidateLeaveQueries()
      showToast({
        title: res.status === 'PENDING' ? 'Leave Submitted' : 'Draft Saved',
        description:
          res.status === 'PENDING'
            ? `Application ${res.application_code} submitted for HOD review (${res.affected_sessions_count} affected session(s) detected).`
            : `Draft ${res.application_code} saved cleanly.`,
        variant: 'success',
      })
      navigate('/faculty/leaves')
    },
    onError: (err) => {
      showToast({
        title: 'Unable to Save Leave',
        description: extractApiErrorMessage(err),
        variant: 'error',
      })
    },
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">
          {initialDraft
            ? `Edit Draft (${initialDraft.application_code})`
            : 'New Leave Application'}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <Label htmlFor="lv-type">Leave Type</Label>
            <Select
              id="lv-type"
              value={activeLeaveType}
              onChange={(e) => setLeaveType(e.target.value)}
            >
              {leaveTypes.map((lt) => (
                <option key={lt.id} value={lt.code}>
                  {lt.name} {lt.default_annual_quota ? `(Quota ${lt.default_annual_quota})` : ''}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label htmlFor="lv-start">Start Date</Label>
            <Input
              id="lv-start"
              type="date"
              value={startDate}
              onChange={(e) => {
                setStartDate(e.target.value)
                if (endDate < e.target.value) setEndDate(e.target.value)
              }}
            />
          </div>
          <div>
            <Label htmlFor="lv-end">End Date</Label>
            <Input
              id="lv-end"
              type="date"
              min={startDate}
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-3">
          <div className="flex flex-wrap items-center gap-6">
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-[#142B4A]">
              <input
                type="radio"
                checked={!isPartialDay}
                onChange={() => setIsPartialDay(false)}
                className="accent-[#2563EB]"
              />
              Full-Day Leave
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-[#142B4A]">
              <input
                type="radio"
                checked={isPartialDay}
                onChange={() => setIsPartialDay(true)}
                className="accent-[#2563EB]"
              />
              Partial-Day Leave (Specific Period Range)
            </label>
          </div>

          {isPartialDay && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="lv-pstart">Start Period</Label>
                <Input
                  id="lv-pstart"
                  type="number"
                  min={1}
                  max={12}
                  value={startPeriod}
                  onChange={(e) => setStartPeriod(Number(e.target.value) || 1)}
                />
              </div>
              <div>
                <Label htmlFor="lv-pend">End Period</Label>
                <Input
                  id="lv-pend"
                  type="number"
                  min={startPeriod}
                  max={12}
                  value={endPeriod}
                  onChange={(e) => setEndPeriod(Number(e.target.value) || startPeriod)}
                />
              </div>
            </div>
          )}
        </div>

        <div>
          <Label htmlFor="lv-reason">Reason for Leave</Label>
          <textarea
            id="lv-reason"
            rows={4}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Describe the purpose of your leave (private to you and HOD; never shown to students)."
            className="mt-1 w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#172033] focus:border-[#2563EB] focus:outline-none"
          />
        </div>

        <div>
          <Label htmlFor="lv-file">Supporting Document (Optional, PDF/PNG/JPG/DOC up to 2 MB)</Label>
          <div className="mt-1 flex items-center gap-3">
            <Input
              id="lv-file"
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.doc,.docx"
              onChange={handleFileChange}
            />
            {attachment && (
              <span className="flex items-center gap-1 text-xs text-[#16A34A]">
                <FileUp className="h-3.5 w-3.5" />
                {attachment.file_name}
              </span>
            )}
          </div>
          {!attachment && initialDraft?.attachment_name && (
            <p className="mt-1 text-xs text-[#64748B]">
              Current attachment: {initialDraft.attachment_name}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-end gap-3 border-t border-[#E2E8F0] pt-4">
          <Button
            type="button"
            variant="outline"
            disabled={saveMutation.isPending || reason.trim().length < 5}
            onClick={() => saveMutation.mutate(false)}
          >
            <Save className="mr-1.5 h-4 w-4" />
            Save as Draft
          </Button>
          <Button
            type="button"
            disabled={saveMutation.isPending || reason.trim().length < 5}
            onClick={() => saveMutation.mutate(true)}
          >
            <Send className="mr-1.5 h-4 w-4" />
            Submit Application
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}

export function ApplyLeavePage() {
  const [searchParams] = useSearchParams()
  const editId = searchParams.get('editId') ?? ''

  const { data: draftDetail, isLoading } = useQuery({
    queryKey: ['my-leave-detail', editId],
    queryFn: () => leaveSubService.getMyLeaveDetail(editId),
    enabled: Boolean(editId),
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Apply Leave"
        description="Submit full-day, multi-day, or partial-day leave requests linked directly to your published teaching timetable."
      />
      {editId && isLoading ? (
        <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
          Loading draft leave application...
        </div>
      ) : (
        <LeaveFormBody key={draftDetail?.id ?? 'new'} initialDraft={draftDetail ?? null} />
      )}
    </div>
  )
}
