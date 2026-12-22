import { apiClient } from '@/services/api'
import type {
  AuthenticatedUserResponse,
  LoginPayload,
  PublicDepartmentOption,
  RegisterPayload,
  RegisterResponse,
  StudentAcademicPreview,
  TokenResponse,
} from '@/types/api'

export const authService = {
  async listDepartments(): Promise<PublicDepartmentOption[]> {
    const { data } = await apiClient.get<PublicDepartmentOption[]>('/auth/departments')
    return data
  },

  async getStudentAcademicPreview(currentYear: number): Promise<StudentAcademicPreview> {
    const { data } = await apiClient.get<StudentAcademicPreview>(
      '/auth/student-academic-preview',
      { params: { current_year: currentYear } }
    )
    return data
  },

  async register(payload: RegisterPayload): Promise<RegisterResponse> {
    const { data } = await apiClient.post<RegisterResponse>('/auth/register', payload)
    return data
  },

  async login(payload: LoginPayload): Promise<TokenResponse> {
    const { data } = await apiClient.post<TokenResponse>('/auth/login', payload)
    return data
  },

  async logout(): Promise<void> {
    await apiClient.post('/auth/logout')
  },

  async me(): Promise<AuthenticatedUserResponse> {
    const { data } = await apiClient.get<AuthenticatedUserResponse>('/auth/me')
    return data
  },
}
