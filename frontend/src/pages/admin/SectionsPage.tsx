import { useEffect, useMemo, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Edit2, Plus, Power, Trash2 } from 'lucide-react'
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
import { academicYearService } from '@/services/academicYearService'
import { extractApiErrorMessage } from '@/services/api'
import { departmentService } from '@/services/departmentService'
import { sectionService } from '@/services/sectionService'
import type { SectionItem } from '@/types/api'

const sectionSchema = z
  .object({
    department_id: z.string().min(1, 'Department is required'),
    academic_year_name: z
      .string()
      .trim()
      .regex(/^\d{4}-\d{4}$/, 'Academic year must be in YYYY-YYYY format (e.g. 2026-2027)')
      .refine(
        (val) => {
          const [start, end] = val.split('-').map(Number)
          return end === start + 1
        },
        { message: 'End year must be exactly one year greater than start year (e.g. 2026-2027)' }
      ),
    semester_number: z
      .string()
      .trim()
      .regex(/^[1-8]$/, 'Semester must be a whole number between 1 and 8'),
    year_of_study: z.number().int().min(1).max(6),
    name: z.string().min(1, 'Section name is required').max(20),
    student_strength: z.number().int().min(0).max(500),
    max_capacity: z.number().int().min(1).max(500),
    is_active: z.boolean(),
  })
  .refine((v) => v.student_strength <= v.max_capacity, {
    message: 'Student strength cannot exceed maximum capacity',
    path: ['student_strength'],
  })

type SectionFormValues = z.infer<typeof sectionSchema>

