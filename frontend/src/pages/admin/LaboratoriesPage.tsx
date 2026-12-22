import { useEffect, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Edit2, Eye, Plus, Trash2 } from 'lucide-react'
import { useFieldArray, useForm } from 'react-hook-form'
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
import type { LaboratoryItem, RoomType } from '@/types/api'

const equipmentSchema = z.object({
  equipment_name: z.string().min(2, 'Equipment name required'),
  quantity: z.number().int().min(1),
  specification: z.string(),
  status: z.string(),
})

const labSchema = z.object({
  code: z.string().min(2, 'Lab code is required').max(30),
  name: z.string().min(2, 'Lab name is required').max(120),
  room_type: z.enum(['COMPUTER_LAB', 'ELECTRONICS_LAB', 'OTHER_LAB']),
  building_name: z.string().min(1, 'Building name is required').max(100),
  floor: z.string().min(1, 'Floor is required').max(30),
  lab_type: z.string().min(2, 'Lab category is required').max(60),
  computer_count: z.number().int().min(0).max(500),
  operating_systems: z.string(),
  software_csv: z.string(),
  internet_available: z.boolean(),
  tools_csv: z.string(),
  max_student_capacity: z.number().int().min(1, 'Capacity must be > 0').max(1000),
  facilities_csv: z.string(),
  equipment_details: z.string(),
  is_active: z.boolean(),
  equipment_items: z.array(equipmentSchema),
})

type LabFormValues = z.infer<typeof labSchema>

