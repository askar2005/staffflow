import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, CheckCircle2, Layers, ShieldCheck } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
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
import type { IncidentStatus, ResolutionCategory } from '@/types/api'

export function HodSessionIncidentsPage() {
  const { incidentId } = useParams<{ incidentId: string }>()
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [statusFilter, setStatusFilter] = useState<string>('')
  const [resCategory, setResCategory] = useState<ResolutionCategory>('CLASS_RESCHEDULED')
  const [resDesc, setResDesc] = useState('')

  const { data: listData, isLoading } = useQuery({
    queryKey: ['hod-incidents-list', statusFilter],
    queryFn: () =>
      classReportingService.listHodIncidents({
        status_filter: statusFilter ? (statusFilter as IncidentStatus) : undefined,
        page: 1,
        page_size: 30,
      }),
    enabled: !incidentId,
  })

  const { data: detail, isLoading: detailLoading } = useQuery({
    queryKey: ['hod-incident-detail', incidentId],
    queryFn: () => classReportingService.getHodIncidentDetail(incidentId!),
    enabled: Boolean(incidentId),
  })

  const verifyIncMutation = useMutation({
    mutationFn: () =>
      classReportingService.verifyIncident(incidentId!, {
        public_note: 'Incident verified by HOD.',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['hod-incident-detail', incidentId] })
      queryClient.invalidateQueries({ queryKey: ['hod-incidents-list'] })
      showToast({ title: 'Incident verified.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Failed to verify incident.'), variant: 'error' }),
  })

  const resolveIncMutation = useMutation({
    mutationFn: () =>
      classReportingService.resolveIncident(incidentId!, {
        resolution_category: resCategory,
        resolution_description: resDesc.trim(),
      }),
    onSuccess: () => {
      setResDesc('')
      queryClient.invalidateQueries({ queryKey: ['hod-incident-detail', incidentId] })
      queryClient.invalidateQueries({ queryKey: ['hod-incidents-list'] })
      showToast({ title: 'Incident and linked student reports resolved.', variant: 'success' })
    },
    onError: (e) => showToast({ title: extractApiErrorMessage(e, 'Failed to resolve incident.'), variant: 'error' }),
  })

  if (incidentId) {
    if (detailLoading || !detail) {
      return <div className="p-6 text-sm text-[#64748B]">Loading session incident...</div>
    }
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link to="/admin/communication/incidents">
              <Button variant="outline" size="sm">
                <ArrowLeft className="h-4 w-4" />
                All Incidents
              </Button>
            </Link>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-semibold text-[#172033]">{detail.incident_code}</h1>
                <ReportPriorityBadge priority={detail.priority} />
                <ReportStatusBadge status={detail.status} />
              </div>
              <p className="text-xs text-[#64748B]">
                {detail.subject_code} — {detail.subject_name} · {detail.report_date} · Period{' '}
                {detail.start_period_number} ({detail.participating_section_names.join(', ')})
              </p>
            </div>
          </div>
          <Button
            size="sm"
            variant="outline"
            disabled={verifyIncMutation.isPending}
            onClick={() => verifyIncMutation.mutate()}
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            Verify Incident
          </Button>
        </div>

        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="p-5 lg:col-span-2">
            <h2 className="mb-3 text-sm font-semibold text-[#172033]">
              Grouped Student Reports ({detail.report_count})
            </h2>
            <div className="divide-y divide-[#E2E8F0]">
              {detail.reports.map((r) => (
                <div key={r.id} className="flex items-center justify-between py-3 text-xs">
                  <div>
                    <p className="font-semibold text-[#142B4A]">
                      {r.report_code} · {r.student_name} ({r.register_number})
                    </p>
                    <p className="text-[#64748B]">
                      Section Y{r.year_of_study}-{r.section_name} ·{' '}
                      {new Date(r.submitted_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <ReportStatusBadge status={r.status} />
                    <Link to={`/admin/communication/reports/${r.id}`}>
                      <Button size="sm" variant="outline">
                        Inspect
                      </Button>
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card className="space-y-3 p-5">
            <h2 className="text-sm font-semibold text-[#172033]">Resolve Shared Incident</h2>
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
              placeholder="Resolution summary applied to this session incident..."
              className="w-full rounded-lg border border-[#E2E8F0] p-2 text-xs"
            />
            <Button
              size="sm"
              variant="primary"
              className="w-full"
              disabled={resolveIncMutation.isPending || resDesc.trim().length < 5}
              onClick={() => resolveIncMutation.mutate()}
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              Resolve Incident & All Linked Reports
            </Button>
          </Card>
        </div>
      </div>
    )
  }

  const incidents = listData?.items ?? []

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-[#172033]">
            <Layers className="h-6 w-6 text-[#2563EB]" />
            Grouped Session Incidents
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Multiple student reports for the same logical session (including combined labs) are
            grouped here while preserving every individual report.
          </p>
        </div>
        <Select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="w-48"
        >
          <option value="">All Incident Statuses</option>
          <option value="PENDING_VERIFICATION">Pending Verification</option>
          <option value="UNDER_INVESTIGATION">Under Investigation</option>
          <option value="VERIFIED">Verified</option>
          <option value="RESOLVED">Resolved</option>
          <option value="CLOSED">Closed</option>
        </Select>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {isLoading ? (
          <Card className="p-6 text-sm text-[#64748B]">Loading incidents...</Card>
        ) : incidents.length === 0 ? (
          <Card className="p-8 text-center text-sm text-[#64748B] md:col-span-2">
            No grouped session incidents found.
          </Card>
        ) : (
          incidents.map((inc) => (
            <Card key={inc.id} className="space-y-3 p-5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-xs font-bold text-[#2563EB]">{inc.incident_code}</span>
                  <h2 className="text-base font-semibold text-[#172033]">
                    {inc.subject_code} — {inc.subject_name}
                  </h2>
                  <p className="text-xs text-[#64748B]">
                    {inc.report_date} · Period {inc.start_period_number} · Sections:{' '}
                    {inc.participating_section_names.join(', ')}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <ReportStatusBadge status={inc.status} />
                  <ReportPriorityBadge priority={inc.priority} />
                </div>
              </div>
              <div className="flex flex-wrap justify-between gap-2 rounded-lg bg-[#F8FAFC] px-3 py-2 text-xs text-[#475569]">
                <span>Category: {inc.primary_category_name}</span>
                <span className="font-semibold text-[#142B4A]">
                  {inc.report_count} Student Report(s)
                </span>
              </div>
              <div className="flex items-center justify-between text-xs text-[#64748B]">
                <span>Faculty: {inc.effective_staff_name ?? inc.original_staff_name ?? '—'}</span>
                <Link to={`/admin/communication/incidents/${inc.id}`}>
                  <Button size="sm" variant="outline">
                    Open Incident
                  </Button>
                </Link>
              </div>
            </Card>
          ))
        )}
      </div>
    </div>
  )
}
