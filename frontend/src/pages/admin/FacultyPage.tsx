import { useEffect, useMemo, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Edit2, Eye, FileSpreadsheet, Plus, Power, Trash2 } from 'lucide-react'
import { useFieldArray, useForm } from 'react-hook-form'
import { Link } from 'react-router-dom'
import { z } from 'zod'
import { BulkImportModal } from '@/components/admin/BulkImportModal'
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
import { departmentService } from '@/services/departmentService'
import { facultyService } from '@/services/facultyService'
import type { EmploymentStatus, FacultyListItem } from '@/types/api'

const qualificationSchema = z.object({
  qualification: z.string().min(2, 'Qualification is required').max(120),
  specialization: z.string().min(2, 'Specialisation is required').max(150),
  institution: z.string().max(200).optional(),
  year_of_passing: z.string().optional(),
  is_primary: z.boolean(),
})

const subjectSchema = z.object({
  subject_code: z.string().min(2, 'Subject code is required').max(30),
  subject_name: z.string().min(2, 'Subject name is required').max(150),
  semester_number: z.string().optional(),
})

const facultyFormSchema = z.object({
  staff_id: z.string().min(2, 'Staff ID is required').max(40),
  full_name: z.string().min(2, 'Full name is required').max(150),
  email: z.string().email('Enter a valid email address'),
  phone: z.string().min(6, 'Phone number is required').max(30),
  department_id: z.string().min(1, 'Department is required'),
  designation: z.string().min(2, 'Designation is required').max(100),
  employment_status: z.enum(['PERMANENT', 'CONTRACT', 'VISITING', 'ON_PROBATION']),
  max_weekly_workload: z.number().int().min(1).max(45),
  password: z.string().optional(),
  qualifications: z.array(qualificationSchema).min(1, 'At least one qualification is required'),
  subject_eligibilities: z.array(subjectSchema),
})

type FacultyFormValues = z.infer<typeof facultyFormSchema>

const EMPLOYMENT_LABELS: Record<EmploymentStatus, string> = {
  PERMANENT: 'Permanent',
  CONTRACT: 'Contract',
  VISITING: 'Visiting',
  ON_PROBATION: 'On Probation',
}

