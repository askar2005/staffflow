import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { TimetableGrid } from '@/components/timetable/TimetableGrid'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { roomService } from '@/services/roomService'
import { timetableService } from '@/services/timetableService'

interface RoomLabTimetablesPageProps {
  mode: 'LAB' | 'ROOM'
}

export function RoomLabTimetablesPage({ mode }: RoomLabTimetablesPageProps) {
  const [searchParams, setSearchParams] = useSearchParams()
  const urlTimetableId = searchParams.get('timetableId') ?? ''
  const [manualRoomId, setManualRoomId] = useState('')

  const { data: timetables = [] } = useQuery({
    queryKey: ['timetables-list'],
    queryFn: () => timetableService.list(),
  })

  const activeTimetableId = useMemo(() => {
    if (urlTimetableId && timetables.some((t) => t.id === urlTimetableId)) return urlTimetableId
    return timetables[0]?.id ?? ''
  }, [timetables, urlTimetableId])

  const { data: roomsResp } = useQuery({
    queryKey: ['rooms-all-active-tt'],
    queryFn: () => roomService.listRooms({ is_active: true, page: 1, page_size: 100 }),
  })

  const filteredRooms = useMemo(() => {
    const items = roomsResp?.items ?? []
    return mode === 'LAB'
      ? items.filter((r) => r.room_type !== 'CLASSROOM')
      : items.filter((r) => r.room_type === 'CLASSROOM')
  }, [roomsResp?.items, mode])

  const activeRoomId = useMemo(() => {
    if (manualRoomId && filteredRooms.some((r) => r.id === manualRoomId)) return manualRoomId
    return filteredRooms[0]?.id ?? ''
  }, [manualRoomId, filteredRooms])

  const { data: roomView, isLoading } = useQuery({
    queryKey: ['room-grid', activeTimetableId, activeRoomId],
    queryFn: () => timetableService.getRoomGrid(activeTimetableId, activeRoomId),
    enabled: Boolean(activeTimetableId && activeRoomId),
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title={mode === 'LAB' ? 'Lab Timetables' : 'Room Timetables'}
        description={
          mode === 'LAB'
            ? 'View weekly laboratory utilization, combined-section allocations, and consecutive lab sessions.'
            : 'View weekly classroom occupancy and utilization across sections.'
        }
      />

      <Card>
        <CardContent className="flex flex-wrap items-end justify-between gap-4 p-4">
          <div className="flex flex-wrap items-end gap-4">
            <div className="min-w-[240px]">
              <Label htmlFor="rm-tt-select">Timetable Run</Label>
              <Select
                id="rm-tt-select"
                value={activeTimetableId}
                onChange={(e) => setSearchParams({ timetableId: e.target.value })}
              >
                {timetables.length === 0 && <option value="">No timetables available</option>}
                {timetables.map((tt) => (
                  <option key={tt.id} value={tt.id}>
                    {tt.name} — {tt.status}
                  </option>
                ))}
              </Select>
            </div>

            <div className="min-w-[250px]">
              <Label htmlFor="rm-pick">
                {mode === 'LAB' ? 'Laboratory' : 'Classroom'}
              </Label>
              <Select
                id="rm-pick"
                value={activeRoomId}
                onChange={(e) => setManualRoomId(e.target.value)}
              >
                {filteredRooms.length === 0 && (
                  <option value="">
                    No active {mode === 'LAB' ? 'laboratories' : 'classrooms'} found
                  </option>
                )}
                {filteredRooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.code} — {r.name} (Cap {r.capacity})
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {roomView && (
            <div className="flex items-center gap-2 text-xs">
              <Badge variant="info">{roomView.room_type}</Badge>
              <Badge variant="neutral">Capacity: {roomView.capacity}</Badge>
              <Badge variant="success">Utilization: {roomView.utilization_percent}%</Badge>
            </div>
          )}
        </CardContent>
      </Card>

      {isLoading && (
        <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
          Loading occupancy grid...
        </div>
      )}

      {!isLoading && roomView && <TimetableGrid grid={roomView.grid} />}
    </div>
  )
}
