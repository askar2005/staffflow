import { apiClient } from '@/services/api'
import type { PaginatedResponse, SemesterItem } from '@/types/api'

export interface SemesterPayload {
  academic_year_id: string
  number: number
  name: string
  start_date?: string | null
  end_date?: string | null
  is_active: boolean
  is_current: boolean
}

export const semesterService = {
  async list(params: {
    academic_year_id?: string
    search?: string
    is_active?: boolean | ''
    page?: number
    page_size?: number
  }): Promise<PaginatedResponse<SemesterItem>> {
    const { data } = await apiClient.get<PaginatedResponse<SemesterItem>>('/semesters', {
      params: {
        academic_year_id: params.academic_year_id || undefined,
        search: params.search || undefined,
        is_active: params.is_active === '' ? undefined : params.is_active,
        page: params.page ?? 1,
        page_size: params.page_size ?? 20,
      },
    })
    return data
  },

  async create(payload: SemesterPayload): Promise<SemesterItem> {
    const { data } = await apiClient.post<SemesterItem>('/semesters', payload)
    return data
  },

  async update(
    id: string,
    payload: Partial<Omit<SemesterPayload, 'academic_year_id'>>
  ): Promise<SemesterItem> {
    const { data } = await apiClient.put<SemesterItem>(`/semesters/${id}`, payload)
    return data
  },

  async remove(id: string): Promise<void> {
    await apiClient.delete(`/semesters/${id}`)
  },
}
