import { apiClient } from '@/services/api'
import type { PaginatedResponse, SectionItem } from '@/types/api'

export interface SectionPayload {
  department_id: string
  academic_year_id?: string
  academic_year_name?: string
  semester_id?: string
  semester_number?: number
  year_of_study: number
  name: string
  student_strength: number
  max_capacity: number
  is_active: boolean
}

export const sectionService = {
  async list(params: {
    search?: string
    department_id?: string
    academic_year_id?: string
    semester_id?: string
    year_of_study?: number | ''
    is_active?: boolean | ''
    page?: number
    page_size?: number
  }): Promise<PaginatedResponse<SectionItem>> {
    const { data } = await apiClient.get<PaginatedResponse<SectionItem>>('/sections', {
      params: {
        search: params.search || undefined,
        department_id: params.department_id || undefined,
        academic_year_id: params.academic_year_id || undefined,
        semester_id: params.semester_id || undefined,
        year_of_study: params.year_of_study === '' ? undefined : params.year_of_study,
        is_active: params.is_active === '' ? undefined : params.is_active,
        page: params.page ?? 1,
        page_size: params.page_size ?? 10,
      },
    })
    return data
  },

  async create(payload: SectionPayload): Promise<SectionItem> {
    const { data } = await apiClient.post<SectionItem>('/sections', payload)
    return data
  },

  async update(id: string, payload: Partial<SectionPayload>): Promise<SectionItem> {
    const { data } = await apiClient.put<SectionItem>(`/sections/${id}`, payload)
    return data
  },

  async setStatus(id: string, is_active: boolean): Promise<SectionItem> {
    const { data } = await apiClient.patch<SectionItem>(`/sections/${id}/status`, { is_active })
    return data
  },

  async remove(id: string): Promise<void> {
    await apiClient.delete(`/sections/${id}`)
  },
}
