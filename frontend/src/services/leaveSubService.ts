import { apiClient } from '@/services/api'
import type {
  EffectiveTimetableResponse,
  HodLeaveDashboardResponse,
  LeaveApplicationItem,
  LeaveApplicationStatus,
  LeaveDetailItem,
  LeaveTypeConfigItem,
  NotificationItem,
  SubstituteAssignmentStatus,
  SubstituteCandidateItem,
  SubstituteRecommendationBundleItem,
} from '@/types/api'

export interface LeaveAttachmentPayload {
  file_name: string
  mime_type: string
  content_base64: string
}

export interface LeaveCreatePayload {
  leave_type: string
  start_date: string
  end_date: string
  is_partial_day: boolean
  start_period_number?: number | null
  end_period_number?: number | null
  reason: string
  submit: boolean
  attachment?: LeaveAttachmentPayload | null
}

export interface LeaveUpdatePayload {
  leave_type: string
  start_date: string
  end_date: string
  is_partial_day: boolean
  start_period_number?: number | null
  end_period_number?: number | null
  reason: string
  attachment?: LeaveAttachmentPayload | null
  remove_attachment?: boolean
}

export const leaveSubService = {
  // Leave types
  listLeaveTypes: async (activeOnly = false): Promise<LeaveTypeConfigItem[]> => {
    const res = await apiClient.get<LeaveTypeConfigItem[]>('/leave-types', {
      params: { active_only: activeOnly },
    })
    return res.data
  },

  // Faculty leave lifecycle
  listMyLeaves: async (): Promise<LeaveApplicationItem[]> => {
    const res = await apiClient.get<LeaveApplicationItem[]>('/leaves/my')
    return res.data
  },

  createLeave: async (payload: LeaveCreatePayload): Promise<LeaveDetailItem> => {
    const res = await apiClient.post<LeaveDetailItem>('/leaves', payload)
    return res.data
  },

  getMyLeaveDetail: async (leaveId: string): Promise<LeaveDetailItem> => {
    const res = await apiClient.get<LeaveDetailItem>(`/leaves/${leaveId}`)
    return res.data
  },

  updateDraftLeave: async (
    leaveId: string,
    payload: LeaveUpdatePayload,
  ): Promise<LeaveDetailItem> => {
    const res = await apiClient.put<LeaveDetailItem>(`/leaves/${leaveId}`, payload)
    return res.data
  },

  submitDraftLeave: async (leaveId: string): Promise<LeaveDetailItem> => {
    const res = await apiClient.post<LeaveDetailItem>(`/leaves/${leaveId}/submit`)
    return res.data
  },

  cancelLeave: async (leaveId: string, reason: string): Promise<LeaveDetailItem> => {
    const res = await apiClient.post<LeaveDetailItem>(`/leaves/${leaveId}/cancel`, { reason })
    return res.data
  },

  downloadAttachmentUrl: (leaveId: string) => `/api/v1/leaves/${leaveId}/attachment`,

  // HOD Leave Dashboard & Approval
  getHodDashboard: async (): Promise<HodLeaveDashboardResponse> => {
    const res = await apiClient.get<HodLeaveDashboardResponse>('/hod/leaves/dashboard')
    return res.data
  },

  listHodLeaves: async (params?: {
    staff_id?: string
    department_id?: string
    leave_type?: string
    status?: LeaveApplicationStatus
    date_from?: string
    date_to?: string
    search?: string
  }): Promise<LeaveApplicationItem[]> => {
    const res = await apiClient.get<LeaveApplicationItem[]>('/hod/leaves', { params })
    return res.data
  },

  getHodLeaveDetail: async (leaveId: string): Promise<LeaveDetailItem> => {
    const res = await apiClient.get<LeaveDetailItem>(`/hod/leaves/${leaveId}`)
    return res.data
  },

  approveLeave: async (leaveId: string, comment?: string): Promise<LeaveDetailItem> => {
    const res = await apiClient.post<LeaveDetailItem>(`/hod/leaves/${leaveId}/approve`, {
      comment: comment || null,
    })
    return res.data
  },

  rejectLeave: async (leaveId: string, reason: string): Promise<LeaveDetailItem> => {
    const res = await apiClient.post<LeaveDetailItem>(`/hod/leaves/${leaveId}/reject`, {
      reason,
    })
    return res.data
  },

  decideCancellation: async (
    leaveId: string,
    approve: boolean,
    comment?: string,
  ): Promise<LeaveDetailItem> => {
    const res = await apiClient.post<LeaveDetailItem>(
      `/hod/leaves/${leaveId}/cancel-approval`,
      { approve, comment: comment || null },
    )
    return res.data
  },

  // Recommendations & Substitutions
  recommendSubstitutes: async (
    leaveId: string,
  ): Promise<SubstituteRecommendationBundleItem[]> => {
    const res = await apiClient.post<SubstituteRecommendationBundleItem[]>(
      `/leaves/${leaveId}/recommend-substitutes`,
    )
    return res.data
  },

  getRecommendations: async (
    leaveId: string,
  ): Promise<SubstituteRecommendationBundleItem[]> => {
    const res = await apiClient.get<SubstituteRecommendationBundleItem[]>(
      `/leaves/${leaveId}/recommendations`,
    )
    return res.data
  },

  listSubstitutions: async (params?: {
    status?: SubstituteAssignmentStatus
    substitute_staff_id?: string
    leave_application_id?: string
    session_date?: string
  }): Promise<SubstituteCandidateItem[]> => {
    const res = await apiClient.get<SubstituteCandidateItem[]>('/substitutions', { params })
    return res.data
  },

  listMySubstitutions: async (): Promise<SubstituteCandidateItem[]> => {
    const res = await apiClient.get<SubstituteCandidateItem[]>('/substitutions/my')
    return res.data
  },

  confirmSubstitution: async (
    assignmentId: string,
    notes?: string,
  ): Promise<SubstituteCandidateItem> => {
    const res = await apiClient.post<SubstituteCandidateItem>(
      `/substitutions/${assignmentId}/confirm`,
      { notes: notes || null },
    )
    return res.data
  },

  manualAssignSubstitute: async (
    affectedSessionId: string,
    substituteStaffId: string,
    notes?: string,
  ): Promise<SubstituteCandidateItem> => {
    const res = await apiClient.post<SubstituteCandidateItem>('/substitutions/manual-assign', {
      affected_session_id: affectedSessionId,
      substitute_staff_id: substituteStaffId,
      notes: notes || null,
    })
    return res.data
  },

  rejectSubstitution: async (
    assignmentId: string,
    notes?: string,
  ): Promise<SubstituteCandidateItem> => {
    const res = await apiClient.post<SubstituteCandidateItem>(
      `/substitutions/${assignmentId}/reject`,
      { notes: notes || null },
    )
    return res.data
  },

  cancelSubstitution: async (
    assignmentId: string,
    notes?: string,
  ): Promise<SubstituteCandidateItem> => {
    const res = await apiClient.post<SubstituteCandidateItem>(
      `/substitutions/${assignmentId}/cancel`,
      { notes: notes || null },
    )
    return res.data
  },

  // Effective Timetables
  getEffectiveOverview: async (targetDate: string): Promise<EffectiveTimetableResponse> => {
    const res = await apiClient.get<EffectiveTimetableResponse>('/timetables/effective', {
      params: { target_date: targetDate },
    })
    return res.data
  },

  getEffectiveMySection: async (targetDate: string): Promise<EffectiveTimetableResponse> => {
    const res = await apiClient.get<EffectiveTimetableResponse>(
      '/timetables/effective/my-section',
      { params: { target_date: targetDate } },
    )
    return res.data
  },

  getEffectiveSection: async (
    sectionId: string,
    targetDate: string,
  ): Promise<EffectiveTimetableResponse> => {
    const res = await apiClient.get<EffectiveTimetableResponse>(
      `/timetables/effective/sections/${sectionId}`,
      { params: { target_date: targetDate } },
    )
    return res.data
  },

  getEffectiveStaff: async (
    staffId: string,
    targetDate: string,
  ): Promise<EffectiveTimetableResponse> => {
    const res = await apiClient.get<EffectiveTimetableResponse>(
      `/timetables/effective/staff/${staffId}`,
      { params: { target_date: targetDate } },
    )
    return res.data
  },

  // Notifications
  listNotifications: async (unreadOnly = false): Promise<NotificationItem[]> => {
    const res = await apiClient.get<NotificationItem[]>('/notifications', {
      params: { unread_only: unreadOnly },
    })
    return res.data
  },

  getUnreadCount: async (): Promise<number> => {
    const res = await apiClient.get<{ unread_count: number }>('/notifications/unread-count')
    return res.data.unread_count
  },

  markRead: async (notificationId: string): Promise<NotificationItem> => {
    const res = await apiClient.patch<NotificationItem>(
      `/notifications/${notificationId}/read`,
    )
    return res.data
  },

  markAllRead: async (): Promise<void> => {
    await apiClient.post('/notifications/read-all')
  },
}
