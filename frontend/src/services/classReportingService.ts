import { apiClient } from '@/services/api'
import type {
  ComplaintHistoryEventItem,
  FacultyReportItem,
  HodDashboardSummary,
  HodIncidentDetail,
  HodIncidentPageResponse,
  HodReportAnalytics,
  HodReportDetail,
  HodReportPageResponse,
  IncidentStatus,
  ReportAttachmentPayload,
  ReportCategoryItem,
  ReportStatus,
  ResolutionCategory,
  StudentReportDetail,
  StudentReportListResponse,
  StudentReportingContext,
} from '@/types/api'

export const classReportingService = {
  // ------------------------------------------------------------------
  // Student Endpoints
  // ------------------------------------------------------------------
  getStudentContext: async (targetDate: string): Promise<StudentReportingContext> => {
    const res = await apiClient.get<StudentReportingContext>('/student/reports/context', {
      params: { target_date: targetDate },
    })
    return res.data
  },

  submitStudentReport: async (payload: {
    report_date: string
    timetable_session_id?: string | null
    category_code: string
    description: string
    attachment?: ReportAttachmentPayload | null
  }): Promise<StudentReportDetail> => {
    const res = await apiClient.post<StudentReportDetail>('/student/reports', payload)
    return res.data
  },

  listMyReports: async (params?: {
    status_filter?: ReportStatus
    page?: number
    page_size?: number
  }): Promise<StudentReportListResponse> => {
    const res = await apiClient.get<StudentReportListResponse>('/student/reports/my', { params })
    return res.data
  },

  getMyReportDetail: async (reportId: string): Promise<StudentReportDetail> => {
    const res = await apiClient.get<StudentReportDetail>(`/student/reports/${reportId}`)
    return res.data
  },

  submitAdditionalInfo: async (
    reportId: string,
    payload: { additional_info: string; attachment?: ReportAttachmentPayload | null },
  ): Promise<StudentReportDetail> => {
    const res = await apiClient.post<StudentReportDetail>(
      `/student/reports/${reportId}/additional-information`,
      payload,
    )
    return res.data
  },

  // ------------------------------------------------------------------
  // HOD Endpoints
  // ------------------------------------------------------------------
  getHodSummary: async (departmentId?: string): Promise<HodDashboardSummary> => {
    const res = await apiClient.get<HodDashboardSummary>('/hod/reports/summary', {
      params: departmentId ? { department_id: departmentId } : undefined,
    })
    return res.data
  },

  listCategories: async (activeOnly = false): Promise<ReportCategoryItem[]> => {
    const res = await apiClient.get<ReportCategoryItem[]>('/hod/reports/categories', {
      params: { active_only: activeOnly },
    })
    return res.data
  },

  createCategory: async (payload: {
    code: string
    name: string
    description?: string
    requires_session?: boolean
  }): Promise<ReportCategoryItem> => {
    const res = await apiClient.post<ReportCategoryItem>('/hod/reports/categories', payload)
    return res.data
  },

  listHodReports: async (params?: {
    search?: string
    department_id?: string
    year_of_study?: number
    section_name?: string
    subject_code?: string
    faculty_name?: string
    category_code?: string
    status_filter?: ReportStatus
    date_from?: string
    date_to?: string
    sort_by?: 'latest' | 'oldest' | 'priority'
    page?: number
    page_size?: number
  }): Promise<HodReportPageResponse> => {
    const res = await apiClient.get<HodReportPageResponse>('/hod/reports', { params })
    return res.data
  },

  getHodReportDetail: async (reportId: string): Promise<HodReportDetail> => {
    const res = await apiClient.get<HodReportDetail>(`/hod/reports/${reportId}`)
    return res.data
  },

  verifyReport: async (
    reportId: string,
    payload: {
      public_note?: string
      internal_note?: string
      mark_under_investigation?: boolean
    },
  ): Promise<HodReportDetail> => {
    const res = await apiClient.post<HodReportDetail>(`/hod/reports/${reportId}/verify`, payload)
    return res.data
  },

  rejectReport: async (
    reportId: string,
    payload: { reason: string; internal_note?: string },
  ): Promise<HodReportDetail> => {
    const res = await apiClient.post<HodReportDetail>(`/hod/reports/${reportId}/reject`, payload)
    return res.data
  },

  requestInformation: async (
    reportId: string,
    payload: { prompt: string; share_with_faculty?: boolean; internal_note?: string },
  ): Promise<HodReportDetail> => {
    const res = await apiClient.post<HodReportDetail>(
      `/hod/reports/${reportId}/request-information`,
      payload,
    )
    return res.data
  },

  shareWithFaculty: async (
    reportId: string,
    payload: { staff_id?: string; note?: string },
  ): Promise<HodReportDetail> => {
    const res = await apiClient.post<HodReportDetail>(
      `/hod/reports/${reportId}/share-with-faculty`,
      payload,
    )
    return res.data
  },

  addInternalNote: async (reportId: string, note: string): Promise<HodReportDetail> => {
    const res = await apiClient.post<HodReportDetail>(`/hod/reports/${reportId}/notes`, { note })
    return res.data
  },

  resolveReport: async (
    reportId: string,
    payload: {
      resolution_category: ResolutionCategory
      resolution_description: string
      public_response?: string
      internal_note?: string
    },
  ): Promise<HodReportDetail> => {
    const res = await apiClient.post<HodReportDetail>(`/hod/reports/${reportId}/resolve`, payload)
    return res.data
  },

  reopenReport: async (reportId: string, reason: string): Promise<HodReportDetail> => {
    const res = await apiClient.post<HodReportDetail>(`/hod/reports/${reportId}/reopen`, {
      reason,
    })
    return res.data
  },

  closeReport: async (reportId: string, note?: string): Promise<HodReportDetail> => {
    const res = await apiClient.post<HodReportDetail>(`/hod/reports/${reportId}/close`, { note })
    return res.data
  },

  listHodIncidents: async (params?: {
    department_id?: string
    status_filter?: IncidentStatus
    page?: number
    page_size?: number
  }): Promise<HodIncidentPageResponse> => {
    const res = await apiClient.get<HodIncidentPageResponse>('/hod/incidents', { params })
    return res.data
  },

  getHodIncidentDetail: async (incidentId: string): Promise<HodIncidentDetail> => {
    const res = await apiClient.get<HodIncidentDetail>(`/hod/incidents/${incidentId}`)
    return res.data
  },

  verifyIncident: async (
    incidentId: string,
    payload: {
      public_note?: string
      internal_note?: string
      mark_under_investigation?: boolean
    },
  ): Promise<HodIncidentDetail> => {
    const res = await apiClient.post<HodIncidentDetail>(
      `/hod/incidents/${incidentId}/verify`,
      payload,
    )
    return res.data
  },

  resolveIncident: async (
    incidentId: string,
    payload: {
      resolution_category: ResolutionCategory
      resolution_description: string
      public_response?: string
      internal_note?: string
    },
  ): Promise<HodIncidentDetail> => {
    const res = await apiClient.post<HodIncidentDetail>(
      `/hod/incidents/${incidentId}/resolve`,
      payload,
    )
    return res.data
  },

  listHodHistory: async (params?: {
    department_id?: string
    status_filter?: ReportStatus
    date_from?: string
    date_to?: string
    limit?: number
  }): Promise<ComplaintHistoryEventItem[]> => {
    const res = await apiClient.get<ComplaintHistoryEventItem[]>('/hod/reports/history', {
      params,
    })
    return res.data
  },

  getHodAnalytics: async (departmentId?: string): Promise<HodReportAnalytics> => {
    const res = await apiClient.get<HodReportAnalytics>('/hod/reports/analytics', {
      params: departmentId ? { department_id: departmentId } : undefined,
    })
    return res.data
  },

  // ------------------------------------------------------------------
  // Faculty Endpoints
  // ------------------------------------------------------------------
  listFacultyReports: async (): Promise<FacultyReportItem[]> => {
    const res = await apiClient.get<FacultyReportItem[]>('/faculty/reports')
    return res.data
  },

  getFacultyReportDetail: async (reportId: string): Promise<FacultyReportItem> => {
    const res = await apiClient.get<FacultyReportItem>(`/faculty/reports/${reportId}`)
    return res.data
  },

  submitFacultyResponse: async (
    reportId: string,
    payload: { explanation: string; attachment?: ReportAttachmentPayload | null },
  ): Promise<FacultyReportItem> => {
    const res = await apiClient.post<FacultyReportItem>(
      `/faculty/reports/${reportId}/response`,
      payload,
    )
    return res.data
  },

  downloadAttachment: async (attachmentId: string, fileName: string): Promise<void> => {
    const res = await apiClient.get<Blob>(`/report-attachments/${attachmentId}`, {
      responseType: 'blob',
    })
    const url = URL.createObjectURL(res.data)
    const link = document.createElement('a')
    link.href = url
    link.download = fileName
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  },
}
