import { apiClient } from '@/services/api'
import type {
  PaginatedResponse,
  StudentCsvImportResponse,
  StudentListItem,
} from '@/types/api'

export interface StudentFilters {
  search?: string
  department_id?: string
  academic_year_id?: string
  semester_id?: string
  current_year?: number | ''
  section?: string
  batch_academic_year?: string
  is_active?: boolean | ''
  page?: number
  page_size?: number
}

export interface CreateStudentPayload {
  register_number: string
  full_name: string
  email: string
  phone: string
  department_id: string
  academic_year_id: string
  semester_id: string
  current_year: number
  section: string
  admission_year: number
  password: string
  is_active: boolean
}

export type UpdateStudentPayload = Omit<CreateStudentPayload, 'password' | 'is_active'>

export interface CsvImportPayload {
  csv_content: string
  default_password?: string
  skip_invalid: boolean
}

export const studentService = {
  async list(params: StudentFilters): Promise<PaginatedResponse<StudentListItem>> {
    const { data } = await apiClient.get<PaginatedResponse<StudentListItem>>('/students', {
      params: {
        search: params.search || undefined,
        department_id: params.department_id || undefined,
        academic_year_id: params.academic_year_id || undefined,
        semester_id: params.semester_id || undefined,
        current_year: params.current_year === '' ? undefined : params.current_year,
        section: params.section || undefined,
        batch_academic_year: params.batch_academic_year || undefined,
        is_active: params.is_active === '' ? undefined : params.is_active,
        page: params.page ?? 1,
        page_size: params.page_size ?? 10,
      },
    })
    return data
  },

  async getById(id: string): Promise<StudentListItem> {
    const { data } = await apiClient.get<StudentListItem>(`/students/${id}`)
    return data
  },

  async create(payload: CreateStudentPayload): Promise<StudentListItem> {
    const { data } = await apiClient.post<StudentListItem>('/students', payload)
    return data
  },

  async update(id: string, payload: UpdateStudentPayload): Promise<StudentListItem> {
    const { data } = await apiClient.patch<StudentListItem>(`/students/${id}`, payload)
    return data
  },

  async toggleStatus(id: string, is_active: boolean): Promise<StudentListItem> {
    const { data } = await apiClient.patch<StudentListItem>(`/students/${id}/status`, {
      is_active,
    })
    return data
  },

  async remove(id: string): Promise<void> {
    await apiClient.delete(`/students/${id}`)
  },

  async importCsv(payload: CsvImportPayload): Promise<StudentCsvImportResponse> {
    const { data } = await apiClient.post<StudentCsvImportResponse>(
      '/students/import-csv',
      payload
    )
    return data
  },
}
