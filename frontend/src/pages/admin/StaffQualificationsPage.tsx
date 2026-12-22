import { useEffect, useMemo, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Award, Edit2, Plus, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { EmptyState } from '@/components/common/EmptyState'
import { FilterPanel } from '@/components/common/FilterPanel'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchBar } from '@/components/common/SearchBar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import { facultyService } from '@/services/facultyService'
import { staffConfigService } from '@/services/staffConfigService'
import type { StaffQualificationItem } from '@/types/api'

const qualificationSchema = z.object({
  qualification: z.string().min(2, 'Qualification name is required').max(120),
  degree: z.string().max(120),
  specialization: z.string().min(2, 'Specialization is required').max(150),
  institution: z.string().max(200),
  year_of_passing: z.string(),
  certification: z.string().max(200),
  is_primary: z.boolean(),
})

type QualificationFormValues = z.infer<typeof qualificationSchema>

export function StaffQualificationsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const [qualSearch, setQualSearch] = useState('')
  const [selectedStaffId, setSelectedStaffId] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingQual, setEditingQual] = useState<StaffQualificationItem | null>(null)
  const [deletingQual, setDeletingQual] = useState<StaffQualificationItem | null>(null)

  const { data: facultyResp, isLoading: loadingStaff } = useQuery({
    queryKey: ['faculty-for-quals', qualSearch],
    queryFn: () =>
      facultyService.list({
        qualification: qualSearch || undefined,
        page: 1,
        page_size: 100,
      }),
  })
  const staffList = useMemo(() => facultyResp?.items ?? [], [facultyResp?.items])

  const activeStaffId =
    selectedStaffId && staffList.some((s) => s.id === selectedStaffId)
      ? selectedStaffId
      : staffList[0]?.id ?? ''

  const selectedStaff = useMemo(
    () => staffList.find((s) => s.id === activeStaffId) ?? null,
    [staffList, activeStaffId]
  )

  const {
    data: qualifications = [],
    isLoading: loadingQuals,
  } = useQuery({
    queryKey: ['staff-qualifications', activeStaffId],
    queryFn: () => staffConfigService.listQualifications(activeStaffId),
    enabled: Boolean(activeStaffId),
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<QualificationFormValues>({
    resolver: zodResolver(qualificationSchema),
    defaultValues: {
      qualification: '',
      degree: '',
      specialization: '',
      institution: '',
      year_of_passing: '',
      certification: '',
      is_primary: false,
    },
  })

  useEffect(() => {
    if (editingQual) {
      reset({
        qualification: editingQual.qualification,
        degree: editingQual.degree || '',
        specialization: editingQual.specialization,
        institution: editingQual.institution || '',
        year_of_passing: editingQual.year_of_passing
          ? String(editingQual.year_of_passing)
          : '',
        certification: editingQual.certification || '',
        is_primary: editingQual.is_primary,
      })
    } else {
      reset({
        qualification: '',
        degree: '',
        specialization: '',
        institution: '',
        year_of_passing: '',
        certification: '',
        is_primary: qualifications.length === 0,
      })
    }
  }, [editingQual, qualifications.length, reset])

  const saveMutation = useMutation({
    mutationFn: (vals: QualificationFormValues) => {
      const payload = {
        qualification: vals.qualification.trim(),
        degree: vals.degree.trim() || null,
        specialization: vals.specialization.trim(),
        institution: vals.institution.trim() || null,
        year_of_passing: vals.year_of_passing ? Number(vals.year_of_passing) : null,
        certification: vals.certification.trim() || null,
        is_primary: vals.is_primary,
      }
      return editingQual
        ? staffConfigService.updateQualification(activeStaffId, editingQual.id, payload)
        : staffConfigService.addQualification(activeStaffId, payload)
    },
    onSuccess: (saved) => {
      showToast({
        variant: 'success',
        title: editingQual ? 'Qualification updated' : 'Qualification added',
        description: saved.qualification,
      })
      void queryClient.invalidateQueries({
        queryKey: ['staff-qualifications', activeStaffId],
      })
      void queryClient.invalidateQueries({ queryKey: ['faculty'] })
      setDialogOpen(false)
      setEditingQual(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to save qualification',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (qualId: string) =>
      staffConfigService.deleteQualification(activeStaffId, qualId),
    onSuccess: () => {
      showToast({ variant: 'success', title: 'Qualification removed' })
      void queryClient.invalidateQueries({
        queryKey: ['staff-qualifications', activeStaffId],
      })
      void queryClient.invalidateQueries({ queryKey: ['faculty'] })
      setDeletingQual(null)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to remove qualification',
        description: extractApiErrorMessage(err),
      })
      setDeletingQual(null)
    },
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Staff Qualifications"
        description="Manage multiple academic degrees, specializations, and certifications per faculty member."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Staff Qualifications' }]}
        actions={
          <Button
            variant="primary"
            disabled={!activeStaffId}
            onClick={() => {
              setEditingQual(null)
              setDialogOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Qualification
          </Button>
        }
      />

      <FilterPanel
        hasActiveFilters={Boolean(qualSearch)}
        onReset={() => setQualSearch('')}
      >
        <SearchBar
          value={qualSearch}
          onChange={setQualSearch}
          placeholder="Filter staff by qualification or degree..."
        />
        <Select
          className="min-w-[260px]"
          value={activeStaffId}
          onChange={(e) => setSelectedStaffId(e.target.value)}
          aria-label="Select faculty member"
        >
          {staffList.map((s) => (
            <option key={s.id} value={s.id}>
              {s.staff_id} — {s.full_name} ({s.department_code})
            </option>
          ))}
        </Select>
      </FilterPanel>

      {loadingStaff || loadingQuals ? (
        <Skeleton className="h-44 w-full rounded-xl" />
      ) : !selectedStaff ? (
        <EmptyState
          title="No matching faculty members"
          description="Adjust the qualification filter or provision faculty in Faculty Management."
          icon={<Award className="h-5 w-5" />}
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>
              {selectedStaff.full_name} ({selectedStaff.staff_id})
            </CardTitle>
            <CardDescription>
              {selectedStaff.designation} &middot; {selectedStaff.department_name}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {qualifications.length === 0 ? (
              <EmptyState
                title="No qualifications added yet"
                description="Add academic degrees, specializations, and certifications for this faculty member."
                icon={<Award className="h-5 w-5" />}
                action={
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => {
                      setEditingQual(null)
                      setDialogOpen(true)
                    }}
                  >
                    <Plus className="h-4 w-4" />
                    Add Qualification
                  </Button>
                }
              />
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {qualifications.map((q) => (
                  <div
                    key={q.id}
                    className="flex flex-col justify-between rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4"
                  >
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-semibold text-[#172033]">
                          {q.qualification}
                        </p>
                        {q.is_primary && <Badge variant="navy">Primary</Badge>}
                      </div>
                      <p className="text-xs font-medium text-[#2563EB]">
                        {q.degree ? `${q.degree} · ` : ''}
                        {q.specialization}
                      </p>
                      {(q.institution || q.year_of_passing) && (
                        <p className="text-xs text-[#64748B]">
                          {[q.institution, q.year_of_passing].filter(Boolean).join(' · ')}
                        </p>
                      )}
                      {q.certification && (
                        <p className="text-xs text-[#475569]">
                          Certification: {q.certification}
                        </p>
                      )}
                    </div>
                    <div className="mt-4 flex justify-end gap-1.5 border-t border-[#E2E8F0] pt-2.5">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          setEditingQual(q)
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
                        onClick={() => setDeletingQual(q)}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Remove
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Dialog
        open={dialogOpen}
        onClose={() => {
          setDialogOpen(false)
          setEditingQual(null)
        }}
        title={editingQual ? 'Edit Qualification' : 'Add Qualification'}
      >
        <form
          onSubmit={handleSubmit((vals) => saveMutation.mutate(vals))}
          className="space-y-4"
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Qualification Name</Label>
              <Input
                placeholder="M.Tech Artificial Intelligence"
                {...register('qualification')}
              />
              {errors.qualification && (
                <p className="text-xs text-[#DC2626]">{errors.qualification.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label>Degree</Label>
              <Input placeholder="M.Tech / Ph.D. / M.E." {...register('degree')} />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label>Specialization</Label>
            <Input placeholder="Computer Science & Engineering" {...register('specialization')} />
            {errors.specialization && (
              <p className="text-xs text-[#DC2626]">{errors.specialization.message}</p>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5 sm:col-span-2">
              <Label>Institution</Label>
              <Input placeholder="Anna University" {...register('institution')} />
            </div>
            <div className="space-y-1.5">
              <Label>Year of Completion</Label>
              <Input type="number" placeholder="2020" {...register('year_of_passing')} />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label>Additional Certification (optional)</Label>
            <Input placeholder="AWS / NPTEL / Oracle Certified" {...register('certification')} />
          </div>

          <label className="flex items-center gap-2 text-sm text-[#334155]">
            <input type="checkbox" className="h-4 w-4" {...register('is_primary')} />
            Set as primary qualification
          </label>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                setDialogOpen(false)
                setEditingQual(null)
              }}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending ? 'Saving...' : 'Save Qualification'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deletingQual)}
        onClose={() => setDeletingQual(null)}
        onConfirm={() => deletingQual && deleteMutation.mutate(deletingQual.id)}
        title="Remove Qualification"
        description={
          deletingQual
            ? `Remove '${deletingQual.qualification}' from ${selectedStaff?.full_name}?`
            : ''
        }
        confirmLabel="Remove"
        isLoading={deleteMutation.isPending}
      />
    </div>
  )
}