export function SectionsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [search, setSearch] = useState('')
  const [departmentFilter, setDepartmentFilter] = useState('')
  const [academicYearFilter, setAcademicYearFilter] = useState('')
  const [yearFilter, setYearFilter] = useState('')
  const [page, setPage] = useState(1)
  const pageSize = 10

  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingSection, setEditingSection] = useState<SectionItem | null>(null)
  const [deletingSection, setDeletingSection] = useState<SectionItem | null>(null)
  const [archiveTarget, setArchiveTarget] = useState<SectionItem | null>(null)

  const { data: deptResp } = useQuery({
    queryKey: ['departments-all-active'],
    queryFn: () => departmentService.list({ is_active: true, page: 1, page_size: 100 }),
  })
  const departments = useMemo(() => deptResp?.items ?? [], [deptResp?.items])

  const { data: academicYears = [] } = useQuery({
    queryKey: ['academic-years'],
    queryFn: () => academicYearService.list(),
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['sections', search, departmentFilter, academicYearFilter, yearFilter, page],
    queryFn: () =>
      sectionService.list({
        search,
        department_id: departmentFilter,
        academic_year_id: academicYearFilter,
        year_of_study: yearFilter ? Number(yearFilter) : '',
        page,
        page_size: pageSize,
      }),
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<SectionFormValues>({
    resolver: zodResolver(sectionSchema),
    defaultValues: {
      department_id: '',
      academic_year_name: '',
      semester_number: '1',
      year_of_study: 1,
      name: 'A',
      student_strength: 60,
      max_capacity: 60,
      is_active: true,
    },
  })

  useEffect(() => {
    if (editingSection) {
      reset({
        department_id: editingSection.department_id,
        academic_year_name: editingSection.academic_year_name,
        semester_number: String(editingSection.semester_number),
        year_of_study: editingSection.year_of_study,
        name: editingSection.name,
        student_strength: editingSection.student_strength,
        max_capacity: editingSection.max_capacity,
        is_active: editingSection.is_active,
      })
    } else {
      const defaultAy = academicYears.find((y) => y.is_current) ?? academicYears[0]
      reset({
        department_id: departments[0]?.id ?? '',
        academic_year_name: defaultAy?.name ?? '',
        semester_number: String(defaultAy?.semesters[0]?.number ?? 1),
        year_of_study: 1,
        name: 'A',
        student_strength: 55,
        max_capacity: 60,
        is_active: true,
      })
    }
  }, [editingSection, departments, academicYears, reset])

  const saveMutation = useMutation({
    mutationFn: (vals: SectionFormValues) => {
      const payload = {
        department_id: vals.department_id,
        academic_year_name: vals.academic_year_name.trim(),
        semester_number: Number(vals.semester_number.trim()),
        year_of_study: vals.year_of_study,
        name: vals.name.trim().toUpperCase(),
        student_strength: vals.student_strength,
        max_capacity: vals.max_capacity,
        is_active: vals.is_active,
      }
      return editingSection
        ? sectionService.update(editingSection.id, payload)
        : sectionService.create(payload)
    },
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingSection ? 'Section updated' : 'Section created',
        description: `${saved.department_code} - Year ${saved.year_of_study} - Section ${saved.name}`,
      })
      void queryClient.invalidateQueries({ queryKey: ['sections'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDialogOpen(false)
      setEditingSection(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to save section',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => sectionService.remove(id),
    onSuccess: () => {
      showToast({ variant: 'success', title: 'Section deleted' })
      void queryClient.invalidateQueries({ queryKey: ['sections'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDeletingSection(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Cannot delete section',
        description: extractApiErrorMessage(err),
      })
      setDeletingSection(null)
    },
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: string; isActive: boolean }) =>
      sectionService.setStatus(id, isActive),
    onSuccess: (updated) => {
      showToast({
        variant: 'success',
        title: updated.is_active ? 'Section restored' : 'Section archived',
        description: `${updated.department_code} Year ${updated.year_of_study} Section ${updated.name}`,
      })
      void queryClient.invalidateQueries({ queryKey: ['sections'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setArchiveTarget(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to update section status',
        description: extractApiErrorMessage(err),
      })
      setArchiveTarget(null)
    },
  })

  const columns: DataTableColumn<SectionItem>[] = [
    {
      key: 'section',
      header: 'Section',
      render: (sec) => (
        <div>
          <p className="font-semibold text-[#142B4A]">
            {sec.department_code} &middot; Year {sec.year_of_study} &middot; Section {sec.name}
          </p>
          <p className="text-xs text-[#64748B]">{sec.department_name}</p>
        </div>
      ),
    },
    {
      key: 'term',
      header: 'Academic Context',
      render: (sec) => (
        <div>
          <p className="text-sm font-medium text-[#172033]">{sec.academic_year_name}</p>
          <p className="text-xs text-[#64748B]">{sec.semester_name}</p>
        </div>
      ),
    },
    {
      key: 'strength',
      header: 'Strength / Capacity',
      render: (sec) => (
        <span className="text-sm font-medium text-[#172033]">
          {sec.student_strength} / {sec.max_capacity} students
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (sec) => <StatusBadge active={sec.is_active} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      className: 'text-right',
      render: (sec) => (
        <div className="flex justify-end gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditingSection(sec)
              setDialogOpen(true)
            }}
          >
            <Edit2 className="h-3.5 w-3.5" />
            Edit
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className={
              sec.is_active
                ? 'text-[#D97706] hover:bg-[#FFFBEB]'
                : 'text-[#16A34A] hover:bg-[#F0FDF4]'
            }
            onClick={() => setArchiveTarget(sec)}
          >
            <Power className="h-3.5 w-3.5" />
            {sec.is_active ? 'Archive' : 'Restore'}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-[#DC2626] hover:bg-[#FEF2F2]"
            onClick={() => setDeletingSection(sec)}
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
        title="Section Management"
        description="Configure department sections, student strength, and capacity limits for Phase 3 timetabling."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Sections' }]}
        actions={
          <Button
            variant="primary"
            onClick={() => {
              setEditingSection(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Section
          </Button>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(
          search || departmentFilter || academicYearFilter || yearFilter
        )}
        onReset={() => {
          setSearch('')
          setDepartmentFilter('')
          setAcademicYearFilter('')
          setYearFilter('')
          setPage(1)
        }}
      >
        <SearchBar
          value={search}
          onChange={(v) => {
            setSearch(v)
            setPage(1)
          }}
          placeholder="Search section name..."
        />
        <Select
          className="w-44"
          value={departmentFilter}
          onChange={(e) => {
            setDepartmentFilter(e.target.value)
            setPage(1)
          }}
        >
          <option value="">All Departments</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.code} — {d.name}
            </option>
          ))}
        </Select>
        <Select
          className="w-40"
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
          className="w-32"
          value={yearFilter}
          onChange={(e) => {
            setYearFilter(e.target.value)
            setPage(1)
          }}
        >
          <option value="">All Years</option>
          {[1, 2, 3, 4].map((y) => (
            <option key={y} value={y}>
              Year {y}
            </option>
          ))}
        </Select>
      </FilterPanel>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        getRowKey={(row) => row.id}
        isLoading={isLoading}
        errorMessage={error ? extractApiErrorMessage(error) : null}
        onRetry={() => void refetch()}
        emptyTitle="No sections configured"
        emptyDescription="Create sections such as CSE - Year 2 - Section A with actual student strength."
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
          setEditingSection(null)
        }}
        title={
          editingSection
            ? `Edit Section — ${editingSection.department_code} Y${editingSection.year_of_study} ${editingSection.name}`
            : 'Create Section'
        }
        maxWidthClass="max-w-xl"
      >
        <form
          onSubmit={handleSubmit((vals) => saveMutation.mutate(vals))}
          className="space-y-4"
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Department</Label>
              <Select {...register('department_id')}>
                <option value="">Select department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sec-ay">Academic Year</Label>
              <Input
                id="sec-ay"
                type="text"
                placeholder="e.g. 2026-2027"
                {...register('academic_year_name')}
              />
              {errors.academic_year_name && (
                <p className="text-xs text-[#DC2626]">{errors.academic_year_name.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="sec-sem">Semester</Label>
              <Input
                id="sec-sem"
                type="text"
                inputMode="numeric"
                placeholder="e.g. 6"
                {...register('semester_number')}
              />
              {errors.semester_number && (
                <p className="text-xs text-[#DC2626]">{errors.semester_number.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label>Year of Study</Label>
              <Input
                type="number"
                min={1}
                max={6}
                {...register('year_of_study', { valueAsNumber: true })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Section Name</Label>
              <Input placeholder="A" {...register('name')} />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Student Strength</Label>
              <Input
                type="number"
                min={0}
                max={500}
                {...register('student_strength', { valueAsNumber: true })}
              />
              {errors.student_strength && (
                <p className="text-xs text-[#DC2626]">{errors.student_strength.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label>Maximum Capacity</Label>
              <Input
                type="number"
                min={1}
                max={500}
                {...register('max_capacity', { valueAsNumber: true })}
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm text-[#334155]">
            <input type="checkbox" className="h-4 w-4" {...register('is_active')} />
            Section is active
          </label>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingSection(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Saving...'
                : editingSection
                  ? 'Save Changes'
                  : 'Create Section'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deletingSection)}
        onClose={() => setDeletingSection(null)}
        onConfirm={() => deletingSection && deleteMutation.mutate(deletingSection.id)}
        title="Delete Section"
        description={
          deletingSection
            ? `Permanently delete ${deletingSection.department_code} Year ${deletingSection.year_of_study} Section ${deletingSection.name}? Sections with enrolled students, timetable sessions, or reports cannot be permanently deleted and should be archived instead.`
            : ''
        }
        confirmLabel="Delete"
        isLoading={deleteMutation.isPending}
      />

      <ConfirmDialog
        open={Boolean(archiveTarget)}
        onClose={() => setArchiveTarget(null)}
        onConfirm={() =>
          archiveTarget &&
          statusMutation.mutate({ id: archiveTarget.id, isActive: !archiveTarget.is_active })
        }
        title={archiveTarget?.is_active ? 'Archive Section' : 'Restore Section'}
        description={
          archiveTarget?.is_active
            ? `Archive ${archiveTarget.department_code} Year ${archiveTarget.year_of_study} Section ${archiveTarget.name}? Archived sections remain preserved for historical records and can be restored anytime.`
            : `Restore ${archiveTarget?.department_code} Year ${archiveTarget?.year_of_study} Section ${archiveTarget?.name} to active status?`
        }
        confirmLabel={archiveTarget?.is_active ? 'Archive Section' : 'Restore Section'}
        variant={archiveTarget?.is_active ? 'destructive' : 'primary'}
        isLoading={statusMutation.isPending}
      />
    </div>
  )
}
