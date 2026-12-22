import { apiClient } from '@/services/api'
import type {
  AcademicConfigPreviewResponse,
  AcademicConfigResponse,
  WorkingDayConfigItem,
} from '@/types/api'

export const academicConfigService = {
  async getConfig(params?: {
    academic_year_id?: string
    semester_id?: string
  }): Promise<AcademicConfigResponse> {
    const { data } = await apiClient.get<AcademicConfigResponse>('/academic-config', {
      params: {
        academic_year_id: params?.academic_year_id || undefined,
        semester_id: params?.semester_id || undefined,
      },
    })
    return data
  },

  async saveConfig(payload: {
    academic_year_id: string
    semester_id?: string | null
    working_days: WorkingDayConfigItem[]
  }): Promise<AcademicConfigResponse> {
    const { data } = await apiClient.put<AcademicConfigResponse>('/academic-config', payload)
    return data
  },

  async getPreview(params?: {
    academic_year_id?: string
    semester_id?: string
  }): Promise<AcademicConfigPreviewResponse> {
    const { data } = await apiClient.get<AcademicConfigPreviewResponse>(
      '/academic-config/preview',
      {
        params: {
          academic_year_id: params?.academic_year_id || undefined,
          semester_id: params?.semester_id || undefined,
        },
      }
    )
    return data
  },
}
