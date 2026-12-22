import type { IncidentStatus, ReportPriority, ReportStatus } from '@/types/api'

const STATUS_STYLES: Record<string, string> = {
  SUBMITTED: 'bg-slate-100 text-slate-700 border-slate-200',
  OPEN: 'bg-slate-100 text-slate-700 border-slate-200',
  PENDING_VERIFICATION: 'bg-amber-50 text-amber-800 border-amber-200',
  UNDER_INVESTIGATION: 'bg-blue-50 text-blue-700 border-blue-200',
  VERIFIED: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  RESOLVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  REJECTED: 'bg-rose-50 text-rose-700 border-rose-200',
  CLOSED: 'bg-slate-100 text-slate-600 border-slate-200',
  REOPENED: 'bg-orange-50 text-orange-800 border-orange-200',
}

const PRIORITY_STYLES: Record<ReportPriority, string> = {
  LOW: 'bg-slate-100 text-slate-600 border-slate-200',
  NORMAL: 'bg-sky-50 text-sky-700 border-sky-200',
  HIGH: 'bg-amber-50 text-amber-800 border-amber-300',
  URGENT: 'bg-rose-50 text-rose-700 border-rose-300',
}

export function ReportStatusBadge({ status }: { status: ReportStatus | IncidentStatus }) {
  const cls = STATUS_STYLES[status] ?? 'bg-slate-100 text-slate-700 border-slate-200'
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${cls}`}
    >
      {status.replace(/_/g, ' ')}
    </span>
  )
}

export function ReportPriorityBadge({ priority }: { priority: ReportPriority }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold ${PRIORITY_STYLES[priority]}`}
    >
      {priority}
    </span>
  )
}
