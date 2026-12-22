import { apiClient } from '@/services/api'
import type {
  PaginatedResponse,
  RoomType,
  StaffEligibilityItem,
  SubjectItem,
  SubjectLabConfigItem,
  SubjectType,
} from '@/types/api'

export interface SubjectPayload {
  department_id: string
  academic_year_id: string
  semester_id: string
  year_of_study: number
  code: string
  name: string
  subject_type: SubjectType
  weekly_theory_hours: number
  weekly_practical_hours: number
  total_semester_hours: number
  credits: number
  required_room_type: RoomType
  description?: string | null
  is_active: boolean
  lab_configuration?: Omit<SubjectLabConfigItem, 'id'> | null
}

export const subjectService = {
  async list(params: {
    search?: string
    department_id?: string
    academic_year_id?: string
    semester_id?: string
    year_of_study?: number | ''
    subject_type?: SubjectType | ''
    is_active?: boolean | ''
    page?: number
    page_size?: number
  }): Promise<PaginatedResponse<SubjectItem>> {
    const { data } = await apiClient.get<PaginatedResponse<SubjectItem>>('/subjects', {
      params: {
        search: params.search || undefined,
        department_id: params.department_id || undefined,
        academic_year_id: params.academic_year_id || undefined,
        semester_id: params.semester_id || undefined,
        year_of_study: params.year_of_study === '' ? undefined : params.year_of_study,
        subject_type: params.subject_type || undefined,
        is_active: params.is_active === '' ? undefined : params.is_active,
        page: params.page ?? 1,
        page_size: params.page_size ?? 10,
      },
    })
    return data
  },

  async getById(id: string): Promise<SubjectItem> {
    const { data } = await apiClient.get<SubjectItem>(`/subjects/${id}`)
    return data
  },

  async getEligibleStaff(subjectId: string): Promise<StaffEligibilityItem[]> {
    const { data } = await apiClient.get<StaffEligibilityItem[]>(
      `/subjects/${subjectId}/eligible-staff`
    )
    return data
  },

  async create(payload: SubjectPayload): Promise<SubjectItem> {
    const { data } = await apiClient.post<SubjectItem>('/subjects', payload)
    return data
  },

  async update(id: string, payload: Partial<SubjectPayload>): Promise<SubjectItem> {
    const { data } = await apiClient.put<SubjectItem>(`/subjects/${id}`, payload)
    return data
  },

  async remove(id: string): Promise<void> {
    await apiClient.delete(`/subjects/${id}`)
  },
}
