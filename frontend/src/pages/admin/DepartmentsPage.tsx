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
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { departmentService } from '@/services/departmentService'
import type { DepartmentItem } from '@/types/api'

const departmentSchema = z.object({
  code: z.string().min(2, 'Code must be at least 2 characters').max(20),
  name: z.string().min(2, 'Department name is required').max(150),
  hod_user_id: z.string(),
  is_active: z.boolean(),
})

type DepartmentFormValues = z.infer<typeof departmentSchema>

export function DepartmentsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<'' | 'true' | 'false'>('')
  const [page, setPage] = useState(1)
  const pageSize = 10

  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingDept, setEditingDept] = useState<DepartmentItem | null>(null)
  const [deletingDept, setDeletingDept] = useState<DepartmentItem | null>(null)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['departments', search, statusFilter, page],
    queryFn: () =>
      departmentService.list({
        search,
        is_active: statusFilter === '' ? '' : statusFilter === 'true',
        page,
        page_size: pageSize,
      }),
  })

  const { data: hodCandidates = [] } = useQuery({
    queryKey: ['hod-candidates'],
    queryFn: () => departmentService.listHodCandidates(),
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<DepartmentFormValues>({
    resolver: zodResolver(departmentSchema),
    defaultValues: {
      code: '',
      name: '',
      hod_user_id: '',
      is_active: true,
    },
  })

  useEffect(() => {
    if (editingDept) {
      reset({
        code: editingDept.code,
        name: editingDept.name,
        hod_user_id: editingDept.hod_user_id || '',
        is_active: editingDept.is_active,
      })
    } else {
      reset({
        code: '',
        name: '',
        hod_user_id: '',
        is_active: true,
      })
    }
  }, [editingDept, reset])

  const saveMutation = useMutation({
    mutationFn: (values: DepartmentFormValues) => {
      const payload = {
        code: values.code.trim().toUpperCase(),
        name: values.name.trim(),
        hod_user_id: values.hod_user_id ? values.hod_user_id : null,
        is_active: values.is_active,
      }
      return editingDept
        ? departmentService.update(editingDept.id, payload)
        : departmentService.create(payload)
    },
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingDept ? 'Department updated' : 'Department created',
        description: `${saved.code} — ${saved.name}`,
      })
      void queryClient.invalidateQueries({ queryKey: ['departments'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDialogOpen(false)
      setEditingDept(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to save department',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => departmentService.remove(id),
    onSuccess: () => {
      showToast({
        variant: 'success',
        title: 'Department deleted',
        description: 'The department has been permanently removed.',
      })
      void queryClient.invalidateQueries({ queryKey: ['departments'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDeletingDept(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Cannot delete department',
        description: extractApiErrorMessage(err),
      })
      setDeletingDept(null)
    },
  })

  const columns: DataTableColumn<DepartmentItem>[] = [
    {
      key: 'code',
      header: 'Code',
      render: (dept) => (
        <span className="font-semibold text-[#142B4A]">{dept.code}</span>
      ),
    },
    {
      key: 'name',
      header: 'Department Name',
      render: (dept) => <span className="font-medium text-[#172033]">{dept.name}</span>,
    },
    {
      key: 'hod',
      header: 'HOD Assignment',
      render: (dept) =>
        dept.hod_name ? (
          <div>
            <p className="text-sm font-medium text-[#172033]">{dept.hod_name}</p>
            <p className="text-xs text-[#64748B]">{dept.hod_email}</p>
          </div>
        ) : (
          <span className="text-xs text-[#94A3B8]">Unassigned</span>
        ),
    },
    {
      key: 'counts',
      header: 'Members',
      render: (dept) => (
        <span className="text-xs text-[#475569]">
          {dept.faculty_count} faculty &middot; {dept.student_count} students
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (dept) => <StatusBadge active={dept.is_active} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      className: 'text-right',
      render: (dept) => (
        <div className="flex justify-end gap-1.5">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditingDept(dept)
              setDialogOpen(true)
            }}
          >
            <Edit2 className="h-3.5 w-3.5" />
            Edit
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-[#DC2626] hover:bg-[#FEF2F2] hover:text-[#B91C1C]"
            onClick={() => setDeletingDept(dept)}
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
        title="Department Management"
        description="Create academic departments, assign department heads, and manage active status."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Departments' }]}
        actions={
          <Button
            variant="primary"
            onClick={() => {
              setEditingDept(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Department
          </Button>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(search || statusFilter)}
        onReset={() => {
          setSearch('')
          setStatusFilter('')
          setPage(1)
        }}
      >
        <SearchBar
          value={search}
          onChange={(val) => {
            setSearch(val)
            setPage(1)
          }}
          placeholder="Search by code or name..."
        />
        <Select
          className="w-44"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as '' | 'true' | 'false')
            setPage(1)
          }}
          aria-label="Filter by status"
        >
          <option value="">All Statuses</option>
          <option value="true">Active Only</option>
          <option value="false">Inactive Only</option>
        </Select>
      </FilterPanel>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        getRowKey={(row) => row.id}
        isLoading={isLoading}
        errorMessage={error ? extractApiErrorMessage(error) : null}
        onRetry={() => void refetch()}
        emptyTitle="No departments found"
        emptyDescription="Create an academic department to start assigning faculty and enrolling students."
        emptyAction={
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              setEditingDept(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Department
          </Button>
        }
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
          setEditingDept(null)
        }}
        title={editingDept ? `Edit Department — ${editingDept.code}` : 'Add Department'}
        description="Department codes must be unique across the institution."
      >
        <form
          onSubmit={handleSubmit((vals) => saveMutation.mutate(vals))}
          className="space-y-4"
        >
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="dept-code">Department Code</Label>
              <Input id="dept-code" placeholder="CSE" {...register('code')} />
              {errors.code && (
                <p className="text-xs text-[#DC2626]">{errors.code.message}</p>
              )}
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="dept-name">Department Name</Label>
              <Input
                id="dept-name"
                placeholder="Computer Science and Engineering"
                {...register('name')}
              />
              {errors.name && (
                <p className="text-xs text-[#DC2626]">{errors.name.message}</p>
              )}
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="dept-hod">Assigned HOD</Label>
            <Select id="dept-hod" {...register('hod_user_id')}>
              <option value="">Unassigned</option>
              {hodCandidates.map((hod) => (
                <option key={hod.id} value={hod.id}>
                  {hod.full_name} ({hod.email})
                </option>
              ))}
            </Select>
          </div>

          <label className="flex items-center gap-2 text-sm text-[#334155]">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-[#CBD5E1] text-[#2563EB]"
              {...register('is_active')}
            />
            Department is active
          </label>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingDept(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Saving...'
                : editingDept
                  ? 'Save Changes'
                  : 'Create Department'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deletingDept)}
        onClose={() => setDeletingDept(null)}
        onConfirm={() => deletingDept && deleteMutation.mutate(deletingDept.id)}
        title="Delete Department"
        description={
          deletingDept
            ? `Are you sure you want to delete ${deletingDept.code} (${deletingDept.name})? Deletion is automatically blocked if faculty or students are assigned.`
            : ''
        }
        confirmLabel="Delete Department"
        isLoading={deleteMutation.isPending}
      />
    </div>
  )
}
