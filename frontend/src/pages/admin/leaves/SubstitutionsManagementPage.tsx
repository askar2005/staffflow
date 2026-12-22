import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, XCircle } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { leaveSubService } from '@/services/leaveSubService'
import type { SubstituteAssignmentStatus } from '@/types/api'

export function SubstitutionsManagementPage({
  defaultStatus = '',
  pageTitle = 'Substitution Management',
}: {
  defaultStatus?: SubstituteAssignmentStatus | ''
  pageTitle?: string
}) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [statusFilter, setStatusFilter] = useState<string>(defaultStatus)
  const [dateFilter, setDateFilter] = useState('')

  const { data: items = [], isLoading } = useQuery({
    queryKey: ['substitutions-list', statusFilter, dateFilter],
    queryFn: () =>
      leaveSubService.listSubstitutions({
        status: (statusFilter || undefined) as SubstituteAssignmentStatus | undefined,
        session_date: dateFilter || undefined,
      }),
  })

  const refreshSubs = () => {
    queryClient.invalidateQueries({ queryKey: ['substitutions-list'] })
    queryClient.invalidateQueries({ queryKey: ['hod-leave-dashboard'] })
    queryClient.invalidateQueries({ queryKey: ['hod-leave-detail'] })
    queryClient.invalidateQueries({ queryKey: ['effective-overview'] })
  }

  const confirmMutation = useMutation({
    mutationFn: (id: string) => leaveSubService.confirmSubstitution(id),
    onSuccess: (res) => {
      refreshSubs()
      showToast({
        title: 'Substitution Confirmed',
        description: `${res.substitute_staff_name} confirmed for ${res.subject_code}.`,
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

  const cancelMutation = useMutation({
    mutationFn: (id: string) => leaveSubService.cancelSubstitution(id),
    onSuccess: () => {
      refreshSubs()
      showToast({
        title: 'Substitution Cancelled',
        description: 'Temporary substitution revoked and history preserved.',
        variant: 'info',
      })
    },
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title={pageTitle}
        description="Manage temporary substitute recommendations, HOD confirmations, cancellations, and unresolved leave classes."
      />

      <Card>
        <CardContent className="flex flex-wrap items-end gap-4 p-4">
          <div className="min-w-[220px]">
            <Label htmlFor="sub-st-filter">Assignment Status</Label>
            <Select
              id="sub-st-filter"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">All Statuses</option>
              <option value="AWAITING_HOD_CONFIRMATION">Awaiting HOD Confirmation</option>
              <option value="CONFIRMED">Confirmed</option>
              <option value="UNRESOLVED">Unresolved</option>
              <option value="REJECTED">Rejected</option>
              <option value="CANCELLED">Cancelled</option>
            </Select>
          </div>
          <div>
            <Label htmlFor="sub-date-filter">Session Date</Label>
            <Input
              id="sub-date-filter"
              type="date"
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              className="w-44"
            />
          </div>
          {dateFilter && (
            <Button type="button" variant="outline" size="sm" onClick={() => setDateFilter('')}>
              Clear Date
            </Button>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardContent className="overflow-x-auto p-0">
          {isLoading ? (
            <div className="p-8 text-center text-sm text-[#64748B]">
              Loading substitution records...
            </div>
          ) : items.length === 0 ? (
            <div className="p-8 text-center text-sm text-[#64748B]">
              No matching substitution records found.
            </div>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Date / Period</th>
                  <th className="px-4 py-2.5 font-semibold">Subject / Sections</th>
                  <th className="px-4 py-2.5 font-semibold">Absent Faculty</th>
                  <th className="px-4 py-2.5 font-semibold">Substitute Candidate</th>
                  <th className="px-4 py-2.5 font-semibold">Score / Rank</th>
                  <th className="px-4 py-2.5 font-semibold">Status</th>
                  <th className="px-4 py-2.5 text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-3">
                      <div className="font-medium text-[#142B4A]">{item.session_date}</div>
                      <div className="text-[11px] text-[#64748B]">
                        {item.day_name} • P{item.start_period_number} ({item.duration_periods}p) •{' '}
                        {item.room_code}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-[#142B4A]">
                        {item.subject_code} — {item.subject_name}
                      </div>
                      <div className="text-[11px] text-[#64748B]">
                        {item.section_names.join(', ')}
                      </div>
                    </td>
                    <td className="px-4 py-3">{item.original_staff_name}</td>
                    <td className="px-4 py-3">
                      {item.substitute_staff_name ? (
                        <span className="font-medium text-[#142B4A]">
                          {item.substitute_staff_name} ({item.substitute_staff_code})
                        </span>
                      ) : (
                        <span className="text-[#DC2626]">No eligible candidate</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {item.recommendation_rank ? `#${item.recommendation_rank}` : '—'}{' '}
                      {item.recommendation_score > 0
                        ? `(${item.recommendation_score.toFixed(1)})`
                        : ''}
                    </td>
                    <td className="px-4 py-3">
                      <Badge
                        variant={
                          item.status === 'CONFIRMED'
                            ? 'success'
                            : item.status === 'UNRESOLVED'
                              ? 'error'
                              : item.status === 'AWAITING_HOD_CONFIRMATION'
                                ? 'info'
                                : 'neutral'
                        }
                      >
                        {item.status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex justify-end gap-1.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => navigate(`/admin/leaves/${item.leave_application_id}`)}
                        >
                          Leave
                        </Button>
                        {item.status === 'AWAITING_HOD_CONFIRMATION' && (
                          <Button
                            type="button"
                            size="sm"
                            onClick={() => confirmMutation.mutate(item.id)}
                          >
                            <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                            Confirm
                          </Button>
                        )}
                        {item.status === 'CONFIRMED' && (
                          <Button
                            type="button"
                            size="sm"
                            variant="destructive"
                            onClick={() => cancelMutation.mutate(item.id)}
                          >
                            <XCircle className="mr-1 h-3.5 w-3.5" />
                            Cancel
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
    </div>
  )
}
