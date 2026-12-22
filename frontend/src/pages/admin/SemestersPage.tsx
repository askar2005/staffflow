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
import { academicYearService } from '@/services/academicYearService'
import { extractApiErrorMessage } from '@/services/api'
import { semesterService } from '@/services/semesterService'
import type { SemesterItem } from '@/types/api'

const semesterSchema = z
  .object({
    academic_year_id: z.string().min(1, 'Academic year is required'),
    number: z.number().int().min(1).max(12),
    name: z.string().min(2, 'Semester name is required').max(60),
    start_date: z.string(),
    end_date: z.string(),
    is_active: z.boolean(),
    is_current: z.boolean(),
  })
  .refine(
    (v) =>
      (!v.start_date && !v.end_date) ||
      (Boolean(v.start_date) && Boolean(v.end_date) && v.end_date > v.start_date),
    {
      message: 'Provide both dates with end date after start date, or leave both blank',
      path: ['end_date'],
    }
  )

type SemesterFormValues = z.infer<typeof semesterSchema>

export function SemestersPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [academicYearFilter, setAcademicYearFilter] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<'' | 'true' | 'false'>('')
  const [page, setPage] = useState(1)
  const pageSize = 10

  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingSem, setEditingSem] = useState<SemesterItem | null>(null)
  const [deletingSem, setDeletingSem] = useState<SemesterItem | null>(null)

  const { data: academicYears = [] } = useQuery({
    queryKey: ['academic-years'],
    queryFn: () => academicYearService.list(),
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['semesters', academicYearFilter, search, statusFilter, page],
    queryFn: () =>
      semesterService.list({
        academic_year_id: academicYearFilter,
        search,
        is_active: statusFilter === '' ? '' : statusFilter === 'true',
        page,
        page_size: pageSize,
      }),
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<SemesterFormValues>({
    resolver: zodResolver(semesterSchema),
    defaultValues: {
      academic_year_id: '',
      number: 1,
      name: '',
      start_date: '',
      end_date: '',
      is_active: true,
      is_current: false,
    },
  })

  useEffect(() => {
    if (editingSem) {
      reset({
        academic_year_id: editingSem.academic_year_id,
        number: editingSem.number,
        name: editingSem.name,
        start_date: editingSem.start_date || '',
        end_date: editingSem.end_date || '',
        is_active: editingSem.is_active,
        is_current: editingSem.is_current,
      })
    } else {
      reset({
        academic_year_id: academicYears[0]?.id ?? '',
        number: 1,
        name: '',
        start_date: '',
        end_date: '',
        is_active: true,
        is_current: false,
      })
    }
  }, [editingSem, academicYears, reset])

  const saveMutation = useMutation({
    mutationFn: (vals: SemesterFormValues) =>
      editingSem
        ? semesterService.update(editingSem.id, {
            number: vals.number,
            name: vals.name.trim(),
            start_date: vals.start_date || null,
            end_date: vals.end_date || null,
            is_active: vals.is_active,
            is_current: vals.is_current,
          })
        : semesterService.create({
            academic_year_id: vals.academic_year_id,
            number: vals.number,
            name: vals.name.trim(),
            start_date: vals.start_date || null,
            end_date: vals.end_date || null,
            is_active: vals.is_active,
            is_current: vals.is_current,
          }),
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingSem ? 'Semester updated' : 'Semester created',
        description: `${saved.name} (${saved.academic_year_name || ''})`,
      })
      void queryClient.invalidateQueries({ queryKey: ['semesters'] })
      void queryClient.invalidateQueries({ queryKey: ['academic-years'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDialogOpen(false)
      setEditingSem(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Failed to save semester',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => semesterService.remove(id),
    onSuccess: () => {
      showToast({
        variant: 'success',
        title: 'Semester deleted',
      })
      void queryClient.invalidateQueries({ queryKey: ['semesters'] })
      void queryClient.invalidateQueries({ queryKey: ['academic-years'] })
      setDeletingSem(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Cannot delete semester',
        description: extractApiErrorMessage(err),
      })
      setDeletingSem(null)
    },
  })

  const columns: DataTableColumn<SemesterItem>[] = [
    {
      key: 'number',
      header: 'Sem #',
      render: (s) => <span className="font-semibold text-[#142B4A]">Sem {s.number}</span>,
    },
    {
      key: 'name',
      header: 'Semester Name',
      render: (s) => (
        <div className="flex items-center gap-2">
          <span className="font-medium text-[#172033]">{s.name}</span>
          {s.is_current && <Badge variant="info">Current</Badge>}
        </div>
      ),
    },
    {
      key: 'year',
      header: 'Academic Year',
      render: (s) => <span className="text-sm text-[#475569]">{s.academic_year_name || '—'}</span>,
    },
    {
      key: 'dates',
      header: 'Term Dates',
      render: (s) =>
        s.start_date && s.end_date ? (
          <span className="text-xs text-[#475569]">
            {s.start_date} to {s.end_date}
          </span>
        ) : (
          <span className="text-xs text-[#94A3B8]">Not specified</span>
        ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (s) => <StatusBadge active={s.is_active} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      className: 'text-right',
      render: (s) => (
        <div className="flex justify-end gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditingSem(s)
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
            onClick={() => setDeletingSem(s)}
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
        title="Semester Management"
        description="Configure semesters, term dates, and current semester indicators per academic year."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Semesters' }]}
        actions={
          <Button
            variant="primary"
            onClick={() => {
              setEditingSem(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Semester
          </Button>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(search || academicYearFilter || statusFilter)}
        onReset={() => {
          setSearch('')
          setAcademicYearFilter('')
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
          placeholder="Search semester name..."
        />
        <Select
          className="w-44"
          value={academicYearFilter}
          onChange={(e) => {
            setAcademicYearFilter(e.target.value)
            setPage(1)
          }}
        >
          <option value="">All Academic Years</option>
          {academicYears.map((ay) => (
            <option key={ay.id} value={ay.id}>
              {ay.name}
            </option>
          ))}
        </Select>
        <Select
          className="w-40"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as '' | 'true' | 'false')
            setPage(1)
          }}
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
        emptyTitle="No semesters found"
        emptyDescription="Add semesters under an academic year to organize sections and subjects."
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
          setEditingSem(null)
        }}
        title={editingSem ? `Edit ${editingSem.name}` : 'Create Semester'}
        description="Semester dates must fall within the parent academic year."
      >
        <form
          onSubmit={handleSubmit((vals) => saveMutation.mutate(vals))}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <Label htmlFor="sem-ay">Academic Year</Label>
            <Select
              id="sem-ay"
              disabled={Boolean(editingSem)}
              {...register('academic_year_id')}
            >
              <option value="">Select academic year</option>
              {academicYears.map((ay) => (
                <option key={ay.id} value={ay.id}>
                  {ay.name} ({ay.start_date} to {ay.end_date})
                </option>
              ))}
            </Select>
            {errors.academic_year_id && (
              <p className="text-xs text-[#DC2626]">{errors.academic_year_id.message}</p>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="sem-num">Semester Number</Label>
              <Input
                id="sem-num"
                type="number"
                min={1}
                max={12}
                {...register('number', { valueAsNumber: true })}
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="sem-name">Semester Name</Label>
              <Input id="sem-name" placeholder="Semester 1" {...register('name')} />
              {errors.name && (
                <p className="text-xs text-[#DC2626]">{errors.name.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="sem-start">Start Date (optional)</Label>
              <Input id="sem-start" type="date" {...register('start_date')} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sem-end">End Date (optional)</Label>
              <Input id="sem-end" type="date" {...register('end_date')} />
              {errors.end_date && (
                <p className="text-xs text-[#DC2626]">{errors.end_date.message}</p>
              )}
            </div>
          </div>

          <div className="space-y-2">
            <label className="flex items-center gap-2 text-sm text-[#334155]">
              <input type="checkbox" className="h-4 w-4" {...register('is_active')} />
              Semester is active
            </label>
            <label className="flex items-center gap-2 text-sm text-[#334155]">
              <input type="checkbox" className="h-4 w-4" {...register('is_current')} />
              Mark as current semester
            </label>
          </div>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingSem(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Saving...'
                : editingSem
                  ? 'Save Changes'
                  : 'Create Semester'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deletingSem)}
        onClose={() => setDeletingSem(null)}
        onConfirm={() => deletingSem && deleteMutation.mutate(deletingSem.id)}
        title="Delete Semester"
        description={
          deletingSem
            ? `Delete ${deletingSem.name}? Deletion is blocked if students, sections, subjects, or working day configurations reference it.`
            : ''
        }
        confirmLabel="Delete"
        isLoading={deleteMutation.isPending}
      />
    </div>
  )
}
