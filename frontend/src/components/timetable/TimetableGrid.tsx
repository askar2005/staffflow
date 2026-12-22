import { Fragment, useMemo } from 'react'
import { Download, FlaskConical, Lock, Unlock } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { exportGridToCsv } from '@/lib/timetableExport'
import { cn } from '@/lib/utils'
import type { TimetableGridResponse, TimetableSessionItem } from '@/types/api'

interface TimetableGridProps {
  grid: TimetableGridResponse
  interactive?: boolean
  selectedSessionId?: string | null
  swapSourceId?: string | null
  onSelectSession?: (session: TimetableSessionItem) => void
  onToggleLock?: (session: TimetableSessionItem) => void
}

export function TimetableGrid({
  grid,
  interactive = false,
  selectedSessionId = null,
  swapSourceId = null,
  onSelectSession,
  onToggleLock,
}: TimetableGridProps) {
  const activeDays = useMemo(() => grid.days.filter((d) => d.is_working), [grid.days])

  const slotMap = useMemo(() => {
    const map = new Map<
      string,
      { session: TimetableSessionItem; isStart: boolean }
    >()
    for (const sess of grid.sessions) {
      for (let off = 0; off < sess.duration_periods; off++) {
        map.set(`${sess.day_of_week}-${sess.start_period_number + off}`, {
          session: sess,
          isStart: off === 0,
        })
      }
    }
    return map
  }, [grid.sessions])

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-xs text-[#64748B]">
          <span className="font-semibold text-[#142B4A]">{grid.entity_label}</span>
          <span>•</span>
          <span>Scheduled: {grid.total_scheduled_hours} hrs/week</span>
          <span>•</span>
          <Badge
            variant={
              grid.timetable_status === 'PUBLISHED'
                ? 'success'
                : grid.timetable_status === 'APPROVED'
                  ? 'info'
                  : 'neutral'
            }
          >
            {grid.timetable_status}
          </Badge>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => exportGridToCsv(grid)}
        >
          <Download className="mr-1.5 h-3.5 w-3.5" />
          Export CSV
        </Button>
      </div>

      <div className="overflow-x-auto rounded-lg border border-[#E2E8F0] bg-white shadow-xs">
        <table className="w-full min-w-[780px] border-collapse text-left text-xs">
          <thead>
            <tr className="bg-[#142B4A] text-white">
              <th className="w-32 border-b border-r border-[#1E3A5F] px-3 py-2.5 font-semibold">
                Period / Time
              </th>
              {activeDays.map((day) => (
                <th
                  key={day.day_of_week}
                  className="border-b border-r border-[#1E3A5F] px-3 py-2.5 font-semibold last:border-r-0"
                >
                  {day.day_name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {grid.periods.length === 0 ? (
              <tr>
                <td
                  colSpan={activeDays.length + 1}
                  className="px-4 py-8 text-center text-sm text-[#64748B]"
                >
                  No periods configured for this semester.
                </td>
              </tr>
            ) : (
              grid.periods.map((period) => (
                <Fragment key={period.period_number}>
                  <tr className="border-b border-[#E2E8F0] hover:bg-[#F8FAFC]/50">
                    <td className="border-r border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2.5 align-top">
                      <div className="font-semibold text-[#142B4A]">
                        Period {period.period_number}
                      </div>
                      <div className="mt-0.5 text-[11px] text-[#64748B]">
                        {period.start_time} – {period.end_time}
                      </div>
                    </td>

                    {activeDays.map((day) => {
                      const entry = slotMap.get(`${day.day_of_week}-${period.period_number}`)
                      if (entry && !entry.isStart) {
                        return null
                      }
                      if (!entry) {
                        return (
                          <td
                            key={`${day.day_of_week}-${period.period_number}`}
                            className="h-20 border-r border-[#E2E8F0] px-2 py-2 align-middle text-center text-[11px] text-[#94A3B8] last:border-r-0"
                          >
                            Free
                          </td>
                        )
                      }

                      const sess = entry.session
                      const isPractical = sess.session_type === 'PRACTICAL'
                      const isSelected = selectedSessionId === sess.id
                      const isSwapSource = swapSourceId === sess.id
                      const sectionNames = sess.sections
                        .map((s) => `Y${s.year_of_study}-${s.section_name}`)
                        .join(', ')

                      return (
                        <td
                          key={`${day.day_of_week}-${period.period_number}`}
                          rowSpan={sess.duration_periods}
                          className="border-r border-[#E2E8F0] p-1.5 align-top last:border-r-0"
                        >
                          <div
                            role={interactive ? 'button' : undefined}
                            tabIndex={interactive ? 0 : undefined}
                            onClick={() => interactive && onSelectSession?.(sess)}
                            onKeyDown={(e) => {
                              if (interactive && (e.key === 'Enter' || e.key === ' ')) {
                                e.preventDefault()
                                onSelectSession?.(sess)
                              }
                            }}
                            className={cn(
                              'flex h-full min-h-[72px] flex-col justify-between rounded-md border p-2 transition-colors',
                              isPractical
                                ? 'border-[#BFDBFE] bg-[#EFF6FF]'
                                : 'border-[#E2E8F0] bg-[#FFFFFF]',
                              interactive && 'cursor-pointer hover:border-[#2563EB]',
                              isSelected && 'ring-2 ring-[#2563EB]',
                              isSwapSource && 'border-[#D97706] bg-[#FFFBEB] ring-2 ring-[#D97706]',
                            )}
                          >
                            <div>
                              <div className="flex items-start justify-between gap-1">
                                <span className="font-semibold text-[#142B4A]">
                                  {sess.subject_code}
                                </span>
                                <div className="flex items-center gap-1">
                                  {sess.is_combined_lab && (
                                    <Badge variant="navy" className="px-1.5 py-0 text-[10px]">
                                      Combined
                                    </Badge>
                                  )}
                                  {isPractical && !sess.is_combined_lab && (
                                    <FlaskConical className="h-3 w-3 text-[#2563EB]" />
                                  )}
                                  {interactive && onToggleLock ? (
                                    <button
                                      type="button"
                                      title={sess.is_locked ? 'Unlock session' : 'Lock session'}
                                      onClick={(e) => {
                                        e.stopPropagation()
                                        onToggleLock(sess)
                                      }}
                                      className="rounded p-0.5 text-[#64748B] hover:bg-[#E2E8F0] hover:text-[#142B4A]"
                                    >
                                      {sess.is_locked ? (
                                        <Lock className="h-3 w-3 text-[#D97706]" />
                                      ) : (
                                        <Unlock className="h-3 w-3" />
                                      )}
                                    </button>
                                  ) : (
                                    sess.is_locked && (
                                      <Lock className="h-3 w-3 text-[#D97706]" />
                                    )
                                  )}
                                </div>
                              </div>
                              <div className="mt-0.5 line-clamp-2 text-[11px] font-medium text-[#172033]">
                                {sess.subject_name}
                              </div>
                            </div>

                            <div className="mt-1.5 space-y-0.5 border-t border-[#E2E8F0]/70 pt-1 text-[10px] text-[#475569]">
                              {grid.entity_type !== 'STAFF' && (
                                <div className="truncate font-medium">{sess.staff_name}</div>
                              )}
                              {grid.entity_type !== 'SECTION' && (
                                <div className="truncate font-medium">
                                  Sections: {sectionNames}
                                </div>
                              )}
                              {grid.entity_type === 'SECTION' && sess.is_combined_lab && (
                                <div className="truncate text-[#1D4ED8]">
                                  Combined: {sectionNames}
                                </div>
                              )}
                              {grid.entity_type !== 'ROOM' && (
                                <div className="flex items-center justify-between text-[#64748B]">
                                  <span>{sess.room_code}</span>
                                  {sess.duration_periods > 1 && (
                                    <span>{sess.duration_periods}p block</span>
                                  )}
                                </div>
                              )}
                              {grid.entity_type === 'ROOM' && sess.duration_periods > 1 && (
                                <div className="text-[#64748B]">{sess.duration_periods}p block</div>
                              )}
                            </div>
                          </div>
                        </td>
                      )
                    })}
                  </tr>

                  {period.break_after && (
                    <tr className="border-b border-[#E2E8F0] bg-[#F8FAFC]">
                      <td className="border-r border-[#E2E8F0] px-3 py-1.5 font-medium text-[#475569]">
                        {period.break_after.name}
                        <span className="ml-1.5 text-[10px] text-[#64748B]">
                          ({period.break_after.start_time}–{period.break_after.end_time})
                        </span>
                      </td>
                      <td
                        colSpan={activeDays.length}
                        className="px-3 py-1.5 text-center text-[11px] font-medium tracking-wide text-[#64748B]"
                      >
                        {period.break_after.name} — {period.break_after.duration_minutes} mins break (non-schedulable)
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
