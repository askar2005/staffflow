import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, Clock, Coffee, Copy, Plus, Save, Trash2 } from 'lucide-react'
import { ErrorState } from '@/components/common/ErrorState'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/use-toast'
import { academicConfigService } from '@/services/academicConfigService'
import { academicYearService } from '@/services/academicYearService'
import { extractApiErrorMessage } from '@/services/api'
import type {
  BreakConfigItem,
  BreakType,
  PeriodConfigItem,
  PeriodType,
  WorkingDayConfigItem,
} from '@/types/api'

function toMinutes(timeStr: string): number {
  const [h, m] = timeStr.split(':').map((n) => Number(n) || 0)
  return h * 60 + m
}

function normalizeTimeForApi(val: string): string {
  return val.length === 5 ? `${val}:00` : val
}

function shortTime(val: string): string {
  return val.slice(0, 5)
}

export function WorkingDaysConfigPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const { data: academicYears = [] } = useQuery({
    queryKey: ['academic-years'],
    queryFn: () => academicYearService.list(),
  })

  const [selectedAyId, setSelectedAyId] = useState('')
  const [selectedSemId, setSelectedSemId] = useState('')
  const [activeDayNum, setActiveDayNum] = useState(1)
  const [draftDays, setDraftDays] = useState<WorkingDayConfigItem[]>([])

  const effectiveAyId =
    selectedAyId ||
    academicYears.find((y) => y.is_current)?.id ||
    academicYears[0]?.id ||
    ''

  const availableSemesters = useMemo(
    () => academicYears.find((y) => y.id === effectiveAyId)?.semesters ?? [],
    [academicYears, effectiveAyId]
  )

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['academic-config', effectiveAyId, selectedSemId],
    queryFn: () =>
      academicConfigService.getConfig({
        academic_year_id: effectiveAyId || undefined,
        semester_id: selectedSemId || undefined,
      }),
    enabled: Boolean(effectiveAyId),
  })

  useEffect(() => {
    if (data?.working_days) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setDraftDays(structuredClone(data.working_days))
    }
  }, [data])

  const activeDay = useMemo(
    () => draftDays.find((d) => d.day_of_week === activeDayNum) ?? draftDays[0],
    [draftDays, activeDayNum]
  )

  const saveMutation = useMutation({
    mutationFn: () =>
      academicConfigService.saveConfig({
        academic_year_id: effectiveAyId,
        semester_id: selectedSemId || null,
        working_days: draftDays.map((d) => ({
          ...d,
          periods: d.periods.map((p) => ({
            ...p,
            start_time: normalizeTimeForApi(p.start_time),
            end_time: normalizeTimeForApi(p.end_time),
          })),
          breaks: d.breaks.map((b) => ({
            ...b,
            start_time: normalizeTimeForApi(b.start_time),
            end_time: normalizeTimeForApi(b.end_time),
          })),
        })),
      }),
    onSuccess: (saved) => {
      setDraftDays(structuredClone(saved.working_days))
      showToast({
        variant: 'success',
        title: 'Timetable configuration saved',
        description: `Working days, periods, and breaks updated for ${saved.academic_year_name}.`,
      })
      void queryClient.invalidateQueries({ queryKey: ['academic-config'] })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Invalid schedule configuration',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const updateDay = (dayOfWeek: number, updater: (day: WorkingDayConfigItem) => WorkingDayConfigItem) => {
    setDraftDays((prev) => prev.map((d) => (d.day_of_week === dayOfWeek ? updater(d) : d)))
  }

  const updatePeriod = (
    dayOfWeek: number,
    index: number,
    patch: Partial<PeriodConfigItem>
  ) => {
    updateDay(dayOfWeek, (day) => {
      const periods = day.periods.map((p, idx) => {
        if (idx !== index) return p
        const next = { ...p, ...patch }
        const diff = toMinutes(next.end_time) - toMinutes(next.start_time)
        next.duration_minutes = diff > 0 ? diff : p.duration_minutes
        return next
      })
      return { ...day, periods }
    })
  }

  const updateBreak = (
    dayOfWeek: number,
    index: number,
    patch: Partial<BreakConfigItem>
  ) => {
    updateDay(dayOfWeek, (day) => {
      const breaks = day.breaks.map((b, idx) => {
        if (idx !== index) return b
        const next = { ...b, ...patch }
        const diff = toMinutes(next.end_time) - toMinutes(next.start_time)
        next.duration_minutes = diff > 0 ? diff : b.duration_minutes
        return next
      })
      return { ...day, breaks }
    })
  }

  const applyActiveDayToAllWorkingDays = () => {
    if (!activeDay) return
    setDraftDays((prev) =>
      prev.map((d) =>
        d.is_working
          ? {
              ...d,
              periods: structuredClone(activeDay.periods),
              breaks: structuredClone(activeDay.breaks),
            }
          : d
      )
    )
    showToast({
      variant: 'info',
      title: `Copied ${activeDay.day_name} schedule`,
      description: 'Applied periods and breaks to all enabled working days. Click Save Configuration to persist.',
    })
  }

  const livePreviewStats = useMemo(() => {
    const working = draftDays.filter((d) => d.is_working)
    const sampleDay = working[0]
    const teachingPerDay = sampleDay
      ? sampleDay.periods.filter((p) => p.is_active && p.period_type !== 'ACTIVITY').length
      : 0
    const minsPerDay = sampleDay
      ? sampleDay.periods
          .filter((p) => p.is_active && p.period_type !== 'ACTIVITY')
          .reduce((acc, p) => acc + Math.max(0, toMinutes(p.end_time) - toMinutes(p.start_time)), 0)
      : 0
    const totalWeeklyMins = working.reduce(
      (sum, d) =>
        sum +
        d.periods
          .filter((p) => p.is_active && p.period_type !== 'ACTIVITY')
          .reduce((acc, p) => acc + Math.max(0, toMinutes(p.end_time) - toMinutes(p.start_time)), 0),
      0
    )

    return {
      workingCount: working.length,
      teachingPerDay,
      hoursPerDay: (minsPerDay / 60).toFixed(2),
      weeklyHours: (totalWeeklyMins / 60).toFixed(2),
    }
  }, [draftDays])

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-64 w-full rounded-xl" />
      </div>
    )
  }

  if (error) {
    return (
      <ErrorState
        message={extractApiErrorMessage(error, 'Failed to load working day configuration.')}
        onRetry={() => void refetch()}
      />
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Working Days & Period Configuration"
        description="Configure institutional working days (Mon–Sat), period timings, and tea/lunch break intervals."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Working Days & Periods' }]}
        actions={
          <Button
            variant="primary"
            disabled={saveMutation.isPending || draftDays.length === 0}
            onClick={() => saveMutation.mutate()}
          >
            <Save className="h-4 w-4" />
            {saveMutation.isPending ? 'Saving...' : 'Save Configuration'}
          </Button>
        }
      />

      {/* Scope Selection */}
      <Card>
        <CardContent className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-wrap items-end gap-4">
            <div className="w-52 space-y-1.5">
              <Label>Academic Year</Label>
              <Select
                value={effectiveAyId}
                onChange={(e) => {
                  setSelectedAyId(e.target.value)
                  setSelectedSemId('')
                }}
              >
                {academicYears.map((ay) => (
                  <option key={ay.id} value={ay.id}>
                    {ay.name} {ay.is_current ? '(Current)' : ''}
                  </option>
                ))}
              </Select>
            </div>
            <div className="w-52 space-y-1.5">
              <Label>Semester Scope (Optional)</Label>
              <Select
                value={selectedSemId}
                onChange={(e) => setSelectedSemId(e.target.value)}
              >
                <option value="">Academic Year Default</option>
                {availableSemesters.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={data?.is_configured ? 'success' : 'warning'}>
              {data?.is_configured ? 'Saved in PostgreSQL' : 'Default Template (Unsaved)'}
            </Badge>
            <Badge variant="info">{livePreviewStats.workingCount} Working Days</Badge>
            <Badge variant="navy">
              {livePreviewStats.teachingPerDay} Periods/Day ({livePreviewStats.hoursPerDay} hrs)
            </Badge>
            <Badge variant="neutral">
              {livePreviewStats.weeklyHours} hrs/week
            </Badge>
          </div>
        </CardContent>
      </Card>

      {/* Working Days Toggle Strip */}
      <Card>
        <CardHeader>
          <CardTitle>Working Days (Monday – Saturday)</CardTitle>
          <CardDescription>
            Enable or disable days and select a day to customize its periods and breaks.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {draftDays.map((day) => {
            const isSelected = activeDay?.day_of_week === day.day_of_week
            return (
              <div
                key={day.day_of_week}
                className={`rounded-xl border p-3 transition-colors ${
                  isSelected
                    ? 'border-[#2563EB] bg-[#EFF6FF]/60'
                    : 'border-[#E2E8F0] bg-white'
                }`}
              >
                <div className="flex items-center justify-between">
                  <button
                    type="button"
                    onClick={() => setActiveDayNum(day.day_of_week)}
                    className="text-left text-sm font-semibold text-[#172033] cursor-pointer"
                  >
                    {day.day_name}
                  </button>
                  <input
                    type="checkbox"
                    checked={day.is_working}
                    onChange={(e) =>
                      updateDay(day.day_of_week, (d) => ({
                        ...d,
                        is_working: e.target.checked,
                      }))
                    }
                    aria-label={`Toggle ${day.day_name} working status`}
                    className="h-4 w-4 rounded border-[#CBD5E1] text-[#2563EB]"
                  />
                </div>
                <button
                  type="button"
                  onClick={() => setActiveDayNum(day.day_of_week)}
                  className="mt-2 block text-xs text-[#64748B] cursor-pointer"
                >
                  {day.is_working
                    ? `${day.periods.filter((p) => p.is_active).length} periods · ${day.breaks.filter((b) => b.is_active).length} breaks`
                    : 'Holiday / Off'}
                </button>
              </div>
            )
          })}
        </CardContent>
      </Card>

      {/* Active Day Period & Break Editor */}
      {activeDay && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Clock className="h-4 w-4 text-[#2563EB]" />
                  {activeDay.day_name} — Periods
                </CardTitle>
                <CardDescription>
                  Periods must be non-overlapping and ordered by period number.
                </CardDescription>
              </div>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={applyActiveDayToAllWorkingDays}
                >
                  <Copy className="h-3.5 w-3.5" />
                  Apply to All Days
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    updateDay(activeDay.day_of_week, (day) => {
                      const nextNum =
                        day.periods.length > 0
                          ? Math.max(...day.periods.map((p) => p.period_number)) + 1
                          : 1
                      return {
                        ...day,
                        periods: [
                          ...day.periods,
                          {
                            period_number: nextNum,
                            start_time: '16:45',
                            end_time: '17:35',
                            duration_minutes: 50,
                            period_type: 'TEACHING',
                            is_active: true,
                          },
                        ],
                      }
                    })
                  }
                >
                  <Plus className="h-3.5 w-3.5" />
                  Period
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {activeDay.periods.map((p, idx) => (
                <div
                  key={`${p.period_number}-${idx}`}
                  className="grid items-center gap-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5 sm:grid-cols-12"
                >
                  <div className="sm:col-span-2">
                    <Label className="text-[10px]">No.</Label>
                    <Input
                      type="number"
                      min={1}
                      value={p.period_number}
                      onChange={(e) =>
                        updatePeriod(activeDay.day_of_week, idx, {
                          period_number: Number(e.target.value) || 1,
                        })
                      }
                    />
                  </div>
                  <div className="sm:col-span-3">
                    <Label className="text-[10px]">Start</Label>
                    <Input
                      type="time"
                      value={shortTime(p.start_time)}
                      onChange={(e) =>
                        updatePeriod(activeDay.day_of_week, idx, {
                          start_time: e.target.value,
                        })
                      }
                    />
                  </div>
                  <div className="sm:col-span-3">
                    <Label className="text-[10px]">End</Label>
                    <Input
                      type="time"
                      value={shortTime(p.end_time)}
                      onChange={(e) =>
                        updatePeriod(activeDay.day_of_week, idx, {
                          end_time: e.target.value,
                        })
                      }
                    />
                  </div>
                  <div className="sm:col-span-3">
                    <Label className="text-[10px]">Type</Label>
                    <Select
                      value={p.period_type}
                      onChange={(e) =>
                        updatePeriod(activeDay.day_of_week, idx, {
                          period_type: e.target.value as PeriodType,
                        })
                      }
                    >
                      <option value="TEACHING">Teaching</option>
                      <option value="LAB">Lab</option>
                      <option value="ACTIVITY">Activity</option>
                    </Select>
                  </div>
                  <div className="flex justify-end pt-4 sm:col-span-1">
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() =>
                        updateDay(activeDay.day_of_week, (day) => ({
                          ...day,
                          periods: day.periods.filter((_, i) => i !== idx),
                        }))
                      }
                      aria-label="Remove period"
                    >
                      <Trash2 className="h-3.5 w-3.5 text-[#DC2626]" />
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Coffee className="h-4 w-4 text-[#D97706]" />
                  {activeDay.day_name} — Break Intervals
                </CardTitle>
                <CardDescription>
                  Tea breaks and lunch break intervals separate from teaching periods.
                </CardDescription>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() =>
                  updateDay(activeDay.day_of_week, (day) => ({
                    ...day,
                    breaks: [
                      ...day.breaks,
                      {
                        name: 'Tea Break',
                        break_type: 'TEA_BREAK',
                        after_period_number: 2,
                        start_time: '10:40',
                        end_time: '10:50',
                        duration_minutes: 10,
                        is_active: true,
                      },
                    ],
                  }))
                }
              >
                <Plus className="h-3.5 w-3.5" />
                Break
              </Button>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {activeDay.breaks.length === 0 ? (
                <p className="text-xs text-[#64748B]">No breaks configured for this day.</p>
              ) : (
                activeDay.breaks.map((b, idx) => (
                  <div
                    key={`${b.name}-${idx}`}
                    className="grid items-center gap-2 rounded-lg border border-[#E2E8F0] bg-[#FFFBEB]/40 p-2.5 sm:grid-cols-12"
                  >
                    <div className="sm:col-span-3">
                      <Label className="text-[10px]">Label</Label>
                      <Input
                        value={b.name}
                        onChange={(e) =>
                          updateBreak(activeDay.day_of_week, idx, { name: e.target.value })
                        }
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <Label className="text-[10px]">Type</Label>
                      <Select
                        value={b.break_type}
                        onChange={(e) =>
                          updateBreak(activeDay.day_of_week, idx, {
                            break_type: e.target.value as BreakType,
                          })
                        }
                      >
                        <option value="TEA_BREAK">Tea</option>
                        <option value="LUNCH_BREAK">Lunch</option>
                        <option value="OTHER">Other</option>
                      </Select>
                    </div>
                    <div className="sm:col-span-2">
                      <Label className="text-[10px]">After P#</Label>
                      <Input
                        type="number"
                        min={1}
                        value={b.after_period_number}
                        onChange={(e) =>
                          updateBreak(activeDay.day_of_week, idx, {
                            after_period_number: Number(e.target.value) || 1,
                          })
                        }
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <Label className="text-[10px]">Start</Label>
                      <Input
                        type="time"
                        value={shortTime(b.start_time)}
                        onChange={(e) =>
                          updateBreak(activeDay.day_of_week, idx, {
                            start_time: e.target.value,
                          })
                        }
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <Label className="text-[10px]">End</Label>
                      <Input
                        type="time"
                        value={shortTime(b.end_time)}
                        onChange={(e) =>
                          updateBreak(activeDay.day_of_week, idx, {
                            end_time: e.target.value,
                          })
                        }
                      />
                    </div>
                    <div className="flex justify-end pt-4 sm:col-span-1">
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() =>
                          updateDay(activeDay.day_of_week, (day) => ({
                            ...day,
                            breaks: day.breaks.filter((_, i) => i !== idx),
                          }))
                        }
                        aria-label="Remove break"
                      >
                        <Trash2 className="h-3.5 w-3.5 text-[#DC2626]" />
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Visual Weekly Schedule Preview */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <CalendarClock className="h-4 w-4 text-[#2563EB]" />
            Weekly Schedule Preview
          </CardTitle>
          <CardDescription>
            Live visual timeline of working days, teaching periods, and break intervals.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 overflow-x-auto">
          {draftDays.map((day) => {
            const timeline = [
              ...day.periods
                .filter((p) => p.is_active)
                .map((p) => ({
                  kind: 'PERIOD' as const,
                  label: `P${p.period_number}`,
                  start: shortTime(p.start_time),
                  end: shortTime(p.end_time),
                  mins: p.duration_minutes,
                })),
              ...day.breaks
                .filter((b) => b.is_active)
                .map((b) => ({
                  kind: 'BREAK' as const,
                  label: b.name,
                  start: shortTime(b.start_time),
                  end: shortTime(b.end_time),
                  mins: b.duration_minutes,
                })),
            ].sort((a, b) => toMinutes(a.start) - toMinutes(b.start))

            return (
              <div
                key={day.day_of_week}
                className="flex flex-col gap-2 rounded-xl border border-[#E2E8F0] p-3 sm:flex-row sm:items-center"
              >
                <div className="w-28 shrink-0">
                  <p className="text-xs font-semibold text-[#172033]">{day.day_name}</p>
                  <p className="text-[11px] text-[#64748B]">
                    {day.is_working ? `${day.periods.length} periods` : 'Disabled'}
                  </p>
                </div>
                {!day.is_working ? (
                  <span className="text-xs italic text-[#94A3B8]">Non-working day</span>
                ) : (
                  <div className="flex flex-wrap gap-1.5">
                    {timeline.map((slot, idx) => (
                      <div
                        key={`${slot.label}-${idx}`}
                        className={`rounded-lg border px-2.5 py-1.5 text-[11px] ${
                          slot.kind === 'BREAK'
                            ? 'border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]'
                            : 'border-[#BFDBFE] bg-[#EFF6FF] text-[#1E3A8A]'
                        }`}
                      >
                        <p className="font-semibold">{slot.label}</p>
                        <p className="text-[10px] opacity-85">
                          {slot.start}–{slot.end} ({slot.mins}m)
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </CardContent>
      </Card>
    </div>
  )
}
