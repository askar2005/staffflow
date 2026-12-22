import { apiClient } from '@/services/api'
import type {
  DeliveryChannel,
  DeliveryStats,
  FailedDeliveryItem,
  HodNotificationDashboard,
  InstitutionNotificationPolicy,
  InstitutionNotificationPolicyUpdate,
  NotificationDeliveryItem,
  NotificationDetailItem,
  NotificationPageResponse,
  NotificationPreference,
  NotificationPreferenceUpdate,
  PushSubscriptionItem,
  ReminderReconcileResult,
  ReminderStatus,
  ReminderStatusSummary,
  ScheduledReminderItem,
} from '@/types/api'

export const notificationService = {
  getFeed: async (params?: {
    unread_only?: boolean
    category?: string
    search?: string
    limit?: number
    offset?: number
  }): Promise<NotificationPageResponse> => {
    const res = await apiClient.get<NotificationPageResponse>('/notifications/feed', {
      params,
    })
    return res.data
  },

  getDetail: async (notificationId: string): Promise<NotificationDetailItem> => {
    const res = await apiClient.get<NotificationDetailItem>(`/notifications/${notificationId}`)
    return res.data
  },

  getPreferences: async (): Promise<NotificationPreference> => {
    const res = await apiClient.get<NotificationPreference>('/notifications/preferences')
    return res.data
  },

  updatePreferences: async (
    payload: NotificationPreferenceUpdate,
  ): Promise<NotificationPreference> => {
    const res = await apiClient.put<NotificationPreference>('/notifications/preferences', payload)
    return res.data
  },

  getInstitutionPolicy: async (): Promise<InstitutionNotificationPolicy> => {
    const res = await apiClient.get<InstitutionNotificationPolicy>('/notifications/policy')
    return res.data
  },

  updateInstitutionPolicy: async (
    payload: InstitutionNotificationPolicyUpdate,
  ): Promise<InstitutionNotificationPolicy> => {
    const res = await apiClient.put<InstitutionNotificationPolicy>(
      '/notifications/policy',
      payload,
    )
    return res.data
  },

  listPushSubscriptions: async (): Promise<PushSubscriptionItem[]> => {
    const res = await apiClient.get<PushSubscriptionItem[]>('/notifications/push/subscriptions')
    return res.data
  },

  subscribePush: async (payload: {
    channel: DeliveryChannel
    endpoint_or_token: string
    p256dh_key?: string | null
    auth_key?: string | null
    device_label?: string | null
  }): Promise<PushSubscriptionItem> => {
    const res = await apiClient.post<PushSubscriptionItem>(
      '/notifications/push/subscribe',
      payload,
    )
    return res.data
  },

  unsubscribePush: async (endpoint_or_token: string): Promise<{ unsubscribed: boolean }> => {
    const res = await apiClient.delete<{ unsubscribed: boolean }>(
      '/notifications/push/unsubscribe',
      { data: { endpoint_or_token } },
    )
    return res.data
  },

  listReminders: async (params?: {
    target_date?: string
    status?: ReminderStatus
    limit?: number
  }): Promise<ScheduledReminderItem[]> => {
    const res = await apiClient.get<ScheduledReminderItem[]>('/reminders', { params })
    return res.data
  },

  getReminderStatus: async (): Promise<ReminderStatusSummary> => {
    const res = await apiClient.get<ReminderStatusSummary>('/reminders/status')
    return res.data
  },

  reconcileReminders: async (params?: {
    target_date?: string
    dispatch_due?: boolean
  }): Promise<ReminderReconcileResult> => {
    const res = await apiClient.post<ReminderReconcileResult>('/reminders/reconcile', null, {
      params,
    })
    return res.data
  },

  getHodDashboard: async (): Promise<HodNotificationDashboard> => {
    const res = await apiClient.get<HodNotificationDashboard>('/hod/notifications/dashboard')
    return res.data
  },

  getDeliveryStats: async (): Promise<DeliveryStats> => {
    const res = await apiClient.get<DeliveryStats>('/hod/notifications/delivery-stats')
    return res.data
  },

  listFailedDeliveries: async (limit = 50): Promise<FailedDeliveryItem[]> => {
    const res = await apiClient.get<FailedDeliveryItem[]>('/hod/notifications/failed', {
      params: { limit },
    })
    return res.data
  },

  retryDelivery: async (deliveryId: string): Promise<NotificationDeliveryItem> => {
    const res = await apiClient.post<NotificationDeliveryItem>(
      `/hod/notifications/${deliveryId}/retry`,
    )
    return res.data
  },
}
