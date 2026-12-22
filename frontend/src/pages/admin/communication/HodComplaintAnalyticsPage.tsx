import { useQuery } from '@tanstack/react-query'
import { BarChart3, Info } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Card } from '@/components/ui/card'
import { classReportingService } from '@/services/classReportingService'

function BarList({
  title,
  items,
}: {
  title: string
  items: Array<{ label: string; count: number; verified_count: number }>
}) {
  const max = Math.max(1, ...items.map((i) => i.count))
  return (
    <Card className="space-y-3 p-5">
      <h2 className="text-sm font-semibold text-[#172033]">{title}</h2>
      {items.length === 0 ? (
        <p className="text-xs text-[#64748B]">No data recorded yet.</p>
      ) : (
        <div className="space-y-2.5">
          {items.map((item) => (
            <div key={item.label} className="space-y-1 text-xs">
              <div className="flex justify-between">
                <span className="font-medium text-[#172033]">{item.label}</span>
                <span className="text-[#64748B]">
                  {item.count} total ({item.verified_count} verified)
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-[#2563EB]"
                  style={{ width: `${Math.round((item.count / max) * 100)}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}

export function HodComplaintAnalyticsPage() {
  const { data: analytics, isLoading } = useQuery({
    queryKey: ['hod-complaint-analytics'],
    queryFn: () => classReportingService.getHodAnalytics(),
  })

  if (isLoading || !analytics) {
    return <div className="p-6 text-sm text-[#64748B]">Loading reporting analytics...</div>
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-[#172033]">
          <BarChart3 className="h-6 w-6 text-[#2563EB]" />
          Class Reporting Analytics
        </h1>
        <p className="mt-1 text-sm text-[#64748B]">
          Neutral operational metrics distinguishing verified incidents from unverified submissions.
        </p>
      </div>

      <div className="flex items-start gap-2 rounded-xl border border-blue-200 bg-blue-50/70 p-3 text-xs text-blue-950">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#2563EB]" />
        <span>
          Fairness Notice: Student reports represent submissions awaiting or undergoing verification
          and do not alone establish faculty misconduct. Always evaluate sample sizes and verified
          incident counts.
        </span>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Card className="p-4">
          <p className="text-xs text-[#64748B]">Total Reports</p>
          <p className="mt-1 text-2xl font-bold text-[#172033]">{analytics.total_reports}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-[#64748B]">Verified Reports</p>
          <p className="mt-1 text-2xl font-bold text-indigo-700">{analytics.verified_reports}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-[#64748B]">Pending / Unverified</p>
          <p className="mt-1 text-2xl font-bold text-amber-700">
            {analytics.unverified_or_pending_reports}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-[#64748B]">Avg Verification Time</p>
          <p className="mt-1 text-2xl font-bold text-[#142B4A]">
            {analytics.average_verification_hours !== null
              ? `${analytics.average_verification_hours}h`
              : '—'}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-[#64748B]">Avg Resolution Time</p>
          <p className="mt-1 text-2xl font-bold text-emerald-700">
            {analytics.average_resolution_hours !== null
              ? `${analytics.average_resolution_hours}h`
              : '—'}
          </p>
        </Card>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <BarList title="Reports by Category" items={analytics.by_category} />
        <BarList title="Reports by Section" items={analytics.by_section} />
        <BarList title="Reports by Subject" items={analytics.by_subject} />
        <BarList title="Reports by Month" items={analytics.by_month} />
      </div>

      <Card className="overflow-hidden p-5">
        <h2 className="mb-3 text-sm font-semibold text-[#172033]">
          Session Context Summary by Faculty (Neutral Sample Context)
        </h2>
        {analytics.by_faculty.length === 0 ? (
          <p className="text-xs text-[#64748B]">No faculty-linked reports recorded yet.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
              <tr>
                <th className="px-3 py-2">Faculty</th>
                <th className="px-3 py-2">Total Reports</th>
                <th className="px-3 py-2">Verified</th>
                <th className="px-3 py-2">Resolved</th>
                <th className="px-3 py-2">Rejected / Unsubstantiated</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {analytics.by_faculty.map((f) => (
                <tr key={f.staff_id}>
                  <td className="px-3 py-2 font-medium text-[#172033]">{f.staff_name}</td>
                  <td className="px-3 py-2">{f.total_reports}</td>
                  <td className="px-3 py-2">{f.verified_count}</td>
                  <td className="px-3 py-2">{f.resolved_count}</td>
                  <td className="px-3 py-2">{f.rejected_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      {analytics.repeated_incidents.length > 0 && (
        <Card className="p-5">
          <h2 className="mb-3 text-sm font-semibold text-[#172033]">
            Repeated / Multi-Report Session Incidents
          </h2>
          <div className="divide-y divide-[#E2E8F0] text-xs">
            {analytics.repeated_incidents.map((inc) => (
              <div key={inc.id} className="flex items-center justify-between py-2.5">
                <div>
                  <span className="font-semibold text-[#142B4A]">{inc.incident_code}</span> ·{' '}
                  {inc.subject_code} ({inc.report_date}) · {inc.report_count} reports
                </div>
                <Link
                  to={`/admin/communication/incidents/${inc.id}`}
                  className="font-semibold text-[#2563EB] hover:underline"
                >
                  View Incident &rarr;
                </Link>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}