export function FacultyPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [search, setSearch] = useState('')
  const [departmentFilter, setDepartmentFilter] = useState('')
  const [employmentFilter, setEmploymentFilter] = useState<EmploymentStatus | ''>('')
  const [statusFilter, setStatusFilter] = useState<'' | 'true' | 'false'>('')
  const [page, setPage] = useState(1)
  const pageSize = 10

  const [dialogOpen, setDialogOpen] = useState(false)
  const [excelImportOpen, setExcelImportOpen] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [statusTarget, setStatusTarget] = useState<FacultyListItem | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<FacultyListItem | null>(null)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['faculty', search, departmentFilter, employmentFilter, statusFilter, page],
    queryFn: () =>
      facultyService.list({
        search,
        department_id: departmentFilter,
        employment_status: employmentFilter,
        is_active: statusFilter === '' ? '' : statusFilter === 'true',
        page,
        page_size: pageSize,
      }),
  })

  const { data: deptResp } = useQuery({
    queryKey: ['departments-all-active'],
    queryFn: () => departmentService.list({ is_active: true, page: 1, page_size: 100 }),
  })
  const departments = useMemo(() => deptResp?.items ?? [], [deptResp?.items])

  const { data: editingDetail } = useQuery({
    queryKey: ['faculty-detail', editingId],
    queryFn: () => facultyService.getById(editingId!),
    enabled: Boolean(editingId),
  })

  const {
    register,
    control,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<FacultyFormValues>({
    resolver: zodResolver(facultyFormSchema),
    defaultValues: {
      staff_id: '',
      full_name: '',
      email: '',
      phone: '',
      department_id: '',
      designation: '',
      employment_status: 'PERMANENT',
      max_weekly_workload: 18,
      password: '',
      qualifications: [
        {
          qualification: '',
          specialization: '',
          institution: '',
          year_of_passing: '',
          is_primary: true,
        },
      ],
      subject_eligibilities: [],
    },
  })

  const {
    fields: qualFields,
    append: appendQual,
    remove: removeQual,
  } = useFieldArray({ control, name: 'qualifications' })

  const {
    fields: subjFields,
    append: appendSubj,
    remove: removeSubj,
  } = useFieldArray({ control, name: 'subject_eligibilities' })

  useEffect(() => {
    if (!editingId) {
      reset({
        staff_id: '',
        full_name: '',
        email: '',
        phone: '',
        department_id: departments[0]?.id ?? '',
        designation: '',
        employment_status: 'PERMANENT',
        max_weekly_workload: 18,
        password: '',
        qualifications: [
          {
            qualification: '',
            specialization: '',
            institution: '',
            year_of_passing: '',
            is_primary: true,
          },
        ],
        subject_eligibilities: [],
      })
      return
    }

    if (!editingDetail) return

    reset({
      staff_id: editingDetail.staff_id,
      full_name: editingDetail.full_name,
      email: editingDetail.email,
      phone: editingDetail.phone,
      department_id: editingDetail.department_id,
      designation: editingDetail.designation,
      employment_status: editingDetail.employment_status,
      max_weekly_workload: editingDetail.max_weekly_workload,
      password: '',
      qualifications:
        editingDetail.qualifications.length > 0
          ? editingDetail.qualifications.map((q) => ({
              qualification: q.qualification,
              specialization: q.specialization,
              institution: q.institution || '',
              year_of_passing: q.year_of_passing ? String(q.year_of_passing) : '',
              is_primary: q.is_primary,
            }))
          : [
              {
                qualification: '',
                specialization: '',
                institution: '',
                year_of_passing: '',
                is_primary: true,
              },
            ],
      subject_eligibilities: editingDetail.subject_eligibilities.map((s) => ({
        subject_code: s.subject_code,
        subject_name: s.subject_name,
        semester_number: s.semester_number ? String(s.semester_number) : '',
      })),
    })
  }, [editingId, editingDetail, departments, reset])

  const saveMutation = useMutation({
    mutationFn: (values: FacultyFormValues) => {
      const normalizedQuals = values.qualifications.map((q, idx) => ({
        qualification: q.qualification.trim(),
        specialization: q.specialization.trim(),
        institution: q.institution?.trim() || null,
        year_of_passing: q.year_of_passing ? Number(q.year_of_passing) : null,
        is_primary: idx === 0 ? true : q.is_primary,
      }))
      const normalizedSubjs = values.subject_eligibilities.map((s) => ({
        subject_code: s.subject_code.trim().toUpperCase(),
        subject_name: s.subject_name.trim(),
        semester_number: s.semester_number ? Number(s.semester_number) : null,
      }))

      if (editingId) {
        return facultyService.update(editingId, {
          staff_id: values.staff_id.trim().toUpperCase(),
          full_name: values.full_name.trim(),
          email: values.email.trim(),
          phone: values.phone.trim(),
          department_id: values.department_id,
          designation: values.designation.trim(),
          employment_status: values.employment_status,
          max_weekly_workload: values.max_weekly_workload,
          qualifications: normalizedQuals,
          subject_eligibilities: normalizedSubjs,
        })
      }

      return facultyService.create({
        staff_id: values.staff_id.trim().toUpperCase(),
        full_name: values.full_name.trim(),
        email: values.email.trim(),
        phone: values.phone.trim(),
        department_id: values.department_id,
        designation: values.designation.trim(),
        employment_status: values.employment_status,
        max_weekly_workload: values.max_weekly_workload,
        password: values.password || '',
        is_active: true,
        qualifications: normalizedQuals,
        subject_eligibilities: normalizedSubjs,
      })
    },
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingId ? 'Faculty updated' : 'Faculty provisioned',
        description: `${saved.staff_id} — ${saved.full_name}`,
      })
      void queryClient.invalidateQueries({ queryKey: ['faculty'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDialogOpen(false)
      setEditingId(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to save faculty member',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: string; isActive: boolean }) =>
      facultyService.toggleStatus(id, isActive),
    onSuccess: (updated) => {
      showToast({
        variant: 'success',
        title: updated.is_active ? 'Account activated' : 'Account deactivated',
        description: `${updated.full_name} (${updated.staff_id}) is now ${
          updated.is_active ? 'active' : 'inactive'
        }.`,
      })
      void queryClient.invalidateQueries({ queryKey: ['faculty'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setStatusTarget(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Failed to update status',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => facultyService.remove(id),
    onSuccess: () => {
      showToast({ variant: 'success', title: 'Faculty deleted' })
      void queryClient.invalidateQueries({ queryKey: ['faculty'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDeleteTarget(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Cannot delete faculty',
        description: extractApiErrorMessage(err),
      })
      setDeleteTarget(null)
    },
  })

  const onSubmit = (values: FacultyFormValues) => {
    if (!editingId && (!values.password || values.password.length < 8)) {
      setError('password', {
        type: 'manual',
        message: 'Initial password must be at least 8 characters',
      })
      return
    }
    saveMutation.mutate(values)
  }

  const columns: DataTableColumn<FacultyListItem>[] = [
    {
      key: 'staff_id',
      header: 'Staff ID',
      render: (item) => (
        <span className="font-semibold text-[#142B4A]">{item.staff_id}</span>
      ),
    },
    {
      key: 'name',
      header: 'Faculty Member',
      render: (item) => (
        <div>
          <p className="font-medium text-[#172033]">{item.full_name}</p>
          <p className="text-xs text-[#64748B]">{item.email}</p>
        </div>
      ),
    },
    {
      key: 'department',
      header: 'Department & Role',
      render: (item) => (
        <div>
          <p className="text-sm font-medium text-[#172033]">{item.department_code}</p>
          <p className="text-xs text-[#64748B]">{item.designation}</p>
        </div>
      ),
    },
    {
      key: 'qualification',
      header: 'Qualification',
      render: (item) => (
        <div>
          <p className="text-sm text-[#172033]">{item.primary_qualification || '—'}</p>
          <p className="text-xs text-[#64748B]">{item.primary_specialization || '—'}</p>
        </div>
      ),
    },
    {
      key: 'workload',
      header: 'Workload / Status',
      render: (item) => (
        <div className="space-y-1">
          <p className="text-xs font-medium text-[#334155]">
            Max {item.max_weekly_workload} hrs/wk &middot; {item.subject_count} subj
          </p>
          <Badge variant="info">{EMPLOYMENT_LABELS[item.employment_status]}</Badge>
        </div>
      ),
    },
    {
      key: 'account_status',
      header: 'Account',
      render: (item) => <StatusBadge active={item.is_active} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      className: 'text-right',
      render: (item) => (
        <div className="flex justify-end gap-1">
          <Link to={`/admin/faculty/${item.id}`}>
            <Button variant="ghost" size="sm">
              <Eye className="h-3.5 w-3.5" />
              Profile
            </Button>
          </Link>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditingId(item.id)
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
              item.is_active
                ? 'text-[#D97706] hover:bg-[#FFFBEB]'
                : 'text-[#16A34A] hover:bg-[#F0FDF4]'
            }
            onClick={() => setStatusTarget(item)}
          >
            <Power className="h-3.5 w-3.5" />
            {item.is_active ? 'Deactivate' : 'Activate'}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-[#DC2626] hover:bg-[#FEF2F2]"
            onClick={() => setDeleteTarget(item)}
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
        title="Faculty Management"
        description="Provision faculty accounts, manage qualifications, subject eligibility, and workload limits."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Faculty' }]}
        actions={
          <>
            <Button variant="outline" onClick={() => setExcelImportOpen(true)}>
              <FileSpreadsheet className="h-4 w-4" />
              Import from Excel
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                setEditingId(null)
                setDialogOpen(true)
              }}
            >
              <Plus className="h-4 w-4" />
              Add Faculty
            </Button>
          </>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(
          search || departmentFilter || employmentFilter || statusFilter
        )}
        onReset={() => {
          setSearch('')
          setDepartmentFilter('')
          setEmploymentFilter('')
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
          placeholder="Search name, staff ID, email..."
        />
        <Select
          className="w-44"
          value={departmentFilter}
          onChange={(e) => {
            setDepartmentFilter(e.target.value)
            setPage(1)
          }}
          aria-label="Filter by department"
        >
          <option value="">All Departments</option>
          {departments.map((dept) => (
            <option key={dept.id} value={dept.id}>
              {dept.code} — {dept.name}
            </option>
          ))}
        </Select>
        <Select
          className="w-40"
          value={employmentFilter}
          onChange={(e) => {
            setEmploymentFilter(e.target.value as EmploymentStatus | '')
            setPage(1)
          }}
          aria-label="Filter by employment status"
        >
          <option value="">All Employment</option>
          <option value="PERMANENT">Permanent</option>
          <option value="CONTRACT">Contract</option>
          <option value="VISITING">Visiting</option>
          <option value="ON_PROBATION">On Probation</option>
        </Select>
        <Select
          className="w-36"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as '' | 'true' | 'false')
            setPage(1)
          }}
          aria-label="Filter by account status"
        >
          <option value="">All Accounts</option>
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
        emptyTitle="No faculty members found"
        emptyDescription="Provision your first faculty member or adjust your active filters."
        emptyAction={
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              setEditingId(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Faculty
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
          setEditingId(null)
        }}
        title={
          editingId
            ? `Edit Faculty — ${editingDetail?.staff_id || ''}`
            : 'Provision Faculty Member'
        }
        description="Creates both the staff profile and faculty portal login credentials."
        maxWidthClass="max-w-3xl"
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="fac-staff-id">Staff ID</Label>
              <Input id="fac-staff-id" placeholder="FAC-101" {...register('staff_id')} />
              {errors.staff_id && (
                <p className="text-xs text-[#DC2626]">{errors.staff_id.message}</p>
              )}
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="fac-name">Full Name</Label>
              <Input id="fac-name" placeholder="Dr. Kavitha Rao" {...register('full_name')} />
              {errors.full_name && (
                <p className="text-xs text-[#DC2626]">{errors.full_name.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="fac-email">Institutional Email</Label>
              <Input id="fac-email" type="email" {...register('email')} />
              {errors.email && (
                <p className="text-xs text-[#DC2626]">{errors.email.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="fac-phone">Phone Number</Label>
              <Input id="fac-phone" placeholder="+91-9876543210" {...register('phone')} />
              {errors.phone && (
                <p className="text-xs text-[#DC2626]">{errors.phone.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1.5 lg:col-span-2">
              <Label htmlFor="fac-dept">Department</Label>
              <Select id="fac-dept" {...register('department_id')}>
                <option value="">Select department</option>
                {departments.map((dept) => (
                  <option key={dept.id} value={dept.id}>
                    {dept.code} — {dept.name}
                  </option>
                ))}
              </Select>
              {errors.department_id && (
                <p className="text-xs text-[#DC2626]">{errors.department_id.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="fac-designation">Designation</Label>
              <Input
                id="fac-designation"
                placeholder="Assistant Professor"
                {...register('designation')}
              />
              {errors.designation && (
                <p className="text-xs text-[#DC2626]">{errors.designation.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="fac-workload">Max Weekly Hours</Label>
              <Input
                id="fac-workload"
                type="number"
                min={1}
                max={45}
                {...register('max_weekly_workload', { valueAsNumber: true })}
              />
              {errors.max_weekly_workload && (
                <p className="text-xs text-[#DC2626]">
                  {errors.max_weekly_workload.message}
                </p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="fac-emp-status">Employment Status</Label>
              <Select id="fac-emp-status" {...register('employment_status')}>
                <option value="PERMANENT">Permanent</option>
                <option value="CONTRACT">Contract</option>
                <option value="VISITING">Visiting</option>
                <option value="ON_PROBATION">On Probation</option>
              </Select>
            </div>
            {!editingId && (
              <div className="space-y-1.5">
                <Label htmlFor="fac-password">Initial Account Password</Label>
                <Input
                  id="fac-password"
                  type="password"
                  placeholder="Min 8 characters"
                  {...register('password')}
                />
                {errors.password && (
                  <p className="text-xs text-[#DC2626]">{errors.password.message}</p>
                )}
              </div>
            )}
          </div>

          {/* Qualifications */}
          <div className="space-y-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-[#172033]">
                  Educational Qualifications & Specialisation
                </p>
                <p className="text-[11px] text-[#64748B]">
                  First entry is treated as the primary academic qualification.
                </p>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  appendQual({
                    qualification: '',
                    specialization: '',
                    institution: '',
                    year_of_passing: '',
                    is_primary: false,
                  })
                }
              >
                <Plus className="h-3.5 w-3.5" />
                Add Qualification
              </Button>
            </div>

            {qualFields.map((field, index) => (
              <div
                key={field.id}
                className="grid gap-3 rounded-lg border border-[#E2E8F0] bg-white p-3 sm:grid-cols-12"
              >
                <div className="space-y-1 sm:col-span-3">
                  <Label>Qualification</Label>
                  <Input
                    placeholder="Ph.D. / M.Tech"
                    {...register(`qualifications.${index}.qualification`)}
                  />
                </div>
                <div className="space-y-1 sm:col-span-4">
                  <Label>Specialisation</Label>
                  <Input
                    placeholder="Data Science"
                    {...register(`qualifications.${index}.specialization`)}
                  />
                </div>
                <div className="space-y-1 sm:col-span-3">
                  <Label>Institution</Label>
                  <Input
                    placeholder="Optional"
                    {...register(`qualifications.${index}.institution`)}
                  />
                </div>
                <div className="flex items-end gap-1 sm:col-span-2">
                  <div className="flex-1 space-y-1">
                    <Label>Year</Label>
                    <Input
                      type="number"
                      placeholder="2020"
                      {...register(`qualifications.${index}.year_of_passing`)}
                    />
                  </div>
                  {qualFields.length > 1 && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      onClick={() => removeQual(index)}
                      aria-label="Remove qualification"
                    >
                      <Trash2 className="h-4 w-4 text-[#DC2626]" />
                    </Button>
                  )}
                </div>
              </div>
            ))}
            {errors.qualifications && (
              <p className="text-xs text-[#DC2626]">
                Please complete all required qualification and specialisation fields.
              </p>
            )}
          </div>

          {/* Subject Eligibilities */}
          <div className="space-y-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-[#172033]">
                  Subject Eligibility
                </p>
                <p className="text-[11px] text-[#64748B]">
                  Subjects this faculty member is qualified to teach.
                </p>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  appendSubj({
                    subject_code: '',
                    subject_name: '',
                    semester_number: '',
                  })
                }
              >
                <Plus className="h-3.5 w-3.5" />
                Add Subject
              </Button>
            </div>

            {subjFields.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No subjects added yet. Click &ldquo;Add Subject&rdquo; to assign eligible subjects.
              </p>
            ) : (
              subjFields.map((field, index) => (
                <div
                  key={field.id}
                  className="grid gap-3 rounded-lg border border-[#E2E8F0] bg-white p-3 sm:grid-cols-12"
                >
                  <div className="space-y-1 sm:col-span-3">
                    <Label>Subject Code</Label>
                    <Input
                      placeholder="CS301"
                      {...register(`subject_eligibilities.${index}.subject_code`)}
                    />
                  </div>
                  <div className="space-y-1 sm:col-span-6">
                    <Label>Subject Name</Label>
                    <Input
                      placeholder="Operating Systems"
                      {...register(`subject_eligibilities.${index}.subject_name`)}
                    />
                  </div>
                  <div className="flex items-end gap-1 sm:col-span-3">
                    <div className="flex-1 space-y-1">
                      <Label>Semester</Label>
                      <Input
                        type="number"
                        min={1}
                        max={12}
                        placeholder="3"
                        {...register(`subject_eligibilities.${index}.semester_number`)}
                      />
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      onClick={() => removeSubj(index)}
                      aria-label="Remove subject"
                    >
                      <Trash2 className="h-4 w-4 text-[#DC2626]" />
                    </Button>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingId(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Saving...'
                : editingId
                  ? 'Save Changes'
                  : 'Create Faculty'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(statusTarget)}
        onClose={() => setStatusTarget(null)}
        onConfirm={() =>
          statusTarget &&
          statusMutation.mutate({
            id: statusTarget.id,
            isActive: !statusTarget.is_active,
          })
        }
        title={
          statusTarget?.is_active ? 'Deactivate Faculty Account' : 'Activate Faculty Account'
        }
        description={
          statusTarget?.is_active
            ? `Deactivating ${statusTarget.full_name} (${statusTarget.staff_id}) immediately prevents them from signing in.`
            : `Reactivating ${statusTarget?.full_name} (${statusTarget?.staff_id}) restores their portal access.`
        }
        confirmLabel={statusTarget?.is_active ? 'Deactivate Account' : 'Activate Account'}
        variant={statusTarget?.is_active ? 'destructive' : 'primary'}
        isLoading={statusMutation.isPending}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        title="Delete Faculty Profile"
        description={
          deleteTarget
            ? `Permanently delete ${deleteTarget.full_name} (${deleteTarget.staff_id})? Faculty with timetable, leave, substitution, or report history cannot be deleted and should be deactivated instead.`
            : ''
        }
        confirmLabel="Delete"
        isLoading={deleteMutation.isPending}
      />

      <BulkImportModal
        open={excelImportOpen}
        onClose={() => setExcelImportOpen(false)}
        defaultImportType="faculty"
      />
    </div>
  )
}
