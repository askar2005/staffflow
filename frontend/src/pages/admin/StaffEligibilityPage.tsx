import { useEffect, useMemo, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Edit2, Plus, ShieldAlert, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { FilterPanel } from '@/components/common/FilterPanel'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchBar } from '@/components/common/SearchBar'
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
import { staffConfigService } from '@/services/staffConfigService'
import { subjectService } from '@/services/subjectService'
import type { EligibilityStatus, StaffEligibilityItem } from '@/types/api'

const eligibilityCreateSchema = z.object({
  staff_id: z.string().min(1, 'Faculty member is required'),
  subject_id: z.string().min(1, 'Subject is required'),
  eligibility_status: z.enum(['ELIGIBLE', 'PROVISIONAL', 'REVOKED']),
  qualification_basis: z.string().max(200),
  hod_verified: z.boolean(),
})

const eligibilityEditSchema = z.object({
  eligibility_status: z.enum(['ELIGIBLE', 'PROVISIONAL', 'REVOKED']),
  qualification_basis: z.string().max(200),
  hod_verified: z.boolean(),
})

type EligibilityCreateValues = z.infer<typeof eligibilityCreateSchema>
type EligibilityEditValues = z.infer<typeof eligibilityEditSchema>

export function StaffEligibilityPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [search, setSearch] = useState('')
  const [departmentFilter, setDepartmentFilter] = useState('')
  const [verifiedFilter, setVerifiedFilter] = useState<'' | 'true' | 'false'>('')
  const [page, setPage] = useState(1)
  const pageSize = 15

  const [createOpen, setCreateOpen] = useState(false)
  const [editingItem, setEditingItem] = useState<StaffEligibilityItem | null>(null)
  const [deletingItem, setDeletingItem] = useState<StaffEligibilityItem | null>(null)

  const { data: deptResp } = useQuery({
    queryKey: ['departments-all-active'],
    queryFn: () => departmentService.list({ is_active: true, page: 1, page_size: 100 }),
  })
  const departments = useMemo(() => deptResp?.items ?? [], [deptResp?.items])

  const { data: facultyResp } = useQuery({
    queryKey: ['faculty-active-list'],
    queryFn: () => facultyService.list({ is_active: true, page: 1, page_size: 100 }),
  })
  const activeStaff = useMemo(() => facultyResp?.items ?? [], [facultyResp?.items])

  const { data: subjectResp } = useQuery({
    queryKey: ['subjects-active-list'],
    queryFn: () => subjectService.list({ is_active: true, page: 1, page_size: 100 }),
  })
  const activeSubjects = useMemo(() => subjectResp?.items ?? [], [subjectResp?.items])

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['staff-eligibility', search, departmentFilter, verifiedFilter, page],
    queryFn: () =>
      staffConfigService.listEligibilities({
        search,
        department_id: departmentFilter,
        hod_verified: verifiedFilter === '' ? '' : verifiedFilter === 'true',
        page,
        page_size: pageSize,
      }),
  })

  const createForm = useForm<EligibilityCreateValues>({
    resolver: zodResolver(eligibilityCreateSchema),
    defaultValues: {
      staff_id: '',
      subject_id: '',
      eligibility_status: 'ELIGIBLE',
      qualification_basis: '',
      hod_verified: true,
    },
  })

  const editForm = useForm<EligibilityEditValues>({
    resolver: zodResolver(eligibilityEditSchema),
    defaultValues: {
      eligibility_status: 'ELIGIBLE',
      qualification_basis: '',
      hod_verified: false,
    },
  })

  useEffect(() => {
    if (createOpen) {
      createForm.reset({
        staff_id: activeStaff[0]?.id ?? '',
        subject_id: activeSubjects[0]?.id ?? '',
        eligibility_status: 'ELIGIBLE',
        qualification_basis: '',
        hod_verified: true,
      })
    }
  }, [createOpen, activeStaff, activeSubjects, createForm])

  useEffect(() => {
    if (editingItem) {
      editForm.reset({
        eligibility_status: editingItem.eligibility_status as EligibilityStatus,
        qualification_basis: editingItem.qualification_basis || '',
        hod_verified: editingItem.hod_verified,
      })
    }
  }, [editingItem, editForm])

  const createMutation = useMutation({
    mutationFn: (vals: EligibilityCreateValues) =>
      staffConfigService.assignEligibility({
        staff_id: vals.staff_id,
        subject_id: vals.subject_id,
        eligibility_status: vals.eligibility_status,
        qualification_basis: vals.qualification_basis.trim() || null,
        hod_verified: vals.hod_verified,
      }),
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: 'Eligibility mapped',
        description: `${saved.staff_name} -> ${saved.subject_code}`,
      })
      void queryClient.invalidateQueries({ queryKey: ['staff-eligibility'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setCreateOpen(false)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to assign eligibility',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: EligibilityEditValues }) =>
      staffConfigService.updateEligibility(id, {
        eligibility_status: payload.eligibility_status,
        qualification_basis: payload.qualification_basis.trim() || null,
        hod_verified: payload.hod_verified,
      }),
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: 'Eligibility updated',
        description: `${saved.staff_name} · ${saved.subject_code} (${
          saved.hod_verified ? 'Verified' : 'Unverified'
        })`,
      })
      void queryClient.invalidateQueries({ queryKey: ['staff-eligibility'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setEditingItem(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to update eligibility',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const quickVerifyMutation = useMutation({
    mutationFn: (item: StaffEligibilityItem) =>
      staffConfigService.updateEligibility(item.id, {
        hod_verified: !item.hod_verified,
      }),
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: saved.hod_verified ? 'Eligibility verified by HOD' : 'Verification revoked',
        description: `${saved.staff_name} — ${saved.subject_code}`,
      })
      void queryClient.invalidateQueries({ queryKey: ['staff-eligibility'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Verification update failed',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => staffConfigService.deleteEligibility(id),
    onSuccess: () => {
      showToast({ variant: 'success', title: 'Eligibility mapping removed' })
      void queryClient.invalidateQueries({ queryKey: ['staff-eligibility'] })
      void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
      setDeletingItem(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to delete mapping',
        description: extractApiErrorMessage(err),
      })
      setDeletingItem(null)
    },
  })

  const columns: DataTableColumn<StaffEligibilityItem>[] = [
    {
      key: 'staff',
      header: 'Faculty Member',
      render: (m) => (
        <div>
          <p className="font-medium text-[#172033]">{m.staff_name}</p>
          <p className="text-xs text-[#64748B]">
            {m.staff_code} &middot; {m.staff_department_code}
          </p>
        </div>
      ),
    },
    {
      key: 'subject',
      header: 'Subject',
      render: (m) => (
        <div>
          <p className="font-semibold text-[#142B4A]">
            {m.subject_code} — {m.subject_name}
          </p>
          <p className="text-xs text-[#64748B]">
            {m.qualification_basis || 'No qualification note'}
          </p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Eligibility Status',
      render: (m) => (
        <Badge
          variant={
            m.eligibility_status === 'ELIGIBLE'
              ? 'info'
              : m.eligibility_status === 'PROVISIONAL'
                ? 'warning'
                : 'error'
          }
        >
          {m.eligibility_status}
        </Badge>
      ),
    },
    {
      key: 'verification',
      header: 'HOD Verification',
      render: (m) => (
        <div>
          <Badge variant={m.is_approved_for_timetable ? 'success' : 'warning'}>
            {m.is_approved_for_timetable ? (
              <CheckCircle2 className="h-3 w-3" />
            ) : (
              <ShieldAlert className="h-3 w-3" />
            )}
            {m.hod_verified ? 'Verified' : 'Pending HOD Approval'}
          </Badge>
          {m.verified_by_name && (
            <p className="mt-0.5 text-[11px] text-[#64748B]">
              By {m.verified_by_name}
            </p>
          )}
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      className: 'text-right',
      render: (m) => (
        <div className="flex justify-end gap-1">
          <Button
            variant="outline"
            size="sm"
            onClick={() => quickVerifyMutation.mutate(m)}
          >
            {m.hod_verified ? 'Revoke' : 'Verify'}
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setEditingItem(m)}>
            <Edit2 className="h-3.5 w-3.5" />
            Edit
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-[#DC2626] hover:bg-[#FEF2F2]"
            onClick={() => setDeletingItem(m)}
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-5">
      <PageHeader
        title="Staff Subject Eligibility"
        description="Map active faculty to subjects in compatible departments and verify HOD approval for Phase 3 timetabling."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Staff Eligibility' }]}
        actions={
          <Button variant="primary" onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            Assign Subject Eligibility
          </Button>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(search || departmentFilter || verifiedFilter)}
        onReset={() => {
          setSearch('')
          setDepartmentFilter('')
          setVerifiedFilter('')
          setPage(1)
        }}
      >
        <SearchBar
          value={search}
          onChange={(v) => {
            setSearch(v)
            setPage(1)
          }}
          placeholder="Search staff or subject..."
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
          className="w-44"
          value={verifiedFilter}
          onChange={(e) => {
            setVerifiedFilter(e.target.value as '' | 'true' | 'false')
            setPage(1)
          }}
        >
          <option value="">All Verifications</option>
          <option value="true">HOD Verified Only</option>
          <option value="false">Pending Approval</option>
        </Select>
      </FilterPanel>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        getRowKey={(row) => row.id}
        isLoading={isLoading}
        errorMessage={error ? extractApiErrorMessage(error) : null}
        onRetry={() => void refetch()}
        emptyTitle="No staff eligibility mappings"
        emptyDescription="Assign active faculty members to active subjects and verify their eligibility."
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
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Assign Staff Subject Eligibility"
        description="Only active staff and active subjects in compatible departments can be mapped."
      >
        <form
          onSubmit={createForm.handleSubmit((vals) => createMutation.mutate(vals))}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <Label>Faculty Member</Label>
            <Select {...createForm.register('staff_id')}>
              <option value="">Select faculty member</option>
              {activeStaff.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.staff_id} — {s.full_name} ({s.department_code})
                </option>
              ))}
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Subject</Label>
            <Select {...createForm.register('subject_id')}>
              <option value="">Select subject</option>
              {activeSubjects.map((sub) => (
                <option key={sub.id} value={sub.id}>
                  {sub.code} — {sub.name} ({sub.department_code}, {sub.semester_name})
                </option>
              ))}
            </Select>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Eligibility Status</Label>
              <Select {...createForm.register('eligibility_status')}>
                <option value="ELIGIBLE">Eligible</option>
                <option value="PROVISIONAL">Provisional</option>
                <option value="REVOKED">Revoked</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Qualification Basis</Label>
              <Input
                placeholder="e.g. Ph.D. in AI / 5 yrs experience"
                {...createForm.register('qualification_basis')}
              />
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm text-[#334155]">
            <input
              type="checkbox"
              className="h-4 w-4"
              {...createForm.register('hod_verified')}
            />
            Approve & verify immediately for Phase 3 timetable allocation
          </label>
          <div className="flex justify-end gap-2.5 pt-2">
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createMutation.isPending}>
              {createMutation.isPending ? 'Assigning...' : 'Assign Eligibility'}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={Boolean(editingItem)}
        onClose={() => setEditingItem(null)}
        title={
          editingItem
            ? `Edit Eligibility — ${editingItem.staff_name} (${editingItem.subject_code})`
            : 'Edit Eligibility'
        }
      >
        <form
          onSubmit={editForm.handleSubmit(
            (vals) =>
              editingItem && updateMutation.mutate({ id: editingItem.id, payload: vals })
          )}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <Label>Eligibility Status</Label>
            <Select {...editForm.register('eligibility_status')}>
              <option value="ELIGIBLE">Eligible</option>
              <option value="PROVISIONAL">Provisional</option>
              <option value="REVOKED">Revoked</option>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Qualification Basis</Label>
            <Input {...editForm.register('qualification_basis')} />
          </div>
          <label className="flex items-center gap-2 text-sm text-[#334155]">
            <input
              type="checkbox"
              className="h-4 w-4"
              {...editForm.register('hod_verified')}
            />
            HOD verified for timetable allocation
          </label>
          <div className="flex justify-end gap-2.5 pt-2">
            <Button variant="outline" onClick={() => setEditingItem(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={updateMutation.isPending}>
              {updateMutation.isPending ? 'Saving...' : 'Save Changes'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deletingItem)}
        onClose={() => setDeletingItem(null)}
        onConfirm={() => deletingItem && deleteMutation.mutate(deletingItem.id)}
        title="Remove Eligibility Mapping"
        description={
          deletingItem
            ? `Remove subject eligibility ${deletingItem.subject_code} from ${deletingItem.staff_name}?`
            : ''
        }
        confirmLabel="Remove"
        isLoading={deleteMutation.isPending}
      />
    </div>
  )
}
