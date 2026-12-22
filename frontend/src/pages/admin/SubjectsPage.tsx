import { useEffect, useMemo, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Edit2, Eye, Plus, Trash2 } from 'lucide-react'
import { useForm, useWatch } from 'react-hook-form'
import { Link } from 'react-router-dom'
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
import { departmentService } from '@/services/departmentService'
import { subjectService } from '@/services/subjectService'
import type { RoomType, SubjectItem, SubjectType } from '@/types/api'

const subjectSchema = z
  .object({
    department_id: z.string().min(1, 'Department is required'),
    academic_year_id: z.string().min(1, 'Academic year is required'),
    semester_id: z.string().min(1, 'Semester is required'),
    year_of_study: z.number().int().min(1).max(6),
    code: z.string().min(2, 'Subject code is required').max(30),
    name: z.string().min(2, 'Subject name is required').max(150),
    subject_type: z.enum(['THEORY', 'PRACTICAL', 'INTEGRATED']),
    weekly_theory_hours: z.number().int().min(0).max(30),
    weekly_practical_hours: z.number().int().min(0).max(30),
    total_semester_hours: z.number().int().min(1).max(500),
    credits: z.number().gt(0).max(20),
    required_room_type: z.enum([
      'CLASSROOM',
      'COMPUTER_LAB',
      'ELECTRONICS_LAB',
      'OTHER_LAB',
    ]),
    description: z.string().max(1000),
    is_active: z.boolean(),
    lab_duration_minutes: z.number().int().min(30).max(360),
    consecutive_periods: z.number().int().min(1).max(6),
    required_lab_type: z.enum(['COMPUTER_LAB', 'ELECTRONICS_LAB', 'OTHER_LAB']),
    required_lab_capacity: z.number().int().min(1).max(500),
    batch_count: z.number().int().min(1).max(10),
    allow_combined_sections: z.boolean(),
    min_combined_sections: z.number().int().min(2).max(10),
    max_combined_sections: z.number().int().min(2).max(10),
  })
  .superRefine((val, ctx) => {
    if (val.subject_type === 'THEORY') {
      if (val.weekly_theory_hours <= 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Theory subjects must have weekly theory hours > 0',
          path: ['weekly_theory_hours'],
        })
      }
      if (val.weekly_practical_hours !== 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Theory subjects must have 0 practical hours',
          path: ['weekly_practical_hours'],
        })
      }
    } else if (val.subject_type === 'PRACTICAL') {
      if (val.weekly_practical_hours <= 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Practical subjects must have weekly practical hours > 0',
          path: ['weekly_practical_hours'],
        })
      }
      if (val.required_room_type === 'CLASSROOM') {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Select a laboratory room type for practical subjects',
          path: ['required_room_type'],
        })
      }
    } else if (val.subject_type === 'INTEGRATED') {
      if (val.weekly_theory_hours <= 0 || val.weekly_practical_hours <= 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Integrated subjects require both theory and practical weekly hours > 0',
          path: ['weekly_practical_hours'],
        })
      }
    }

    if (
      val.subject_type !== 'THEORY' &&
      val.allow_combined_sections &&
      val.max_combined_sections < val.min_combined_sections
    ) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: 'Max combined sections must be >= min combined sections',
        path: ['max_combined_sections'],
      })
    }
  })

type SubjectFormValues = z.infer<typeof subjectSchema>

