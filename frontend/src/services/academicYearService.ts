import { apiClient } from '@/services/api'
import type { AcademicYearItem } from '@/types/api'

export interface CreateAcademicYearPayload {
  name: string
  start_date: string
  end_date: string
  is_active: boolean
  is_current: boolean
  semester_count: number
}

export interface UpdateAcademicYearPayload {
  name?: string
  start_date?: string
  end_date?: string
  is_active?: boolean
  is_current?: boolean
}

export const academicYearService = {
  async list(params?: { search?: string; is_active?: boolean | '' }): Promise<AcademicYearItem[]> {
    const { data } = await apiClient.get<AcademicYearItem[]>('/academic-years', {
      params: {
        search: params?.search || undefined,
        is_active: params?.is_active === '' ? undefined : params?.is_active,
      },
    })
    return data
  },

  async create(payload: CreateAcademicYearPayload): Promise<AcademicYearItem> {
    const { data } = await apiClient.post<AcademicYearItem>('/academic-years', payload)
    return data
  },

  async update(id: string, payload: UpdateAcademicYearPayload): Promise<AcademicYearItem> {
    const { data } = await apiClient.put<AcademicYearItem>(`/academic-years/${id}`, payload)
    return data
  },

  async activate(id: string, markCurrent = true): Promise<AcademicYearItem> {
    const { data } = await apiClient.patch<AcademicYearItem>(
      `/academic-years/${id}/activate`,
      null,
      { params: { mark_current: markCurrent } }
    )
    return data
  },

  async remove(id: string): Promise<void> {
    await apiClient.delete(`/academic-years/${id}`)
  },
}
