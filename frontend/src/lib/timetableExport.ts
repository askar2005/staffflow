import type { TimetableGridResponse, TimetableSessionItem } from '@/types/api'

export function exportGridToCsv(grid: TimetableGridResponse, filename?: string) {
  const activeDays = grid.days.filter((d) => d.is_working)
  const headers = ['Period', 'Time', ...activeDays.map((d) => d.day_name)]
  const rows: string[][] = []

  const lookup = new Map<string, TimetableSessionItem>()
  for (const sess of grid.sessions) {
    for (let off = 0; off < sess.duration_periods; off++) {
      lookup.set(`${sess.day_of_week}-${sess.start_period_number + off}`, sess)
    }
  }

  for (const period of grid.periods) {
    const row = [
      `P${period.period_number}`,
      `${period.start_time}-${period.end_time}`,
      ...activeDays.map((d) => {
        const s = lookup.get(`${d.day_of_week}-${period.period_number}`)
        if (!s) return 'Free'
        const secs = s.sections
          .map((sec) => `${sec.department_code} Y${sec.year_of_study}-${sec.section_name}`)
          .join('+')
        return `${s.subject_code} | ${s.staff_name} | ${s.room_code}${s.is_combined_lab ? ` [Combined: ${secs}]` : ` [${secs}]`}`
      }),
    ]
    rows.push(row)
    if (period.break_after) {
      rows.push([
        period.break_after.name,
        `${period.break_after.start_time}-${period.break_after.end_time}`,
        ...activeDays.map(() => 'BREAK'),
      ])
    }
  }

  const escapeCsv = (cell: string) => `"${cell.replace(/"/g, '""')}"`
  const csv = [headers, ...rows].map((r) => r.map(escapeCsv).join(',')).join('\n')
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename ?? `${grid.entity_label.replace(/[^a-zA-Z0-9_-]/g, '_')}.csv`
  link.click()
  URL.revokeObjectURL(url)
}
