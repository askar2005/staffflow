import { apiClient } from '@/services/api'
import type {
  FacultyDetail,
  HodDashboardResponse,
  StudentListItem,
  UserSummary,
} from '@/types/api'

export interface FacultyDashboardPayload {
  user: UserSummary
  profile: Omit<FacultyDetail, 'user_id' | 'primary_qualification' | 'primary_specialization' | 'subject_count' | 'created_at' | 'updated_at'>
}

export interface StudentDashboardPayload {
  user: UserSummary
  profile: Omit<StudentListItem, 'user_id' | 'created_at' | 'updated_at'>
}

export const dashboardService = {
  async getHodDashboard(): Promise<HodDashboardResponse> {
    const { data } = await apiClient.get<HodDashboardResponse>('/dashboard/hod')
    return data
  },

  async getFacultyDashboard(): Promise<FacultyDashboardPayload> {
    const { data } = await apiClient.get<FacultyDashboardPayload>('/dashboard/faculty')
    return data
  },

  async getStudentDashboard(): Promise<StudentDashboardPayload> {
    const { data } = await apiClient.get<StudentDashboardPayload>('/dashboard/student')
    return data
  },
}
