import { useEffect, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Edit2, Plus, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { FilterPanel } from '@/components/common/FilterPanel'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchBar } from '@/components/common/SearchBar'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { roomService } from '@/services/roomService'
import type { RoomItem, RoomType } from '@/types/api'

const roomSchema = z.object({
  code: z.string().min(2, 'Room code is required').max(30),
  name: z.string().min(2, 'Room name is required').max(120),
  room_type: z.enum(['CLASSROOM', 'COMPUTER_LAB', 'ELECTRONICS_LAB', 'OTHER_LAB']),
  building_name: z.string().min(1, 'Building name is required').max(100),
  floor: z.string().min(1, 'Floor is required').max(30),
  capacity: z.number().int().min(1, 'Capacity must be greater than 0').max(1000),
  facilities_csv: z.string(),
  description: z.string().max(1000),
  is_active: z.boolean(),
})

type RoomFormValues = z.infer<typeof roomSchema>

export function ClassroomsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [search, setSearch] = useState('')
  const [roomTypeFilter, setRoomTypeFilter] = useState<RoomType | ''>('')
  const [buildingFilter, setBuildingFilter] = useState('')
  const [minCapFilter, setMinCapFilter] = useState('')
  const [page, setPage] = useState(1)
  const pageSize = 10

  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingRoom, setEditingRoom] = useState<RoomItem | null>(null)
  const [deletingRoom, setDeletingRoom] = useState<RoomItem | null>(null)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['rooms', search, roomTypeFilter, buildingFilter, minCapFilter, page],
    queryFn: () =>
      roomService.listRooms({
        search,
        room_type: roomTypeFilter,
        building_name: buildingFilter,
        min_capacity: minCapFilter ? Number(minCapFilter) : '',
        page,
        page_size: pageSize,
      }),
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<RoomFormValues>({
    resolver: zodResolver(roomSchema),
    defaultValues: {
      code: '',
      name: '',
      room_type: 'CLASSROOM',
      building_name: '',
      floor: '',
      capacity: 60,
      facilities_csv: '',
      description: '',
      is_active: true,
    },
  })

  useEffect(() => {
    if (editingRoom) {
      reset({
        code: editingRoom.code,
        name: editingRoom.name,
        room_type: editingRoom.room_type,
        building_name: editingRoom.building_name,
        floor: editingRoom.floor,
        capacity: editingRoom.capacity,
        facilities_csv: (editingRoom.facilities ?? []).join(', '),
        description: editingRoom.description || '',
        is_active: editingRoom.is_active,
      })
    } else {
      reset({
        code: '',
        name: '',
        room_type: 'CLASSROOM',
        building_name: 'Main Block',
        floor: '1st Floor',
        capacity: 60,
        facilities_csv: 'Projector, Whiteboard',
        description: '',
        is_active: true,
      })
    }
  }, [editingRoom, reset])

  const saveMutation = useMutation({
    mutationFn: (vals: RoomFormValues) => {
      const payload = {
        code: vals.code.trim().toUpperCase(),
        name: vals.name.trim(),
        room_type: vals.room_type as RoomType,
        building_name: vals.building_name.trim(),
        floor: vals.floor.trim(),
        capacity: vals.capacity,
        facilities: vals.facilities_csv
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        description: vals.description.trim() || null,
        is_active: vals.is_active,
      }
      return editingRoom
        ? roomService.updateRoom(editingRoom.id, payload)
        : roomService.createRoom(payload)
    },
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingRoom ? 'Room updated' : 'Classroom created',
        description: `${saved.code} — ${saved.name} (capacity ${saved.capacity})`,
      })
      void queryClient.invalidateQueries({ queryKey: ['rooms'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDialogOpen(false)
      setEditingRoom(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to save room',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => roomService.deleteRoom(id),
    onSuccess: () => {
      showToast({ variant: 'success', title: 'Room deleted' })
      void queryClient.invalidateQueries({ queryKey: ['rooms'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDeletingRoom(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Cannot delete room',
        description: extractApiErrorMessage(err),
      })
      setDeletingRoom(null)
    },
  })

  const columns: DataTableColumn<RoomItem>[] = [
    {
      key: 'code',
      header: 'Room Code',
      render: (r) => <span className="font-semibold text-[#142B4A]">{r.code}</span>,
    },
    {
      key: 'name',
      header: 'Room & Location',
      render: (r) => (
        <div>
          <p className="font-medium text-[#172033]">{r.name}</p>
          <p className="text-xs text-[#64748B]">
            {r.building_name} &middot; {r.floor}
          </p>
        </div>
      ),
    },
    {
      key: 'type',
      header: 'Type',
      render: (r) => <Badge variant="info">{r.room_type}</Badge>,
    },
    {
      key: 'capacity',
      header: 'Capacity',
      render: (r) => <span className="font-semibold">{r.capacity} seats</span>,
    },
    {
      key: 'facilities',
      header: 'Facilities',
      render: (r) => (
        <span className="text-xs text-[#475569]">
          {(r.facilities ?? []).length > 0 ? r.facilities?.join(', ') : '—'}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => <StatusBadge active={r.is_active} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      className: 'text-right',
      render: (r) => (
        <div className="flex justify-end gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditingRoom(r)
              setDialogOpen(true)
            }}
          >
            <Edit2 className="h-3.5 w-3.5" />
            Edit
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-[#DC2626] hover:bg-[#FEF2F2]"
            onClick={() => setDeletingRoom(r)}
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-5">
      <PageHeader
        title="Classroom & Room Management"
        description="Manage classrooms, lecture halls, seating capacities, and room facilities."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Classrooms' }]}
        actions={
          <Button
            variant="primary"
            onClick={() => {
              setEditingRoom(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Classroom
          </Button>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(
          search || roomTypeFilter || buildingFilter || minCapFilter
        )}
        onReset={() => {
          setSearch('')
          setRoomTypeFilter('')
          setBuildingFilter('')
          setMinCapFilter('')
          setPage(1)
        }}
      >
        <SearchBar
          value={search}
          onChange={(v) => {
            setSearch(v)
            setPage(1)
          }}
          placeholder="Search code, name, building..."
        />
        <Select
          className="w-40"
          value={roomTypeFilter}
          onChange={(e) => {
            setRoomTypeFilter(e.target.value as RoomType | '')
            setPage(1)
          }}
        >
          <option value="">All Room Types</option>
          <option value="CLASSROOM">Classroom</option>
          <option value="COMPUTER_LAB">Computer Lab</option>
          <option value="ELECTRONICS_LAB">Electronics Lab</option>
          <option value="OTHER_LAB">Other Lab</option>
        </Select>
        <Input
          className="w-40"
          placeholder="Building name"
          value={buildingFilter}
          onChange={(e) => {
            setBuildingFilter(e.target.value)
            setPage(1)
          }}
        />
        <Input
          className="w-32"
          type="number"
          min={1}
          placeholder="Min capacity"
          value={minCapFilter}
          onChange={(e) => {
            setMinCapFilter(e.target.value)
            setPage(1)
          }}
        />
      </FilterPanel>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        getRowKey={(row) => row.id}
        isLoading={isLoading}
        errorMessage={error ? extractApiErrorMessage(error) : null}
        onRetry={() => void refetch()}
        emptyTitle="No classrooms configured"
        emptyDescription="Add lecture classrooms (e.g. CSE-101) with seating capacity."
        pagination={
          data
            ? {
                page: data.page,
                pageSize: data.page_size,
                total: data.total,
                totalPages: data.total_pages,
                onPageChange: setPage,
              }
            : undefined
        }
      />

      <Dialog
        open={dialogOpen}
        onClose={() => {
          setDialogOpen(false)
          setEditingRoom(null)
        }}
        title={editingRoom ? `Edit Room — ${editingRoom.code}` : 'Add Classroom'}
      >
        <form
          onSubmit={handleSubmit((vals) => saveMutation.mutate(vals))}
          className="space-y-4"
        >
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label>Room Code</Label>
              <Input placeholder="CSE-101" {...register('code')} />
              {errors.code && <p className="text-xs text-[#DC2626]">{errors.code.message}</p>}
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label>Room Name</Label>
              <Input placeholder="CSE Lecture Hall 101" {...register('name')} />
              {errors.name && <p className="text-xs text-[#DC2626]">{errors.name.message}</p>}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Room Type</Label>
              <Select {...register('room_type')}>
                <option value="CLASSROOM">Classroom</option>
                <option value="COMPUTER_LAB">Computer Lab</option>
                <option value="ELECTRONICS_LAB">Electronics Lab</option>
                <option value="OTHER_LAB">Other Lab</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Seating Capacity</Label>
              <Input
                type="number"
                min={1}
                max={1000}
                {...register('capacity', { valueAsNumber: true })}
              />
              {errors.capacity && (
                <p className="text-xs text-[#DC2626]">{errors.capacity.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Building Name</Label>
              <Input placeholder="Main Academic Block" {...register('building_name')} />
            </div>
            <div className="space-y-1.5">
              <Label>Floor</Label>
              <Input placeholder="1st Floor" {...register('floor')} />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label>Facilities (comma-separated)</Label>
            <Input placeholder="Projector, Smart Board, AC" {...register('facilities_csv')} />
          </div>

          <div className="space-y-1.5">
            <Label>Description (optional)</Label>
            <Input {...register('description')} />
          </div>

          <label className="flex items-center gap-2 text-sm text-[#334155]">
            <input type="checkbox" className="h-4 w-4" {...register('is_active')} />
            Room is active
          </label>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingRoom(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Saving...'
                : editingRoom
                  ? 'Save Changes'
                  : 'Create Classroom'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deletingRoom)}
        onClose={() => setDeletingRoom(null)}
        onConfirm={() => deletingRoom && deleteMutation.mutate(deletingRoom.id)}
        title="Delete Room"
        description={
          deletingRoom ? `Delete room ${deletingRoom.code} (${deletingRoom.name})?` : ''
        }
        confirmLabel="Delete"
        isLoading={deleteMutation.isPending}
      />
    </div>
  )
}