export function LaboratoriesPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [search, setSearch] = useState('')
  const [labTypeFilter, setLabTypeFilter] = useState('')
  const [facilityFilter, setFacilityFilter] = useState('')
  const [page, setPage] = useState(1)
  const pageSize = 10

  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingLab, setEditingLab] = useState<LaboratoryItem | null>(null)
  const [viewingLab, setViewingLab] = useState<LaboratoryItem | null>(null)
  const [deletingLab, setDeletingLab] = useState<LaboratoryItem | null>(null)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['labs', search, labTypeFilter, facilityFilter, page],
    queryFn: () =>
      roomService.listLabs({
        search,
        lab_type: labTypeFilter,
        facility: facilityFilter,
        page,
        page_size: pageSize,
      }),
  })

  const {
    register,
    control,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<LabFormValues>({
    resolver: zodResolver(labSchema),
    defaultValues: {
      code: '',
      name: '',
      room_type: 'COMPUTER_LAB',
      building_name: '',
      floor: '',
      lab_type: 'Computer Programming Lab',
      computer_count: 60,
      operating_systems: 'Ubuntu 24.04 / Windows 11',
      software_csv: 'Python 3.12, VS Code, PostgreSQL',
      internet_available: true,
      tools_csv: 'Git, Docker',
      max_student_capacity: 60,
      facilities_csv: 'AC, UPS, Projector',
      equipment_details: '',
      is_active: true,
      equipment_items: [],
    },
  })

  const { fields, append, remove } = useFieldArray({
    control,
    name: 'equipment_items',
  })

  useEffect(() => {
    if (editingLab) {
      reset({
        code: editingLab.code,
        name: editingLab.name,
        room_type:
          editingLab.room_type === 'CLASSROOM'
            ? 'COMPUTER_LAB'
            : (editingLab.room_type as 'COMPUTER_LAB' | 'ELECTRONICS_LAB' | 'OTHER_LAB'),
        building_name: editingLab.building_name,
        floor: editingLab.floor,
        lab_type: editingLab.lab_type,
        computer_count: editingLab.computer_count,
        operating_systems: editingLab.operating_systems || '',
        software_csv: (editingLab.software_availability ?? []).join(', '),
        internet_available: editingLab.internet_available,
        tools_csv: (editingLab.installed_tools ?? []).join(', '),
        max_student_capacity: editingLab.max_student_capacity,
        facilities_csv: (editingLab.available_facilities ?? []).join(', '),
        equipment_details: editingLab.equipment_details || '',
        is_active: editingLab.is_active,
        equipment_items: editingLab.equipment_items.map((e) => ({
          equipment_name: e.equipment_name,
          quantity: e.quantity,
          specification: e.specification || '',
          status: e.status,
        })),
      })
    } else {
      reset({
        code: '',
        name: '',
        room_type: 'COMPUTER_LAB',
        building_name: 'Tech Block',
        floor: '2nd Floor',
        lab_type: 'Computer Programming Lab',
        computer_count: 60,
        operating_systems: 'Ubuntu 24.04 / Windows 11',
        software_csv: 'Python 3.12, VS Code, PostgreSQL',
        internet_available: true,
        tools_csv: 'Git, Docker',
        max_student_capacity: 60,
        facilities_csv: 'AC, UPS, Projector',
        equipment_details: '',
        is_active: true,
        equipment_items: [],
      })
    }
  }, [editingLab, reset])

  const splitCsv = (val: string) =>
    val
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)

  const saveMutation = useMutation({
    mutationFn: (vals: LabFormValues) => {
      const payload = {
        code: vals.code.trim().toUpperCase(),
        name: vals.name.trim(),
        room_type: vals.room_type as RoomType,
        building_name: vals.building_name.trim(),
        floor: vals.floor.trim(),
        lab_type: vals.lab_type.trim(),
        computer_count: vals.computer_count,
        operating_systems: vals.operating_systems.trim() || null,
        software_availability: splitCsv(vals.software_csv),
        internet_available: vals.internet_available,
        installed_tools: splitCsv(vals.tools_csv),
        max_student_capacity: vals.max_student_capacity,
        available_facilities: splitCsv(vals.facilities_csv),
        equipment_details: vals.equipment_details.trim() || null,
        is_active: vals.is_active,
        equipment_items: vals.equipment_items.map((eq) => ({
          equipment_name: eq.equipment_name.trim(),
          quantity: eq.quantity,
          specification: eq.specification.trim() || null,
          status: eq.status.trim() || 'WORKING',
        })),
      }
      return editingLab
        ? roomService.updateLab(editingLab.id, payload)
        : roomService.createLab(payload)
    },
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingLab ? 'Laboratory updated' : 'Laboratory created',
        description: `${saved.code} — ${saved.name}`,
      })
      void queryClient.invalidateQueries({ queryKey: ['labs'] })
      void queryClient.invalidateQueries({ queryKey: ['rooms'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDialogOpen(false)
      setEditingLab(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to save laboratory',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => roomService.deleteLab(id),
    onSuccess: () => {
      showToast({ variant: 'success', title: 'Laboratory deleted' })
      void queryClient.invalidateQueries({ queryKey: ['labs'] })
      void queryClient.invalidateQueries({ queryKey: ['rooms'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDeletingLab(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Cannot delete laboratory',
        description: extractApiErrorMessage(err),
      })
      setDeletingLab(null)
    },
  })

  const columns: DataTableColumn<LaboratoryItem>[] = [
    {
      key: 'code',
      header: 'Lab Code',
      render: (l) => <span className="font-semibold text-[#142B4A]">{l.code}</span>,
    },
    {
      key: 'name',
      header: 'Laboratory',
      render: (l) => (
        <div>
          <p className="font-medium text-[#172033]">{l.name}</p>
          <p className="text-xs text-[#64748B]">
            {l.lab_type} &middot; {l.building_name} ({l.floor})
          </p>
        </div>
      ),
    },
    {
      key: 'resources',
      header: 'Systems & Capacity',
      render: (l) => (
        <div className="text-xs text-[#475569]">
          <p className="font-semibold text-[#172033]">
            {l.max_student_capacity} students max &middot; {l.computer_count} PCs
          </p>
          <p>{l.operating_systems || 'OS not specified'}</p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (l) => <StatusBadge active={l.is_active} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      className: 'text-right',
      render: (l) => (
        <div className="flex justify-end gap-1">
          <Button variant="ghost" size="sm" onClick={() => setViewingLab(l)}>
            <Eye className="h-3.5 w-3.5" />
            Details
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditingLab(l)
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
            onClick={() => setDeletingLab(l)}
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
        title="Laboratory Management"
        description="Configure specialized labs, workstation counts, installed software, equipment, and max capacity."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Laboratories' }]}
        actions={
          <Button
            variant="primary"
            onClick={() => {
              setEditingLab(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Laboratory
          </Button>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(search || labTypeFilter || facilityFilter)}
        onReset={() => {
          setSearch('')
          setLabTypeFilter('')
          setFacilityFilter('')
          setPage(1)
        }}
      >
        <SearchBar
          value={search}
          onChange={(v) => {
            setSearch(v)
            setPage(1)
          }}
          placeholder="Search code, name, OS..."
        />
        <Input
          className="w-44"
          placeholder="Lab type (e.g. AI Lab)"
          value={labTypeFilter}
          onChange={(e) => {
            setLabTypeFilter(e.target.value)
            setPage(1)
          }}
        />
        <Input
          className="w-44"
          placeholder="Software / facility"
          value={facilityFilter}
          onChange={(e) => {
            setFacilityFilter(e.target.value)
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
        emptyTitle="No laboratories configured"
        emptyDescription="Add computer, AI, database, or electronics laboratories with capacity details."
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
          setEditingLab(null)
        }}
        title={editingLab ? `Edit Laboratory — ${editingLab.code}` : 'Add Laboratory'}
        maxWidthClass="max-w-3xl"
      >
        <form
          onSubmit={handleSubmit((vals) => saveMutation.mutate(vals))}
          className="space-y-4"
        >
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label>Lab Code</Label>
              <Input placeholder="CSE-LAB-01" {...register('code')} />
              {errors.code && <p className="text-xs text-[#DC2626]">{errors.code.message}</p>}
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label>Lab Name</Label>
              <Input placeholder="AI & Data Science Lab" {...register('name')} />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-4">
            <div className="space-y-1.5">
              <Label>Room Type</Label>
              <Select {...register('room_type')}>
                <option value="COMPUTER_LAB">Computer Lab</option>
                <option value="ELECTRONICS_LAB">Electronics Lab</option>
                <option value="OTHER_LAB">Other Lab</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Lab Category</Label>
              <Input placeholder="AI / DBMS Lab" {...register('lab_type')} />
            </div>
            <div className="space-y-1.5">
              <Label>Building</Label>
              <Input {...register('building_name')} />
            </div>
            <div className="space-y-1.5">
              <Label>Floor</Label>
              <Input {...register('floor')} />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label>Max Student Capacity</Label>
              <Input
                type="number"
                min={1}
                {...register('max_student_capacity', { valueAsNumber: true })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Computer Count</Label>
              <Input
                type="number"
                min={0}
                {...register('computer_count', { valueAsNumber: true })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Operating Systems</Label>
              <Input {...register('operating_systems')} />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label>Software (comma-separated)</Label>
              <Input {...register('software_csv')} />
            </div>
            <div className="space-y-1.5">
              <Label>Installed Tools (comma-separated)</Label>
              <Input {...register('tools_csv')} />
            </div>
            <div className="space-y-1.5">
              <Label>Facilities (comma-separated)</Label>
              <Input {...register('facilities_csv')} />
            </div>
          </div>

          <div className="flex flex-wrap gap-6">
            <label className="flex items-center gap-2 text-sm text-[#334155]">
              <input
                type="checkbox"
                className="h-4 w-4"
                {...register('internet_available')}
              />
              High-speed internet available
            </label>
            <label className="flex items-center gap-2 text-sm text-[#334155]">
              <input type="checkbox" className="h-4 w-4" {...register('is_active')} />
              Laboratory is active
            </label>
          </div>

          {/* Equipment items */}
          <div className="space-y-2.5 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
            <div className="flex items-center justify-between">
              <p className="text-xs font-semibold text-[#172033]">Laboratory Equipment</p>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  append({
                    equipment_name: '',
                    quantity: 1,
                    specification: '',
                    status: 'WORKING',
                  })
                }
              >
                <Plus className="h-3.5 w-3.5" />
                Add Equipment
              </Button>
            </div>
            {fields.map((f, idx) => (
              <div
                key={f.id}
                className="grid gap-2 rounded-lg border border-[#E2E8F0] bg-white p-2.5 sm:grid-cols-12"
              >
                <div className="sm:col-span-4">
                  <Label className="text-[10px]">Equipment</Label>
                  <Input {...register(`equipment_items.${idx}.equipment_name`)} />
                </div>
                <div className="sm:col-span-2">
                  <Label className="text-[10px]">Qty</Label>
                  <Input
                    type="number"
                    min={1}
                    {...register(`equipment_items.${idx}.quantity`, {
                      valueAsNumber: true,
                    })}
                  />
                </div>
                <div className="sm:col-span-3">
                  <Label className="text-[10px]">Specification</Label>
                  <Input {...register(`equipment_items.${idx}.specification`)} />
                </div>
                <div className="sm:col-span-2">
                  <Label className="text-[10px]">Status</Label>
                  <Input {...register(`equipment_items.${idx}.status`)} />
                </div>
                <div className="flex items-end sm:col-span-1">
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() => remove(idx)}
                    aria-label="Remove equipment"
                  >
                    <Trash2 className="h-4 w-4 text-[#DC2626]" />
                  </Button>
                </div>
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingLab(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Saving...'
                : editingLab
                  ? 'Save Changes'
                  : 'Create Laboratory'}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={Boolean(viewingLab)}
        onClose={() => setViewingLab(null)}
        title={viewingLab ? `${viewingLab.code} — ${viewingLab.name}` : 'Lab Details'}
      >
        {viewingLab && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <Badge variant="navy">{viewingLab.lab_type}</Badge>
              <Badge variant="info">{viewingLab.max_student_capacity} students</Badge>
              <Badge variant="neutral">{viewingLab.computer_count} PCs</Badge>
              <Badge variant={viewingLab.internet_available ? 'success' : 'warning'}>
                {viewingLab.internet_available ? 'Internet Available' : 'Offline Lab'}
              </Badge>
            </div>
            <p className="text-xs text-[#475569]">
              Location: {viewingLab.building_name} · {viewingLab.floor} · OS:{' '}
              {viewingLab.operating_systems || '—'}
            </p>
            <div>
              <p className="text-xs font-semibold text-[#172033]">Software & Tools</p>
              <p className="mt-1 text-xs text-[#475569]">
                {[
                  ...(viewingLab.software_availability ?? []),
                  ...(viewingLab.installed_tools ?? []),
                ].join(', ') || '—'}
              </p>
            </div>
            <div>
              <p className="text-xs font-semibold text-[#172033]">
                Equipment ({viewingLab.equipment_items.length})
              </p>
              {viewingLab.equipment_items.length === 0 ? (
                <p className="mt-1 text-xs text-[#64748B]">No equipment items listed.</p>
              ) : (
                <ul className="mt-1.5 space-y-1 text-xs text-[#475569]">
                  {viewingLab.equipment_items.map((eq, i) => (
                    <li key={eq.id ?? i}>
                      {eq.equipment_name} &times; {eq.quantity}{' '}
                      {eq.specification ? `(${eq.specification})` : ''} — {eq.status}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </Dialog>

      <ConfirmDialog
        open={Boolean(deletingLab)}
        onClose={() => setDeletingLab(null)}
        onConfirm={() => deletingLab && deleteMutation.mutate(deletingLab.id)}
        title="Delete Laboratory"
        description={
          deletingLab ? `Delete laboratory ${deletingLab.code} (${deletingLab.name})?` : ''
        }
        confirmLabel="Delete"
        isLoading={deleteMutation.isPending}
      />
    </div>
  )
}