export function SubjectsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [search, setSearch] = useState('')
  const [departmentFilter, setDepartmentFilter] = useState('')
  const [semesterFilter, setSemesterFilter] = useState('')
  const [yearFilter, setYearFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState<SubjectType | ''>('')
  const [page, setPage] = useState(1)
  const pageSize = 10

  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingSubject, setEditingSubject] = useState<SubjectItem | null>(null)
  const [deletingSubject, setDeletingSubject] = useState<SubjectItem | null>(null)

  const { data: deptResp } = useQuery({
    queryKey: ['departments-all-active'],
    queryFn: () => departmentService.list({ is_active: true, page: 1, page_size: 100 }),
  })
  const departments = useMemo(() => deptResp?.items ?? [], [deptResp?.items])

  const { data: academicYears = [] } = useQuery({
    queryKey: ['academic-years'],
    queryFn: () => academicYearService.list(),
  })

  const allSemesters = useMemo(
    () => academicYears.flatMap((y) => y.semesters),
    [academicYears]
  )

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: [
      'subjects',
      search,
      departmentFilter,
      semesterFilter,
      yearFilter,
      typeFilter,
      page,
    ],
    queryFn: () =>
      subjectService.list({
        search,
        department_id: departmentFilter,
        semester_id: semesterFilter,
        year_of_study: yearFilter ? Number(yearFilter) : '',
        subject_type: typeFilter,
        page,
        page_size: pageSize,
      }),
  })

  const {
    register,
    control,
    handleSubmit,
    reset,
    setValue,
    formState: { errors },
  } = useForm<SubjectFormValues>({
    resolver: zodResolver(subjectSchema),
    defaultValues: {
      department_id: '',
      academic_year_id: '',
      semester_id: '',
      year_of_study: 2,
      code: '',
      name: '',
      subject_type: 'THEORY',
      weekly_theory_hours: 4,
      weekly_practical_hours: 0,
      total_semester_hours: 60,
      credits: 4,
      required_room_type: 'CLASSROOM',
      description: '',
      is_active: true,
      lab_duration_minutes: 100,
      consecutive_periods: 2,
      required_lab_type: 'COMPUTER_LAB',
      required_lab_capacity: 30,
      batch_count: 1,
      allow_combined_sections: false,
      min_combined_sections: 2,
      max_combined_sections: 2,
    },
  })

  const selectedAyId = useWatch({ control, name: 'academic_year_id' })
  const subjectType = useWatch({ control, name: 'subject_type' })
  const allowCombined = useWatch({ control, name: 'allow_combined_sections' })

  const formSemesters = useMemo(
    () => academicYears.find((y) => y.id === selectedAyId)?.semesters ?? [],
    [academicYears, selectedAyId]
  )

  useEffect(() => {
    if (editingSubject) {
      const lab = editingSubject.lab_configuration
      reset({
        department_id: editingSubject.department_id,
        academic_year_id: editingSubject.academic_year_id,
        semester_id: editingSubject.semester_id,
        year_of_study: editingSubject.year_of_study,
        code: editingSubject.code,
        name: editingSubject.name,
        subject_type: editingSubject.subject_type,
        weekly_theory_hours: editingSubject.weekly_theory_hours,
        weekly_practical_hours: editingSubject.weekly_practical_hours,
        total_semester_hours: editingSubject.total_semester_hours,
        credits: editingSubject.credits,
        required_room_type: editingSubject.required_room_type,
        description: editingSubject.description || '',
        is_active: editingSubject.is_active,
        lab_duration_minutes: lab?.lab_duration_minutes ?? 100,
        consecutive_periods: lab?.consecutive_periods ?? 2,
        required_lab_type:
          lab && lab.required_lab_type !== 'CLASSROOM'
            ? (lab.required_lab_type as 'COMPUTER_LAB' | 'ELECTRONICS_LAB' | 'OTHER_LAB')
            : 'COMPUTER_LAB',
        required_lab_capacity: lab?.required_lab_capacity ?? 30,
        batch_count: lab?.batch_count ?? 1,
        allow_combined_sections: lab?.allow_combined_sections ?? false,
        min_combined_sections: lab?.min_combined_sections ?? 2,
        max_combined_sections: lab?.max_combined_sections ?? 2,
      })
    } else {
      const defaultAy = academicYears.find((y) => y.is_current) ?? academicYears[0]
      reset({
        department_id: departments[0]?.id ?? '',
        academic_year_id: defaultAy?.id ?? '',
        semester_id: defaultAy?.semesters[0]?.id ?? '',
        year_of_study: 2,
        code: '',
        name: '',
        subject_type: 'THEORY',
        weekly_theory_hours: 4,
        weekly_practical_hours: 0,
        total_semester_hours: 60,
        credits: 4,
        required_room_type: 'CLASSROOM',
        description: '',
        is_active: true,
        lab_duration_minutes: 100,
        consecutive_periods: 2,
        required_lab_type: 'COMPUTER_LAB',
        required_lab_capacity: 30,
        batch_count: 1,
        allow_combined_sections: false,
        min_combined_sections: 2,
        max_combined_sections: 2,
      })
    }
  }, [editingSubject, departments, academicYears, reset])

  const saveMutation = useMutation({
    mutationFn: (vals: SubjectFormValues) => {
      const isLabCapable = vals.subject_type !== 'THEORY'
      const payload = {
        department_id: vals.department_id,
        academic_year_id: vals.academic_year_id,
        semester_id: vals.semester_id,
        year_of_study: vals.year_of_study,
        code: vals.code.trim().toUpperCase(),
        name: vals.name.trim(),
        subject_type: vals.subject_type,
        weekly_theory_hours: vals.weekly_theory_hours,
        weekly_practical_hours: vals.weekly_practical_hours,
        total_semester_hours: vals.total_semester_hours,
        credits: vals.credits,
        required_room_type: vals.required_room_type as RoomType,
        description: vals.description.trim() || null,
        is_active: vals.is_active,
        lab_configuration: isLabCapable
          ? {
              lab_duration_minutes: vals.lab_duration_minutes,
              consecutive_periods: vals.consecutive_periods,
              required_lab_type: vals.required_lab_type as RoomType,
              required_lab_capacity: vals.required_lab_capacity,
              batch_count: vals.batch_count,
              allow_combined_sections: vals.allow_combined_sections,
              min_combined_sections: vals.allow_combined_sections
                ? vals.min_combined_sections
                : null,
              max_combined_sections: vals.allow_combined_sections
                ? vals.max_combined_sections
                : null,
            }
          : null,
      }
      return editingSubject
        ? subjectService.update(editingSubject.id, payload)
        : subjectService.create(payload)
    },
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingSubject ? 'Subject updated' : 'Subject created',
        description: `${saved.code} — ${saved.name}`,
      })
      void queryClient.invalidateQueries({ queryKey: ['subjects'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDialogOpen(false)
      setEditingSubject(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to save subject',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => subjectService.remove(id),
    onSuccess: () => {
      showToast({ variant: 'success', title: 'Subject deleted' })
      void queryClient.invalidateQueries({ queryKey: ['subjects'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDeletingSubject(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Cannot delete subject',
        description: extractApiErrorMessage(err),
      })
      setDeletingSubject(null)
    },
  })

  const columns: DataTableColumn<SubjectItem>[] = [
    {
      key: 'code',
      header: 'Code',
      render: (s) => <span className="font-semibold text-[#142B4A]">{s.code}</span>,
    },
    {
      key: 'name',
      header: 'Subject',
      render: (s) => (
        <div>
          <p className="font-medium text-[#172033]">{s.name}</p>
          <p className="text-xs text-[#64748B]">
            {s.department_code} &middot; Year {s.year_of_study} &middot; {s.semester_name}
          </p>
        </div>
      ),
    },
    {
      key: 'type',
      header: 'Type',
      render: (s) => (
        <Badge
          variant={
            s.subject_type === 'THEORY'
              ? 'info'
              : s.subject_type === 'PRACTICAL'
                ? 'success'
                : 'navy'
          }
        >
          {s.subject_type}
        </Badge>
      ),
    },
    {
      key: 'hours',
      header: 'Hours / Credits',
      render: (s) => (
        <div className="text-xs text-[#475569]">
          <p className="font-semibold text-[#172033]">
            {s.total_weekly_hours} hrs/wk ({s.weekly_theory_hours}T +{' '}
            {s.weekly_practical_hours}P)
          </p>
          <p>
            {s.total_semester_hours} sem hrs &middot; {s.credits} credits
          </p>
        </div>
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
          <Link to={`/admin/subjects/${s.id}`}>
            <Button variant="ghost" size="sm">
              <Eye className="h-3.5 w-3.5" />
              Details
            </Button>
          </Link>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditingSubject(s)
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
            onClick={() => setDeletingSubject(s)}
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
        title="Theory & Lab Subject Management"
        description="Configure theory, practical, and integrated courses with lab duration and combined-section limits."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Subjects' }]}
        actions={
          <Button
            variant="primary"
            onClick={() => {
              setEditingSubject(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Subject
          </Button>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(
          search || departmentFilter || semesterFilter || yearFilter || typeFilter
        )}
        onReset={() => {
          setSearch('')
          setDepartmentFilter('')
          setSemesterFilter('')
          setYearFilter('')
          setTypeFilter('')
          setPage(1)
        }}
      >
        <SearchBar
          value={search}
          onChange={(v) => {
            setSearch(v)
            setPage(1)
          }}
          placeholder="Search code or name..."
        />
        <Select
          className="w-40"
          value={departmentFilter}
          onChange={(e) => {
            setDepartmentFilter(e.target.value)
            setPage(1)
          }}
        >
          <option value="">All Departments</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.code}
            </option>
          ))}
        </Select>
        <Select
          className="w-36"
          value={semesterFilter}
          onChange={(e) => {
            setSemesterFilter(e.target.value)
            setPage(1)
          }}
        >
          <option value="">All Semesters</option>
          {allSemesters.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
        <Select
          className="w-28"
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
        <Select
          className="w-36"
          value={typeFilter}
          onChange={(e) => {
            setTypeFilter(e.target.value as SubjectType | '')
            setPage(1)
          }}
        >
          <option value="">All Types</option>
          <option value="THEORY">Theory</option>
          <option value="PRACTICAL">Practical</option>
          <option value="INTEGRATED">Integrated</option>
        </Select>
      </FilterPanel>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        getRowKey={(row) => row.id}
        isLoading={isLoading}
        errorMessage={error ? extractApiErrorMessage(error) : null}
        onRetry={() => void refetch()}
        emptyTitle="No subjects configured"
        emptyDescription="Add theory, practical, or integrated subjects for your semesters."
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
          setEditingSubject(null)
        }}
        title={editingSubject ? `Edit Subject — ${editingSubject.code}` : 'Create Subject'}
        maxWidthClass="max-w-3xl"
      >
        <form
          onSubmit={handleSubmit((vals) => saveMutation.mutate(vals))}
          className="space-y-4"
        >
          <div className="grid gap-4 sm:grid-cols-4">
            <div className="space-y-1.5">
              <Label>Department</Label>
              <Select {...register('department_id')}>
                <option value="">Select dept</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Academic Year</Label>
              <Select
                {...register('academic_year_id', {
                  onChange: (e) => {
                    const yr = academicYears.find((y) => y.id === e.target.value)
                    setValue('semester_id', yr?.semesters[0]?.id ?? '')
                  },
                })}
              >
                <option value="">Select year</option>
                {academicYears.map((ay) => (
                  <option key={ay.id} value={ay.id}>
                    {ay.name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Semester</Label>
              <Select {...register('semester_id')}>
                <option value="">Select semester</option>
                {formSemesters.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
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
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label>Subject Code</Label>
              <Input placeholder="CS3501" {...register('code')} />
              {errors.code && <p className="text-xs text-[#DC2626]">{errors.code.message}</p>}
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label>Subject Name</Label>
              <Input placeholder="Artificial Intelligence" {...register('name')} />
              {errors.name && <p className="text-xs text-[#DC2626]">{errors.name.message}</p>}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-4">
            <div className="space-y-1.5">
              <Label>Subject Type</Label>
              <Select
                {...register('subject_type', {
                  onChange: (e) => {
                    const nextType = e.target.value as SubjectType
                    if (nextType === 'THEORY') {
                      setValue('weekly_practical_hours', 0)
                      setValue('required_room_type', 'CLASSROOM')
                    } else if (nextType === 'PRACTICAL') {
                      setValue('weekly_theory_hours', 0)
                      setValue('weekly_practical_hours', 4)
                      setValue('required_room_type', 'COMPUTER_LAB')
                    } else {
                      setValue('weekly_theory_hours', 3)
                      setValue('weekly_practical_hours', 2)
                      setValue('required_room_type', 'COMPUTER_LAB')
                    }
                  },
                })}
              >
                <option value="THEORY">Theory</option>
                <option value="PRACTICAL">Practical</option>
                <option value="INTEGRATED">Integrated</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Weekly Theory Hrs</Label>
              <Input
                type="number"
                min={0}
                max={30}
                {...register('weekly_theory_hours', { valueAsNumber: true })}
              />
              {errors.weekly_theory_hours && (
                <p className="text-xs text-[#DC2626]">{errors.weekly_theory_hours.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label>Weekly Practical Hrs</Label>
              <Input
                type="number"
                min={0}
                max={30}
                {...register('weekly_practical_hours', { valueAsNumber: true })}
              />
              {errors.weekly_practical_hours && (
                <p className="text-xs text-[#DC2626]">
                  {errors.weekly_practical_hours.message}
                </p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label>Required Room Type</Label>
              <Select {...register('required_room_type')}>
                <option value="CLASSROOM">Classroom</option>
                <option value="COMPUTER_LAB">Computer Lab</option>
                <option value="ELECTRONICS_LAB">Electronics Lab</option>
                <option value="OTHER_LAB">Other Lab</option>
              </Select>
              {errors.required_room_type && (
                <p className="text-xs text-[#DC2626]">{errors.required_room_type.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Total Semester Hours</Label>
              <Input
                type="number"
                min={1}
                max={500}
                {...register('total_semester_hours', { valueAsNumber: true })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Credits</Label>
              <Input
                type="number"
                step="0.5"
                min={0.5}
                max={20}
                {...register('credits', { valueAsNumber: true })}
              />
            </div>
          </div>

          {subjectType !== 'THEORY' && (
            <div className="space-y-3 rounded-xl border border-[#BFDBFE] bg-[#EFF6FF]/40 p-4">
              <p className="text-xs font-semibold text-[#142B4A]">
                Laboratory Session Requirements (Phase 3 Engine Ready)
              </p>
              <div className="grid gap-3 sm:grid-cols-4">
                <div className="space-y-1">
                  <Label>Duration (mins)</Label>
                  <Input
                    type="number"
                    min={30}
                    max={360}
                    {...register('lab_duration_minutes', { valueAsNumber: true })}
                  />
                </div>
                <div className="space-y-1">
                  <Label>Consecutive Periods</Label>
                  <Input
                    type="number"
                    min={1}
                    max={6}
                    {...register('consecutive_periods', { valueAsNumber: true })}
                  />
                </div>
                <div className="space-y-1">
                  <Label>Lab Type</Label>
                  <Select {...register('required_lab_type')}>
                    <option value="COMPUTER_LAB">Computer Lab</option>
                    <option value="ELECTRONICS_LAB">Electronics Lab</option>
                    <option value="OTHER_LAB">Other Lab</option>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label>Min Lab Capacity</Label>
                  <Input
                    type="number"
                    min={1}
                    max={500}
                    {...register('required_lab_capacity', { valueAsNumber: true })}
                  />
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div className="space-y-1">
                  <Label>Student Batches</Label>
                  <Input
                    type="number"
                    min={1}
                    max={10}
                    {...register('batch_count', { valueAsNumber: true })}
                  />
                </div>
                <div className="flex items-end pb-2 sm:col-span-2">
                  <label className="flex items-center gap-2 text-xs font-medium text-[#172033]">
                    <input
                      type="checkbox"
                      className="h-4 w-4"
                      {...register('allow_combined_sections')}
                    />
                    Allow multiple sections to share a combined lab session
                  </label>
                </div>
              </div>

              {allowCombined && (
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-1">
                    <Label>Min Combined Sections (at least 2)</Label>
                    <Input
                      type="number"
                      min={2}
                      max={10}
                      {...register('min_combined_sections', { valueAsNumber: true })}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>Max Combined Sections</Label>
                    <Input
                      type="number"
                      min={2}
                      max={10}
                      {...register('max_combined_sections', { valueAsNumber: true })}
                    />
                    {errors.max_combined_sections && (
                      <p className="text-xs text-[#DC2626]">
                        {errors.max_combined_sections.message}
                      </p>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="space-y-1.5">
            <Label>Description (optional)</Label>
            <Input placeholder="Syllabus overview..." {...register('description')} />
          </div>

          <label className="flex items-center gap-2 text-sm text-[#334155]">
            <input type="checkbox" className="h-4 w-4" {...register('is_active')} />
            Subject is active
          </label>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingSubject(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Saving...'
                : editingSubject
                  ? 'Save Changes'
                  : 'Create Subject'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deletingSubject)}
        onClose={() => setDeletingSubject(null)}
        onConfirm={() => deletingSubject && deleteMutation.mutate(deletingSubject.id)}
        title="Delete Subject"
        description={
          deletingSubject
            ? `Delete ${deletingSubject.code} — ${deletingSubject.name}? Deletion is blocked if staff eligibility mappings reference this subject.`
            : ''
        }
        confirmLabel="Delete"
        isLoading={deleteMutation.isPending}
      />
    </div>
  )
}
