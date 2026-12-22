import { apiClient } from '@/services/api'
import type {
  DepartmentItem,
  HodOption,
  PaginatedResponse,
} from '@/types/api'

export interface DepartmentFilters {
  search?: string
  is_active?: boolean | ''
  page?: number
  page_size?: number
}

export interface DepartmentPayload {
  code: string
  name: string
  hod_user_id: string | null
  is_active: boolean
}

export const departmentService = {
  async list(params: DepartmentFilters): Promise<PaginatedResponse<DepartmentItem>> {
    const { data } = await apiClient.get<PaginatedResponse<DepartmentItem>>('/departments', {
      params: {
        search: params.search || undefined,
        is_active: params.is_active === '' ? undefined : params.is_active,
        page: params.page ?? 1,
        page_size: params.page_size ?? 10,
      },
    })
    return data
  },

  async listHodCandidates(): Promise<HodOption[]> {
    const { data } = await apiClient.get<HodOption[]>('/departments/hod-candidates')
    return data
  },

  async create(payload: DepartmentPayload): Promise<DepartmentItem> {
    const { data } = await apiClient.post<DepartmentItem>('/departments', payload)
    return data
  },

  async update(id: string, payload: Partial<DepartmentPayload>): Promise<DepartmentItem> {
    const { data } = await apiClient.patch<DepartmentItem>(`/departments/${id}`, payload)
    return data
  },

  async remove(id: string): Promise<void> {
    await apiClient.delete(`/departments/${id}`)
  },
}
