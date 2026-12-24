import { apiClient } from '@/services/api'
import type {
  EmploymentStatus,
  FacultyDetail,
  FacultyListItem,
  PaginatedResponse,
} from '@/types/api'

export interface FacultyFilters {
  search?: string
  department_id?: string
  employment_status?: EmploymentStatus | ''
  qualification?: string
  is_active?: boolean | ''
  page?: number
  page_size?: number
}

export interface QualificationFormInput {
  qualification: string
  specialization: string
  institution?: string | null
  year_of_passing?: number | null
  is_primary: boolean
}

export interface SubjectEligibilityFormInput {
  subject_code: string
  subject_name: string
  semester_number?: number | null
}

export interface CreateFacultyPayload {
  staff_id: string
  full_name: string
  email?: string
  phone?: string
  department_id: string
  designation: string
  employment_status: EmploymentStatus
  max_weekly_workload: number
  password?: string
  is_active: boolean
  qualifications?: QualificationFormInput[]
  subject_eligibilities: SubjectEligibilityFormInput[]
}

export type UpdateFacultyPayload = Partial<Omit<CreateFacultyPayload, 'password' | 'is_active'>>

export const facultyService = {
  async list(params: FacultyFilters): Promise<PaginatedResponse<FacultyListItem>> {
    const { data } = await apiClient.get<PaginatedResponse<FacultyListItem>>('/faculty', {
      params: {
        search: params.search || undefined,
        department_id: params.department_id || undefined,
        employment_status: params.employment_status || undefined,
        qualification: params.qualification || undefined,
        is_active: params.is_active === '' ? undefined : params.is_active,
        page: params.page ?? 1,
        page_size: params.page_size ?? 10,
      },
    })
    return data
  },

  async getById(id: string): Promise<FacultyDetail> {
    const { data } = await apiClient.get<FacultyDetail>(`/faculty/${id}`)
    return data
  },

  async create(payload: CreateFacultyPayload): Promise<FacultyDetail> {
    const { data } = await apiClient.post<FacultyDetail>('/faculty', payload)
    return data
  },

  async update(id: string, payload: UpdateFacultyPayload): Promise<FacultyDetail> {
    const { data } = await apiClient.patch<FacultyDetail>(`/faculty/${id}`, payload)
    return data
  },

  async toggleStatus(id: string, is_active: boolean): Promise<FacultyDetail> {
    const { data } = await apiClient.patch<FacultyDetail>(`/faculty/${id}/status`, {
      is_active,
    })
    return data
  },

  async remove(id: string): Promise<void> {
    await apiClient.delete(`/faculty/${id}`)
  },
}
