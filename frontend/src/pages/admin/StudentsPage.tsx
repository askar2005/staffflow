import { useEffect, useMemo, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Download,
  Edit2,
  Eye,
  FileSpreadsheet,
  Plus,
  Power,
  Trash2,
  Upload,
} from 'lucide-react'
import { useForm, useWatch } from 'react-hook-form'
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
import { academicYearService } from '@/services/academicYearService'
import { extractApiErrorMessage } from '@/services/api'
import { departmentService } from '@/services/departmentService'
import { studentService } from '@/services/studentService'
import type { StudentCsvImportResponse, StudentListItem } from '@/types/api'

const studentFormSchema = z.object({
  register_number: z.string().min(3, 'Register number is required').max(40),
  full_name: z.string().min(2, 'Full name is required').max(150),
  email: z.string().email('Enter a valid email address'),
  phone: z.string().min(6, 'Phone number is required').max(30),
  department_id: z.string().min(1, 'Department is required'),
  academic_year_id: z.string().min(1, 'Academic year is required'),
  semester_id: z.string().min(1, 'Semester is required'),
  current_year: z.number().int().min(1).max(6),
  section: z.string().min(1, 'Section is required').max(10),
  admission_year: z.number().int().min(2000).max(2100),
  password: z.string().optional(),
})

type StudentFormValues = z.infer<typeof studentFormSchema>

const SAMPLE_CSV = [
  'register_number,full_name,email,phone,department_code,academic_year,semester_number,current_year,section,admission_year',
  '26CSE001,Ananya Krishnan,ananya.k@university.edu,+91-9876500101,CSE,2026-2027,1,1,A,2026',
  '26CSE002,Rohan Deshmukh,rohan.d@university.edu,+91-9876500102,CSE,2026-2027,1,1,A,2026',
].join('\n')

