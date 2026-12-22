import { useEffect, useMemo, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Gauge, Save } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { EmptyState } from '@/components/common/EmptyState'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { facultyService } from '@/services/facultyService'
import { staffConfigService } from '@/services/staffConfigService'

const DAYS = [
  { num: 1, label: 'Monday' },
  { num: 2, label: 'Tuesday' },
  { num: 3, label: 'Wednesday' },
  { num: 4, label: 'Thursday' },
  { num: 5, label: 'Friday' },
  { num: 6, label: 'Saturday' },
]

const workloadSchema = z
  .object({
    max_weekly_hours: z.number().int().min(1, 'Must be >= 1').max(50),
    min_weekly_hours: z.string(),
    max_consecutive_periods: z.string(),
    is_active: z.boolean(),
  })
  .superRefine((v, ctx) => {
    if (v.min_weekly_hours) {
      const minVal = Number(v.min_weekly_hours)
      if (Number.isNaN(minVal) || minVal < 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Minimum hours cannot be negative',
          path: ['min_weekly_hours'],
        })
      } else if (minVal > v.max_weekly_hours) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Minimum hours cannot exceed maximum weekly hours',
          path: ['min_weekly_hours'],
        })
      }
    }
  })

type WorkloadFormValues = z.infer<typeof workloadSchema>

