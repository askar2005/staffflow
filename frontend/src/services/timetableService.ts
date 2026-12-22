import { apiClient } from '@/services/api'
import type {
  AlternativeSlotItem,
  ConflictReportResponse,
  GenerationJobItem,
  ReadinessCheckResponse,
  RoomTimetableViewResponse,
  StaffTimetableViewResponse,
  StaffWorkloadSummaryItem,
  TimetableDetailItem,
  TimetableGridResponse,
  TimetableSessionItem,
  TimetableStatus,
  TimetableSummaryItem,
  TimetableVersionItem,
} from '@/types/api'

export interface ReadinessCheckPayload {
  academic_year_id: string
  semester_id: string
  section_ids: string[]
}

export interface GenerateTimetablePayload {
  name: string
  academic_year_id: string
  semester_id: string
  section_ids: string[]
  department_id?: string | null
  source_timetable_id?: string | null
  preserve_locked_sessions?: boolean
  max_nodes?: number
  time_limit_seconds?: number
  weight_workload_balance?: number
  weight_faculty_gaps?: number
  weight_section_distribution?: number
  weight_resource_utilization?: number
}

export interface SessionUpdatePayload {
  day_of_week: number
  start_period_number: number
  staff_id: string
  room_id: string
  notes?: string | null
}

export const timetableService = {
  checkReadiness: async (payload: ReadinessCheckPayload): Promise<ReadinessCheckResponse> => {
    const res = await apiClient.post<ReadinessCheckResponse>('/timetables/readiness', payload)
    return res.data
  },

  generate: async (payload: GenerateTimetablePayload): Promise<GenerationJobItem> => {
    const res = await apiClient.post<GenerationJobItem>('/timetables/generate', payload)
    return res.data
  },

  getGenerationJob: async (jobId: string): Promise<GenerationJobItem> => {
    const res = await apiClient.get<GenerationJobItem>(`/timetables/generation/${jobId}`)
    return res.data
  },

  cancelGenerationJob: async (jobId: string): Promise<GenerationJobItem> => {
    const res = await apiClient.post<GenerationJobItem>(`/timetables/generation/${jobId}/cancel`)
    return res.data
  },

  list: async (params?: {
    academic_year_id?: string
    semester_id?: string
    status?: TimetableStatus
  }): Promise<TimetableSummaryItem[]> => {
    const res = await apiClient.get<TimetableSummaryItem[]>('/timetables', { params })
    return res.data
  },

  getDetail: async (timetableId: string): Promise<TimetableDetailItem> => {
    const res = await apiClient.get<TimetableDetailItem>(`/timetables/${timetableId}`)
    return res.data
  },

  getSectionGrid: async (
    timetableId: string,
    sectionId: string,
  ): Promise<TimetableGridResponse> => {
    const res = await apiClient.get<TimetableGridResponse>(
      `/timetables/${timetableId}/sections/${sectionId}`,
    )
    return res.data
  },

  listStaffWorkloads: async (timetableId: string): Promise<StaffWorkloadSummaryItem[]> => {
    const res = await apiClient.get<StaffWorkloadSummaryItem[]>(
      `/timetables/${timetableId}/staff`,
    )
    return res.data
  },

  getStaffGrid: async (
    timetableId: string,
    staffId: string,
  ): Promise<StaffTimetableViewResponse> => {
    const res = await apiClient.get<StaffTimetableViewResponse>(
      `/timetables/${timetableId}/staff/${staffId}`,
    )
    return res.data
  },

  getRoomGrid: async (
    timetableId: string,
    roomId: string,
  ): Promise<RoomTimetableViewResponse> => {
    const res = await apiClient.get<RoomTimetableViewResponse>(
      `/timetables/${timetableId}/rooms/${roomId}`,
    )
    return res.data
  },

  validate: async (timetableId: string): Promise<ConflictReportResponse> => {
    const res = await apiClient.post<ConflictReportResponse>(
      `/timetables/${timetableId}/validate`,
    )
    return res.data
  },

  getConflicts: async (timetableId: string): Promise<ConflictReportResponse> => {
    const res = await apiClient.get<ConflictReportResponse>(
      `/timetables/${timetableId}/conflicts`,
    )
    return res.data
  },

  updateSession: async (
    timetableId: string,
    sessionId: string,
    payload: SessionUpdatePayload,
  ): Promise<TimetableSessionItem> => {
    const res = await apiClient.put<TimetableSessionItem>(
      `/timetables/${timetableId}/sessions/${sessionId}`,
      payload,
    )
    return res.data
  },

  getAlternatives: async (
    timetableId: string,
    sessionId: string,
  ): Promise<AlternativeSlotItem[]> => {
    const res = await apiClient.get<AlternativeSlotItem[]>(
      `/timetables/${timetableId}/sessions/${sessionId}/alternatives`,
    )
    return res.data
  },

  swapSessions: async (
    timetableId: string,
    sessionIdA: string,
    sessionIdB: string,
  ): Promise<TimetableDetailItem> => {
    const res = await apiClient.post<TimetableDetailItem>(
      `/timetables/${timetableId}/sessions/swap`,
      {
        session_id_a: sessionIdA,
        session_id_b: sessionIdB,
      },
    )
    return res.data
  },

  lockSession: async (
    timetableId: string,
    sessionId: string,
  ): Promise<TimetableSessionItem> => {
    const res = await apiClient.post<TimetableSessionItem>(
      `/timetables/${timetableId}/sessions/${sessionId}/lock`,
    )
    return res.data
  },

  unlockSession: async (
    timetableId: string,
    sessionId: string,
  ): Promise<TimetableSessionItem> => {
    const res = await apiClient.post<TimetableSessionItem>(
      `/timetables/${timetableId}/sessions/${sessionId}/unlock`,
    )
    return res.data
  },

  approve: async (timetableId: string): Promise<TimetableDetailItem> => {
    const res = await apiClient.post<TimetableDetailItem>(`/timetables/${timetableId}/approve`)
    return res.data
  },

  publish: async (timetableId: string): Promise<TimetableDetailItem> => {
    const res = await apiClient.post<TimetableDetailItem>(`/timetables/${timetableId}/publish`)
    return res.data
  },

  listVersions: async (timetableId: string): Promise<TimetableVersionItem[]> => {
    const res = await apiClient.get<TimetableVersionItem[]>(
      `/timetables/${timetableId}/versions`,
    )
    return res.data
  },

  restoreVersion: async (
    timetableId: string,
    versionId: string,
  ): Promise<TimetableDetailItem> => {
    const res = await apiClient.post<TimetableDetailItem>(
      `/timetables/${timetableId}/versions/${versionId}/restore`,
    )
    return res.data
  },

  archive: async (timetableId: string): Promise<TimetableDetailItem> => {
    const res = await apiClient.post<TimetableDetailItem>(`/timetables/${timetableId}/archive`)
    return res.data
  },

  remove: async (timetableId: string): Promise<void> => {
    await apiClient.delete(`/timetables/${timetableId}`)
  },

  deleteSession: async (timetableId: string, sessionId: string): Promise<void> => {
    await apiClient.delete(`/timetables/${timetableId}/sessions/${sessionId}`)
  },

  getMyFacultyPublished: async (): Promise<StaffTimetableViewResponse> => {
    const res = await apiClient.get<StaffTimetableViewResponse>(
      '/timetables/published/my-faculty',
    )
    return res.data
  },

  getMyStudentPublished: async (): Promise<TimetableGridResponse> => {
    const res = await apiClient.get<TimetableGridResponse>('/timetables/published/my-section')
    return res.data
  },
}
