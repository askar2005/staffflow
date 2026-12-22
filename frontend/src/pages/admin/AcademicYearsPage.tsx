import { useEffect, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarRange, CheckCircle2, Edit2, Plus, Star, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { FilterPanel } from '@/components/common/FilterPanel'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchBar } from '@/components/common/SearchBar'
import { StatusBadge } from '@/components/common/StatusBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/use-toast'
import { academicYearService } from '@/services/academicYearService'
import { extractApiErrorMessage } from '@/services/api'
import type { AcademicYearItem } from '@/types/api'

const academicYearSchema = z
  .object({
    name: z.string().min(4, 'Enter academic year name (e.g. 2026-2027)').max(30),
    start_date: z.string().min(1, 'Start date is required'),
    end_date: z.string().min(1, 'End date is required'),
    semester_count: z.number().int().min(0).max(12),
    is_active: z.boolean(),
    is_current: z.boolean(),
  })
  .refine((vals) => vals.end_date > vals.start_date, {
    message: 'End date must be after start date',
    path: ['end_date'],
  })

type AcademicYearFormValues = z.infer<typeof academicYearSchema>

export function AcademicYearsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<'' | 'true' | 'false'>('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingYear, setEditingYear] = useState<AcademicYearItem | null>(null)
  const [deletingYear, setDeletingYear] = useState<AcademicYearItem | null>(null)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['academic-years', search, statusFilter],
    queryFn: () =>
      academicYearService.list({
        search,
        is_active: statusFilter === '' ? '' : statusFilter === 'true',
      }),
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<AcademicYearFormValues>({
    resolver: zodResolver(academicYearSchema),
    defaultValues: {
      name: '',
      start_date: '',
      end_date: '',
      semester_count: 8,
      is_active: true,
      is_current: false,
    },
  })

  useEffect(() => {
    if (editingYear) {
      reset({
        name: editingYear.name,
        start_date: editingYear.start_date,
        end_date: editingYear.end_date,
        semester_count: editingYear.semesters.length,
        is_active: editingYear.is_active,
        is_current: editingYear.is_current,
      })
    } else {
      reset({
        name: '',
        start_date: '',
        end_date: '',
        semester_count: 8,
        is_active: true,
        is_current: false,
      })
    }
  }, [editingYear, reset])

  const saveMutation = useMutation({
    mutationFn: (vals: AcademicYearFormValues) =>
      editingYear
        ? academicYearService.update(editingYear.id, {
            name: vals.name,
            start_date: vals.start_date,
            end_date: vals.end_date,
            is_active: vals.is_active,
            is_current: vals.is_current,
          })
        : academicYearService.create(vals),
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingYear ? 'Academic year updated' : 'Academic year created',
        description: `${saved.name} (${saved.start_date} to ${saved.end_date})`,
      })
      void queryClient.invalidateQueries({ queryKey: ['academic-years'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDialogOpen(false)
      setEditingYear(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Failed to save academic year',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const activateMutation = useMutation({
    mutationFn: ({ id, markCurrent }: { id: string; markCurrent: boolean }) =>
      academicYearService.activate(id, markCurrent),
    onSuccess: (updated) => {
      showToast({
        variant: 'success',
        title: 'Current academic year updated',
        description: `${updated.name} is now active and marked current.`,
      })
      void queryClient.invalidateQueries({ queryKey: ['academic-years'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Activation failed',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => academicYearService.remove(id),
    onSuccess: () => {
      showToast({
        variant: 'success',
        title: 'Academic year deleted',
        description: 'The academic year record was removed.',
      })
      void queryClient.invalidateQueries({ queryKey: ['academic-years'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDeletingYear(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Cannot delete academic year',
        description: extractApiErrorMessage(err),
      })
      setDeletingYear(null)
    },
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Academic Years"
        description="Configure academic sessions, mark the current academic year, and manage statuses."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Academic Years' }]}
        actions={
          <Button
            variant="primary"
            onClick={() => {
              setEditingYear(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Academic Year
          </Button>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(search || statusFilter)}
        onReset={() => {
          setSearch('')
          setStatusFilter('')
        }}
      >
        <SearchBar
          value={search}
          onChange={setSearch}
          placeholder="Search academic year..."
        />
        <Select
          className="w-44"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as '' | 'true' | 'false')}
          aria-label="Filter by status"
        >
          <option value="">All Statuses</option>
          <option value="true">Active Only</option>
          <option value="false">Inactive Only</option>
        </Select>
      </FilterPanel>

      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Skeleton className="h-40 rounded-xl" />
          <Skeleton className="h-40 rounded-xl" />
        </div>
      ) : error ? (
        <ErrorState
          message={extractApiErrorMessage(error, 'Failed to load academic years.')}
          onRetry={() => void refetch()}
        />
      ) : !data || data.length === 0 ? (
        <EmptyState
          title="No academic years configured"
          description="Create an academic year (for example, 2026-2027) to begin semester and timetable configuration."
          icon={<CalendarRange className="h-5 w-5" />}
          action={
            <Button
              variant="primary"
              onClick={() => {
                setEditingYear(null)
                setDialogOpen(true)
              }}
            >
              <Plus className="h-4 w-4" />
              Create Academic Year
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.map((year) => (
            <Card key={year.id}>
              <CardHeader className="flex flex-row items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <CardTitle className="text-base">{year.name}</CardTitle>
                    {year.is_current && (
                      <Badge variant="info">
                        <Star className="h-3 w-3" />
                        Current Year
                      </Badge>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-[#64748B]">
                    {year.start_date} to {year.end_date} &middot; Created{' '}
                    {new Date(year.created_at).toLocaleDateString()}
                  </p>
                </div>
                <StatusBadge active={year.is_active} />
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <p className="mb-2 text-xs font-semibold text-[#475569]">
                    Semesters ({year.semesters.length})
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {year.semesters.length === 0 ? (
                      <span className="text-xs text-[#94A3B8]">No semesters added yet</span>
                    ) : (
                      year.semesters.map((sem) => (
                        <Badge key={sem.id} variant={sem.is_current ? 'navy' : 'neutral'}>
                          {sem.name}
                        </Badge>
                      ))
                    )}
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-end gap-2 border-t border-[#F1F5F9] pt-3">
                  {(!year.is_active || !year.is_current) && (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={activateMutation.isPending}
                      onClick={() =>
                        activateMutation.mutate({ id: year.id, markCurrent: true })
                      }
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Set Active & Current
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setEditingYear(year)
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
                    onClick={() => setDeletingYear(year)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Dialog
        open={dialogOpen}
        onClose={() => {
          setDialogOpen(false)
          setEditingYear(null)
        }}
        title={editingYear ? `Edit Academic Year — ${editingYear.name}` : 'Create Academic Year'}
        description="Only one academic year can be marked current at a time."
      >
        <form
          onSubmit={handleSubmit((vals) => saveMutation.mutate(vals))}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <Label htmlFor="ay-name">Academic Year Name</Label>
            <Input id="ay-name" placeholder="2026-2027" {...register('name')} />
            {errors.name && <p className="text-xs text-[#DC2626]">{errors.name.message}</p>}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="ay-start">Start Date</Label>
              <Input id="ay-start" type="date" {...register('start_date')} />
              {errors.start_date && (
                <p className="text-xs text-[#DC2626]">{errors.start_date.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ay-end">End Date</Label>
              <Input id="ay-end" type="date" {...register('end_date')} />
              {errors.end_date && (
                <p className="text-xs text-[#DC2626]">{errors.end_date.message}</p>
              )}
            </div>
          </div>

          {!editingYear && (
            <div className="space-y-1.5">
              <Label htmlFor="ay-semesters">Auto-generate Semesters (0–12)</Label>
              <Input
                id="ay-semesters"
                type="number"
                min={0}
                max={12}
                {...register('semester_count', { valueAsNumber: true })}
              />
            </div>
          )}

          <div className="space-y-2">
            <label className="flex items-center gap-2 text-sm text-[#334155]">
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-[#CBD5E1] text-[#2563EB]"
                {...register('is_active')}
              />
              Academic year is active
            </label>
            <label className="flex items-center gap-2 text-sm text-[#334155]">
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-[#CBD5E1] text-[#2563EB]"
                {...register('is_current')}
              />
              Mark as current institutional academic year
            </label>
          </div>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingYear(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Saving...'
                : editingYear
                  ? 'Save Changes'
                  : 'Create Academic Year'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deletingYear)}
        onClose={() => setDeletingYear(null)}
        onConfirm={() => deletingYear && deleteMutation.mutate(deletingYear.id)}
        title="Delete Academic Year"
        description={
          deletingYear
            ? `Delete academic year ${deletingYear.name}? Deletion is blocked if semesters, sections, subjects, or students exist under it.`
            : ''
        }
        confirmLabel="Delete"
        isLoading={deleteMutation.isPending}
      />
    </div>
  )
}