export function StaffWorkloadPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const { data: facultyResp, isLoading: loadingStaff } = useQuery({
    queryKey: ['faculty-for-workload'],
    queryFn: () => facultyService.list({ page: 1, page_size: 100 }),
  })
  const staffList = useMemo(() => facultyResp?.items ?? [], [facultyResp?.items])

  const [selectedStaffId, setSelectedStaffId] = useState('')
  const activeStaffId = selectedStaffId || staffList[0]?.id || ''
  const [preferredDays, setPreferredDays] = useState<number[]>([1, 2, 3, 4, 5, 6])

  const { data: workload, isLoading: loadingConfig } = useQuery({
    queryKey: ['staff-workload', activeStaffId],
    queryFn: () => staffConfigService.getWorkload(activeStaffId),
    enabled: Boolean(activeStaffId),
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<WorkloadFormValues>({
    resolver: zodResolver(workloadSchema),
    defaultValues: {
      max_weekly_hours: 18,
      min_weekly_hours: '',
      max_consecutive_periods: '',
      is_active: true,
    },
  })

  useEffect(() => {
    if (workload) {
      reset({
        max_weekly_hours: workload.max_weekly_hours,
        min_weekly_hours:
          workload.min_weekly_hours !== null ? String(workload.min_weekly_hours) : '',
        max_consecutive_periods:
          workload.max_consecutive_periods !== null
            ? String(workload.max_consecutive_periods)
            : '',
        is_active: workload.is_active,
      })
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setPreferredDays(workload.preferred_working_days ?? [1, 2, 3, 4, 5, 6])
    }
  }, [workload, reset])

  const saveMutation = useMutation({
    mutationFn: (vals: WorkloadFormValues) =>
      staffConfigService.saveWorkload(activeStaffId, {
        max_weekly_hours: vals.max_weekly_hours,
        min_weekly_hours: vals.min_weekly_hours ? Number(vals.min_weekly_hours) : null,
        max_consecutive_periods: vals.max_consecutive_periods
          ? Number(vals.max_consecutive_periods)
          : null,
        preferred_working_days: preferredDays,
        is_active: vals.is_active,
      }),
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: 'Workload configuration saved',
        description: `${saved.staff_name}: max ${saved.max_weekly_hours} hrs/week`,
      })
      void queryClient.invalidateQueries({ queryKey: ['staff-workload', activeStaffId] })
      void queryClient.invalidateQueries({ queryKey: ['faculty'] })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Failed to save workload configuration',
        description: extractApiErrorMessage(err),
      })
    },
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Staff Workload Configuration"
        description="Configure weekly teaching caps, consecutive period limits, and preferred working days for Phase 3."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Staff Workload' }]}
      />

      {loadingStaff ? (
        <Skeleton className="h-44 w-full rounded-xl" />
      ) : staffList.length === 0 ? (
        <EmptyState
          title="No faculty members available"
          description="Provision faculty in Faculty Management before configuring workload constraints."
          icon={<Gauge className="h-5 w-5" />}
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle>Select Faculty Member</CardTitle>
              <CardDescription>
                Choose a faculty member to view or edit workload constraints.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Select
                value={activeStaffId}
                onChange={(e) => setSelectedStaffId(e.target.value)}
              >
                {staffList.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.staff_id} — {s.full_name} ({s.department_code})
                  </option>
                ))}
              </Select>
              {workload && (
                <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs text-[#475569]">
                  <p className="font-semibold text-[#172033]">
                    {workload.staff_name} ({workload.staff_code})
                  </p>
                  <p className="mt-1">
                    Current weekly cap: <strong>{workload.max_weekly_hours} hrs</strong>
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Workload Parameters</CardTitle>
              <CardDescription>
                Synchronized with the staff profile maximum weekly workload.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {loadingConfig ? (
                <Skeleton className="h-40 w-full" />
              ) : (
                <form
                  onSubmit={handleSubmit((vals) => saveMutation.mutate(vals))}
                  className="space-y-5"
                >
                  <div className="grid gap-4 sm:grid-cols-3">
                    <div className="space-y-1.5">
                      <Label>Max Weekly Teaching Hours</Label>
                      <Input
                        type="number"
                        min={1}
                        max={50}
                        {...register('max_weekly_hours', { valueAsNumber: true })}
                      />
                      {errors.max_weekly_hours && (
                        <p className="text-xs text-[#DC2626]">
                          {errors.max_weekly_hours.message}
                        </p>
                      )}
                    </div>
                    <div className="space-y-1.5">
                      <Label>Min Weekly Hours (Optional)</Label>
                      <Input
                        type="number"
                        min={0}
                        max={50}
                        placeholder="e.g. 8"
                        {...register('min_weekly_hours')}
                      />
                      {errors.min_weekly_hours && (
                        <p className="text-xs text-[#DC2626]">
                          {errors.min_weekly_hours.message}
                        </p>
                      )}
                    </div>
                    <div className="space-y-1.5">
                      <Label>Max Consecutive Periods</Label>
                      <Input
                        type="number"
                        min={1}
                        max={8}
                        placeholder="e.g. 3"
                        {...register('max_consecutive_periods')}
                      />
                    </div>
                  </div>

                  <div className="space-y-2">
                    <Label>Preferred Working Days</Label>
                    <div className="flex flex-wrap gap-2">
                      {DAYS.map((day) => {
                        const checked = preferredDays.includes(day.num)
                        return (
                          <button
                            key={day.num}
                            type="button"
                            onClick={() =>
                              setPreferredDays((prev) =>
                                checked
                                  ? prev.filter((d) => d !== day.num)
                                  : [...prev, day.num].sort()
                              )
                            }
                            className={`rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer ${
                              checked
                                ? 'border-[#2563EB] bg-[#EFF6FF] text-[#1D4ED8]'
                                : 'border-[#E2E8F0] bg-white text-[#64748B]'
                            }`}
                          >
                            {day.label}
                          </button>
                        )
                      })}
                    </div>
                  </div>

                  <label className="flex items-center gap-2 text-sm text-[#334155]">
                    <input type="checkbox" className="h-4 w-4" {...register('is_active')} />
                    Workload constraint active
                  </label>

                  <div className="flex justify-end">
                    <Button type="submit" disabled={saveMutation.isPending}>
                      <Save className="h-4 w-4" />
                      {saveMutation.isPending ? 'Saving...' : 'Save Workload Configuration'}
                    </Button>
                  </div>
                </form>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
