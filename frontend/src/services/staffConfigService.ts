import { apiClient } from '@/services/api'
import type {
  EligibilityStatus,
  PaginatedResponse,
  StaffEligibilityItem,
  StaffQualificationItem,
  StaffWorkloadConfigItem,
} from '@/types/api'

export interface StaffQualificationPayload {
  qualification: string
  degree?: string | null
  specialization: string
  institution?: string | null
  year_of_passing?: number | null
  certification?: string | null
  is_primary: boolean
}

export interface StaffEligibilityCreatePayload {
  staff_id: string
  subject_id: string
  eligibility_status: EligibilityStatus
  qualification_basis?: string | null
  hod_verified: boolean
}

export interface StaffEligibilityUpdatePayload {
  eligibility_status?: EligibilityStatus
  qualification_basis?: string | null
  hod_verified?: boolean
}

export interface StaffWorkloadPayload {
  max_weekly_hours: number
  min_weekly_hours?: number | null
  max_consecutive_periods?: number | null
  preferred_working_days?: number[] | null
  is_active: boolean
}

export const staffConfigService = {
  async listQualifications(staffId: string): Promise<StaffQualificationItem[]> {
    const { data } = await apiClient.get<StaffQualificationItem[]>(
      `/staff/${staffId}/qualifications`
    )
    return data
  },

  async addQualification(
    staffId: string,
    payload: StaffQualificationPayload
  ): Promise<StaffQualificationItem> {
    const { data } = await apiClient.post<StaffQualificationItem>(
      `/staff/${staffId}/qualifications`,
      payload
    )
    return data
  },

  async updateQualification(
    staffId: string,
    qualificationId: string,
    payload: Partial<StaffQualificationPayload>
  ): Promise<StaffQualificationItem> {
    const { data } = await apiClient.put<StaffQualificationItem>(
      `/staff/${staffId}/qualifications/${qualificationId}`,
      payload
    )
    return data
  },

  async deleteQualification(staffId: string, qualificationId: string): Promise<void> {
    await apiClient.delete(`/staff/${staffId}/qualifications/${qualificationId}`)
  },

  async listEligibilities(params: {
    search?: string
    staff_id?: string
    subject_id?: string
    department_id?: string
    hod_verified?: boolean | ''
    eligibility_status?: string
    page?: number
    page_size?: number
  }): Promise<PaginatedResponse<StaffEligibilityItem>> {
    const { data } = await apiClient.get<PaginatedResponse<StaffEligibilityItem>>(
      '/staff-eligibility',
      {
        params: {
          search: params.search || undefined,
          staff_id: params.staff_id || undefined,
          subject_id: params.subject_id || undefined,
          department_id: params.department_id || undefined,
          hod_verified: params.hod_verified === '' ? undefined : params.hod_verified,
          eligibility_status: params.eligibility_status || undefined,
          page: params.page ?? 1,
          page_size: params.page_size ?? 20,
        },
      }
    )
    return data
  },

  async assignEligibility(
    payload: StaffEligibilityCreatePayload
  ): Promise<StaffEligibilityItem> {
    const { data } = await apiClient.post<StaffEligibilityItem>(
      '/staff-eligibility',
      payload
    )
    return data
  },

  async updateEligibility(
    id: string,
    payload: StaffEligibilityUpdatePayload
  ): Promise<StaffEligibilityItem> {
    const { data } = await apiClient.put<StaffEligibilityItem>(
      `/staff-eligibility/${id}`,
      payload
    )
    return data
  },

  async deleteEligibility(id: string): Promise<void> {
    await apiClient.delete(`/staff-eligibility/${id}`)
  },

  async getWorkload(staffId: string): Promise<StaffWorkloadConfigItem> {
    const { data } = await apiClient.get<StaffWorkloadConfigItem>(
      `/staff/${staffId}/workload-config`
    )
    return data
  },

  async saveWorkload(
    staffId: string,
    payload: StaffWorkloadPayload
  ): Promise<StaffWorkloadConfigItem> {
    const { data } = await apiClient.put<StaffWorkloadConfigItem>(
      `/staff/${staffId}/workload-config`,
      payload
    )
    return data
  },
}