export function StudentsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [search, setSearch] = useState('')
  const [departmentFilter, setDepartmentFilter] = useState('')
  const [academicYearFilter, setAcademicYearFilter] = useState('')
  const [currentYearFilter, setCurrentYearFilter] = useState('')
  const [sectionFilter, setSectionFilter] = useState('')
  const [batchFilter, setBatchFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState<'' | 'true' | 'false'>('')
  const [page, setPage] = useState(1)
  const pageSize = 10

  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingStudent, setEditingStudent] = useState<StudentListItem | null>(null)
  const [statusTarget, setStatusTarget] = useState<StudentListItem | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<StudentListItem | null>(null)

  const [csvOpen, setCsvOpen] = useState(false)
  const [excelImportOpen, setExcelImportOpen] = useState(false)
  const [csvText, setCsvText] = useState('')
  const [csvFileName, setCsvFileName] = useState('')
  const [csvDefaultPassword, setCsvDefaultPassword] = useState('')
  const [csvSkipInvalid, setCsvSkipInvalid] = useState(false)
  const [csvResult, setCsvResult] = useState<StudentCsvImportResponse | null>(null)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: [
      'students',
      search,
      departmentFilter,
      academicYearFilter,
      currentYearFilter,
      sectionFilter,
      batchFilter,
      statusFilter,
      page,
    ],
    queryFn: () =>
      studentService.list({
        search,
        department_id: departmentFilter,
        academic_year_id: academicYearFilter,
        current_year: currentYearFilter ? Number(currentYearFilter) : '',
        section: sectionFilter,
        batch_academic_year: batchFilter,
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

  const { data: academicYears = [] } = useQuery({
    queryKey: ['academic-years'],
    queryFn: () => academicYearService.list(),
  })

  const activeAcademicYear = useMemo(
    () => academicYears.find((y) => y.is_active) ?? academicYears[0],
    [academicYears]
  )

  const {
    register,
    control,
    handleSubmit,
    reset,
    setValue,
    setError,
    formState: { errors },
  } = useForm<StudentFormValues>({
    resolver: zodResolver(studentFormSchema),
    defaultValues: {
      register_number: '',
      full_name: '',
      email: '',
      phone: '',
      department_id: '',
      academic_year_id: '',
      semester_id: '',
      current_year: 1,
      section: 'A',
      admission_year: new Date().getFullYear(),
      password: '',
    },
  })

  const selectedAcademicYearId = useWatch({ control, name: 'academic_year_id' })
  const availableSemesters = useMemo(() => {
    const year = academicYears.find((y) => y.id === selectedAcademicYearId)
    return year?.semesters ?? []
  }, [academicYears, selectedAcademicYearId])

  useEffect(() => {
    if (editingStudent) {
      reset({
        register_number: editingStudent.register_number,
        full_name: editingStudent.full_name,
        email: editingStudent.email,
        phone: editingStudent.phone,
        department_id: editingStudent.department_id,
        academic_year_id: editingStudent.academic_year_id,
        semester_id: editingStudent.semester_id,
        current_year: editingStudent.current_year,
        section: editingStudent.section,
        admission_year: editingStudent.admission_year,
        password: '',
      })
    } else {
      reset({
        register_number: '',
        full_name: '',
        email: '',
        phone: '',
        department_id: departments[0]?.id ?? '',
        academic_year_id: activeAcademicYear?.id ?? '',
        semester_id: activeAcademicYear?.semesters[0]?.id ?? '',
        current_year: 1,
        section: 'A',
        admission_year: new Date().getFullYear(),
        password: '',
      })
    }
  }, [editingStudent, departments, activeAcademicYear, reset])

  const saveMutation = useMutation({
    mutationFn: (values: StudentFormValues) => {
      const base = {
        register_number: values.register_number.trim().toUpperCase(),
        full_name: values.full_name.trim(),
        email: values.email.trim(),
        phone: values.phone.trim(),
        department_id: values.department_id,
        academic_year_id: values.academic_year_id,
        semester_id: values.semester_id,
        current_year: values.current_year,
        section: values.section.trim().toUpperCase(),
        admission_year: values.admission_year,
      }
      if (editingStudent) {
        return studentService.update(editingStudent.id, base)
      }
      return studentService.create({
        ...base,
        password: values.password || '',
        is_active: true,
      })
    },
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingStudent ? 'Student updated' : 'Student enrolled',
        description: `${saved.register_number} — ${saved.full_name}`,
      })
      void queryClient.invalidateQueries({ queryKey: ['students'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDialogOpen(false)
      setEditingStudent(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to save student',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: string; isActive: boolean }) =>
      studentService.toggleStatus(id, isActive),
    onSuccess: (updated) => {
      showToast({
        variant: 'success',
        title: updated.is_active ? 'Account activated' : 'Account deactivated',
        description: `${updated.full_name} (${updated.register_number}) is now ${
          updated.is_active ? 'active' : 'inactive'
        }.`,
      })
      void queryClient.invalidateQueries({ queryKey: ['students'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setStatusTarget(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Status update failed',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const csvMutation = useMutation({
    mutationFn: () =>
      studentService.importCsv({
        csv_content: csvText,
        default_password: csvDefaultPassword.trim() || undefined,
        skip_invalid: csvSkipInvalid,
      }),
    onSuccess: (result) => {
      setCsvResult(result)
      if (result.imported_count > 0) {
        showToast({
          variant: result.failed_count > 0 ? 'warning' : 'success',
          title: `Imported ${result.imported_count} student(s)`,
          description:
            result.failed_count > 0
              ? `${result.failed_count} row(s) skipped due to duplicate or invalid data.`
              : 'All rows imported successfully.',
        })
        void queryClient.invalidateQueries({ queryKey: ['students'] })
        void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      } else {
        showToast({
          variant: 'warning',
          title: 'Import blocked due to validation errors',
          description: `${result.failed_count} row(s) require attention.`,
        })
      }
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'CSV import failed',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => studentService.remove(id),
    onSuccess: () => {
      showToast({ variant: 'success', title: 'Student deleted' })
      void queryClient.invalidateQueries({ queryKey: ['students'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDeleteTarget(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Cannot delete student',
        description: extractApiErrorMessage(err),
      })
      setDeleteTarget(null)
    },
  })

  const onSubmit = (values: StudentFormValues) => {
    if (!editingStudent && (!values.password || values.password.length < 8)) {
      setError('password', {
        type: 'manual',
        message: 'Initial password must be at least 8 characters',
      })
      return
    }
    saveMutation.mutate(values)
  }

  const handleDownloadSampleCsv = () => {
    const blob = new Blob([SAMPLE_CSV], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'staffflow_students_template.csv'
    link.click()
    URL.revokeObjectURL(url)
  }

  const columns: DataTableColumn<StudentListItem>[] = [
    {
      key: 'register_number',
      header: 'Register No.',
      render: (s) => (
        <span className="font-semibold text-[#142B4A]">{s.register_number}</span>
      ),
    },
    {
      key: 'name',
      header: 'Student',
      render: (s) => (
        <div>
          <p className="font-medium text-[#172033]">{s.full_name}</p>
          <p className="text-xs text-[#64748B]">{s.email}</p>
        </div>
      ),
    },
    {
      key: 'department',
      header: 'Department',
      render: (s) => (
        <div>
          <p className="text-sm font-medium text-[#172033]">{s.department_code}</p>
          <p className="text-xs text-[#64748B]">Batch {s.batch_academic_year}</p>
        </div>
      ),
    },
    {
      key: 'academic',
      header: 'Academic Standing',
      render: (s) => (
        <div>
          <p className="text-xs font-medium text-[#172033]">
            Year {s.current_year} &middot; {s.semester_name} &middot; Sec {s.section}
          </p>
          <p className="text-xs text-[#64748B]">{s.academic_year_name}</p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Account',
      render: (s) => <StatusBadge active={s.is_active} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      className: 'text-right',
      render: (s) => (
        <div className="flex justify-end gap-1">
          <Link to={`/admin/students/${s.id}`}>
            <Button variant="ghost" size="sm">
              <Eye className="h-3.5 w-3.5" />
              Profile
            </Button>
          </Link>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setEditingStudent(s)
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
              s.is_active
                ? 'text-[#D97706] hover:bg-[#FFFBEB]'
                : 'text-[#16A34A] hover:bg-[#F0FDF4]'
            }
            onClick={() => setStatusTarget(s)}
          >
            <Power className="h-3.5 w-3.5" />
            {s.is_active ? 'Deactivate' : 'Activate'}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-[#DC2626] hover:bg-[#FEF2F2]"
            onClick={() => setDeleteTarget(s)}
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
        title="Student Management"
        description="Enroll students individually or in bulk via CSV with duplicate register number detection."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Students' }]}
        actions={
          <>
            <Button
              variant="outline"
              onClick={() => {
                setCsvResult(null)
                setCsvText('')
                setCsvFileName('')
                setCsvOpen(true)
              }}
            >
              <Upload className="h-4 w-4" />
              Bulk Import CSV
            </Button>
            <Button variant="outline" onClick={() => setExcelImportOpen(true)}>
              <FileSpreadsheet className="h-4 w-4" />
              Import from Excel
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                setEditingStudent(null)
                setDialogOpen(true)
              }}
            >
              <Plus className="h-4 w-4" />
              Add Student
            </Button>
          </>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(
          search ||
            departmentFilter ||
            academicYearFilter ||
            currentYearFilter ||
            sectionFilter ||
            batchFilter ||
            statusFilter
        )}
        onReset={() => {
          setSearch('')
          setDepartmentFilter('')
          setAcademicYearFilter('')
          setCurrentYearFilter('')
          setSectionFilter('')
          setBatchFilter('')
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
          placeholder="Search register no., name, email..."
        />
        <Select
          className="w-40"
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
          className="w-36"
          value={academicYearFilter}
          onChange={(e) => {
            setAcademicYearFilter(e.target.value)
            setPage(1)
          }}
          aria-label="Filter by academic year"
        >
          <option value="">All Sessions</option>
          {academicYears.map((ay) => (
            <option key={ay.id} value={ay.id}>
              {ay.name}
            </option>
          ))}
        </Select>
        <Input
          className="w-28"
          placeholder="Batch (e.g. 2024-2028)"
          value={batchFilter}
          onChange={(e) => {
            setBatchFilter(e.target.value)
            setPage(1)
          }}
          aria-label="Filter by batch"
        />
        <Select
          className="w-28"
          value={currentYearFilter}
          onChange={(e) => {
            setCurrentYearFilter(e.target.value)
            setPage(1)
          }}
          aria-label="Filter by year"
        >
          <option value="">All Years</option>
          {[1, 2, 3, 4].map((yr) => (
            <option key={yr} value={yr}>
              Year {yr}
            </option>
          ))}
        </Select>
        <Input
          className="w-24"
          placeholder="Section"
          value={sectionFilter}
          onChange={(e) => {
            setSectionFilter(e.target.value)
            setPage(1)
          }}
          aria-label="Filter by section"
        />
        <Select
          className="w-36"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as '' | 'true' | 'false')
            setPage(1)
          }}
          aria-label="Filter by status"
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
        emptyTitle="No students found"
        emptyDescription="Add a student or import a CSV roster to populate this directory."
        emptyAction={
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              setEditingStudent(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Student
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

      {/* Add / Edit Student Dialog */}
      <Dialog
        open={dialogOpen}
        onClose={() => {
          setDialogOpen(false)
          setEditingStudent(null)
        }}
        title={
          editingStudent
            ? `Edit Student — ${editingStudent.register_number}`
            : 'Enroll Student'
        }
        description="Creates both the student academic record and portal login account."
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="stu-reg">Register Number</Label>
              <Input id="stu-reg" placeholder="26CSE001" {...register('register_number')} />
              {errors.register_number && (
                <p className="text-xs text-[#DC2626]">{errors.register_number.message}</p>
              )}
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="stu-name">Full Name</Label>
              <Input id="stu-name" placeholder="Ananya Krishnan" {...register('full_name')} />
              {errors.full_name && (
                <p className="text-xs text-[#DC2626]">{errors.full_name.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="stu-email">Institutional Email</Label>
              <Input id="stu-email" type="email" {...register('email')} />
              {errors.email && (
                <p className="text-xs text-[#DC2626]">{errors.email.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="stu-phone">Phone Number</Label>
              <Input id="stu-phone" placeholder="+91-9876543210" {...register('phone')} />
              {errors.phone && (
                <p className="text-xs text-[#DC2626]">{errors.phone.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="stu-dept">Department</Label>
              <Select id="stu-dept" {...register('department_id')}>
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
              <Label htmlFor="stu-ay">Academic Year</Label>
              <Select
                id="stu-ay"
                {...register('academic_year_id', {
                  onChange: (e) => {
                    const nextYear = academicYears.find((y) => y.id === e.target.value)
                    setValue('semester_id', nextYear?.semesters[0]?.id ?? '')
                  },
                })}
              >
                <option value="">Select session</option>
                {academicYears.map((ay) => (
                  <option key={ay.id} value={ay.id}>
                    {ay.name}
                  </option>
                ))}
              </Select>
              {errors.academic_year_id && (
                <p className="text-xs text-[#DC2626]">{errors.academic_year_id.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="stu-sem">Semester</Label>
              <Select id="stu-sem" {...register('semester_id')}>
                <option value="">Select semester</option>
                {availableSemesters.map((sem) => (
                  <option key={sem.id} value={sem.id}>
                    {sem.name}
                  </option>
                ))}
              </Select>
              {errors.semester_id && (
                <p className="text-xs text-[#DC2626]">{errors.semester_id.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="stu-curr-yr">Current Year</Label>
              <Input
                id="stu-curr-yr"
                type="number"
                min={1}
                max={6}
                {...register('current_year', { valueAsNumber: true })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="stu-section">Section</Label>
              <Input id="stu-section" placeholder="A" {...register('section')} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="stu-adm">Admission Year</Label>
              <Input
                id="stu-adm"
                type="number"
                min={2000}
                max={2100}
                {...register('admission_year', { valueAsNumber: true })}
              />
            </div>
          </div>

          {!editingStudent && (
            <div className="space-y-1.5">
              <Label htmlFor="stu-password">Initial Account Password</Label>
              <Input
                id="stu-password"
                type="password"
                placeholder="Min 8 characters"
                {...register('password')}
              />
              {errors.password && (
                <p className="text-xs text-[#DC2626]">{errors.password.message}</p>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingStudent(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending
                ? 'Saving...'
                : editingStudent
                  ? 'Save Changes'
                  : 'Enroll Student'}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* CSV Bulk Import Dialog */}
      <Dialog
        open={csvOpen}
        onClose={() => setCsvOpen(false)}
        title="Bulk Import Students via CSV"
        description="Detects duplicate register numbers and invalid academic references before committing."
        maxWidthClass="max-w-2xl"
      >
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5">
            <div className="flex items-center gap-2.5">
              <FileSpreadsheet className="h-5 w-5 text-[#2563EB]" />
              <div>
                <p className="text-xs font-semibold text-[#172033]">
                  Required CSV Columns
                </p>
                <p className="text-[11px] text-[#64748B]">
                  register_number, full_name, email, phone, department_code, academic_year,
                  semester_number, current_year, section, admission_year
                </p>
              </div>
            </div>
            <Button variant="outline" size="sm" onClick={handleDownloadSampleCsv}>
              <Download className="h-3.5 w-3.5" />
              Sample Template
            </Button>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="csv-file">Select CSV File</Label>
            <Input
              id="csv-file"
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => {
                const file = e.target.files?.[0]
                if (!file) return
                setCsvFileName(file.name)
                setCsvResult(null)
                void file.text().then((text) => setCsvText(text))
              }}
            />
            {csvFileName && (
              <p className="text-xs text-[#64748B]">Loaded file: {csvFileName}</p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="csv-default-pwd">
              Default Initial Password (used if CSV has no &ldquo;password&rdquo; column)
            </Label>
            <Input
              id="csv-default-pwd"
              type="password"
              placeholder="Min 8 characters"
              value={csvDefaultPassword}
              onChange={(e) => setCsvDefaultPassword(e.target.value)}
            />
          </div>

          <label className="flex items-center gap-2 text-xs text-[#334155]">
            <input
              type="checkbox"
              checked={csvSkipInvalid}
              onChange={(e) => setCsvSkipInvalid(e.target.checked)}
              className="h-4 w-4 rounded border-[#CBD5E1] text-[#2563EB]"
            />
            Import valid rows and skip duplicate/invalid rows (uncheck for strict all-or-nothing import)
          </label>

          {csvResult && (
            <div className="space-y-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="info">Total Rows: {csvResult.total_rows}</Badge>
                <Badge variant="success">Imported: {csvResult.imported_count}</Badge>
                <Badge variant={csvResult.failed_count > 0 ? 'error' : 'neutral'}>
                  Failed / Duplicates: {csvResult.failed_count}
                </Badge>
              </div>
              {csvResult.errors.length > 0 && (
                <div className="max-h-44 overflow-y-auto rounded-lg border border-[#FECACA] bg-white p-2.5 text-xs">
                  <ul className="space-y-1.5">
                    {csvResult.errors.map((err, idx) => (
                      <li key={idx} className="text-[#991B1B]">
                        <span className="font-semibold">Row {err.row_number}</span>
                        {err.register_number ? ` (${err.register_number})` : ''}: {err.reason}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2.5 pt-2">
            <Button variant="outline" onClick={() => setCsvOpen(false)}>
              Close
            </Button>
            <Button
              variant="primary"
              disabled={!csvText.trim() || csvMutation.isPending}
              onClick={() => csvMutation.mutate()}
            >
              <Upload className="h-4 w-4" />
              {csvMutation.isPending ? 'Importing...' : 'Run CSV Import'}
            </Button>
          </div>
        </div>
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
          statusTarget?.is_active ? 'Deactivate Student Account' : 'Activate Student Account'
        }
        description={
          statusTarget?.is_active
            ? `Deactivating ${statusTarget.full_name} (${statusTarget.register_number}) immediately blocks student portal login.`
            : `Reactivating ${statusTarget?.full_name} (${statusTarget?.register_number}) restores student portal login.`
        }
        confirmLabel={statusTarget?.is_active ? 'Deactivate Account' : 'Activate Account'}
        variant={statusTarget?.is_active ? 'destructive' : 'primary'}
        isLoading={statusMutation.isPending}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        title="Delete Student Profile"
        description={
          deleteTarget
            ? `Permanently delete ${deleteTarget.full_name} (${deleteTarget.register_number})? Students with submitted class reports cannot be deleted and should be deactivated instead.`
            : ''
        }
        confirmLabel="Delete"
        isLoading={deleteMutation.isPending}
      />

      <BulkImportModal
        open={excelImportOpen}
        onClose={() => setExcelImportOpen(false)}
        defaultImportType="students"
      />
    </div>
  )
}
